"""Repeat the isolated native 474 protocol on each CQC-derived shear backbone.

Run from One_Metre or pass --one-metre. Only isolated 1D coupon models are solved.
[REF Check_M6_Constitutive_Reversals.py shear_coupon and element_cycle]
"""

import argparse
import csv
import hashlib
import io
import math
import os
import sys
from pathlib import Path


def cycle_spec(hinge):
    """Build the existing signed plateau protocol in kN and m for one candidate."""
    points = hinge["backbone"]["points"]
    (sy, vy), (limit, plateau), (end, strength) = points
    if not (
        all(math.isfinite(x) for pair in points for x in pair)
        and 0 < sy < limit < end
        and 0 < strength < vy == plateau == hinge["vn_kN"]
    ):
        raise ValueError("Invalid shear backbone")
    positive = tuple(x for d, v in points for x in (v, d))
    card = (
        "Hysteretic",
        1,
        *positive,
        *(-value for value in positive),
        1.0,
        1.0,
        0.0,
        0.0,
        0.0,
    )
    return card, [0.0, sy / 2, -sy / 2, limit, -limit, 0.0], "m", "kN", 1.0


def validate_cycle(oid, hinge, rows):
    """Require five complete branches and balanced end actions at every sample."""
    if len(rows) != 250:
        raise ValueError(f"Incomplete reversal at {oid}")
    targets = cycle_spec(hinge)[1]
    for index, row in enumerate(rows):
        k, j = divmod(index, 50)
        expected = targets[k] + (targets[k + 1] - targets[k]) * (j + 1) / 50
        if not (
            row["branch"] == k + 1
            and row["reversal"] == (j == 49)
            and abs(row["deformation"] - expected) < 1e-10
            and abs(row["action"] + row["base_reaction_kN"]) < 1e-7
        ):
            raise ValueError(f"Invalid reversal {oid} at sample {index + 1}")
    peak = max(r["action"] for r in rows)
    trough = min(r["action"] for r in rows)
    if not all(math.isclose(x, hinge["vn_kN"], rel_tol=1e-8) for x in (peak, -trough)):
        raise ValueError(f"Peak mismatch at {oid}")
    return peak, trough, max(abs(r["action"] + r["base_reaction_kN"]) for r in rows)


def cycle_bytes(rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def run(here, verify):
    """Use the private model and output receipts. Never replace existing evidence."""
    here = Path(here).resolve()
    dest = here / "M6_Edge_Kobe" / "Load_Path" / "SharedModal"
    if not (here / "edge_modal.py").is_file() or not (dest / "Verified.json").is_file():
        raise FileNotFoundError(
            "Provide One_Metre with the completed SharedModal receipt"
        )
    names = (
        "All_Cyclic_Checks.csv",
        "All_Cyclic_History.csv",
        "All_Cyclic_Checks.json",
    )
    if not verify and any((dest / name).exists() for name in names):
        raise FileExistsError(
            "Saved cyclic trials exist. Use --verify for a read-only replay."
        )
    sys.path.insert(0, str(here))
    os.environ.update(
        KOBE_REVIEW_WORKER="1",
        KOBE_WORKER_REPO=str(here.parents[3] / "edge-gravity-main"),
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_THREADING_LAYER="SEQUENTIAL",
        NUMEXPR_NUM_THREADS="1",
    )
    import edge_modal as m
    from Check_M6_Constitutive_Reversals import element_cycle, shear_coupon

    from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
    from tools.kobe_recovery.m6_shared_modal import gravity, require, review_demands

    demand = dest / "Demand.json"
    digest = m.digest(demand)
    require(
        m.read(dest / "Verified.json") == {"layout": "M6", "demand": digest},
        "Unverified demand",
    )
    result = m.read(demand)
    review_demands(result, m.lintel_objects())
    root = dest.parent / "SharedGravity" / "M6"
    require(
        result["shared_gravity_sha256"] == m.digest(root / "Verified.json"),
        "Gravity identity changed",
    )
    case = gravity(root, m)
    plan = lintel_beam_hinge_plan(
        case.payload,
        "TBI",
        model_dir=case.root,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
        demand_path=demand,
    )
    ref = shear_coupon(case, demand)
    with (dest / "Hinge_474_Cyclic_History.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        reference = list(csv.DictReader(f))
    summaries = []
    histories = []
    try:
        for oid, h in plan.items():
            points = h["backbone"]["points"]
            sy = points[0][0]
            limit = points[1][0]
            protocol = cycle_spec(h)
            if oid == "474":
                require(protocol == ref, "Mismatch with the dedicated 474 case")
            rows = element_cycle(f"Coupling beam {oid} shear", protocol, 1.0)
            peak, trough, residual = validate_cycle(oid, h, rows)
            if oid == "474":
                for actual, expected in zip(rows, reference, strict=True):
                    require(
                        all(
                            abs(actual[k] - float(expected[k])) < 1e-10
                            for k in ("deformation", "action", "base_reaction_kN")
                        ),
                        "Replay mismatch at 474",
                    )
            summaries.append(
                {
                    "object": oid,
                    "story": h["story"],
                    "bay": h["bay"],
                    "samples": len(rows),
                    "Vu_kN": h["vu_kN"],
                    "Vn_kN": h["vn_kN"],
                    "yield_mm": sy * 1000,
                    "amplitude_mm": limit * 1000,
                    "positive_peak_kN": peak,
                    "negative_peak_kN": trough,
                    "max_end_error_kN": residual,
                }
            )
            histories.extend(
                {"object": oid, "sample": n, **r} for n, r in enumerate(rows, 1)
            )
    finally:
        m.ops.wipe()
    require(
        len(histories) == 25000
        and len(summaries) == 100
        and digest == m.digest(demand),
        "Incomplete series",
    )
    summary_bytes = cycle_bytes(summaries)
    history_bytes = cycle_bytes(histories)
    report = {
        "hinges": len(summaries),
        "samples": len(histories),
        "demand_sha256": digest,
        "script_sha256": m.digest(Path(__file__)),
        "history_sha256": hashlib.sha256(history_bytes).hexdigest(),
        "summary_sha256": hashlib.sha256(summary_bytes).hexdigest(),
        "opensees": m.ops.version(),
        "max_end_error_kN": max(r["max_end_error_kN"] for r in summaries),
        "scope": "100 isolated research springs checked to plateau end, no strength or post-peak validation",
    }
    if verify:
        original = m.read(dest / names[2])
        require(
            all(original[k] == v for k, v in report.items() if k != "script_sha256")
            and summary_bytes == (dest / names[0]).read_bytes()
            and history_bytes == (dest / names[1]).read_bytes(),
            "Cyclic replay differs from saved evidence",
        )
        print("Exact read-only CSV replay")
    else:
        for name, content in zip(
            names[:2], (summary_bytes, history_bytes), strict=True
        ):
            with (dest / name).open("xb") as stream:
                stream.write(content)
        m.atomic_json(dest / names[2], report)
    print(report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--one-metre", type=Path, default=Path.cwd())
    cli.add_argument(
        "--verify",
        action="store_true",
        help="Compare with the existing result without writing",
    )
    options = cli.parse_args()
    run(options.one_metre, options.verify)
