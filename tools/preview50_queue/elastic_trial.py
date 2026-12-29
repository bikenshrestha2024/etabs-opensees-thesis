"""Check if one isolated Trial F elastic analysis can start. Default is read only.

No P36 or nonlinear dispatch. [REF tools/preview50_queue/README.md]
"""

import argparse
import os
import shutil
import subprocess
import sys

import psutil

if __package__:
    from . import bind_trial as binding
    from . import stage
else:
    import bind_trial as binding
    import stage

ROOT = binding.ROOT
BUILD = ROOT / "Build"
PIN = "5155e5541f925dfe5a3c3978c058bb9763a92fc179ddf38399a94c95657f27a6"
PLAN = ["GRAVITY", "IS_INITIAL", "COMBINATIONS", "RAYLEIGH", "MODAL", "DRIFT", "MRSM"]


def _resources():
    live = stage._read(stage.BASE / "Nonlinear_Queue/20261227_215741/Status.json")
    count = sum(j["status"] != "DONE" for j in live["jobs"])
    holds = stage._resource_holds(
        count,
        psutil.virtual_memory().available / 2**30,
        shutil.disk_usage(ROOT).free / 2**30,
    )
    if any((base / "Nonlinear_Queue/PAUSE_STARTS").exists() for base in (stage.BASE, ROOT / "Cases")):
        holds.append("new starts paused by user")
    if len(live["jobs"]) != 131 or live["held"]:
        holds.append("unsettled live queue")
    if any(
        (stage.TRIAL / "Build" / f).exists() for f in ("Review.lock", "Recovery.lock")
    ):
        holds.append("Preview50 controller")
    return holds


def _ready():
    plan = binding.DEST / "HeldManifest.json"
    stage._check(stage._sha(plan) == PIN, "Unknown held manifest")
    jobs = stage._read(plan)["jobs"]
    seen = set()
    pending = []
    for j in jobs:
        name = j["layout"]
        if name in seen:
            continue
        seen.add(name)
        done = BUILD / f"Solved{name}.json"
        if done.exists():
            stage._check(stage._solved(done, j), f"Invalid Trial F receipt {name}")
            continue
        pending.append(j)
    if not pending:
        return None, []
    j = pending[0]
    name = j["layout"]
    case = ROOT / "Cases" / name
    stage._check(
        case.resolve() == case and (ROOT / "Engine").resolve() == ROOT / "Engine",
        "Unexpected target path",
    )
    stage._check(
        stage._sha(BUILD / f"Built{name}.json") == j["build_sha256"]
        and stage._sha(case / stage.MODEL) == j["model_sha256"]
        and stage._sha(case / stage.CONFIG) == j["config_sha256"],
        "Invalid model or build ID",
    )
    holds = _resources()
    if not stage._solved(
        stage.TRIAL / "Build" / f"Solved{name}.json",
        {
            "model_sha256": j["preview_sha256"],
            "config_sha256": j["preview_config_sha256"],
        },
    ):
        holds.append("Preview50 incomplete")
    if (ROOT / f"{name}_solve.log").exists() or list(
        case.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json")
    ):
        holds.append("existing attempt")
    if (BUILD / "Elastic.lock").exists():
        holds.append("elastic reservation")
    return j, holds


def _run(job):
    name = job["layout"]
    case = ROOT / "Cases" / name
    engine = ROOT / "Engine"
    for k in (
        "MKL_NUM_THREADS",
        "OMP_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
    ):
        os.environ[k] = "1"
    os.environ.update(MKL_THREADING_LAYER="SEQUENTIAL", OPENSEES_LINTEL_FY_MPA="550")
    cmd = [
        sys.executable,
        "-B",
        "-m",
        "components.model.run_all_checks",
        str(case),
        "--stages",
        *PLAN,
        "--workers",
        "1",
        "--update-case-code",
    ]
    lock = BUILD / "Elastic.lock"
    with lock.open("x") as f:
        f.write(str(os.getpid()))
    try:
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(stage.REPO / "tools/preview50_queue/bind_trial.py"),
                "verify",
            ],
            check=True,
            cwd=stage.REPO,
        )
        stage._check(not _resources(), "Resources changed")
        register = "engineering/model_candidates/lintel_wall_objects.json"
        local = case / "OpenSees_Runtime_V118" / register
        if not local.exists():
            local.parent.mkdir(exist_ok=True, parents=True)
            with local.open("xb") as f:
                f.write((engine / register).read_bytes())
        stage._check(
            stage._sha(local) == stage._sha(engine / register),
            "Lintel geometry mismatch",
        )
        with (ROOT / f"{name}_solve.log").open("xb") as f:
            subprocess.run(
                cmd,
                cwd=engine,
                stdout=f,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "IDLE_PRIORITY_CLASS", 0),
                check=True,
            )
        (status,) = case.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json")
        stage._check(stage._solved(status, job), "Unsettled elastic output")
        saved = BUILD / f"Solved{name}.json"
        with saved.open("xb") as f:
            f.write(status.read_bytes())
    finally:
        lock.unlink()


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--one",
        action="store_true",
        help="Start only one eligible isolated elastic layout",
    )
    args = parser.parse_args()
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    job, holds = _ready()
    if not job:
        print("All seven elastic receipts present")
        return 0
    print(job["layout"], " | ".join(holds) if holds else "eligible for elastic check")
    if holds:
        return 2
    if args.one:
        _run(job)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
