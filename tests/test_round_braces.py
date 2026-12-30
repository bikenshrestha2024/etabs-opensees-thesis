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


def _pinned_legs():
    """Two 3 m half-bay legs and a separate placeholder for a damper. No solver."""
    from components.model.assembly import _frame_property
    from components.model.outrigger_layout import round_chevrons
    from components.nbc105 import reinforcement_design as rd

    row = dict(assigned_section="400*400*20 SHS", section_type="tube", width_m=.4, depth_m=.4,
               tube_web_thickness_m=.02, tube_flange_thickness_m=.02, E_kN_m2=210e6, G_kN_m2=210e6/2.6, weight_per_volume=77.)
    leg = dict(category="BRACE", brace_layout="Inverted V", hinged_brace=True, release_i=True, release_j=True,
               length=math.hypot(3., 3.8))
    legs = [dict(leg, object="1", nodes=[1, 3]), dict(leg, object="2", nodes=[3, 2])]
    host = dict(object="3", properties=dict(E=210e6))
    rows = {str(i): row.copy() for i in (1, 2, 3)}
    round_chevrons([*legs, host], rows, (406.4, 20.), _frame_property, chs_basis=rd.CHS_BASIS)
    assert host["properties"] == dict(E=210e6) and rows["3"] == row
    nodes = {"1": [0., 0., 48.], "2": [6., 0., 48.], "3": [3., 0., 51.8]}
    return dict(nodes=nodes, frames=legs, shells=[])


def test_buckled_brace_may_keep_a_share_of_its_expected_strength():
    """AISC 341-22 F2.3(b): the pushed brace keeps at most 0.3 of its expected strength in compression."""
    from components.nbc105 import reinforcement_design as rd

    payload, solved, rise = _pinned_legs(), {0: 0, 1: 1}, 3.8 / math.hypot(3., 3.8)
    none = rd.brace_pulls(payload, solved)[3]
    assert rd.brace_pulls(payload, solved, residual=.3)[3] == pytest.approx(.7 * 10469.98584 * rise)     # a stocky tube: both strengths are Ry Fy A
    assert rd.brace_pulls(payload, solved, residual=0.)[3] == none
    slim = _pinned_legs()
    for leg in slim["frames"]:
        leg["properties"]["Iy"] /= 25                                                                     # slenderness 177: elastic buckling decides
    elastic = math.pi ** 2 * 200e3 / 176.96 ** 2
    push = .3 * elastic * slim["frames"][0]["properties"]["A"] * 1e3                                       # 0.877 Fe / 0.877
    assert rd.brace_pulls(slim, solved, residual=.3)[3] == pytest.approx((10469.98584 - push) * rise, rel=1e-4)
    for wrong in (-.1, .31):
        with pytest.raises(ValueError):
            rd.brace_pulls(payload, solved, residual=wrong)


def test_workpoint_design_and_steel02_share_section_and_length():
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    import numpy as np
    from components.nbc105 import reinforcement_design as rd
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as base

    payload = _pinned_legs()
    legs = payload["frames"]
    legs.append(dict(category="BEAM", nodes=[1, 2], physical_depth_m=1.05, object="4"))
    action = SimpleNamespace(frame_g=np.zeros((1, 2, 2, 1)), frame_e=np.full((1, 2, 2, 1), 7000.))
    design = rd.design_braces(payload, action, {0: 0, 1: 1})
    assert all(row["effective_length_m"] == pytest.approx(4.841487375) for row in design)
    assert all(row["use"] == pytest.approx(7000 / 6839.121227) and row["reason"] for row in design)
    assert all(row["slenderness"] == pytest.approx(35.39205) and row["nbc_klr_pass"] for row in design)
    assert rd.brace_factors(payload, None, {0: 0, 1: 1, 2: 2}) == {2: 2.75}
    assert rd.brace_pulls(payload, {0: 0, 1: 1})[3] == pytest.approx(10469.98584 * 3.8 / math.hypot(3., 3.8))
    mock = MagicMock()
    mock.getNodeTags.return_value = [1, 2, 3]
    mock.getEleTags.return_value = [base, base + 1]
    mock.eleType.return_value = "CorotTruss"
    mock.nodeCoord.side_effect = lambda tag: payload["nodes"][str(tag)]
    installed = b.install_buckling_braces(mock, payload, fy=FY)
    assert len(installed) == 2
    assert [v.args[2:4] for v in mock.uniaxialMaterial.call_args_list if v.args[0] == "Steel02"] == [(FY, E)] * 2
    for row, brace in zip(design, installed):
        assert brace["yield_kN"] == pytest.approx(8375.98867)
        assert brace["buckling_kN"] == pytest.approx(6839.121227 * 1.1)
        assert row["buckling_kN"] == pytest.approx(brace["design_compression_kN"])
        assert row["yield_kN"] == pytest.approx(brace["design_tension_kN"])
        assert brace["E_MPa"] == 200000 and brace["G_MPa"] == pytest.approx(200000/2.6)
        assert b.deformation_limits(brace)["yield_mm"] == pytest.approx(1000 * row["length_m"] * 1.25 * FY / E)
        with pytest.raises(ValueError, match="length"):
            b.deformation_limits(brace, 3.44)


