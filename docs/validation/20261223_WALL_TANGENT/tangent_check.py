"""Compare the wall-element tangent with the finite-difference derivative of its force. Run from the repository root: python docs/validation/20261223_WALL_TANGENT/tangent_check.py"""
from pathlib import Path
import sys

import numpy as np
import openseespy.opensees as ops

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / "tests")]
import test_wall_tangent_solver as panel  # noqa: E402

panel.WIDTH, panel.HEIGHT = 1.0, 1.5
SPRING, STEP = 1e9, 1e-8


def state(path):
    """Drive the panel top through (sway, vertical) points in metres. Returns its force and tangent."""
    panel.panel(0.0)
    ops.remove("loadPattern", 3)
    ops.remove("mp", 4)
    ops.equalDOF(3, 4, 1, 3)
    ops.node(5, 1.0, 0.0, 1.5)
    ops.fix(5, *[1] * 6)
    ops.uniaxialMaterial("Elastic", 1, SPRING)
    ops.element("zeroLength", 30, 5, 3, "-mat", 1, 1, "-dir", 1, 3)
    ops.wipeAnalysis()
    ops.system("FullGeneral")
    ops.numberer("Plain")
    ops.constraints("Transformation")
    ops.test("NormDispIncr", 1e-13, 200)
    ops.algorithm("KrylovNewton")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static", "-noWarnings")
    last = (0.0, 0.0)
    for tag, point in enumerate(path, 100):
        ops.timeSeries("Constant", tag)
        ops.pattern("Plain", tag, tag)
        ops.load(3, SPRING * (point[0] - last[0]), 0, SPRING * (point[1] - last[1]), 0, 0, 0)
        assert ops.analyze(1) == 0
        last = point
    force = np.array(ops.eleForce(21))
    tangent = np.array(ops.printA("-ret")).reshape(2, 2) - SPRING * np.eye(2)
    return np.array([force[12] + force[18], force[14] + force[20]]), tangent


CASES = {"0.31% shear": ([(k * 1.5e-4, -3e-4) for k in range(1, 31)], (31 * 1.5e-4, -3e-4)),
         "0.021% shear": ([(k * 1.5e-5, -1.5e-4) for k in range(1, 21)], (21 * 1.5e-5, -1.5e-4)),
         "reversal at 0.20% shear": ([(k * 1.5e-4, -3e-4) for k in range(1, 21)], (19.5 * 1.5e-4, -3e-4))}
for name, (path, point) in CASES.items():
    force, tangent = state([*path, point])
    exact = np.column_stack([(state([*path, (point[0] + STEP * (k == 0), point[1] + STEP * (k == 1))])[0] - force) / STEP
                             for k in range(2)])
    left = max(abs(np.linalg.eigvals(np.eye(2) - np.linalg.solve(tangent, exact))))
    print(f"{name}\n  OpenSees tangent (kN/m) {tangent.round(-3).tolist()}\n  Derivative of force     {exact.round(-3).tolist()}"
          f"\n  Error kept per Newton iteration {left:.2f}")
