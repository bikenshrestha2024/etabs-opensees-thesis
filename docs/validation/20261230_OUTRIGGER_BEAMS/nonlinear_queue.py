"""The short nonlinear runs of the Trial 1 building in all layouts, one earthquake after the other.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs folder>                    lists the runs and their state, starts nothing
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs folder> --run --workers 4  starts them, needs the go-ahead of the user

``--final`` takes the runs with the final sizes (Trial 3) instead: YX and XY of one earthquake together, and earthquakes without a finished run on these sizes first.
One set is one earthquake in one direction with M0 to M6. A new run starts when a place is free, memory and disk have room and no file PAUSE_STARTS lies in the folder.
A stopped or failed run is named and not started again, and after two failures in a row nothing new starts. A finished run is compressed in place, and its content is compared first.
Every run is prepared before its start, which compares all its settings. The PC may be hibernated at any time: the solvers stop with it and go on after it wakes.
On mains power the queue keeps the PC from falling asleep by itself. No power setting of Windows is changed.
[REF NBC105-2025 9.3, printed pp. 45-48; REPORTS/STUDIES/Peak_Times_8_Earthquakes/README.md; README.md beside this file]
"""
import argparse
import collections
import ctypes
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
# The final sizes have one finished XY run in each layout, in OutriggerBeams/T3/Critical. These are not repeated.
FINISHED = {("M0", "Loma Prieta"), ("M4", "Loma Prieta"), ("M2", "Kocaeli"), *((m, "Gorkha") for m in ("M1", "M3", "M5", "M6"))}
GAP_S = 240             # a run reaches its full memory in this time
LOOK_S = 20
NO_WINDOW = 0x08000000


def ordered(jobs):
    """The runs of the present plates by earthquake, direction, interval and layout."""
    rows = [dict(layout=j["layout"], event=j["plan"]["event"], orientation=j["id"].split("_")[-3], part=j["plan"]["peak_part"], length_s=j["plan"]["duration_s"]) for j in jobs if j["study"] == "L5R40"]
    return sorted(rows, key=lambda r: (EVENTS.index(r["event"]), r["orientation"], r["part"], r["layout"]))


def ordered_final(jobs):
    """The runs with the final sizes, one earthquake after the other in YX and then in XY, so that both directions of M0 to M6 are complete early.

    Earthquakes without a finished run come first, and among them the one whose YX interval adds most to the largest demands.
    """
    from components.nonlinear_time_history import peak_window

    tested = {event for _, event in FINISHED}
    rows = [r for r in ordered(jobs) if r["orientation"] == "YX" or r["part"] > 1 or (r["layout"], r["event"]) not in FINISHED]
    return sorted(rows, key=lambda r: (r["event"] in tested, peak_window.rank(r["event"], "YX"), r["orientation"] != "YX", r["part"], r["layout"]))


def rows_of(jobs):
    """The list of the building in use."""
    return (ordered_final if nonlinear_run.STUDY == nonlinear_setup.FINAL[0] else ordered)(jobs)


def run_name(row):
    return f"{nonlinear_run.STUDY}_{row['layout']}_{row['event'].replace(' ', '-')}_{row['orientation']}_ULS_{row['part']}"


def alive(folder):
    from components.ui import trial_runs

    return trial_runs.alive(folder)


def state(runs, row, own):
    folder = runs / run_name(row)
    # A receipt can appear just before poll() sees the exit. Collect that
    # child (and its report) before the controller decides it can return.
    if folder.name in own:
        return "RUNNING"
    if (folder / "Finished.json").is_file():
        return "DONE"
    if any(alive(f) for f in folder.glob("M?_*") if f.is_dir()):
        return "RUNNING"
    return "STOPPED" if folder.exists() else "WAITING"


def may_start(running, workers, room, paused, since_last_s):
    return running < workers and not paused and since_last_s >= GAP_S and all(room[k] >= v for k, v in nonlinear_run.FREE.items())


def slept(before, now):
    """True if a short wait took minutes of clock time. Then the PC was asleep, and the solvers need a while to fetch their memory back."""
    return now - before > LOOK_S + 60


def hold(root, ends):
    """After two runs in a row without a result nothing new starts, until somebody has looked."""
    if len(ends) < 2 or any(ends[-2:]):
        return False
    (root / "PAUSE_STARTS").write_text("Two runs in a row ended without a result. Look at their logs, then delete this file to go on.\n", "utf8")
    return True


def stay_awake():
    """Ask Windows not to fall asleep by itself while the queue works on mains power. Hibernating by hand is still possible."""
    if os.name != "nt":
        return False
    power = (ctypes.c_ubyte * 12)()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power))
    mains = power[0] == 1
    ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001 if mains else 0x80000000))       # continuous, system required
    return mains


def queue_runs(pid, script="nonlinear_queue.py"):
    import psutil

    try:
        return any(Path(v).name == script for v in psutil.Process(pid).cmdline())
    except psutil.Error:
        return False


def take(lock, owner=queue_runs):
    """Only one queue may work. The lock of a queue that ended with the PC is replaced."""
    if lock.exists():
        if owner(int(lock.read_text())):
            raise SystemExit("This program is already at work.")
        lock.unlink()
    with lock.open("x") as f:
        f.write(str(os.getpid()))