@pytest.mark.parametrize("field,wrong", [("E", 210e6), ("G", 80e6), ("Iy", .0006), ("chs_basis", "other")])
def test_workpoint_rejects_stale_properties(field, wrong):
    from components.nbc105 import reinforcement_design as rd

    payload = _pinned_legs()
    payload["frames"][0]["properties"][field] = wrong
    with pytest.raises(ValueError, match="CHS"):
        rd.brace_free_lengths(payload)


def test_workpoint_rejects_stale_length_and_overrides():
    from components.nbc105 import reinforcement_design as rd

    payload = _pinned_legs()
    frame = payload["frames"][0]
    for fy, e in ((335e3, 200e6), (345e3, 210e6)):
        with pytest.raises(ValueError, match="CHS"):
            rd.chs_resistance(frame, payload["nodes"], fy_kPa=fy, e_kPa=e)
    frame["length"] = 3.44
    with pytest.raises(ValueError, match="CHS"):
        rd.brace_free_lengths(payload)


def test_workpoint_report_labels_nominal_forces_separately(tmp_path):
    import json
    import numpy as np
    from components.nbc105 import reinforcement_design as rd
    from components.nonlinear_time_history import report_tables as tables

    model_data = _pinned_legs()
    card = rd.chs_resistance(model_data["frames"][0], model_data["nodes"])
    brace = dict(card, length_m=card["effective_length_m"], yield_kN=card["nominal_tension_kN"],
                 buckling_kN=card["nominal_compression_kN"], source="1", tag=100001)
    path = tmp_path / tables.BRACES
    path.write_text(json.dumps(dict(braces=[brace])), encoding="utf-8")
    run = dict(data=tmp_path, index=dict(storey_of={"100001": 12}),
               braces=dict(B1_N_kN=np.array([-7700., 4000.]), B1_extension_m=np.array([-.01, .005])))
    table = tables._braces(run)
    assert "nominal" in table.note and "Near compression reference" == table.rows[0]["state"]
    assert table.rows[0]["compression_ratio"] == pytest.approx(7700 / 7523.03335)
    assert table.rows[0]["design_compression_kN"] == pytest.approx(6839.121227)
    old = {k: v for k, v in brace.items() if k != "chs_basis"}
    path.write_text(json.dumps(dict(braces=[old])), encoding="utf-8")
    assert tables._braces(run).rows[0]["state"] == "At the buckling load"
    path.write_text(json.dumps(dict(braces=[old, brace])), encoding="utf-8")
    with pytest.raises(ValueError, match="Mixed"):
        tables._braces(run)


def test_workpoint_slenderness_can_fail_at_low_demand_and_cannot_mix():
    from types import SimpleNamespace
    from components.nbc105 import reinforcement_design as rd
    import numpy as np

    payload = _pinned_legs()
    payload["nodes"]["3"][2] = 70.
    for frame in payload["frames"]:
        frame["length"] = math.hypot(3., 22.)
    actions = SimpleNamespace(frame_g=np.zeros((1, 2, 2, 1)), frame_e=np.full((1, 2, 2, 1), 1.))
    rows = rd.design_braces(payload, actions, {0: 0, 1: 1})
    assert all(r["reason"] == "NBC_BRACE_SLENDERNESS" and r["use"] < 1 for r in rows)
    del payload["frames"][0]["properties"]["chs_basis"]
    with pytest.raises(ValueError, match="Mixed"):
        rd.design_braces(payload, actions, {0: 0, 1: 1})


def test_workpoint_design_checks_the_shared_beam_even_on_the_bare_layout():
    from types import SimpleNamespace
    from components.nbc105 import reinforcement_design as rd
    import test_brace_pull as rig

    bare = rig._payload(braces=False)
    payload = _pinned_legs()
    active = {0: 0, 1: 1}
    action = rig._Actions(len(bare["frames"]), {2: rd.brace_pulls(payload, active)[3]})
    action.parts = [SimpleNamespace(payload=payload, place=active)]
    beams = rd.design_beams(bare, action, {i: i for i in range(len(bare["frames"]))})
    middle = next(b for b in beams if b["zone"] == "MIDDLE")
    assert middle["brace_pull_kN"] == pytest.approx(8217.711439)
    assert middle["brace_pull_basis"] == "EXPECTED_TENSION_ZERO_COMPRESSION_SCREEN"
    assert "brace_pull_code_use" not in middle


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
