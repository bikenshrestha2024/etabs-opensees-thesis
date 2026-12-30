"""The short nonlinear runs of the Trial 1 building in all layouts, one earthquake after the other.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs folder>                    lists the runs and their state, starts nothing
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs folder> --run --workers 4  starts them, needs the go-ahead of the user

One set is one earthquake in one direction with M0 to M6. A new run starts when a place is free, memory and disk have room and no file PAUSE_STARTS lies in the folder.
A stopped or failed run is named and not started again. A finished run is compressed in place, and its content is compared first.
[REF NBC105-2025 9.3, printed pp. 45-48; REPORTS/STUDIES/Peak_Times_8_Earthquakes/README.md; README.md beside this file]
"""
import argparse
import collections
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3])]
import nonlinear_run
import nonlinear_setup

EVENTS = "Loma Prieta", "Gorkha", "Landers", "Northridge", "Kobe", "Kocaeli", "Chi-Chi", "Hector Mine"
GAP_S = 240             # a run reaches its full memory in this time
NO_WINDOW = 0x08000000


def ordered(jobs):
    """The runs of the present plates by earthquake, direction, interval and layout."""
    rows = [dict(layout=j["layout"], event=j["plan"]["event"], orientation=j["id"].split("_")[-3], part=j["plan"]["peak_part"], length_s=j["plan"]["duration_s"]) for j in jobs if j["study"] == "L5R40"]
    return sorted(rows, key=lambda r: (EVENTS.index(r["event"]), r["orientation"], r["part"], r["layout"]))


def run_name(row):
    return f"{nonlinear_run.STUDY}_{row['layout']}_{row['event'].replace(' ', '-')}_{row['orientation']}_ULS_{row['part']}"


def state(runs, row, own):
    folder = runs / run_name(row)
    if (folder / "Finished.json").is_file():
        return "DONE"
    if folder.name in own:
        return "RUNNING"
    return "STOPPED" if folder.exists() else "WAITING"


def may_start(running, workers, room, paused, since_last_s):
    return running < workers and not paused and since_last_s >= GAP_S and all(room[k] >= v for k, v in nonlinear_run.FREE.items())


def start(outputs, root, row):
    name = run_name(row)
    call = [sys.executable, "-B", str(root / "nonlinear_run.py"), str(outputs), row["event"], row["orientation"], "--part", str(row["part"]), "--layout", row["layout"], "--place", root.name,
            "--run", "--log", str(root / "Logs" / f"{name}.log")]
    settings = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", OPENSEES_LINTEL_FY_MPA="550", MKL_THREADING_LAYER="SEQUENTIAL", **{k: "1" for k in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")})
    settings.pop("PYTHONPATH", None)
    return subprocess.Popen(call, cwd=root.parent / "Engine", env=settings, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW if os.name == "nt" else 0)


def note(root, rows, runs, own):
    states = [dict(r, state=state(runs, r, own)) for r in rows]
    temporary = root / "Queue.tmp"
    temporary.write_text(json.dumps(dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), pid=os.getpid(), counts=collections.Counter(r["state"] for r in states), runs=states), indent=1) + "\n", "utf8")
    os.replace(temporary, root / "Queue.json")
    return states


def work(outputs, rows, workers):
    from components.shared import disk_space

    root = outputs / nonlinear_run.BASE / nonlinear_setup.ALL
    runs, live, last = root / "Runs", {}, -GAP_S
    (root / "Logs").mkdir(exist_ok=True)
    with (root / "Queue.lock").open("x") as lock:
        lock.write(str(os.getpid()))
    try:
        while True:
            for name in [n for n, p in live.items() if p.poll() is not None]:
                del live[name]
                if (runs / name / "Finished.json").is_file() and disk_space.AVAILABLE:
                    disk_space.compress(runs / name)
            states = note(root, rows, runs, set(live))
            waiting = [r for r in states if r["state"] == "WAITING" and run_name(r) not in live]
            if not waiting and not live:
                return states
            if waiting and may_start(len(live), workers, nonlinear_run.free(), (root / "PAUSE_STARTS").exists(), time.monotonic() - last):
                live[run_name(waiting[0])], last = start(outputs, root, waiting[0]), time.monotonic()
            time.sleep(20)
    finally:
        (root / "Queue.lock").unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("outputs", type=Path)
    p.add_argument("--run", action="store_true")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 7))
    p.add_argument("--log", type=Path)
    a = p.parse_args()
    if a.log:
        nonlinear_run.to_log(a.log)
    outputs = a.outputs.resolve()
    rows = ordered(json.loads((outputs / "Study42/Trials/Matrix.json").read_bytes()))
    if a.run:
        rows = work(outputs, rows, a.workers)
    runs = outputs / nonlinear_run.BASE / nonlinear_setup.ALL / "Runs"
    sets = collections.defaultdict(collections.Counter)
    for r in rows:
        sets[r["event"], r["orientation"]][state(runs, r, set())] += 1
    for (event, order), count in sets.items():
        print(f"{event} {order}: " + ", ".join(f"{k.lower()} {v}" for k, v in count.items()))
    print(f"{len(rows)} runs, {sum(r['length_s'] for r in rows):.1f} s of shaking")


if __name__ == "__main__":
    main()
