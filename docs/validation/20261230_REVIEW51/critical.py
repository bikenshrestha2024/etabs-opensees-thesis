"""One explicit, detached Kocaeli YX building check per damped Trial 1 layout.

Use the pinned study engine and the held queue's read-only prepared identity.
No queue operations, retries, publication or model edits. See README.md.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

import psutil

PINS = {
    "M2": "01e6d0baa0d816c9273b97c711eaf964600622c5007e4f033e5cb0fdb2a9c443",
    "M4": "139f7c85692fe762dc7f24889e82300a766a13537c8e7472a06dcd7e03fcf43b",
    "M6": "0e3fa8e41964a787781fe8a1f83fe37c46e1bb51df4f165e4e013f9fe6742dfe",
}
HERE = Path(__file__).resolve()
PLACE = "Nonlinear_M0_M6"
GAP = 240


def require(ok, issue):
    if not ok:
        raise RuntimeError(issue)


def check(path, pin):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == pin, f"Changed {path.name}")


def admission(runner, out, model, name, worker=False):
    study = out / runner.BASE
    common, root = study / PLACE, study / "Critical"
    for location in (common, out / "Study42/Trials"):
        require((location / "PAUSE_STARTS").is_file(), "A queue hold changed")
    require(not (root / "STOP").exists(), "Critical starts stopped")
    q = runner.read(common / "Queue.json")
    require(q["counts"] == {"DONE": 4, "WAITING": 129}, "Queue state changed")
    entry, = [r for r in q["runs"] if (r["layout"], r["event"], r["orientation"], r["part"]) ==
              (model, "Kocaeli", "YX", 1)]
    require(entry["state"] == "WAITING", "Queue already has this run")
    require(not (common / "Runs" / name).exists(), "Common run exists")
    for key in ("Published", "Uploaded"):
        require(not (common / key / f"trial1_{model}_Kocaeli_YX_1.json").exists(), "Already recorded")
    target = root / "Runs" / name
    if not worker:
        require(not target.exists() and not (root / model).exists(), "Already reserved")
    for path in root.glob("M*/Launch.json"):
        previous = runner.read(path)
        if worker and previous["layout"] == model:
            continue
        require(time.time() - previous["birth"] >= GAP, "Wait four minutes between starts")
    for proc in psutil.process_iter(["pid", "name", "cmdline", "create_time"]):
        if proc.pid == os.getpid() or not (proc.info["name"] or "").lower().startswith("python"):
            continue
        args = proc.info["cmdline"] or []
        if any(Path(v).name.lower() in ("critical.py", "nonlinear_run.py") for v in args):
            if "--worker" in args or "--run" in args:
                require(not (model in args and ("--worker" in args or ("Kocaeli" in args and "YX" in args))),
                        "Another matching worker is active")
                require(time.time() - proc.info["create_time"] >= GAP, "A building worker just started")
    room = runner.free()
    require(all(room[k] >= v for k, v in runner.FREE.items()), f"Insufficient resources {room}")
    return dict(at=time.time(), **room)


def start(out, runner, job, engine, root):
    model, name = job["layout"], job["id"]
    root.mkdir(exist_ok=True)
    lock = root / "Admission.lock"
    with lock.open("x") as handle:
        try:
            samples = []
            for n in range(3):
                if n:
                    time.sleep(15)
                samples.append(admission(runner, out, model, name))
                print(model, samples[-1], flush=True)
            folder = root / model
            scratch = folder / "Scratch"
            scratch.mkdir(parents=True)
            (root / "Runs" / name).mkdir(parents=True)
            env = {k: v for k, v in os.environ.items() if not k.startswith("OPENSEES_") and k != "PYTHONPATH"}
            env.update({k: "1" for k in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                         "NUMEXPR_NUM_THREADS", "PYTHONDONTWRITEBYTECODE", "PYTHONUTF8")})
            env.update({key: str(scratch) for key in ("MPLCONFIGDIR", "TEMP", "TMP", "TMPDIR")})
            env.update(MKL_THREADING_LAYER="SEQUENTIAL", OPENSEES_LINTEL_FY_MPA="550")
            cmd = [sys.executable, "-u", "-B", "-X", "utf8", str(HERE), str(out), "--worker", model]
            with (folder / "Worker.log").open("xb") as log:
                child = subprocess.Popen(cmd, cwd=engine, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                         stderr=subprocess.STDOUT, close_fds=True,
                                         creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
            receipt = dict(layout=model, job=name, pid=child.pid, birth=psutil.Process(child.pid).create_time(),
                           identity=PINS[model], script=runner.sha(HERE), samples=samples, member_step_s=0.0)
            runner.write(folder / "Launch.json", receipt)
            print(name, child.pid, receipt["birth"], flush=True)
        finally:
            handle.close()
            lock.unlink()


def worker(out, runner, job, pair, engine, root):
    model, name = job["layout"], job["id"]
    folder = root / model
    ps = psutil.Process()
    ps.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    for _ in range(60):
        try:
            receipt = runner.read(folder / "Launch.json")
            break
        except (FileNotFoundError, json.JSONDecodeError):
            time.sleep(.25)
    else:
        raise RuntimeError("Missing launch receipt")
    require((receipt["pid"], receipt["birth"], receipt["job"], receipt["script"]) ==
            (ps.pid, ps.create_time(), name, runner.sha(HERE)), "Wrong worker")
    admission(runner, out, model, name, worker=True)
    target = root / "Runs" / name
    require(Path.cwd() == engine and not any(target.iterdir()), "Output or engine mismatch")
    from contextlib import contextmanager
    from functools import partial
    import matched_sections
    original = matched_sections.runtime

    @contextmanager
    def recording(*args, **kwargs):
        # Allow the adapter to validate and load its private engine before importing any components.
        with original(*args, **kwargs) as ctx:
            from components.nonlinear_time_history import member_histories as mh
            require(Path(mh.__file__).resolve().is_relative_to(engine), "Wrong recorder engine")
            # The engine calls sample once per accepted state. Remove only the 20 ms decimation.
            with patch.object(mh, "MemberHistories", partial(mh.MemberHistories, step_s=0.0)):
                yield ctx

    with patch.object(matched_sections, "runtime", recording):
        runner.execute(out, job, pair, target, False, place=PLACE)
    from components.nonlinear_time_history import member_histories as histories
    finished = runner.read(target / "Finished.json")
    data = target / finished["run"] / "NONLINEAR_RC/YX"
    index = runner.read(data / histories.INDEX)
    states = finished["gate"]["accepted_states"]
    require(index["step_s"] == 0 and (data / histories.DATA).stat().st_size == states * index["columns"] * 4,
            "Incomplete all-state recorder")
    runner.write(folder / "Recorded.json", dict(states=states, finished_sha256=runner.sha(target / "Finished.json"),
                                                index_sha256=runner.sha(data / histories.INDEX)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    for verb in ("start", "worker", "check"):
        mode.add_argument("--" + verb, choices=PINS)
    a = parser.parse_args()
    require(__debug__ and os.name == "nt" and sys.version_info[:2] == (3, 12), "Use project Windows Python 3.12")
    model, out = a.worker or a.start or a.check, a.outputs.resolve()
    study = out / "OutriggerBeams/T1"
    common, engine, root = study / PLACE, study / "Engine", study / "Critical"
    matrix = out / "Study42/Trials/Matrix.json"
    name = f"OutriggerBeamsT1_{model}_Kocaeli_YX_ULS_1"
    check(common / "nonlinear_run.py", "157877317c4e5e823470f40695e328ef7608e568e49297d82c39af7dba2cc854")
    check(common / "Setup.json", "c2ac86ae70bb83667faeadcd13aa6ac6a445827dc53548c9ab3eda8634a0f28e")
    check(matrix, "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea")
    prepared = common / "Prepared" / name / "Identity.json"
    check(prepared, PINS[model])
    sys.path[:0] = [str(common / "Adapter"), str(common), str(engine)]
    import nonlinear_run as runner
    require(Path(runner.__file__).resolve() == common / "nonlinear_run.py", "Wrong runner")
    entry, = [r for r in runner.read(matrix) if r["id"] == name.replace("OutriggerBeamsT1", "L5R40")]
    job = runner.trial_job(entry, runner.read(common / "Setup.json"), model)
    require(job == runner.read(prepared)["job"], "Inputs differ from prepared run")
    pair = runner.motions(out, job)
    if a.check:
        print(name, admission(runner, out, model, name))
    elif a.start:
        start(out, runner, job, engine, root)
    else:
        worker(out, runner, job, pair, engine, root)


if __name__ == "__main__":
    main()
