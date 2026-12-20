"""Verify M6 fitted matrices using free-lateral cycles and equal biaxial compression.

[REF m6_wall_paths.py.md]
[REF m6_wall_trial.sections and m6_wall_law_trial.compress]
The CLI owns and wipes this process's OpenSees domain. No building is solved.
"""

import argparse
import csv
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from . import m6_wall_trial as trial
from .m6_wall_audit import close, digest, require
from .m6_wall_law_calibration import verify_curve
from .m6_wall_law_trial import compress

# Diagnostic imposed strain/TARGET peak strain. No specimen history is assumed.
CYCLE = (0.0, -0.5, 0.04, -1.0, 0.04, -1.5, 0.04, -1.0, 0.0)
EQUAL = (0.0, -2.0)


def matrices(data):
    """Capture the actual fitted commands by layer tag, including every confined panel."""
    args_by_tag = {}
    web_card = data["assignment"]["wall_concrete"]
    props = next(iter(data["shells"].values()))["properties"]
    require(
        all(r["properties"] == props for r in data["shells"].values()),
        "Wall properties differ",
    )

    class Capture:
        def nDMaterial(self, law, key, *args):
            if law == trial.LAW:
                require(
                    len(args) == 8 and key not in args_by_tag, "Fitted concrete command"
                )
                args_by_tag[key] = args

        def uniaxialMaterial(self, law, key, *args):
            pass  # Reinforcement is checked by the section builder and omitted from coupons.

        def section(self, law, key, count, *args):
            require(law == "LayeredShell" and count == 7, "Unexpected layered section")

    web, boundary = trial.sections(
        Capture(), props, data["peer"], data["assignment"], "fitted", data["panels"]
    )
    require(
        set(args_by_tag) == {web, *boundary.values()}, "Matrix/section tag mismatch"
    )
    yield (
        -web_card["fpcc"],
        -web_card["epcc"],
        args_by_tag[web],
        len(data["shells"]) - len(boundary),
    )
    groups = Counter(
        (p["confined_peak_mpa"], p["confined_peak_strain"], args_by_tag[boundary[tag]])
        for tag, p in data["panels"].items()
    )
    require(len(groups) == 7, "Expected seven archived confined peak classes")
    for target, count in sorted(groups.items()):
        yield (*target, count)


def face_error(stress, force, equal):
    """Largest discrepancy in kPa on a square with 1 m² faces and no applied shear."""
    require(
        len(stress) == 12
        and len(force) == 8
        and all(map(math.isfinite, (*stress, *force))),
        "Missing or nonfinite response",
    )
    sx, sy = stress[0], stress[0] if equal else 0.0
    expected = (-sx, -sy, sx, -sy, sx, sy, -sx, sy)
    return max(
        max(
            abs(actual - ref)
            for actual, ref in zip(stress, (sx, sy, 0.0) * 4, strict=True)
        ),
        max(abs(actual - ref / 2) for actual, ref in zip(force, expected, strict=True)),
    )


def history_error(coarse, fine, target):
    """Largest signed stress difference on common strain stations, as % of target MPa."""
    require(len(fine) == 2 * len(coarse) - 1 and target > 0, "Incomplete refinement")
    for a, b in zip(coarse, fine[::2], strict=True):
        close(a[0], b[0], "common strain")
    return (
        100
        * max(abs(a[1] - b[1]) for a, b in zip(coarse, fine[::2], strict=True))
        / target
    )


