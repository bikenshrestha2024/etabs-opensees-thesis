"""Repeat finished intervals with the third set of bars, one after the other, beside the queue. Nothing in the queue changes.

    python -B docs/validation/20270102_PAIR_BARS/proof_runs.py <outputs folder>          lists the two runs and their states
    python -B docs/validation/20270102_PAIR_BARS/proof_runs.py <outputs folder> --run    starts them

M5 Northridge XY has the highest ratio of the whole wall section, M1 Northridge XY the highest cover strain of a beam. Both have a finished run with the
second set of bars, so only the bars differ. The queue works with one run less meanwhile, so the memory holds. The runs lie in ``Nonlinear_M0_M6/Proof``. A finished one is never repeated.
[REF docs/validation/20270102_PAIR_BARS/README.md]
"""
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
RUNS = tuple(dict(layout=layout, event="Northridge", orientation="XY", part=1) for layout in ("M5", "M1"))
WAIT_S = 30


def state(root, row):
    """FINISHED, BEGUN or WAITING. BEGUN is at work or ended early."""
    import nonlinear_queue

    top = root / "Proof/Runs" / nonlinear_queue.run_name(row)
    return "FINISHED" if (top / "Finished.json").is_file() else "BEGUN" if top.exists() else "WAITING"


def main(outputs, run):
    """List or start the runs. The queue gets its number of parallel runs back at the end, unless the user changed it."""
    from components.ui import run_order
    import nonlinear_setup

    nonlinear_setup.use_final()
    root, outputs = Path(outputs).resolve() / nonlinear_setup.BASE / nonlinear_setup.ALL, Path(outputs).resolve()
    say = lambda text: (root / "Logs/Proof.log").open("a", encoding="utf8").write(time.strftime("%d %b %H:%M ") + text + "\n")
    places = run_order.read(root)["workers"] if run else None
    if places and places > 1:
        run_order.change(root, workers=places - 1)
    try:
        each(outputs, root, run, say)
    finally:
        if places and places > 1 and run_order.read(root)["workers"] == places - 1:
            run_order.change(root, workers=places)


def each(outputs, root, run, say):
    import nonlinear_queue
    import nonlinear_run

    for row in RUNS:
        name = nonlinear_queue.run_name(row)
        if not run:
            print(name, state(root, row))
            continue
        if state(root, row) != "WAITING":
            continue
        if not (root / "Proof/Prepared" / name / "Identity.json").is_file():
            call, options = nonlinear_queue.command(outputs, root, row, f"Proof_{name}_prepare.log", "--proof")
            subprocess.run(call, timeout=900, check=True, **options)
        while any(nonlinear_run.free()[k] < v for k, v in nonlinear_run.FREE.items()):
            time.sleep(WAIT_S)
        say(f"{name} started")
        call, options = nonlinear_queue.command(outputs, root, row, f"Proof_{name}.log", "--proof", "--run")
        code = subprocess.run(call, **options).returncode
        say(f"{name} {'finished' if state(root, row) == 'FINISHED' else f'ended with code {code}'}")


if __name__ == "__main__":
    main(sys.argv[1], "--run" in sys.argv)
