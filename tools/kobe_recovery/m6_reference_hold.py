"""Keep older M6 workers in memory while the corresponding direct trials run."""

import json
import os
from pathlib import Path
import sys
import time

HOME = Path("M6_Edge_Kobe").resolve()
DIRECT = HOME / "Load_Path/Step_Trials/Direct"
STATE = DIRECT / "Reference_Hold.json"


def read(path):
    return json.loads(path.read_bytes())


def identity_matches(axis, folder, receipt, args, trial):
    if (
        axis not in ("XY", "YX")
        or receipt["layout"] != "M6"
        or receipt["orientation"] != axis
        or receipt["target_s"] != 40.94
        or receipt["status"] not in ("DYNAMIC", "GRAVITY", "ASSEMBLY")
        or bool(receipt.get("step_trial")) != trial
    ):
        return False
    if trial:
        return (
            len(args) >= 3
            and Path(args[-3]).name == "m6_direct_trial.py"
            and args[-2:] == [axis, "--alongside"]
            and folder == DIRECT / axis
            and receipt["step_trial"]["tolerance"] == 1e-7
        )
    name = "history.py" if axis == "XY" else "edge_history.py"
    return (
        len(args) >= 7
        and Path(args[2]).name == name
        and args[3:5] == ["M6", axis]
        and Path(args[5]).resolve() == folder
        and "--edge" in args
    )


def checked(axis, folder, pid, trial):
    import psutil

    p = psutil.Process(pid)
    receipt = read(folder / "Progress.json")
    if (
        receipt["worker_pid"] != pid
        or Path(p.exe()) != Path(sys.executable)
        or Path(p.cwd()) != Path.cwd()
        or p.status() == psutil.STATUS_STOPPED
        or not identity_matches(axis, folder, receipt, p.cmdline(), trial)
    ):
        raise ValueError(f"Verify active solver identity for {folder}")
    return p


def write(data):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(dict(monitor=os.getpid(), updated=time.time(), cases=data), indent=2)
    )
    tmp.replace(STATE)


def monitor(ids):
    import psutil

    if len(ids) != 4 or len(set(ids)) != 4 or STATE.exists():
        raise ValueError("Expected four distinct active workers and a fresh hold")
    refs = [HOME / "Load_Path/SharedPair/XY", HOME / "YX"]
    pairs = {}
    data = {}
    for i, axis in enumerate(("XY", "YX")):
        old = checked(axis, refs[i], ids[i], False)
        trial = checked(axis, DIRECT / axis, ids[i + 2], True)
        pairs[axis] = (old, trial)
        data[axis] = dict(
            reference=old.pid,
            reference_started=old.create_time(),
            trial=trial.pid,
            trial_started=trial.create_time(),
            status="Verified",
        )
    with STATE.open("x") as f:
        json.dump(dict(monitor=os.getpid(), cases=data), f)
    held = {}

    def release(ax):
        p = held[ax]
        if p.is_running():
            p.resume()
            data[ax].update(status="Resumed", released=time.time())
        else:
            data[ax].update(status="Reference exited", released=time.time())
        del held[ax]
        print(ax, data[ax]["status"], flush=True)

    try:
        for ax, (old, trial) in pairs.items():
            if not trial.is_running():
                raise RuntimeError("Trial exited before hold")
            old.suspend()
            held[ax] = old
            data[ax].update(status="Paused in memory", held=time.time())
            write(data)
            print(ax, old.pid, "paused for", trial.pid, flush=True)
        while held:
            for ax in list(held):
                if not pairs[ax][1].is_running():
                    try:
                        release(ax)
                    except psutil.Error as e:
                        print("Retrying release", ax, e, flush=True)
            try:
                write(data)
            except PermissionError:
                pass
            if held:
                time.sleep(10)
    finally:
        for ax in list(held):
            try:
                release(ax)
            except psutil.Error as e:
                print("Check reference", ax, e, flush=True)
        write(data)


if __name__ == "__main__":
    monitor([int(arg) for arg in sys.argv[1:]])
