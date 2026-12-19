"""Free-lateral compression of M6 concrete matrices. See m6_wall_law_trial.py.md."""

import argparse
import csv
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path

LAW = "PlasticDamageConcretePlaneStress"
FACES = ((2, 3), (3, 4))


def targets(panels, control):
    """Group confined peaks by magnitude. Check the EastControls assignments by section."""
    modulus, nu, ft, _ = next(iter(control.values()))
    cards, by_tag = Counter(), {}
    for row in panels.values():
        fc = row["confined_peak_mpa"]
        strain = row["confined_peak_strain"]
        tag = str(row["section_tag"])
        if (
            tag in by_tag
            or not math.isclose(row["confined_initial_modulus_mpa"] * 1000, modulus)
            or not (0 < fc < modulus / 1000 and 0 < strain < 1)
        ):
            raise ValueError("Inconsistent confined panel")
        by_tag[tag] = [modulus, nu, ft, fc * 1000]
        cards[fc, strain] += 1
    if any(values != by_tag.get(tag) for tag, values in control.items()):
        raise ValueError("Control material differs from panel inputs")
    return cards


def check_sample(axis, force, stress):
    """Check the 1 m² face compression (kN), all four stresses (kPa) and equilibrium."""
    if (
        len(force) != 8
        or len(stress) != 12
        or not all(map(math.isfinite, force + stress))
    ):
        raise ValueError("Missing or nonfinite quad response")
    compression = -sum(force[2 * (n - 1) + axis] for n in FACES[axis])
    error = max(
        abs(sum(force[axis::2])),
        max(map(abs, force[1 - axis :: 2])),
        max(abs(s + compression) for s in stress[axis::3]),
        max(map(abs, stress[1 - axis :: 3])),
        max(map(abs, stress[2::3])),
    )
    if compression <= 0 or error > 1e-5:
        raise ValueError(
            f"Free compression check failed at {compression} kPa, discrepancy {error}"
        )
    return compression, error


def peak(points, steps, fc, ecc):
    """Compare positive compression magnitudes at the peak and at the target strain."""
    strain, strength = max(points, key=lambda pair: pair[1])
    target_strain, at_target = points[steps - 1]
    if (
        not math.isclose(target_strain, ecc)
        or not points[0][0] < strain < points[-1][0]
    ):
        raise ValueError("Missing target strain or no interior peak")
    return {
        "peak_mpa": strength,
        "peak_strain": strain,
        "peak_error_pct": 100 * (strength / fc - 1),
        "strain_error_pct": 100 * (strain / ecc - 1),
        "stress_at_target_mpa": at_target,
        "stress_at_target_error_pct": 100 * (at_target / fc - 1),
    }


def compress(api, args, axis, ecc, steps):
    """Run one homogeneous plane-stress quad with two independent transverse DOFs."""
    api.wipe()
    try:
        api.model("basic", "-ndm", 2, "-ndf", 2)
        for tag, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)), 1):
            api.node(tag, float(x), float(y))
            if not x or not y:
                api.fix(tag, 1 - x, 1 - y)
        api.nDMaterial(LAW, 1, *args)
        api.element("quad", 1, 1, 2, 3, 4, 1.0, "PlaneStress", 1)
        api.timeSeries("Linear", 1)
        api.pattern("Plain", 1, 1)
        for tag in FACES[axis]:
            api.sp(tag, 1 + axis, -1.0)
        api.constraints("Transformation")
        api.numberer("Plain")
        api.system("BandGeneral")
        api.test("NormUnbalance", 1e-7, 60)
        api.algorithm("Newton")
        api.integrator("LoadControl", ecc / steps)
        api.analysis("Static")
        curve, discrepancy = [], 0.0
        for index in range(1, 5 * steps // 2 + 1):
            if api.analyze(1):
                raise RuntimeError(
                    f"Compression failed for {args}, axis {axis}, step {index}"
                )
            axial = [-api.nodeDisp(n, axis + 1) for n in FACES[axis]]
            lateral = [api.nodeDisp(n, 2 - axis) for n in FACES[1 - axis]]
            if not all(
                math.isclose(v, index * ecc / steps, abs_tol=1e-12) for v in axial
            ):
                raise ValueError("Imposed strain mismatch")
            if min(lateral) <= 0 or not math.isclose(*lateral, abs_tol=1e-12):
                raise ValueError("Nonuniform or blocked lateral expansion")
            stress, error = check_sample(
                axis, api.eleForce(1), api.eleResponse(1, "stresses")
            )
            discrepancy = max(discrepancy, error)
            curve.append((axial[0], stress / 1000))
        if not math.isclose(1000 * curve[0][1] / curve[0][0], args[0], rel_tol=1e-8):
            raise ValueError("Initial modulus mismatch")
        return curve, discrepancy
    finally:
        api.wipe()


def main(study):
    from components.sections.verified_source_values import peer_b3_wall_cards

    inputs = {}

    def read(path):
        raw = (study / path).read_bytes()
        inputs[path] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    panels = read("YX/Confined_Wall_Panels.json")["panel_assignments"]
    control = {}
    for level in (16, 18):
        for dt in (5, 10):
            ref = read(f"Load_Path/EastControls/E{level}_{dt}ms.json")
            cards = ref["E_nu_ft_fc_kPa_by_tag"]
            if ref["material"] != LAW or len(cards) != 40:
                raise ValueError("Unexpected control receipt")
            for tag, args in cards.items():
                if control.setdefault(tag, args) != args:
                    raise ValueError("Material changed between control runs")
    common = next(iter(control.values()))[:3]
    groups = targets(panels, control)
    if (len(groups), len(panels), len(control)) != (7, 3000, 80) or common[1:] != [
        0.2,
        1000 * abs(peer_b3_wall_cards()["web_concrete"]["ft"]),
    ]:
        raise ValueError("Expected the M6 panel and control set")

    out = study / "Load_Path/Law"
    out.mkdir(exist_ok=True)
    report, history = out / "Trial.json", out / "Curves.csv"
    if report.exists() or history.exists():
        raise FileExistsError(out)
    for name in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[name] = "1"
    import openseespy.opensees as ops

    rows = []
    with history.open("x", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ("target_mpa", "axis", "steps_to_target", "strain", "stress_mpa")
        )
        for (fc, ecc), count in sorted(groups.items()):
            for steps in (1000, 2000):
                for axis, name in enumerate("XY"):
                    curve, error = compress(ops, [*common, fc * 1000], axis, ecc, steps)
                    rows.append(
                        {
                            "target_mpa": fc,
                            "target_strain": ecc,
                            "panels": count,
                            "axis": name,
                            "steps_to_target": steps,
                            "max_discrepancy_unit_quad": error,
                            **peak(curve, steps, fc, ecc),
                        }
                    )
                    writer.writerows((fc, name, steps, x, y) for x, y in curve)
    receipt = {
        "scope": "Diagnostic free-lateral monotonic compression of the concrete matrix only",
        "version": ops.version(),
        "material": LAW,
        "E_nu_ft_kPa": common,
        "inputs_sha256": inputs,
        "curves_sha256": hashlib.sha256(history.read_bytes()).hexdigest(),
        "runs": rows,
    }
    with report.open("x", encoding="utf8") as f:
        json.dump(receipt, f, indent=2, allow_nan=False)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Private M6_Edge_Kobe directory")
    main(parser.parse_args().study)
