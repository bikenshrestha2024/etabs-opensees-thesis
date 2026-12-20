"""Impose the node 3967 strain sequence in one native quad. [REF wall_replay.py.md]

Run in a dedicated process. The experiment owns and wipes the domain.
"""

import argparse
import hashlib
import json
import math
import sys
from itertools import pairwise
from pathlib import Path

from . import wall_point as point
from .m6_wall_law_trial import LAW

CORNERS = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
HOLDS = 2


def moves(strain):
    """Affine unit-square motion in m, using engineering shear strain. [REF wall_replay.py.md]"""
    a, b, g = strain
    return tuple(v for x, y in CORNERS for v in (x * a + y * g / 2, y * b + x * g / 2))


def tractions(stress):
    """Uniform stresses in kPa to corner forces in kN on 1 m² faces. [REF wall_replay.py.md]"""
    a, b, s = stress
    return tuple(
        v
        for x, y in CORNERS
        for v in (a * (x - 0.5) + s * (y - 0.5), s * (x - 0.5) + b * (y - 0.5))
    )


def error(measured, expected):
    """Maximum component error with strict vector size and finite data."""
    if len(measured) != len(expected) or not all(
        map(math.isfinite, (*measured, *expected))
    ):
        raise ValueError("Missing or invalid coupon response")
    return max(abs(x - y) for x, y in zip(measured, expected, strict=True))


def _build(api, args, imposed):
    api.model("basic", "-ndm", 2, "-ndf", 2)
    for tag, (x, y) in enumerate(CORNERS, 1):
        api.node(tag, x, y)
    api.nDMaterial(LAW, 1, *args)
    api.element("quad", 1, 1, 2, 3, 4, 1.0, "PlaneStress", 1)
    for i, values in enumerate(zip(*imposed, strict=True)):
        api.timeSeries("Path", i + 1, "-dt", 1.0, "-values", 0.0, *values, "-useLast")
        api.pattern("Plain", i + 1, i + 1)
        api.sp(i // 2 + 1, i % 2 + 1, 1.0)
    # Node 1 always stays at the origin. Leave one unloaded equation for BandGeneral.
    api.node(5, 0.0, 0.0)
    api.fix(5, 0, 1)
    api.uniaxialMaterial("Elastic", 2, 1.0)
    api.element("zeroLength", 2, 1, 5, "-mat", 2, "-dir", 1)
    api.constraints("Transformation")
    api.numberer("Plain")
    api.system("BandGeneral")
    api.test("NormUnbalance", 1e-7, 60)
    api.algorithm("Newton")
    api.integrator("LoadControl", 1.0)
    api.analysis("Static")


def _observe(api, args, sequence):
    card = point.Coupon(*args)
    states = {"original": card.initial, "restored": card.initial}
    maxima = dict.fromkeys(states, 0.0)
    force_error = displacement_error = refresh = 0.0
    last = []
    count = len(sequence) - HOLDS
    for i, strain in enumerate(sequence, 1):
        if api.analyze(1) != 0 or api.getTime() != i:
            raise RuntimeError(f"Unexpected step result at sample {i}")
        actual = [v for n in range(1, 6) for v in api.nodeDisp(n)]
        displacement_error = max(
            displacement_error, error(actual, (*moves(strain), 0.0, 0.0))
        )
        stress = tuple(api.eleResponse(1, "stresses"))
        for variant, state in states.items():
            states[variant], expected, _ = card.advance(
                state, strain, restore=variant == "restored"
            )
            maxima[variant] = max(maxima[variant], error(stress, expected * 4))
        force_error = max(force_error, error(api.eleForce(1), tractions(stress[:3])))
        refresh = max(refresh, error(api.eleResponse(1, "stresses"), stress))
        if i >= count:
            last.append(stress)
    getter = tuple(api.eleResponse(1, "strains"))
    return {
        "rows": count,
        "max_error_kPa": maxima,
        "max_displacement_error_m": displacement_error,
        "max_face_error_kN": force_error,
        "max_force_query_change_kPa": refresh,
        "last_strain": sequence[-1],
        "strain_getter_last_error": error(getter, tuple(sequence[-1]) * 4)
        if getter
        else None,
        "last_then_holds_kPa": [s[-3:] for s in last],
        "hold_changes_kPa": [error(s, q) for s, q in pairwise(last)],
    }


def experiment(api, root, expect):
    """Check all four integration points against both predictors. [REF wall_replay.py.md]"""
    if api.version() != "3.8.0" or expect not in ("original", "restored"):
        raise ValueError("Unknown runtime or expected branch")
    reference = point.check(root)
    report = (root / "Joint_Review/Consistency/ReferencePoint/Report.json").read_bytes()
    trial = (root / "Fitted_Kobe/Cube/XY/Trial.json").read_bytes()
    if (
        hashlib.sha256(report).hexdigest() != reference["point_sha256"]
        or hashlib.sha256(trial).hexdigest() != reference["trial_sha256"]
    ):
        raise ValueError("Changed point or coupon")
    args = json.loads(trial)["coupons"][0]["args_kPa"]
    samples = [row["strain"] for row in json.loads(report)["point_path"]]
    sequence = samples + [samples[-1]] * HOLDS
    api.wipe()
    try:
        _build(api, args, map(moves, sequence))
        result = _observe(api, args, sequence)
    finally:
        api.wipe()
    jump = reference["original"]["max_held_change_kPa"]
    mismatch = "restored" if expect == "original" else "original"
    passed = (
        result["max_displacement_error_m"] <= 1e-13
        and result["max_face_error_kN"] <= 1e-7
        and result["max_force_query_change_kPa"] <= point.LIMIT_KPA
        and result["max_error_kPa"][expect] <= point.LIMIT_KPA
        and abs(result["max_error_kPa"][mismatch] - jump) <= point.LIMIT_KPA
        and error(
            result["hold_changes_kPa"], [jump if expect == "original" else 0.0, 0.0]
        )
        <= point.LIMIT_KPA
    )
    module = sys.modules.get(api.eleForce.__module__)
    binary = getattr(module, "__file__", None)
    return {
        "passed": passed,
        "native_module_sha256": hashlib.sha256(Path(binary).read_bytes()).hexdigest()
        if binary
        else None,
        "expected": expect,
        "version": api.version(),
        "point_sha256": reference["point_sha256"],
        "trial_sha256": reference["trial_sha256"],
        "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "predictor_sha256": hashlib.sha256(
            Path(point.__file__).read_bytes()
        ).hexdigest(),
        **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("one_metre", type=Path)
    parser.add_argument("--expect", choices=("original", "restored"), required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error("Use a new JSON path")
    from .m6_wall_trial import native

    report = experiment(native(), args.one_metre, args.expect)
    text = json.dumps(report, allow_nan=False, indent=2)
    if args.out:
        with args.out.open("x", encoding="utf8") as file:
            file.write(text + "\n")
    print(text)
    if not report["passed"]:
        raise SystemExit("Native response differs from the requested reference")


if __name__ == "__main__":
    main()
