"""Dedicated one-metre M0–M6 trials. Never write to the active reference queue."""

import sys, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
ROOT_DIR = SRC.parents[2]
REPO = ROOT_DIR / "mesh-grid-verified"
if (
    Path(sys.argv[0]).name == "history.py"
    or os.environ.get("KOBE_REVIEW_WORKER") == "1"
):
    REPO = Path(
        os.environ.get("KOBE_WORKER_REPO", ROOT_DIR / "kobe-recovery-main")
    ).resolve()
    if not (REPO / "components/nonlinear_time_history/runner_and_gui.py").is_file():
        raise FileNotFoundError(REPO)
RD = ROOT_DIR / "outputs/Export5_RC_Detailing"
ENV = Path("D:/condaenvs/etabs_env312")
if Path(sys.executable).resolve().parent != ENV or sys.flags.optimize:
    raise RuntimeError("Use the registered Python environment without -O or -OO")
os.environ.update(
    MKL_THREADING_LAYER="SEQUENTIAL",
    MKL_NUM_THREADS="1",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    PYTHONDONTWRITEBYTECODE="1",
)
sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC))
import Run_Core

sys.path.insert(0, str(REPO))
Run_Core.REPO = REPO
sys.path.insert(1, str(RD))
OUT = HERE / "Layouts"
OUT.mkdir(exist_ok=True)
import Build_Regular

Build_Regular.OUT = OUT
import components.model.assembly as assembly

assert Path(assembly.__file__).is_relative_to(REPO)
if __name__ == "__main__":
    print(OUT, REPO)
