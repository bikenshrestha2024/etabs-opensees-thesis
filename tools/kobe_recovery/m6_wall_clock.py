"""Replay two isolated M6 wall cuts or summarize their existing clock trials."""

import argparse
import csv
import importlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import NamedTuple

if __package__:
    from . import m6_pier_dynamic as dyn
else:
    import m6_pier_dynamic as dyn


class Cut(NamedTuple):
    tag: int
    level: int
    side: str | bool
    component: int
    end: float
    case: str
    label: str


CUTS = {
    "YX": Cut(12684, 1, False, 1, 3.445, "YX", "Storey 1 west U"),
    "XY": Cut(
        324, 3, "centre", 0, 3.191875, "Load_Path/SharedPair/XY", "Storey 3 central H"
    ),
}
DIRECT = (0.01, 1e-7, 24)
STRICT = (0.01, 1e-8, 48)
HALF = (0.005, 1e-7, 24)
FIELDS = [
    "time_s",
    "dt_s",
    "path_error",
    "iter",
    "rhs",
    "free_force_kN",
    "free_moment_kNm",
    "node_force_kN",
    "node_disp_m",
    "Rx_kN",
    "Ry_kN",
    "Rz_kN",
]
HEADER = [
    "Joint",
    "Orientation",
    "Cut",
    "Target (s)",
    "Step (ms)",
    "Tolerance",
    "Limit",
    "Seconds",
    "Retries",
    "Max free (kN)",
    "Common points",
    "Joint displacement difference (%)",
    "Joint residual difference (kN)",
    "Max support component difference (%)",
]


def paths(root, axis, trial):
    folder = root / f"Wall_{CUTS[axis].tag}_{axis}"
    name = "_".join(map(str, trial))
    return folder / (name + ".csv"), folder / (name + ".json")


def replay(study, axis, output):
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    import psutil

    if __package__:
        from . import m6_pier as pier
    else:
        import m6_pier as pier

    study = study.resolve(strict=True)
    case = CUTS[axis]
    destination = paths(output, axis, DIRECT)[0].parent
    if destination.exists():
        raise FileExistsError(destination)
    sys.path.insert(0, str(study))
    if axis == "XY":
        sys.path.insert(0, str(study / "RevisionDriver"))
    h = importlib.import_module("history" if axis == "XY" else "edge_history")
    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    data = dyn.inputs(
        h,
        pier,
        study / "M6_Edge_Kobe",
        case.case,
        case.level,
        case.side,
        case.end,
        committed=True,
    )
    dyn.check(
        case.tag in data.xyz and abs(data.motion[-1, 0] - case.end) < 1e-9, "Wrong cut"
    )
    destination.mkdir(parents=True)
    for trial in (DIRECT, STRICT, HALF):
        dyn.check(
            psutil.virtual_memory().available > 2 * 2**30, "Insufficient free RAM"
        )
        start = time.perf_counter()
        try:
            rows, reject = dyn.replay(
                h,
                pier,
                data,
                0.01,
                True,
                case.tag,
                component=case.component,
                step_trial=trial,
                gross_force_kN=1e5,
            )
        finally:
            h.ops.wipe()
        elapsed = time.perf_counter() - start
        table, receipt = paths(output, axis, trial)
        with table.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(rows)
        result = {
            "trial": trial,
            "version": h.ops.version(),
            "source": case.case,
            "model": data.model,
            "motion": data.input_sha256,
            "target": case.end,
            "accepted": rows[-1][0] if rows else 0,
            "steps": len(rows),
            "rejects": len(reject),
            "peak_force_kN": max((r[5] for r in rows), default=None),
            "elapsed_s": elapsed,
            "rejected": reject,
            "engineering_acceptance": False,
        }
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
        print(receipt, result["accepted"], len(reject), flush=True)


def read(root, axis, trial):
    table, receipt = paths(root, axis, trial)
    meta = json.loads(receipt.read_bytes())
    case = CUTS[axis]
    rows = {}
    last = 0.0
    with table.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        dyn.check(next(reader, None) == FIELDS, "Wrong trace columns")
        for raw in reader:
            row = list(map(float, raw))
            dyn.check(
                len(row) == len(FIELDS) and all(map(math.isfinite, row)),
                "Invalid trace",
            )
            t, dt, err = row[:3]
            dyn.check(
                0 < dt <= trial[0] + 1e-9
                and t > last
                and abs(t - last - dt) < 1e-9
                and round(t, 9) not in rows
                and 0 <= err < 1e-9
                and 0 <= row[5] < 1e5,
                "Invalid step",
            )
            rows[round(t, 9)] = row
            last = t
    dyn.check(
        tuple(meta["trial"]) == trial
        and meta["source"] == case.case
        and meta["target"] == case.end
        and abs(last - case.end) < 1e-9
        and abs(meta["accepted"] - last) < 1e-9
        and meta["steps"] == len(rows)
        and len(meta["rejected"]) == meta["rejects"]
        and 0 < meta["elapsed_s"] < math.inf
        and math.isclose(meta["peak_force_kN"], max(r[5] for r in rows.values()))
        and all(round(t, 9) in rows for t in dyn.trial_targets(case.end, *trial)),
        "Incomplete or inconsistent wall replay",
    )
    return meta, rows


def differences(reference, rows):
    common = reference.keys() & rows.keys()
    dyn.check(bool(common), "No common times")

    def delta(i):
        return max(abs(reference[t][i] - rows[t][i]) for t in common)

    def percent(i):
        # Historical denominator is the displayed trial's peak on common samples.
        scale = max(abs(rows[t][i]) for t in common)
        dyn.check(scale > 0, "Zero normalization peak")
        return 100 * delta(i) / scale

    return (
        len(common),
        round(percent(8), 6),
        round(delta(7), 6),
        round(max(map(percent, (9, 10, 11))), 5),
    )


def aggregate(root):
    result = [HEADER]
    for axis, case in CUTS.items():
        controls = {trial: read(root, axis, trial) for trial in (STRICT, DIRECT, HALF)}
        base, reference = controls[DIRECT]
        for trial, (meta, rows) in controls.items():
            dyn.check(
                all(
                    meta[key] and meta[key] == base[key]
                    for key in ("model", "motion", "version")
                ),
                "Mixed wall replay inputs",
            )
            result.append(
                [
                    case.tag,
                    axis,
                    case.label,
                    case.end,
                    round(trial[0] * 1000),
                    *trial[1:],
                    round(meta["elapsed_s"], 3),
                    meta["rejects"],
                    round(meta["peak_force_kN"], 2),
                    *differences(reference, rows),
                ]
            )
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    run = sub.add_parser("replay")
    run.add_argument("axis", choices=CUTS)
    run.add_argument(
        "--study", type=Path, required=True, help="Staged One_Metre folder"
    )
    run.add_argument("--out", type=Path, required=True)
    report = sub.add_parser("summarize")
    report.add_argument("folder", type=Path)
    report.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.action == "replay":
        replay(args.study, args.axis, args.out)
        return
    table = aggregate(args.folder)
    if args.out:
        with args.out.open("x", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows(table)
    else:
        csv.writer(sys.stdout, lineterminator="\n").writerows(table)


if __name__ == "__main__":
    main()
