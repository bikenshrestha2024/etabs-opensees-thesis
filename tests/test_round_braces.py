"""Round brace tube without ribs: section, model size, fibres, AISC limit, names and design curve."""
import math

import openseespy.opensees as ops
import pytest

import test_buckling_braces as square
from components.nonlinear_time_history import buckling_braces as b

OUTER, WALL = .4572, .01905
AREA = math.pi / 4 * (OUTER ** 2 - (OUTER - 2 * WALL) ** 2)
INERTIA = math.pi / 64 * (OUTER ** 4 - (OUTER - 2 * WALL) ** 4)
FY, E = 345e3, 2e8
model = square.model


def _round(frame):
    frame["properties"].update(section="457.2*19.05 CHS", A=AREA, Iy=INERTIA, Iz=INERTIA, J=2 * INERTIA, round_m=[OUTER, WALL])


def test_the_builder_puts_one_round_tube_in_every_steel_leg():
    from components.model.assembly import _frame_property
    from components.model.outrigger_layout import round_chevrons

    props = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4, tube_web_thickness_m=.02,
                 tube_flange_thickness_m=.02, E_kN_m2=E, G_kN_m2=8e7, weight_per_volume=77.)
    leg, host = dict(object="1", brace_layout="Inverted V"), dict(object="2", properties="kept")
    rows = {"1": props.copy(), "2": props.copy()}
    round_chevrons([leg, host], rows, (457.2, 19.05), _frame_property)
    p = leg["properties"]
    assert p["A"] == pytest.approx(AREA) and p["Iy"] == p["Iz"] == pytest.approx(INERTIA) and p["J"] == pytest.approx(2 * INERTIA)
    assert p["section"] == rows["1"]["assigned_section"] == "457.2*19.05 CHS" and p["round_m"] == [OUTER, WALL]
    assert leg["physical_width_m"] == leg["physical_depth_m"] == OUTER and p["weight"] == 77.
    assert host == dict(object="2", properties="kept")                              # the damper hosts keep their weight
    for wrong in ((457.2, 0.), (30., 19.05), (457.2,), (457.2, float("nan"))):
        with pytest.raises(ValueError, match="round tube"):
            round_chevrons([dict(object="1", brace_layout="V")], {"1": props.copy()}, wrong, _frame_property)


def test_the_round_brace_buckles_and_yields_like_its_section(model):
    _round(model["frames"][0])
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    assert (brace["width_m"], brace["wall_m"], brace["round"], brace["ribs_m"]) == (OUTER, WALL, True, [])
    assert brace["yield_kN"] == pytest.approx(FY * AREA)
    path = square.drive(brace, [.02, -.06])
    assert path[0][1] / path[0][0] == pytest.approx(E * AREA / brace["length_m"], rel=.02)
    assert max(n for _, n in path) == pytest.approx(brace["yield_kN"], rel=.06)
    ops.wipe()


def test_the_first_buckling_load_of_the_round_brace(model):
    _round(model["frames"][0])
    brace, = b.install_buckling_braces(ops, model, fy=FY)
    assert max(-n for _, n in square.drive(brace, [-.06])) == pytest.approx(brace["buckling_kN"], rel=.12)


def test_limits_of_the_round_brace():
    """ANSI/AISC 342-22 Table C3.4, pp. 38-39, row 4, and 341-22 Table D1.1a, p. 9.1-17: 0.053 E / (Ry Fy) = 27.93."""
    card = dict(width_m=OUTER, wall_m=WALL, ribs_m=[], round=True, length_m=4.841, yield_kN=FY * AREA)
    limits = b.deformation_limits(card, 3.567)
    use = 24 / 27.931
    slender = 3.567 / math.sqrt(INERTIA / AREA) * math.sqrt(345 / 2e5)
    assert limits["width_use"] == pytest.approx(use, rel=1e-3) and limits["whole_section_use"] is None
    assert limits["yield_mm"] == pytest.approx(6.768, rel=1e-3)
    assert limits["shortening_mm"] == pytest.approx(.7 * 4.7 * use ** -1.7 * slender ** .45 * limits["buckling_mm"], rel=1e-3)
    assert limits["extension_mm"] == pytest.approx(.7 * 2.8 * use ** -1.7 * slender ** .45 * limits["yield_mm"], rel=1e-3)
    assert limits["buckling_mm"] + limits["shortening_mm"] == pytest.approx(33.6, abs=.2)
    # A thick wall gets no extra room here, because the row for round tubes follows older data.
    assert limits["buckling_mm"] + limits["shortening_at_width_limit_mm"] == pytest.approx(27.4, abs=.2)


def test_limits_of_a_square_brace_stay_as_they_were():
    area = .35 ** 2 - .318 ** 2 + 4 * .084 * .015
    limits = b.deformation_limits(dict(width_m=.35, wall_m=.016, ribs_m=[.084, .015], length_m=4.841, yield_kN=FY * area), 3.567)
    assert limits["shortening_mm"] == pytest.approx(16.6, abs=.2) and limits["shortening_at_width_limit_mm"] < limits["shortening_mm"]


def test_the_wall_fibres_of_a_round_brace_are_recorded_on_the_axes():
    from components.nonlinear_time_history.full_recorders import _brace_fibres

    found = []
    _brace_fibres(lambda name, tags, request, columns: found.append((name, tags, request)), [7],
                  {7: dict(width_m=OUTER, wall_m=WALL, ribs_m=[], round=True)})
    places = [r[3:5] for name, _, r in found if "Tube_Fibre" in name]
    middle = (OUTER - WALL) / 2
    assert len(places) == 4 and all(math.hypot(y, z) == pytest.approx(middle) and min(abs(y), abs(z)) == 0 for y, z in places)


def test_names_and_buckling_curve():
    from components.nbc105.reinforcement_design import RIBBED_ALPHA, brace_curve
    from components.nbc105.member_design_table import _brace_text
    from components.nbc105.sizing_schedule import _section
    from components.nonlinear_time_history.source_model_handoff import _own_tube

    assert _section("457.2*19.05 CHS") == "CHS 457.2 × 19.05"
    assert _section("350*350*16 SHS ribs 84*15") == "SHS 350 × 350 × 16 with ribs 84 × 15"
    assert _brace_text("457.2*19.05 CHS") == "CHS 457.2 x 19.05" and _brace_text("350*350*16 SHS ribs 84*15") == "SHS 350 x 350 x 16 ribs 84 x 15"
    assert brace_curve("457.2*19.05 CHS") == brace_curve("350*350*16 SHS ribs 84*15") == RIBBED_ALPHA
    assert brace_curve("350*350*16 SHS") < RIBBED_ALPHA < brace_curve("500*500*16 SHS")
    frame = dict(category="BRACE", hinged_brace=True, physical_width_m=OUTER, properties={})
    _round(frame)
    assert _own_tube("457.2*19.05 CHS", [frame]) == dict(width=OUTER, wall=WALL)
    frame["properties"]["A"] *= 1.1
    assert _own_tube("457.2*19.05 CHS", [frame]) is None


def test_the_template_takes_a_round_tube_only_alone(tmp_path):
    from components.model.core_trial import steel_tube

    assert steel_tube((457.2, 19.05)) == dict(steel_round_mm=[457.2, 19.05])
    for kwargs in (dict(ribs=(84, 15)), dict(square=(350, 16)), dict(chevrons=False)):
        with pytest.raises(ValueError, match="round tube"):
            steel_tube((457.2, 19.05), **kwargs)
