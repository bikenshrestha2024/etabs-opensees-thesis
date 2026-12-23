"""Shear force of one wall element as a crack opens, for several crack-friction values.

[REF docs/source/components/validation/crack_friction_check.py.md]

The strain is prescribed, so no solver iteration is involved. A finite force change over a vanishing strain change
is a jump in the material law itself.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIDE_M, THICK_M = 1.0, 0.3
# (vertical strain, shear strain): crack in tension, then slide while the crack is pressed shut.
LOADING = [(k * 2e-5, k * 1e-5) for k in range(1, 16)] + [(3e-4 - k * 2.5e-5, 1.5e-4 + k * 2e-5) for k in range(1, 31)]
OPENING = 5e-4


def shear(points, friction):
    """Element shear in kN after the given strain points. [REF docs/source/components/validation/crack_friction_check.py.md]"""
    import openseespy.opensees as ops
    from components.nonlinear_time_history.material_source_sets import peer_single_source
    from components.validation.parameter_studies import CM, MPF

    source = peer_single_source()
    steel, concrete, law = source["wall_steel"], source["wall_concrete"], source["fsam"]
    patch = json.loads((ROOT / "Material_Catalog/PEER_Web_ESFI_Patch.json").read_text(encoding="utf-8-sig"))["parameters"]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, (x, z) in enumerate(((0, 0), (SIDE_M, 0), (SIDE_M, SIDE_M), (0, SIDE_M)), 1):
        ops.node(tag, x, 0.0, z)
        ops.fix(tag, *([1] * 6 if tag < 3 else [0, 1, 0, 1, 1, 1]))
    # The solver needs one free equation. This spring carries nothing.
    ops.node(9, 9.0, 0.0, 0.0)
    ops.node(10, 9.0, 0.0, 0.0)
    ops.fix(9, *[1] * 6)
    ops.fix(10, 0, 1, 1, 1, 1, 1)
    ops.uniaxialMaterial("Elastic", 9, 1.0)
    ops.element("zeroLength", 9, 9, 10, "-mat", 9, "-dir", 1)
    ops.uniaxialMaterial("SteelMPF", 11, *[steel[k] * (1000 if k in ("fyp", "fyn", "E0") else 1) for k in MPF])
    ops.uniaxialMaterial("ConcreteCM", 12, *[concrete[k] * (1000 if k in ("fpcc", "Ec", "ft") else 1) for k in CM])
    ops.nDMaterial("FSAM", 13, 0.0, 11, 11, 12, patch["rho_x"], patch["rho_y"], friction, law["alpha"])
    ops.element("E_SFI_MVLEM_3D", 1, 1, 2, 3, 4, 2, "-thick", THICK_M, THICK_M, "-width", SIDE_M / 2, SIDE_M / 2, "-mat", 13, 13)
    ops.constraints("Transformation")
    ops.numberer("Plain")
    ops.system("FullGeneral")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static", "-noWarnings")
    try:
        for step, (vertical, sliding) in enumerate(points, 1):
            ops.timeSeries("Constant", step)
            ops.pattern("Plain", step, step)
            for tag in (3, 4):
                ops.sp(tag, 1, sliding * SIDE_M)
                ops.sp(tag, 3, vertical * SIDE_M)
            if ops.analyze(1) != 0:
                raise RuntimeError("The prescribed strain was not applied.")
            force = ops.eleForce(1)
            ops.remove("loadPattern", step)
        return force[12] + force[18]
    finally:
        ops.wipe()


def curve(friction, count=60):
    """(added vertical strain, shear kN) while the crack opens. [REF docs/source/components/validation/crack_friction_check.py.md]"""
    vertical, sliding = LOADING[-1]
    return [(OPENING * i / count, shear([*LOADING, (vertical + OPENING * i / count, sliding)], friction)) for i in range(count + 1)]


def jump(friction, points=None):
    """Size of the largest force jump in kN, and the strain width it was narrowed to.

    [REF docs/source/components/validation/crack_friction_check.py.md]
    """
    points = points or curve(friction)
    (a, fa), (b, fb) = max(zip(points, points[1:]), key=lambda pair: abs(pair[1][1] - pair[0][1]))
    vertical, sliding = LOADING[-1]
    for _ in range(30):
        middle = (a + b) / 2
        fm = shear([*LOADING, (vertical + middle, sliding)], friction)
        if abs(fm - fa) > abs(fb - fm):
            b, fb = middle, fm
        else:
            a, fa = middle, fm
    return dict(friction=friction, before_kN=fa, after_kN=fb, jump_kN=abs(fb - fa), strain_width=b - a, at_added_strain=b)


def write(folder, frictions):
    """Write the table, the curves and the figure. [REF docs/source/components/validation/crack_friction_check.py.md]"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    curves = {f: curve(f) for f in frictions}
    rows = [jump(f, points) for f, points in curves.items()]
    for name, header, lines in (("Crack_Friction_Jump.csv", list(rows[0]), [list(r.values()) for r in rows]),
                                ("Crack_Friction_Curves.csv", ["friction", "added_vertical_strain", "shear_kN"],
                                 [[f, *p] for f, points in curves.items() for p in points])):
        with (folder / name).open("w", newline="", encoding="utf-8-sig") as stream:
            csv.writer(stream).writerows([header, *lines])
    figure, axis = plt.subplots(figsize=(7.2, 4.2), layout="constrained")
    for (friction, points), colour in zip(curves.items(), ("#2a78d6", "#1baf7a", "#eb6834"), strict=False):
        axis.plot([1e3 * p[0] for p in points], [p[1] for p in points], color=colour, linewidth=2, label=f"friction {friction:g}")
    axis.set(xlabel="Added vertical strain while the crack opens (‰)", ylabel="Shear force of the wall element (kN)",
             title="A sudden drop is a jump in the wall material, not a solver error")
    axis.title.set_fontsize(10)
    axis.grid(color="#e4e3df", linewidth=0.6)
    axis.spines[["top", "right"]].set_visible(False)
    axis.legend(frameon=False)
    figure.savefig(folder / "Crack_Friction.png", dpi=160)
    plt.close(figure)
    return rows


def main(argv=None):
    """Command line entry. [REF docs/source/components/validation/crack_friction_check.py.md]"""
    from components.nonlinear_time_history.material_source_sets import peer_single_source

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--friction", type=float, nargs="+", help="Up to three values; default 0, 0.4 and the value of the wall card")
    args = parser.parse_args(argv)
    frictions = sorted(set(args.friction or (0.0, 0.4, peer_single_source()["fsam"]["nu"])))
    if len(frictions) > 3 or not all(0 <= f < 1.5 for f in frictions):
        parser.error("Give one to three friction values from 0 to below 1.5")
    rows = write(args.out, frictions)
    for r in rows:
        print(f"friction {r['friction']:g}: shear {r['before_kN']:.1f} -> {r['after_kN']:.1f} kN over a strain of {r['strain_width']:.1e}")
    print("[RESULT]", "; ".join(f"friction {r['friction']:g}: jump {r['jump_kN']:.0f} kN" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
