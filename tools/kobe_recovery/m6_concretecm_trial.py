"""Isolated wall 16 ConcreteCM test. See m6_concretecm_trial.py.md for scope and units."""

import argparse
import hashlib
import json
import math
import tempfile
from contextlib import chdir
from pathlib import Path

from components.sections.verified_source_values import peer_b3_wall_cards
from components.validation.parameter_studies import CM

# Synthetic committed microstrains. The last four steps make a small tensile loop.
PATH = (-500, 100, -200, 200, -300, 300, 280, 290, 285, 288)


def parameters(panel, *, wall="16"):
    """Match the confined section factory, including PEER 2015/12 B.3 transition terms."""
    if wall not in ("16", "405") or panel["source_wall"] != wall:
        raise ValueError("Unexpected confined wall for replay")
    card = dict(
        peer_b3_wall_cards()["web_concrete"],
        fpcc=-panel["confined_peak_mpa"],
        epcc=-panel["confined_peak_strain"],
        Ec=panel["confined_initial_modulus_mpa"],
        rc=panel["compression_shape"],
    )
    args = [card[k] * (1000.0 if k in ("fpcc", "Ec", "ft") else 1.0) for k in CM]
    if not all(map(math.isfinite, args)) or not (
        args[0] < 0 and args[1] < 0 and min(args[2:]) > 0
    ):
        raise ValueError("Invalid ConcreteCM inputs")
    return args


def response(api, args, extra=False, *, path=PATH):
    """Use a fresh material and commit only the specified path in a dedicated process."""
    api.wipe()
    try:
        api.uniaxialMaterial("ConcreteCM", 1, *args)
        api.testUniaxialMaterial(1)
        history = []
        for strain in path:
            if strain == 200:
                api.setTrialStrain(-199 * 1e-6)
            if extra and strain == 300:
                api.setTrialStrain(-299 * 1e-6)
            api.setTrialStrain(strain * 1e-6)
            history.append((api.getStress(), api.getTangent()))
            api.commitState()
        return history
    finally:
        api.wipe()


def repeat(api, args):
    """Repeat a small tension loop in 24 fresh domains, with no intermediate trials."""
    path = (100, 80, 90, 85, 88)
    runs = [response(api, args, path=path) for _ in range(24)]
    if any(run[:-1] != runs[0][:-1] for run in runs):
        raise ValueError("Repeated paths differ before the last strain")
    final = [run[-1][0] for run in runs]
    return {
        "committed_microstrain": path,
        "identical_prefix_steps": len(path) - 1,
        "prefix_stress_tangent_kN_m2": runs[0][:-1],
        "final_stress_kN_m2": [v if math.isfinite(v) else str(v) for v in final],
        "distinct_final_stresses": len(set(map(str, final))),
    }


def compare(a, b):
    """Check identical history through the penultimate commit, then report the difference."""
    if len(a) != len(PATH) or len(b) != len(PATH) or a[:-1] != b[:-1]:
        raise ValueError("Earlier response differs or is incomplete")
    if not all(math.isfinite(v) for run in (a, b) for row in run for v in row):
        raise ValueError("Nonfinite material response")
    return {
        "committed_microstrain": PATH,
        "identical_prefix_steps": len(PATH) - 1,
        "A_stress_tangent_kN_m2": a,
        "B_stress_tangent_kN_m2": b,
        "difference_kN_m2": a[-1][0] - b[-1][0],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "assignments", type=Path, help="XY_02/Confined_Wall_Panels.json"
    )
    parser.add_argument(
        "--repeat",
        action="store_true",
        help="Repeat an identical five-step path 24 times",
    )
    options = parser.parse_args()
    raw = options.assignments.read_bytes()
    panel = json.loads(raw)["panel_assignments"]["106116"]
    args = parameters(panel)
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        import openseespy.opensees as ops

        if options.repeat:
            report = repeat(ops, args)
        else:
            report = compare(response(ops, args, False), response(ops, args, True))
        report.update(
            native_version=ops.version(),
            assignments_sha256=hashlib.sha256(raw).hexdigest(),
            concrete_cm=dict(zip(CM, args, strict=True)),
        )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
