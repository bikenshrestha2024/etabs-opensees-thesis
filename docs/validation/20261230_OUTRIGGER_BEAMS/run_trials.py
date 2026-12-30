"""Run gravity, modal, ESM and MRSM of one trial with its own frozen engine. Linear analyses only.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/run_trials.py <trial folder> [--layout M5] [--after <file>] [--states ULS SLS] [--workers 1]

``--after`` waits until another run has written its admission file, so that both do not ask for memory at the same moment.
[REF NBC105-2025 5.1, 6 and 7, printed pp. 28-41; README.md beside this file]
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil

STAGES = "GRAVITY MODAL IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MRSM".split()
FREE_GIB, DISK_GIB = 6.5, 25.


def ready(root, after=None):
    return ((after is None or after.is_file()) and psutil.virtual_memory().available > FREE_GIB * 2**30
            and shutil.disk_usage(root).free > DISK_GIB * 2**30)


def open_states(case, states):
    """The limit states whose last stage, the response spectrum, has no result yet."""
    return [s for s in states if not any(case.glob(f"05_MRSM/RUNS/{s}/*/02_RESULTS/MRSM_Results_V132.json"))]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path)
    p.add_argument("--layout", default="M5")
    p.add_argument("--after", type=Path)
    p.add_argument("--states", nargs="+", default=["ULS"])
    p.add_argument("--stages", nargs="+", default=STAGES)
    p.add_argument("--workers", default="1")
    p.add_argument("--again", action="store_true")
    a = p.parse_args()
    root = a.root.resolve()
    case = root / "Cases" / a.layout
    if not case.is_dir():
        raise SystemExit(f"{case} is not built.")
    states = a.states if a.again else open_states(case, a.states)
    if not states:
        raise SystemExit(f"{a.layout} is solved for {' and '.join(a.states)}. --again solves it once more.")
    limit = time.monotonic() + 3600
    while not ready(root, a.after):
        if time.monotonic() > limit:
            raise SystemExit("No free memory or the other run did not start within one hour. Nothing was started.")
        time.sleep(15)
    env = dict(os.environ, MKL_THREADING_LAYER="SEQUENTIAL", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENSEES_LINTEL_FY_MPA="550", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg", PYTHONPATH=str(root / "Engine"))
    done = subprocess.run([sys.executable, "-B", "-m", "components.model.run_all_checks", str(case), "--stages", *a.stages, "--states", *states,
                           "--workers", a.workers], cwd=root / "Engine", env=env,
                          creationflags=getattr(subprocess, "IDLE_PRIORITY_CLASS", 0))
    raise SystemExit(done.returncode)


if __name__ == "__main__":
    main()
