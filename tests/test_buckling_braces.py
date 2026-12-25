"""One 350x350x16 outrigger brace: stiffness, tension yield, buckling load and cyclic loss of strength."""
import math

import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import buckling_braces as b
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as BASE

E, G, FY = 2e8, 7.7e7, 345000.0
OUTER, WALL = 0.35, 0.016
AREA = OUTER ** 2 - (OUTER - 2 * WALL) ** 2
INERTIA = (OUTER ** 4 - (OUTER - 2 * WALL) ** 4) / 12
END = (6.0, 0.0, 3.8)


@pytest.fixture
def model():
    """The brace as assembled: one axial bar between the storey foot and the beam midpoint."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0)
    ops.node(2, *END)
    ops.node(3, *END)
    ops.fix(1, *[1] * 6)
    ops.fix(3, *[1] * 6)
    ops.fix(2, 0, 1, 0, 1, 1, 1)
    ops.uniaxialMaterial("Steel01", 1, FY, E, 0.01)
    ops.element("corotTruss", BASE, 2, 1, AREA, 1)
    frame = dict(object="858", category="BRACE", hinged_brace=True, nodes=[2, 1],
                 properties=dict(A=AREA, Iy=INERTIA, Iz=INERTIA, E=E, G=G))
    yield dict(frames=[frame])
    ops.wipe()


def drive(brace, path, step=1e-4):
    """Move the top along the brace axis with a stiff spring. Returns extension and axial force."""
    length = math.hypot(END[0], END[2])
    c, s = END[0] / length, END[2] / length
    ops.uniaxialMaterial("Elastic", 5, 1e8)
    ops.uniaxialMaterial("Elastic", 6, 1e7)
    ops.element("zeroLength", 8, 3, 2, "-mat", 6, 5, "-dir", 1, 3, "-orient", c, 0, s, 0, 1, 0)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, c * 1e7, 0, s * 1e7, 0, 0, 0)
    ops.system("UmfPack")
    ops.numberer("RCM")
    ops.constraints("Transformation")
    ops.test("NormDispIncr", 1e-9, 60)
    ops.algorithm("KrylovNewton")
    ops.analysis("Static", "-noWarnings")
    out, now = [], 0.0
    for target in path:
        count = max(1, round(abs(target - now) / step))
        ops.integrator("LoadControl", (target - now) / count)
        for _ in range(count):
            assert ops.analyze(1) == 0
            out.append((b.extension(ops, brace), -ops.eleResponse(brace["tag"], "localForce")[0]))
        now = target
    return out


def test_square_tube_recovers_the_section():
    assert b.square_tube(AREA, INERTIA) == pytest.approx((OUTER, WALL), rel=1e-6)
    with pytest.raises(ValueError, match="square tube"):
        b.square_tube(0.1, 0.0001)


def test_deformation_limits_follow_the_width_of_the_wall():
    """FEMA 356 Table 5-7, p. 5-44, life safety: 4 to 1 times the buckling deformation for d/t from 90 to 190 over the root of fy in ksi."""
    def tube(width, wall):
        area = width ** 2 - (width - 2 * wall) ** 2
        return b.deformation_limits(dict(width_m=width, wall_m=wall, length_m=5., yield_kN=FY * area, buckling_kN=.9 * FY * area))

    wide, thick = tube(.4, .016), tube(.35, .02)
    assert wide["yield_mm"] == pytest.approx(5000 * FY / E) and wide["buckling_mm"] == pytest.approx(.9 * wide["yield_mm"])
    assert wide["shortening_mm"] == pytest.approx(1.397 * wide["buckling_mm"], rel=2e-3)          # d/t 25
    assert thick["shortening_mm"] == pytest.approx(2.988 * thick["buckling_mm"], rel=2e-3)        # d/t 17.5
    assert tube(.2, .02)["shortening_mm"] == pytest.approx(4 * wide["buckling_mm"])               # stocky wall
    assert tube(.4, .010)["shortening_mm"] == pytest.approx(1 * wide["buckling_mm"])              # slender wall
    assert wide["extension_mm"] == pytest.approx(7 * wide["yield_mm"])


def test_brace_buckles_near_the_design_load(model):
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    assert ops.eleType(BASE) == "ForceBeamColumn3d" and brace["source"] == "858"
    assert brace["camber_m"] == pytest.approx(brace["length_m"] / 1000)
    path = drive(brace, [-0.06])
    assert path[0][1] / path[0][0] == pytest.approx(E * AREA / brace["length_m"], rel=0.02)
    peak = max(-n for _, n in path)
    assert peak == pytest.approx(brace["buckling_kN"], rel=0.12)
    assert peak < 0.95 * brace["yield_kN"]
    assert -path[-1][1] < 0.5 * peak


def test_cycles_yield_in_tension_and_weaken_in_compression(model):
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    path = drive(brace, [0.02, -0.03, 0.03, -0.05])
    assert max(n for _, n in path) == pytest.approx(brace["yield_kN"], rel=0.06)
    first = min(n for _, n in path[:700])
    second = min(n for _, n in path[1300:])
    assert abs(second) < 0.85 * abs(first)


def test_ribs_halve_the_free_width_of_the_wall_and_keep_the_tube(model):
    """One flat rib along the middle of each face. FEMA 356 Table 5-7, p. 5-44, then gives the limit of a stocky wall."""
    ribs = (.1, .012)
    area, inertia = b.rib_section(OUTER, ribs)
    assert area == pytest.approx(4 * .1 * .012)
    assert inertia == pytest.approx(2 * (.012 * .1 ** 3 / 12 + .0012 * .225 ** 2) + 2 * .1 * .012 ** 3 / 12)
    assert b.rib_section(OUTER, ()) == (0., 0.)
    frame = model["frames"][0]
    frame["physical_width_m"] = OUTER
    frame["properties"].update(A=AREA + area, Iy=INERTIA + inertia, Iz=INERTIA + inertia, ribs_m=list(ribs))
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    assert (brace["width_m"], brace["wall_m"], brace["ribs_m"]) == (pytest.approx(OUTER), pytest.approx(WALL), list(ribs))
    assert brace["yield_kN"] == pytest.approx(FY * (AREA + area))
    path = drive(brace, [-0.06])
    assert path[0][1] / path[0][0] == pytest.approx(E * (AREA + area) / brace["length_m"], rel=0.02)
    assert max(-n for _, n in path) == pytest.approx(brace["buckling_kN"], rel=0.12)
    limits = b.deformation_limits(brace)
    assert limits["width_over_wall"] == pytest.approx(OUTER / WALL / 2) and limits["shortening_times"] == 4
    assert limits["buckling_mm"] == pytest.approx(1e3 * brace["buckling_kN"] / E / (AREA + area) * brace["length_m"])
    assert limits["yield_mm"] == pytest.approx(1e3 * FY / E * brace["length_m"])


def test_other_shapes_and_fixed_ends_stop_the_run(model):
    model["frames"][0]["properties"]["Iz"] *= 2
    with pytest.raises(ValueError, match="square tube"):
        b.install_buckling_braces(ops, model, fy=FY)
    model["frames"][0]["hinged_brace"] = False
    with pytest.raises(ValueError, match="not a hinged axial brace"):
        b.install_buckling_braces(ops, model, fy=FY)
