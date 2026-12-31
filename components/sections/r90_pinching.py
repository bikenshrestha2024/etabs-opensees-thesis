"""Reproduce the normalized D80 pinching sensitivity without a building run.
[REF docs/validation/R90_HISTORY_LINKS.md]
"""

import hashlib
from pathlib import Path

import numpy as np

# Godinez et al. TrussModel_DRCB a46c9ade. PlotV.m uses the ordered
# *_partial.txt trace for work. The full scatter file has no usable chronology.
PROFILES = {
    "D80-1.5": (
        1.0,
        "571b012ac74f2b28123956ed73c1659376b9e433c8d59414e02d30eeedce0ca0",
    ),
    "D80-2.5": (
        100.0,
        "3b4d48c47240c02d64017949b62cc21d4c97b5859ac1946ab54be8b07b39694c",
    ),
}


def trace(folder, name):
    """Normalize each specimen on its first 2–3 percent excursions. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    from scipy.signal import find_peaks

    scale, digest = PROFILES[name]
    file = Path(folder) / (name + "_partial.txt")
    if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError("Check the specimen source and revision")
    x, y = np.loadtxt(file, delimiter=",").T
    x = x / scale
    peaks = np.sort(
        np.concatenate(
            [find_peaks(sign * x, prominence=0.01, distance=30)[0] for sign in (-1, 1)]
        )
    )
    if len(peaks) != 16 or not np.all(np.sign(x[peaks]) == np.tile([1, -1], 8)):
        raise ValueError("Unexpected cycle order")
    y = y / np.median(np.abs(y[peaks[:8]]))
    # Use the early unloading branch to distinguish beam compliance from hinge slip.
    compliance = np.median(
        [np.polyfit(y[k : k + 16], x[k : k + 16], 1)[0] for k in peaks[:7]]
    )
    return x, y, peaks, compliance


def prediction(data, px, py, stop=16):
    """Normalized OpenSees hinge in series with an elastic member. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    import openseespy.opensees as ops

    from components.sections.lintel_diagonal_design import hinge_for_demand

    x, y, peaks, c = data
    bb = hinge_for_demand(
        vu_kN=2718.577, fck_mpa=45, fy_mpa=500, alpha_deg=29.25, rigidity=20,
        fc_cylinder_mpa=45,    # as in the saved fit, which put the cube strength here
    )["backbone"]
    # Normalize the representative post-yield chord rotations by span and retain the 20:1 stiffness ratio.
    a, b = [(s - bb["points"][0][0]) / 2 for s, f in bb["points"][1:]]
    sy = c / 20
    ops.wipe()
    ops.uniaxialMaterial(
        "Hysteretic",
        1,
        1.0,
        sy,
        1.0,
        sy + a,
        0.3,
        sy + b,
        -1.0,
        -sy,
        -1.0,
        -sy - a,
        -0.3,
        -sy - b,
        px,
        py,
        0.0,
        0.0,
        0.0,
    )
    ops.testUniaxialMaterial(1)
    slip = force = 0.0
    errors = []
    work = []
    for j, k in enumerate(peaks[:stop]):
        # Under softening, solve x = slip + c*F on the descending branch.
        demand = abs(x[k])
        slope = 0.7 / (b - a)
        if demand < c + sy or c * slope >= 1:
            raise ValueError("Outside identifiable post-yield branch")
        target = np.sign(x[k]) * (
            demand - c
            if demand <= c + sy + a
            else sy + a + (demand - c - sy - a) / (1 - c * slope)
        )
        s = np.linspace(slip, target, 201)
        f = [force]
        for value in s[1:]:
            ops.setStrain(float(value))
            f.append(ops.getStress())
        force = f[-1]
        slip = target
        if not j:
            continue
        xx = s + c * np.array(f)
        if target < 0:
            xx, f = xx[::-1], f[::-1]
        if np.min(np.diff(xx)) < -1e-8:
            raise ValueError("Nonmonotone branch")
        # Uniform chord bins prevent densely digitized turns dominating the objective.
        sl = slice(peaks[j - 1], k + 1)
        ordered = np.argsort(x[sl])
        grid = np.linspace(xx[0], xx[-1], 101)
        measured = np.interp(grid, x[sl][ordered], y[sl][ordered])
        estimated = np.interp(grid, xx, f)
        errors.append(np.mean((measured - estimated) ** 2))
        work.append(np.trapezoid(estimated - measured, grid) * np.sign(target))
    return np.array(errors), np.array(work)


def fit(folder):
    """Fit only reversals through 3% and reserve remaining excursions for checks. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    import openseespy.opensees as ops

    train = trace(folder, "D80-1.5")

    def objective(pair):
        return float(np.mean(prediction(train, *pair, stop=8)[0]))

    try:
        grid = [(i / 20, j / 20) for i in range(1, 21) for j in range(1, 21)]
        best = min(grid, key=objective)
        fine = [
            (round(best[0] + i / 100, 2), round(best[1] + j / 100, 2))
            for i in range(-4, 5)
            for j in range(-4, 5)
        ]
        pair = min((v for v in fine if min(v) >= 0.05 and max(v) <= 1), key=objective)
        result = []
        for name in PROFILES:
            data = trace(folder, name)
            for x, y in [(1.0, 1.0), (0.8, 0.2), pair]:
                errors, work = prediction(data, x, y)
                for phase, s in [
                    ("2-3%", slice(0, 7)),
                    ("4%", slice(7, 11)),
                    ("6%", slice(11, 15)),
                ]:
                    result.append(
                        {
                            "specimen": name,
                            "range": phase,
                            "pinchX": x,
                            "pinchY": y,
                            "normalized_rmse": float(np.sqrt(errors[s].mean())),
                            "work_error": float(work[s].sum()),
                        }
                    )
        return pair, result
    finally:
        ops.wipe()


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Directory containing both D80 partial traces"
    )
    best, scores = fit(parser.parse_args().folder)
    print(json.dumps({"parameters": best, "scores": scores}, indent=2))