def path(api, args, eps, n, *, equal):
    """Unit plane stress quad. Hold opposite faces parallel, release transverse motion in cycles."""
    turns = EQUAL if equal else CYCLE
    imposed = [
        eps * (a + (b - a) * i / n) for a, b in pairwise(turns) for i in range(n)
    ]
    imposed.append(eps * turns[-1])
    api.wipe()
    try:
        api.model("basic", "-ndm", 2, "-ndf", 2)
        for tag, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)), 1):
            api.node(tag, float(x), float(y))
            if not x or not y:
                api.fix(tag, 1 - x, 1 - y)
        api.nDMaterial(trial.LAW, 1, *args)
        api.element("quad", 1, 1, 2, 3, 4, 1.0, "PlaneStress", 1)
        api.timeSeries("Path", 1, "-dt", 1.0, "-values", *imposed, "-useLast")
        api.pattern("Plain", 1, 1)
        for tag in (2, 3):
            api.sp(tag, 1, 1.0)
        if equal:
            for tag in (3, 4):
                api.sp(tag, 2, 1.0)
            # All eight quad DOFs prescribed. Give BandGeneral an uncoupled, unloaded equation.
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
        curve = [(0.0, 0.0)]
        worst = 0.0
        for i, strain in enumerate(imposed[1:], 1):
            code = api.analyze(1)
            if code:
                raise RuntimeError(
                    f"Native matrix {args} failed at {i=}, {n=}, {equal=}, {strain=}, {code=}"
                )
            for tag in (2, 3):
                close(api.nodeDisp(tag, 1), strain, "imposed X")
            if equal:
                for tag in (3, 4):
                    close(api.nodeDisp(tag, 2), strain, "imposed Y")
                close(api.nodeDisp(5, 1), 0.0, "unloaded equation")
            stress = api.eleResponse(1, "stresses")
            worst = max(worst, face_error(stress, api.eleForce(1), equal))
            require(worst <= 1e-5, f"Quad face mismatch {worst} kPa on step {i}")
            curve.append((strain, stress[0] / 1000))
        index = min(range(len(curve)), key=lambda i: curve[i][1])
        require(0 < index < len(curve) - 1, "Peak outside loaded range")
        row = {
            "steps_per_leg": n,
            "peak_mpa": -curve[index][1],
            "peak_eps_x": curve[index][0],
            "face_error_kpa": worst,
        }
        if not equal:
            work = math.fsum(
                (b[0] - a[0]) * (a[1] + b[1]) * 500 for a, b in pairwise(curve)
            )
            row.update(
                first_mpa=-curve[3 * n][1], reload_mpa=-curve[7 * n][1], work_kJ_m3=work
            )
        return curve, row
    finally:
        api.wipe()


def run(direct, worker_repo, out):
    """Read pinned M6 archives and write a new report and signed coupon samples."""
    out.mkdir(parents=True, exist_ok=False)
    data = trial.load_inputs(direct, worker_repo)
    api = trial.native()
    require(api.version() == "3.8.0", "Unreviewed OpenSees version")
    original = data["peer"]["wall_concrete"]
    nu = next(iter(data["shells"].values()))["properties"]["nu"]
    direct_args = [
        original["Ec"] * 1000,
        nu,
        original["ft"] * 1000,
        -original["fpcc"] * 1000,
    ]
    legacy, _ = compress(api, direct_args, 0, 0.007, 1000)
    strain, peak = max(legacy, key=lambda r: r[1])
    require(legacy[0][0] < strain < legacy[-1][0], "Original peak unbracketed")
    report = {
        "scope": "M6 plane-stress matrices, synthetic paths only. No tower, experimental or code acceptance.",
        "version": api.version(),
        "audit_lock": data["audit"]["lock_sha256"],
        "source_sha256": {
            p.name: digest(p)
            for p in (
                Path(__file__),
                Path(trial.__file__),
                Path(__file__).with_name("m6_wall_law_calibration.py"),
            )
        },
        "model_sha256": data["assignment"]["serialized_model_sha256"],
        "wall_overrides": data["assignment"]["material_overrides"],
        "cage_cylinder_base_mpa": data["audit"]["totals"]["cage_cylinder_base_mpa"],
        "original_web": {"args": direct_args, "peak_mpa": peak, "peak_strain": strain},
        "turns_over_target": {"cyclic": CYCLE, "equal_biaxial": EQUAL},
        "matrices": [],
    }
    samples = out / "Curves.csv"
    with samples.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["target_mpa", "protocol", "steps_per_leg", "step", "eps_x", "sigma_x_mpa"]
        )
        for target, eps, args, count in matrices(data):
            curve, error = compress(api, args, 0, eps, 2000)
            row = {
                "target_mpa": target,
                "target_strain": eps,
                "args": args,
                "panels": count,
                "monotonic": verify_curve(curve, 2000, target, eps, args[0]),
                "face_error_kpa": error,
            }
            for name in ("cyclic", "equal_biaxial"):
                results = {}
                for label, n in (("coarse", 1000), ("fine", 2000)):
                    curve, results[label] = path(
                        api, args, eps, n, equal=name == "equal_biaxial"
                    )
                    if label == "coarse":
                        reference = curve
                    else:
                        results["change_pct_target"] = history_error(
                            reference, curve, target
                        )
                    for i in range(0, len(curve), n // 100):
                        writer.writerow([target, name, n, i, *curve[i]])
                row[name] = results
            row["biaxial_ratio"] = (
                row["equal_biaxial"]["fine"]["peak_mpa"] / row["monotonic"]["peak_mpa"]
            )
            report["matrices"].append(row)
            print(
                target,
                row["biaxial_ratio"],
                row["cyclic"]["change_pct_target"],
                flush=True,
            )
    report["curves_sha256"] = digest(samples)
    text = json.dumps(report, indent=2, allow_nan=False)
    with (out / "Report.json").open("x", encoding="utf-8") as f:
        f.write(text + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    parser.add_argument("--worker-repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    params = parser.parse_args()
    run(params.direct, params.worker_repo, params.output)
