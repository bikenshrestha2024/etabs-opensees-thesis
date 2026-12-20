"""Storeys 14–16 of the original YX east U. One fresh native process per trial."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys


def select_motion(current, other, component):
    import numpy as np

    if current.shape != other.shape or not np.array_equal(current[:, 0], other[:, 0]):
        raise ValueError("Different clocks")
    result = current.copy()
    cols = {"all": slice(1, 4), "x": 1, "y": 2, "rz": 3, "translations": slice(1, 3)}[
        component
    ]
    result[:, cols] = other[:, cols]
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite motion")
    return result


def run(level, load, motion, component, split, attempt):
    import numpy as np

    sys.path.insert(0, str(Path.cwd()))
    import edge_history as h

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_pier as pier
    import m6_pier_dynamic as dyn

    root = Path.cwd() / "M6_Edge_Kobe"
    folder = root / "Load_Path" / "Storey_15"
    folder.mkdir(exist_ok=True)
    dest = folder / f"S{level}_P{load}_U{motion}_{component}_{split}_{attempt}.json"
    path = dest.with_suffix(".csv")
    if path.exists() or dest.exists():
        raise FileExistsError(dest)
    d = dyn.inputs(h, pier, root, "YX", level, True, 2.90, committed=True)
    if not math.isclose(d.height, 3.8) or len(d.panels) != 50:
        raise ValueError("Different pier")
    (node,) = [
        n
        for n, p in d.xyz.items()
        if np.allclose(p, (16.0, 12.0, 3.8 * (level - 1) + 2.3 / 3), rtol=0, atol=1e-7)
    ]
    if motion != level:
        other = pier.kinematics(root / "YX/Storey_Centre_History.csv", motion, 2.90)
        d.motion = select_motion(d.motion, other, component)
    ledger = root.parent / "Edge_Beams/Gravity/M6/Seismic_Storeys.csv"
    if load != level:
        with ledger.open(encoding="utf-8-sig") as f:
            (source,) = [r for r in csv.DictReader(f) if int(r["storey"]) == load]
        d.loads = pier.section_load(d.panels, d.xyz, 3.8 * level, source)
    xyz = d.xyz[node]
    try:
        rows, failed = dyn.replay(
            h, pier, d, None, True, node, split=split, component=0, gross_force_kN=1e5
        )
    finally:
        h.ops.wipe()
    if not rows or not all(math.isfinite(x) for row in rows for x in row):
        raise ValueError("Invalid response")
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "time_s dt_s imposed_error iterations rhs free_kN free_kNm watch_X_kN watch_UX_m base_X_kN base_Y_kN base_Z_kN".split()
        )
        w.writerows(rows)
    free = max(r[5] for r in rows)
    status = (
        "GROSS_FORCE_STOP"
        if free > 1e5
        else "REACHED_REVIEW_RESIDUALS"
        if abs(rows[-1][0] - 2.9) < 1e-8
        else "INCOMPLETE"
    )
    result = dict(
        level=level,
        node=node,
        load=load,
        motion=motion,
        component=component,
        split=split,
        attempt=attempt,
        axial_proxy_kN=math.fsum(d.loads.values()),
        mass_t=math.fsum(d.masses.values()),
        accepted_s=rows[-1][0],
        retries=len(failed),
        first_rejection_s=failed[0][0] if failed else None,
        peak_free_kN=free,
        peak_watch_kN=max((r[7] for r in rows), key=abs),
        status=status,
        xyz=xyz.tolist(),
        model=d.model,
        source_sha256=d.input_sha256,
        applied_sha256=hashlib.sha256(d.motion.astype("<f8").tobytes()).hexdigest(),
        gravity_sha256=h.digest(ledger),
        csv_sha256=h.digest(path),
        failed=failed,
    )
    with dest.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(dest.stem, rows[-1][0], len(failed), free, status, flush=True)


if __name__ == "__main__":
    import psutil

    p = argparse.ArgumentParser(description=__doc__)
    for key in ("level", "load", "motion"):
        p.add_argument(key, type=int, choices=(14, 15, 16))
    p.add_argument("component", choices=("all", "x", "y", "rz", "translations"))
    p.add_argument("split", type=int, choices=(1, 2))
    p.add_argument("--attempt", type=int, choices=(1, 2), default=1)
    p.add_argument("--processor", type=int, default=1)
    args = p.parse_args()
    if psutil.virtual_memory().available < 2**31:
        raise RuntimeError("Memory")
    if os.name == "nt":
        proc = psutil.Process()
        proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        cores = proc.cpu_affinity()
        proc.cpu_affinity([cores[-(args.processor % len(cores))]])
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[k] = "1"
    run(args.level, args.load, args.motion, args.component, args.split, args.attempt)
