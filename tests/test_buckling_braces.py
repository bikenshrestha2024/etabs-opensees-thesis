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


def test_deformation_limits_of_the_ribbed_brace():
    """ANSI/AISC 342-22 Table C3.4, pp. 38-39, rectangular HSS, life safety. SHS 350 x 16 with ribs 90 x 14, Fy 345 MPa, worked out by hand."""
    width, wall, ribs = .35, .016, (.09, .014)
    area = width ** 2 - (width - 2 * wall) ** 2 + 4 * .09 * .014
    card = dict(width_m=width, wall_m=wall, ribs_m=list(ribs), length_m=4.841, yield_kN=345000 * area, buckling_kN=1.)
    clear = b.deformation_limits(card, 3.567)
    assert clear["width_use"] == pytest.approx(90 / 14 / 6.887, rel=1e-3)                          # the rib governs, 0.30 root(E / Ry Fy)
    assert clear["buckling_mm"] == pytest.approx(6.427, rel=1e-3) and clear["yield_mm"] == pytest.approx(6.768, rel=1e-3)
    assert clear["shortening_mm"] == pytest.approx(.7 * 3.387 * 6.427, rel=1e-3)
    assert clear["extension_mm"] == pytest.approx(.7 * 5.099 * 6.768, rel=1e-3)
    whole = b.deformation_limits(card)
    assert whole["length_m"] == 4.841 and whole["shortening_mm"] > 1.5 * clear["shortening_mm"]    # a longer brace may shorten more


def test_a_plain_tube_may_shorten_less():
    """The wall of a plain 350 x 16 tube is 18.9 wide against 14.9, ANSI/AISC 341-22 Table D1.1a, p. 9.1-16. A rib brings it to 9.0."""
    def tube(ribs):
        area = .35 ** 2 - .318 ** 2 + (4 * ribs[0] * ribs[1] if ribs else 0)
        return b.deformation_limits(dict(width_m=.35, wall_m=.016, ribs_m=ribs, length_m=3.567, yield_kN=345000 * area, buckling_kN=1.))

    plain, ribbed = tube(()), tube((.09, .014))
    assert plain["width_use"] == pytest.approx(18.875 / 14.922, rel=1e-3)
    assert plain["shortening_mm"] < .8 * ribbed["shortening_mm"]


def test_range_from_longest_to_shortest_at_fracture():
    """Ashwin Kumar and Sahoo 2018, p. 359, for 3.567 m between the beams. Worked out by hand, expected yield stress 379.5 MPa.

    Round 457.2 x 19.05, Eq. 2 with Table 7: 0.0871 exp(-0.050 x 24) x 3567 = 93.6 mm.
    Square 350 x 16 with ribs 84 x 15, Eq. 3 as a plain tube, B/t 17.875, KL/r 25.46: 2 x 3567 x (0.000949 + 0.06824^2) = 40.0 mm.
    """
    area = math.pi / 4 * (.4572 ** 2 - .4191 ** 2)
    tube = dict(width_m=.4572, wall_m=.01905, round=True, ribs_m=[], length_m=4.841, yield_kN=345000 * area)
    assert b.deformation_limits(tube, 3.567)["fracture_range_mm"] == pytest.approx(93.58, rel=1e-3)
    area = .35 ** 2 - .318 ** 2 + 4 * .084 * .015
    card = dict(width_m=.35, wall_m=.016, ribs_m=[.084, .015], length_m=4.841, yield_kN=345000 * area)
    assert b.deformation_limits(card, 3.567)["fracture_range_mm"] == pytest.approx(39.99, rel=2e-3)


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


def test_ribs_keep_the_tube(model):
    """One flat rib along the middle of each face."""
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
    assert limits["yield_mm"] == pytest.approx(1.1e3 * FY / E * brace["length_m"])
    assert limits["buckling_mm"] < limits["yield_mm"] and limits["length_m"] == brace["length_m"]


def test_other_shapes_and_fixed_ends_stop_the_run(model):
    model["frames"][0]["properties"]["Iz"] *= 2
    with pytest.raises(ValueError, match="square tube"):
        b.install_buckling_braces(ops, model, fy=FY)
    model["frames"][0]["hinged_brace"] = False
    with pytest.raises(ValueError, match="not a hinged axial brace"):
        b.install_buckling_braces(ops, model, fy=FY)
