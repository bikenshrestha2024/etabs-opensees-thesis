"""Fit seven confined monotonic peaks only. See m6_wall_law_calibration.py.md."""

import argparse
import csv
import hashlib
import json
import math
import os
from itertools import pairwise
from pathlib import Path

from .m6_wall_law_trial import LAW, compress, peak, targets

BETA, AP, AN = 0.6, 0.5, 2.0


def normalized_peak(bn):
    """Peak stress and E times peak strain, both normalized by the input threshold."""
    lo, hi = 1.0, 2 / bn
    for _ in range(55):
        y = (lo + hi) / 2
        derivative = (1 - AN) + AN * y * (2 - bn * y) * math.exp(bn * (1 - y))
        if derivative > 0:
            lo = y
        else:
            hi = y
    strength = (1 - AN) * y + AN * y**2 * math.exp(bn * (1 - y))
    return strength, 1 + (y**2 - 1) / (1 - BETA)


def fit(common, fc, ecc, *, bn_bounds=(0.5, 0.99)):
    """Return the native eight inputs in kPa from E, ν, ft, target MPa and strain."""
    if not (fc > 0 and ecc > 0 and common[0] > 0):
        raise ValueError("Expected positive compression magnitudes")
    target = common[0] * ecc / (1000 * fc)
    lo, hi = bn_bounds
    if not 0.5 <= lo < hi < 1.5:
        raise ValueError("Invalid fitting interval for the active damage branch")
    for _ in range(55):
        bn = (lo + hi) / 2
        strength, strain = normalized_peak(bn)
        if strain / strength > target:
            lo = bn
        else:
            hi = bn
    if not math.isclose(strain / strength, target, rel_tol=1e-12):
        raise ValueError("Target outside the selected fitting interval")
    return [*common, 1000 * fc / strength, BETA, AP, AN, bn]


def verify_curve(curve, steps, fc, ecc, modulus):
    """Check measured peak, initial slope and monotone softening on the sampled range."""
    result = peak(curve, steps, fc, ecc)
    result["initial_E_kPa"] = 1000 * curve[0][1] / curve[0][0]
    result["terminal_strength_ratio"] = curve[-1][1] / fc
    if (
        not math.isclose(result["initial_E_kPa"], modulus, rel_tol=1e-8)
        or abs(result["peak_error_pct"]) > 0.001
        or abs(result["strain_error_pct"]) > 100 / steps + 1e-8
        or not math.isclose(curve[-1][0], 2.5 * ecc)
    ):
        raise ValueError("Native monotonic coupon misses the target")
    for (x, y), (u, v) in pairwise(curve):
        if not (x < u and y > 0 and v > 0) or (
            v < y if x < result["peak_strain"] else v > y
        ):
            raise ValueError("Nonpositive response or extra turning point")
    return result


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main(study):
    out = study / "Load_Path/Law"
    trial = out / "Trial.json"
    source = json.loads(trial.read_bytes())
    assignments = "YX/Confined_Wall_Panels.json"
    hashes = source["inputs_sha256"]
    if source["material"] != LAW or any(
        digest(study / k) != v for k, v in hashes.items()
    ):
        raise ValueError("Changed default-law inputs")
    panels = json.loads((study / assignments).read_bytes())["panel_assignments"]
    control = json.loads((study / "Load_Path/EastControls/E16_10ms.json").read_bytes())
    common = source["E_nu_ft_kPa"]
    groups = targets(panels, control["E_nu_ft_fc_kPa_by_tag"])
    if (
        len(groups) != 7
        or len(panels) != 3000
        or common != next(iter(control["E_nu_ft_fc_kPa_by_tag"].values()))[:3]
    ):
        raise ValueError("Unexpected M6 cards")
    cards = {key: fit(common, *key) for key in groups}
    report, curves = out / "Calibrated.json", out / "Calibrated_Curves.csv"
    if report.exists() or curves.exists():
        raise FileExistsError(out)
    for name in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    import openseespy.opensees as ops

    rows = []
    samples = []
    for (fc, ecc), args in sorted(cards.items()):
        for steps in (2000, 4000):
            for axis, name in enumerate("XY"):
                curve, error = compress(ops, args, axis, ecc, steps)
                checked = verify_curve(curve, steps, fc, ecc, args[0])
                rows.append(
                    {
                        "target_mpa": fc,
                        "target_strain": ecc,
                        "panels": groups[fc, ecc],
                        "axis": name,
                        "steps_to_target": steps,
                        "max_discrepancy_unit_quad": error,
                        "args": args,
                        **checked,
                    }
                )
                samples.extend(
                    (fc, name, steps, x, y)
                    for i, (x, y) in enumerate(curve, 1)
                    if i % (steps // 100) == 0 or x == checked["peak_strain"]
                )
    with curves.open("x", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ("target_mpa", "axis", "steps_to_target", "strain", "stress_mpa")
        )
        writer.writerows(samples)
    receipt = {
        "scope": "Monotonic confined matrix fit only. Diagnostic. Cyclic and biaxial behavior unverified.",
        "material": LAW,
        "version": ops.version(),
        "trial_sha256": digest(trial),
        "assignments_sha256": hashes[assignments],
        "curves_sha256": digest(curves),
        "argument_order": [
            "E_kPa",
            "nu",
            "ft_kPa",
            "fc_input_kPa",
            "beta",
            "Ap",
            "An",
            "Bn",
        ],
        "runs": rows,
        "by_section_tag": {
            str(p["section_tag"]): cards[
                p["confined_peak_mpa"], p["confined_peak_strain"]
            ]
            for p in panels.values()
        },
    }
    with report.open("x", encoding="utf8") as f:
        json.dump(receipt, f, indent=2, allow_nan=False)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Private M6_Edge_Kobe directory")
    main(parser.parse_args().study)
