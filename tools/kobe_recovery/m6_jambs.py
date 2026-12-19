"""Test XY and YX reversals on the central and east piers, with every accepted substep."""

import os
import csv
import sys
import json
import argparse
import math
from pathlib import Path
from hashlib import sha256

SHARED = (
    (1, True, 14718),
    (1, "centre", 18663),
    (1, "centre", 18660),
    (4, True, 18937),
)
CASES = (
    (1, True, 14749),
    (1, "centre", 19364),
    (3, "centre", 19352),
    (15, True, 19579),
)


def run_one(
    h, pier, dyn, control, study, level, side, node, end, split, fit, trbdf2=False
):
    folder = (
        study
        / "Load_Path"
        / ("TRBDF2" if trbdf2 else "Matrix" if fit in {"core", "web"} else "Jambs")
    )
    folder.mkdir(exist_ok=True)
    prefix = folder / f"{node}_{fit}_{split}_{round(end * 10**7)}"
    if prefix.with_suffix(".csv").exists() or prefix.with_suffix(".json").exists():
        raise FileExistsError(prefix)
    shared = node in {x[2] for x in SHARED}
    component = 2 if shared else 0
    case = "Load_Path/SharedPair/XY" if shared else "YX"
    data = dyn.inputs(h, pier, study, case, level, side, end, committed=True)
    incident = {data.tags[k] for k in data.tags if node in k}
    if (
        node not in data.xyz
        or node in data.base
        or node in data.top
        or len(incident) != (4 if node in {14718, 14749, 18663, 18937} else 2)
    ):
        raise ValueError("Expected a free node on a jamb or corner")
    env, changed, files = control.prepare(h, study, fit)
    try:
        rows, failed = dyn.replay(
            env,
            pier,
            data,
            None,
            True,
            node,
            split=split,
            component=component,
            trbdf2=trbdf2,
        )
    finally:
        h.ops.wipe()
    if (
        not rows
        or len(changed) != {"original": 0, "both": 41, "web": 1, "core": 40}[fit]
    ):
        raise ValueError("Missing wall actions or law coverage")
    if not all(math.isfinite(x) for r in rows for x in r):
        raise ValueError("Nonfinite cut response")
    reached = rows[-1][0]
    columns = [
        "time_s",
        "dt_s",
        "imposed_error",
        "iterations",
        "rhs",
        "free_kN",
        "free_kNm",
        "watch_Z_kN" if shared else "watch_X_kN",
        "watch_UZ_m" if shared else "watch_UX_m",
        "base_X_kN",
        "base_Y_kN",
        "base_Z_kN",
    ]
    peaks = {k: max((r[i] for r in rows), key=abs) for i, k in enumerate(columns)}
    path = prefix.with_suffix(".csv")
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)
    watch = columns[7]
    result = dict(
        case=case,
        integrator="TRBDF2" if trbdf2 else "Newmark",
        watch=watch,
        node=node,
        level=level,
        model=data.model,
        motion=data.input_sha256,
        fit=fit,
        changes=len(changed),
        inputs=files,
        split=split,
        end=end,
        accepted=reached,
        retries=len(failed),
        incident=sorted(incident),
        peak=peaks,
        peak_time=max(rows, key=lambda r: abs(r[7]))[0],
        unreliable=peaks["free_kN"] > 1.0e5 or abs(end - reached) > 1e-8,
        csv_sha256=sha256(path.read_bytes()).hexdigest(),
    )
    with prefix.with_suffix(".json").open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(
        prefix.name,
        reached,
        len(failed),
        peaks["free_kN"],
        peaks[watch],
        result["peak_time"],
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("end", type=float)
    parser.add_argument(
        "--nodes", nargs="+", type=int, choices=[c[2] for c in CASES + SHARED]
    )
    parser.add_argument("--shared-xy", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--trbdf2", action="store_true")
    group.add_argument(
        "--matrix", action="store_true", help="Change one concrete region at a time"
    )
    a = parser.parse_args()
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    import psutil

    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    sys.path.insert(0, str(Path.cwd()))
    selected = SHARED if a.shared_xy else tuple(reversed(CASES))
    if a.nodes and not set(a.nodes) <= {c[2] for c in selected}:
        raise ValueError("Monitor does not belong to the selected building")
    if a.shared_xy:
        sys.path.insert(0, str(Path("RevisionDriver").resolve()))
        import history as h
    else:
        import edge_history as h
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_pier as pier
    import m6_pier_dynamic as dyn
    import m6_peak_control as control

    study = Path.cwd() / "M6_Edge_Kobe"
    variants = (
        ("original",)
        if a.trbdf2
        else ("core", "web")
        if a.matrix
        else ("original", "both")
    )
    for level, side, node in selected:
        if a.nodes and node not in a.nodes:
            continue
        for split in (1, 2):
            for fit in variants:
                if (
                    psutil.virtual_memory().available < 2**31
                    or proc.memory_info().peak_wset > 2**30
                ):
                    raise RuntimeError("Wall test memory limit")
                run_one(
                    h,
                    pier,
                    dyn,
                    control,
                    study,
                    level,
                    side,
                    node,
                    a.end,
                    split,
                    fit,
                    a.trbdf2,
                )


if __name__ == "__main__":
    main()
