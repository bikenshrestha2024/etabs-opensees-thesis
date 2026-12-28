"""One offline M4 review. Run from the checkout with -B only after controller reviews."""
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import psutil

here = Path(__file__).resolve().parent
out = here.parents[1]
trial = out / "Taper17"
M4 = "a600ec848bc80d453dbf03534defa90966998408f982ced4c4839fcd7c9df850"

def budget():
    if psutil.virtual_memory().available < 1.75 * 2**30:
        raise SystemExit("Insufficient free RAM for postprocessing")

def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def preflight():
    if not __debug__:
        raise RuntimeError("Assertions required")
    budget()
    if not (Path.cwd() / "components/nbc105/reinforcement_design.py").is_file():
        raise SystemExit("Run from the solver checkout")
    receipt = trial / "Build/SolvedM4.json"
    if not receipt.is_file():
        raise SystemExit("M4 controller has not supplied a completed receipt")
    d = json.loads(receipt.read_bytes())
    assert d["model_sha256"] == M4
    assert len(d["jobs"]) == 13 and all(r["status"] == "DONE" for r in d["jobs"])
    assert len(table(here.parent / "M2/ByMethod.csv")) == 40
    assert len(table(here.parent / "M2/FrameMethods.csv")) == 14
    assert len(table(out / "Study20/M2/Trial.csv")) == 7
    assert (out / "Cage17/M4/FrameChecks.csv").is_file()
    assert (trial / "Frame/Common/Inputs/M4_quarter.npz").is_file()
    stages = table(out / "Dual17/Taper17/Stages.csv")
    assert sum(r["layout"] == "M4" and r["model_sha256"] == M4 and r["status"] == "DONE" for r in stages) == 13
    logs = (out / "Study18/recover.log").read_text(encoding="utf-8",errors="replace").splitlines()
    results = [line.rstrip() for line in logs if "M4_review.log" in line]
    assert len(results) >= 3 and all(line.endswith(" True") for line in results[-3:])

def run():
    sys.dont_write_bytecode = True
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[var] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    preflight()
    for script in ("verify_sources", "audit", "frames22", "coupling_static", "coupling_fit"):
        budget()
        subprocess.run([sys.executable, "-B", str(here / (script + ".py"))], check=True,
                       creationflags=subprocess.IDLE_PRIORITY_CLASS if os.name == "nt" else 0)
    assert len(table(here / "ByMethod.csv")) == 45 and len(table(here / "FrameMethods.csv")) == 14
    budget()
    beam_trial = out / "Study20/beam_trial.py"
    assert hashlib.sha256(beam_trial.read_bytes()).hexdigest() == "83690019e33a3e782a5733e4e35339ce9f358a472bf956a8157ba6a7660661da"
    destination = beam_trial.parent / "M4"
    if not destination.exists():
        functions = runpy.run_path(str(beam_trial))
        if os.name == "nt":
            psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
        functions["run"]("M4")
    rows = table(destination / "Trial.csv")
    assert len(rows) == 7 and all(r["layout"] == "M4" and r["approved"] == "False" for r in rows)
    assert len(table(destination / "Groups.csv")) == 7 * 41
    print("M4 completed offline review. No configuration or solver changes.")

if __name__ == "__main__":
    run()
