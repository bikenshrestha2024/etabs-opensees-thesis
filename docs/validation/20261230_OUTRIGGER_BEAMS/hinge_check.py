"""Brace ends in OpenSeesPy: the released member of the linear model and the fibre brace of the nonlinear model beside a true truss and a fixed brace.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/hinge_check.py <result folder>

One 406.4 x 20 mm brace of 4.84 m carries a sideways push of 2,000 kN at its upper end.
[REF OpenSees documentation, elasticBeamColumn -releasey and -releasez: 3 releases both ends; docs/source/components/nonlinear_time_history/buckling_braces.py.md]
"""
import math
from pathlib import Path
import sys

import numpy as np
import openseespy.opensees as ops

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
from components.nonlinear_time_history import buckling_braces as braces

TUBE, FY, E, PUSH = (.4064, .02), 345e3, 2e8, 2000.
RISE, REACH = 3.8, 3.
NAMES = dict(truss="True truss", released="Linear model, ends released", fibre="Nonlinear model, fibre brace with pins", fixed="Fixed ends, for comparison")


def _prepare(integrator, *values, tolerance=1e-9):
    ops.system("UmfPack"), ops.numberer("RCM"), ops.constraints("Plain"), ops.test("NormDispIncr", tolerance, 80), ops.algorithm("Newton")
    ops.integrator(integrator, *values), ops.analysis("Static")


def push(kind):
    """Axial force of the brace, the moment it brings to the lower joint and the movement of the upper joint."""
    area, inertia = braces.round_section(*TUBE)
    ops.wipe(), ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0), ops.node(2, REACH, 0, RISE), ops.node(3, REACH, 0, RISE + 1)
    ops.fix(1, *[1] * 6), ops.fix(2, 0, 1, 0, 1, 0, 1), ops.fix(3, *[1] * 6)
    ops.geomTransf("Linear", 9, 0, 1, 0), ops.geomTransf("PDelta", 1, 0, 1, 0)
    ops.element("elasticBeamColumn", 9, 2, 3, .5, 3e7, 1.2e7, .01, .05, .05, 9)                 # the frame that holds the upper joint
    if kind == "truss":
        ops.uniaxialMaterial("Elastic", 1, E), ops.element("corotTruss", 1, 1, 2, area, 1)
    elif kind == "fibre":
        braces.add_brace(ops, 1, (1, 2), area=area, inertia=inertia, fy=FY, e=E, g=E / 2.6, first_node=100, first_element=100, round_m=TUBE)
    else:
        ends = ("-releasey", 3, "-releasez", 3) if kind == "released" else ()
        ops.element("elasticBeamColumn", 1, 1, 2, area, E, E / 2.6, 0. if ends else 2 * inertia, inertia, inertia, 1, *ends)
    ops.timeSeries("Linear", 1), ops.pattern("Plain", 1, 1), ops.load(2, PUSH, 0, 0, 0, 0, 0)
    _prepare("LoadControl", .1)
    if ops.analyze(10):
        raise RuntimeError(f"{kind}: no equilibrium")
    ops.reactions()
    force = ops.nodeReaction(1)
    return dict(model=NAMES[kind], brace_force_kN=-float(np.dot(force[:3], (REACH, 0, RISE))) / math.hypot(REACH, RISE),
                end_moment_kNm=max(map(abs, force[3:])), sideways_mm=1e3 * ops.nodeDisp(2, 1))


def buckle(steps=200, step=2e-4):
    """Push the fibre brace along its axis. Returns its peak force and the shortening there."""
    area, inertia = braces.round_section(*TUBE)
    ops.wipe(), ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0), ops.node(2, 0, 0, math.hypot(REACH, RISE)), ops.fix(1, *[1] * 6), ops.fix(2, 1, 1, 0, 1, 1, 1)
    brace = braces.add_brace(ops, 1, (1, 2), area=area, inertia=inertia, fy=FY, e=E, g=E / 2.6, first_node=100, first_element=100, round_m=TUBE)
    ops.timeSeries("Linear", 1), ops.pattern("Plain", 1, 1), ops.load(2, 0, 0, -1., 0, 0, 0)
    _prepare("DisplacementControl", 2, 3, -step, tolerance=1e-7)
    forces = [ops.getTime() for _ in range(steps) if ops.analyze(1) == 0]
    return dict(peak_kN=max(forces), peak_mm=1e3 * step * (forces.index(max(forces)) + 1), last_kN=forces[-1], last_mm=1e3 * step * len(forces), code_buckling_kN=brace["buckling_kN"])


if __name__ == "__main__":
    import check_trials as members

    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    rows = [push(k) for k in NAMES]
    members.write(target / "Hinge_Check.csv", rows)
    members.write(target / "Brace_Buckling.csv", [buckle()])
    for r in [*rows, buckle()]:
        print(r)