def command(outputs, root, row, log, *more):
    call = [sys.executable, "-B", str(root / "nonlinear_run.py"), str(outputs), row["event"], row["orientation"], "--part", str(row["part"]), "--layout", row["layout"], "--place", root.name,
            *more, "--log", str(root / "Logs" / log)]
    settings = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", OPENSEES_LINTEL_FY_MPA="550", MKL_THREADING_LAYER="SEQUENTIAL", **{k: "1" for k in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")})
    settings.pop("PYTHONPATH", None)
    engine = root / "Engine" if (root / "Engine").is_dir() else root.parent / "Engine"
    return call, dict(cwd=engine, env=settings, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW if os.name == "nt" else 0)


def start(outputs, root, row):
    call, options = command(outputs, root, row, f"{run_name(row)}.log", "--run")
    return subprocess.Popen(call, **options)


def prepared(outputs, root, row):
    """The preparation builds the case, compares every setting and starts no solution. A run needs it, and it is made once."""
    identity = root / "Prepared" / run_name(row) / "Identity.json"
    if not identity.is_file():
        call, options = command(outputs, root, row, f"{run_name(row)}_prepare.log")
        subprocess.run(call, timeout=900, **options)
    return identity.is_file()


def turn(root, rows, runs, own, workers):
    """The runs in the order of the form, with their states, and the number of parallel runs."""
    from components.ui import run_order

    saved, by_name = run_order.read(root), {run_name(r): r for r in rows}
    workers = saved["workers"] or workers
    return note(root, [by_name[n] for n in run_order.arranged(list(by_name), saved["order"])], runs, own, saved["removed"], workers), workers


def note(root, rows, runs, own, removed=(), workers=None):
    states = [dict(r, name=run_name(r), state=state(runs, r, own)) for r in rows]
    for r in states:
        if r["state"] == "WAITING" and r["name"] in removed:
            r["state"] = "REMOVED"
    temporary = root / "Queue.tmp"
    payload = json.dumps(dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), pid=os.getpid(), workers=workers,
                              counts=collections.Counter(r["state"] for r in states), runs=states), indent=1) + "\n"
    # A Windows reader may briefly deny replacement. Keep the previous
    # snapshot intact and retry only access, sharing and lock violations.
    written = False
    delays = (0, 0.05, 0.1, 0.2, 0.4, 0.8)
    for attempt, delay in enumerate(delays, 1):
        if delay:
            time.sleep(delay)
        try:
            if not written:
                temporary.write_text(payload, "utf8")
                written = True
            os.replace(temporary, root / "Queue.json")
            return states
        except OSError as error:
            if getattr(error, "winerror", None) not in (5, 32, 33):
                raise
            if attempt == len(delays):
                print("Queue.json update failed. No new starts this cycle.", error, flush=True)
                if not own:
                    raise
    # Both controllers start only WAITING rows. Keep polling owned children
    # and collecting exits. This hold is local to this cycle, never persisted.
    return [dict(r, state="BLOCKED") if r["state"] == "WAITING" else r for r in states]


def work(outputs, rows, workers):
    from components.shared import disk_space
    from components.ui import run_order

    root = outputs / nonlinear_run.BASE / nonlinear_setup.ALL
    runs, live, last, ends, refused = root / "Runs", {}, -GAP_S, [], set()
    (root / "Logs").mkdir(exist_ok=True)
    take(root / "Queue.lock")
    known = {run_name(r) for r in rows}
    live.update({name: run_order.Adopted(p) for name, p in run_order.solvers(root).items() if name in known})     # the runs of the queue program before this one
    if live:
        print(time.strftime("%d %b %H:%M"), "goes on with", ", ".join(sorted(live)), flush=True)
    try:
        while True:
            for name in [n for n, p in live.items() if p.poll() is not None]:
                del live[name]
                finished = (runs / name / "Finished.json").is_file()
                print(time.strftime("%d %b %H:%M"), name, "finished" if finished else "ended without a result", flush=True)
                if finished or (runs / name).exists():          # a run that found too little memory made no folder and waits again
                    ends.append(finished)
                    hold(root, ends)
                if finished and disk_space.AVAILABLE:
                    disk_space.compress(runs / name)
            stay_awake()
            states, places = turn(root, rows, runs, set(live), workers)
            run_order.keep_paused(root, live)
            running = sum(r["state"] == "RUNNING" for r in states)
            waiting = [r for r in states if r["state"] == "WAITING" and run_name(r) not in live and run_name(r) not in refused]
            if not waiting and not running and not any(r["state"] == "BLOCKED" for r in states):
                return states
            if waiting and may_start(running, places, nonlinear_run.free(), (root / "PAUSE_STARTS").exists(), time.monotonic() - last):
                row = waiting[0]
                if prepared(outputs, root, row):
                    live[run_name(row)], last = start(outputs, root, row), time.monotonic()
                    print(time.strftime("%d %b %H:%M"), run_name(row), "started", flush=True)
                else:
                    refused.add(run_name(row))
                    ends.append(False)
                    hold(root, ends)
                    print(time.strftime("%d %b %H:%M"), run_name(row), "was refused by its preparation", flush=True)
            before = time.time()
            time.sleep(LOOK_S)
            if slept(before, time.time()):
                last = time.monotonic()
                print(time.strftime("%d %b %H:%M"), "the PC was asleep, the runs go on", flush=True)
    finally:
        (root / "Queue.lock").unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("outputs", type=Path)
    p.add_argument("--run", action="store_true")
    p.add_argument("--final", action="store_true", help="the final sizes (Trial 3) instead of Trial 1")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 7))
    p.add_argument("--log", type=Path)
    a = p.parse_args()
    if a.log:
        nonlinear_run.to_log(a.log)
    if a.final:
        nonlinear_setup.use_final()
    outputs = a.outputs.resolve()
    rows = rows_of(json.loads((outputs / "Study42/Trials/Matrix.json").read_bytes()))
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
