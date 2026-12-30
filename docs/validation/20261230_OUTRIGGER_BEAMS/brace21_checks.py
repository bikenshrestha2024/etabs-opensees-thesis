"""Read a completed M5 trial in a private process using the detailed Review 49 checks.

[REF docs/source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21_checks.py.md]
"""
from pathlib import Path
import json
import math
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_REVIEW49/Compare"))
import compare49 as review

ROOTS = {
    "Study42/Trials": ("L5R40", "Study42/Adapter/L5R40"),
    "OutriggerBeams/T1/Nonlinear": ("OutriggerBeamsT1", "OutriggerBeams/T1/Nonlinear/Bars"),
    "OutriggerBeams/T1/Nonlinear_M0_M6": ("OutriggerBeamsT1", "OutriggerBeams/T1/Nonlinear_M0_M6/Bars/M5"),
    "OutriggerBeams/B21/Nonlinear": ("OutriggerBeamsB21", "OutriggerBeams/B21/Nonlinear/Bars"),
}
SIGNED = dict(pier="Whole pier shear", plate_shear="In-plane shear", plate_NMV="Concurrent N, M and V",
              net_RC_stress="Net concrete shear stress", wall_storey="Storey shear")


def evaluate(outputs, folder):
    """Check all accepted steps and use each run's actual installed capacity and native material records."""
    outputs, folder = outputs.resolve(), folder.resolve()
    root = folder.parent
    location = root.parent.parent.relative_to(outputs).as_posix()
    study, bars = ROOTS[location]
    end = review.read(root / "Finished.json")
    identity = review.read(root / "Identity.json", end["identity_sha256"])
    job = identity["job"]
    plan = job["plan"]
    axis = plan["orientation"]
    name = f"M5_{plan['event']}_{axis}_ULS_1"
    review.require(root.parent.name == "Runs" and folder.name == name and
                   job["id"] == root.name == study + "_" + name and job["layout"] == "M5" and
                   job["study"] == study and plan["peak_part"] == 1 and plan["limit_state"] == "ULS" and
                   (plan["event"], axis) in (("Gorkha", "XY"), ("Kocaeli", "YX"), ("Kocaeli", "XY")),
                   "Wrong M5 trial or interval")
    data = folder / "NONLINEAR_RC" / axis
    header = outputs / bars / "HeaderMap.csv"
    receipt = header.parent / "Verified.json"
    if study != review.BASE:
        review.sha(receipt, identity["bars_sha256"])
    else:
        review.sha(header, review.STUDIES[review.BASE][3])
    verified = review.read(receipt)
    review.sha(header, verified["sha256"]["HeaderMap.csv"])
    review.sha(folder / "Reinforcement_Design.json", verified["sha256"]["Reinforcement_Design.json"])
    review.require(verified["model_sha256"] == job["model_sha256"] and verified["config_sha256"] == job["config_sha256"],
                   "Wrong model for the reinforcement receipt")
    review.prepare(outputs)
    model = data.parent / "isolated_model" / review.rt.MODEL
    review.sha(model, job["model_sha256"])
    review.finish_check(end, identity, folder, data)
    clock = review.inventory(data)
    legs = review.read(data / review.rt.BRACES)["braces"]
    pitch = .021 if study == "OutriggerBeamsB21" else .020
    review.require(len(legs) == 112 and all(r["round"] and math.isclose(r["width_m"], .4064)
                                            and math.isclose(r["wall_m"], pitch) for r in legs),
                   "M5 installed brace dimensions differ")
    # Review 49 takes numeric capacities from the installed leg file. Its historical
    # free-text note names the original 20 mm tube, so do not reuse that note.
    values, members, _, design = review.screens(folder, data, job, model, header)
    review.signed_check(root, folder, data, identity, end, clock, members, design, values)
    review.require(len(values) == 33 and all(len(values[k]) == (50 if k == "wall_storey" else 375)
                                            for k in SIGNED), "Incomplete comparison inventory")
    result = {}
    for key, group in values.items():
        first = group[0]
        role, family = first["role"], first["member"]
        review.require(role in ("Comparison", "Screen") and
                       all(r["role"] == role and r["member"] == family for r in group), "Mixed check types")
        # One value per physical member or wall cut. Retain the worst segment.
        peaks = {}
        for row in group:
            obj = str(row["object"]).split(" / ")[0]
            pair = int(row["storey"]), obj
            ratio = float(row["ratio"])
            review.require(math.isfinite(ratio) and ratio >= 0, "Invalid member ratio")
            peaks[pair] = max(peaks.get(pair, 0.), ratio)
        result[key] = dict(family=family, title=SIGNED[key] if key in SIGNED else first["check"],
                           reference=role == "Comparison", samples=[[s, m, v] for (s, m), v in peaks.items()])
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]), Path(sys.argv[2])), allow_nan=False, separators=(",", ":")))
