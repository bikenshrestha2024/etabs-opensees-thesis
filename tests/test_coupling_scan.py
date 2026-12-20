"""Offline and optional native checks for coupling force reassembly."""

import os
import subprocess
import sys

import pytest

from tools.kobe_recovery import coupling_scan as cs


class Op:
    def __init__(self, count=2):
        self.edges = {}
        self.coords = {}
        for i in range(count):
            n = 10 * i + 1
            for offset, (x, z) in enumerate(
                (
                    (0, 1),
                    (1, 1),
                    (1, 1),
                    (2, 1),
                    (0, 0),
                    (0, 2),
                    (2, 0),
                    (2, 2),
                    (1, 2),
                    (1, 0),
                )
            ):
                self.coords[n + offset] = (x, i, z)
            for k, (a, b) in enumerate(
                ((0, 1), (2, 3), (1, 2), (4, 0), (0, 5), (6, 3), (3, 7), (1, 8), (9, 2))
            ):
                tag = 9000001 + 3 * i + k if k < 3 else 9500001 + 6 * i + k - 3
                self.edges[tag] = (n + a, n + b)

    def eleNodes(self, t):
        return self.edges[t]

    def eleType(self, t):
        if t >= 9500000:
            return "ElasticBeam3d"
        return "ElasticTimoshenkoBeam3d" if t % 3 else "ZeroLength"

    def nodeCoord(self, n):
        return self.coords[n]

    def getTime(self):
        return 0.005

    def nodeDisp(self, n):
        return [0.0] * 6

    def eleResponse(self, t, *query):
        assert self.eleType(t) == "ZeroLength"
        assert (
            query[0] == "material"
            and query[1] in range(1, 7)
            and query[2] == "stressStrain"
        )
        return (0, 0)

    def eleForce(self, t):
        return [0.0] * 12


def cut(op):
    return cs.inventory(op, {"462": 9000003, "710": 9000006})


def test_all_100_couplings():
    op = Op(100)
    groups = cs.inventory(op)
    assert len(cs.membership(groups)) == 1000
    state = cs.capture(op, groups)
    diff = cs.compare(state, state)
    assert (diff["openings"], diff["elements"], diff["balanced"]) == (100, 900, True)


def test_changed_element_at_unchanged_motion():
    op = Op()
    before = cs.capture(op, cut(op))
    after = cs.capture(op, cut(op))
    after["force"][9000001] = (0, 0, 2, 0, 0, 0, 0, 0, -2, 0, -2, 0)
    result = cs.compare(before, after)
    assert result["changed"] == len(result["events"]) == 3
    assert not result["balanced"] and result["max_displacement_change"] == 0
    assert result["max_moment_change_kNm"] == result["max_force_change_kN"] == 2
    assert result["events"][0]["opening"] == "462"
    assert cs.compare(after, after)["balanced"]
    after["force"][9000001] = (0, 0, 2, 0, 0, 0, 0, 0, -2, 0, 0, 0)
    assert not cs.compare(after, after)["balanced"]


def test_material_dof_order_and_slip_check():
    op = Op()
    before = cs.capture(op, cut(op))
    after = cs.capture(op, cut(op))
    after["material"][9000003] = ((1, 0.004),) + ((0, 0),) * 5
    result = cs.compare(before, after)
    assert {r["channel"] for r in result["events"]} == {
        "material",
        "action",
        "kinematic",
    }
    assert all(r["dof"] == 3 for r in result["events"])
    assert not result["balanced"] and result["max_slip_change_m"] == 0.004


def test_changed_geometry_or_clock():
    op = Op()
    before = cs.capture(op, cut(op))
    with pytest.raises(ValueError, match="clock"):
        cs.compare(before, {**before, "time_s": 0.0075})
    op.edges[9500006] = (10, 2)
    with pytest.raises(ValueError, match="connection"):
        cut(op)


@pytest.mark.parametrize("bad", [None, [0], [float("nan"), 0]])
def test_incomplete_station(bad):
    op = Op()
    op.eleResponse = lambda *_: bad
    with pytest.raises(ValueError, match="response"):
        cs.capture(op, cut(op))


@pytest.mark.skipif(not os.getenv("CS_DIRECT"), reason="Needs private cut inputs")
def test_native_isolated_coupling_snapshot():
    code = """
import os
from pathlib import Path
from tools.kobe_recovery import m6_joint_inertia as I, coupling_scan as cs

op=I.joint.walls.native()
try:
    direct=Path(os.environ['CS_DIRECT'])
    worker=Path(os.environ['KOBE_WORKER_REPO'])
    data=I.eq.cube_inputs(I.joint.source(direct,worker))
    args,*_=I.assemble(op,data,0.0025)
    groups=cs.inventory(op,dict(zip(I.joint.OPENINGS,args[3],strict=True)))
    for i in range(3):
        if i:
            assert op.analyze(1,0.0025)==0
        before=cs.capture(op,groups)
        op.reactions('-dynamic')
        result=cs.compare(before,cs.capture(op,groups))
        assert result['nodes']==20 and result['elements']==18 and result['balanced'],result
finally:
    op.wipe()
"""
    subprocess.run([sys.executable, "-B", "-c", code], check=True, timeout=90)
