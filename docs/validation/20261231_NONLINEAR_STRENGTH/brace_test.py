"""One brace of the final size, 406.4 × 20 mm and 4.841 m long, pushed and pulled along its axis in the brace model of the building.

    python -B docs/validation/20261231_NONLINEAR_STRENGTH/brace_test.py

The force that is left after buckling is compared with the fit of Tremblay (2002) to cyclic tests, Eq. 5 and Table 4, p. 688. [REF README.md beside this file]
"""
from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[3])]

LENGTH, DIAMETER, WALL, E, FY = 4.841, .4064, .020, 2e8, 345e3        # m and kN
FIT = {2: (.058, .23, 1.40, .070), 3: (.084, .12, 1.61, .060), 5: (.095, .046, 2.22, .036)}     # a, b, c and the scatter of the tests, by ductility
STEP = 1e-4


def drive(path):
    """Axial change of length in mm and force in kN, one row for each step. ``path`` gives the turning points in m."""
    import openseespy.opensees as ops
    from components.nonlinear_time_history import buckling_braces as model

    area, inertia = model.round_section(DIAMETER, WALL)
    side, unit = LENGTH / math.sqrt(2), 1 / math.sqrt(2)
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for node, at in ((1, 0.), (2, side), (3, side)):
            ops.node(node, at, 0., at)
        ops.fix(1, *[1] * 6), ops.fix(2, 0, 1, 0, 1, 1, 1), ops.fix(3, *[1] * 6)
        model.add_brace(ops, 1, (1, 2), area=area, inertia=inertia, fy=FY, e=E, g=E / 2.6, first_node=10, first_element=10, round_m=(DIAMETER, WALL))
        ops.uniaxialMaterial("Elastic", 900, 1e9), ops.uniaxialMaterial("Elastic", 901, 1.)
        ops.element("zeroLength", 900, 3, 2, "-mat", 901, 900, "-dir", 1, 2, "-orient", 1., 0., 1., -1., 0., 1.)       # the free end moves along the axis only
        ops.timeSeries("Linear", 1), ops.pattern("Plain", 1, 1), ops.load(2, unit, 0., unit, 0., 0., 0.)
        for name, *values in (("constraints", "Transformation"), ("numberer", "RCM"), ("system", "BandGeneral"), ("test", "NormDispIncr", 1e-9, 60), ("algorithm", "Newton")):
            getattr(ops, name)(*values)
        out, at = [(0., 0.)], 0.
        for goal in path:
            count = max(1, round(abs(goal - at) / STEP))
            ops.integrator("DisplacementControl", 2, 1, (goal - at) / count * unit), ops.analysis("Static")
            for _ in range(count):
                if ops.analyze(1):
                    raise RuntimeError(f"The brace test stopped at {out[-1][0]:.1f} mm.")
                out.append((1e3 * (ops.nodeDisp(2, 1) + ops.nodeDisp(2, 3)) * unit, ops.getTime()))
            at = goal
        return np.array(out)
    finally:
        ops.wipe()


def compare():
    """[row for each ductility]: force left in the model and in the fit to the tests, and the cyclic curve."""
    from components.nonlinear_time_history.buckling_braces import round_section

    area, inertia = round_section(DIAMETER, WALL)
    yielding, strength = FY / E * LENGTH, FY * area
    slender = LENGTH / math.sqrt(inertia / area) * math.sqrt(FY / (math.pi ** 2 * E))
    curve = drive([sign * m * yielding for m in (1, 2, 3, 5) for _ in range(2) for sign in (1, -1)])
    turns = [k for k in range(1, len(curve) - 1) if curve[k, 0] < curve[k - 1, 0] and curve[k, 0] < curve[k + 1, 0]] + [len(curve) - 1]
    rows = []
    for ductility, (a, b, c, scatter) in FIT.items():
        first, second = (-float(curve[k, 1]) for k in turns if abs(curve[k, 0] / 1e3 + ductility * yielding) < STEP)
        share = a + b * slender ** -c
        rows.append(dict(ductility=ductility, shortening_mm=1e3 * ductility * yielding, slenderness=slender, model_first_kN=first, model_second_kN=second, tests_kN=share * strength,
                         tests_scatter_kN=scatter * strength, model_over_tests=second / (share * strength)))
    return rows, curve


if __name__ == "__main__":
    found, loop = compare()
    print(f"peak compression {-loop[:, 1].min():,.0f} kN, peak tension {loop[:, 1].max():,.0f} kN")
    for line in found:
        print({k: round(v, 3) for k, v in line.items()})
