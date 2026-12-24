"""NBC 105 Annex A reinforcement: section strength, bar choice, wall section forces and the fibre sections of the model."""
import json
import math

import numpy as np
import pytest

from components.nbc105 import case_check, rc_section_design as rc, reinforcement_design, wall_section_actions as cuts
from components.nonlinear_time_history import designed_reinforcement as model

ops = pytest.importorskip("openseespy.opensees")
FCK, FY = 45., 500.


def test_design_rejects_wrong_face_scope_and_incomplete_action_pairs():
    from components.nbc105.reinforcement_design import validate_cuts
    key = ("99", "100001", "COLUMN", "C")
    cuts = [(*key, "0", "I+"), (*key, "4", "J-")]
    assert validate_cuts(cuts, wall=False) is None
    for bad in (cuts[::-1], cuts[:1], cuts * 2, [cuts[0], ("98", *cuts[1][1:])]):
        with pytest.raises(ValueError):
            validate_cuts(bad, wall=False)
    wall = [("X", "PIER", "0", "2", "2", "0.5", "M45", face) for face in ("BOTTOM", "TOP")]
    validate_cuts(wall, wall=True)
    with pytest.raises(ValueError):
        validate_cuts(wall[::-1], wall=True)


def test_large_column_hoop_fit_precedes_flexural_selection():
    cages = rc.column_cages(1250., 56.)
    def hoops(n, db):
        cage = next(c for c in cages if c.count == n and c.diameter == db)
        return rc.select_column_hoops(588., -856., size=1250., edge=56., cover=40., cage=cage,
                                      fck=FCK, fy=FY, clear_mm=3000.)
    assert hoops(16, 36.)["reason"] == "NO_HOOP_CHOICE"
    selected = hoops(36, 25.)
    assert not selected["reason"]
    assert selected["link_mm"] == pytest.approx(243.6)
    assert selected["ash_provided_mm2"] >= selected["ash_needed_mm2"]


def test_beam_and_column_strength_match_hand_calculation():
    face = rc.Face(5, 32., 1)
    curve = rc.beam_curve(600., 800., face, face, 50., FCK, FY)
    d = rc.effective_depth(800., face, 50.)
    # Tension steel at 0.87 fy with the lever arm to the compression steel is a lower bound. d - d' = 668 mm.
    assert rc.moment_capacity(curve, 0.) >= .87 * FY * face.area * (d - 66) * 1e-6 * .98
    assert rc.moment_capacity(curve, 0.) <= .87 * FY * (face.area + 2 * rc.bar_area(16.) * rc.side_bars(600., 800.)[0]) * d * 1e-6
    cage = next(c for c in rc.column_cages(1100., 56.) if c.area >= .01 * 1100 ** 2)
    axial = rc.column_curve(1100., cage, 56., FCK, FY)[0]
    squash = (rc.CONCRETE_FACTOR * FCK * (1100 ** 2 - cage.area) + .79 * FY * cage.area) * 1e-3
    assert axial.max() == pytest.approx(squash, rel=.04)
    assert axial.min() == pytest.approx(-.87 * FY * cage.area * 1e-3, rel=.01)


def test_beam_bars_follow_moment_and_code_limits():
    options = dict(width=600., depth=800., edge=50., fck=FCK, fy=FY, column_face=True)
    light = rc.select_beam_faces(np.zeros(1), np.array([50.]), np.zeros(1), **options)
    heavy = rc.select_beam_faces(np.zeros(2), np.array([1200., -300.]), np.zeros(2), **options)
    d = rc.effective_depth(800., light[0], 50.)
    assert light[0].area >= .24 * math.sqrt(FCK) / FY * 600 * d
    assert heavy[0].area > light[0].area and heavy[1].area >= .5 * heavy[0].area
    assert heavy[2] <= 1 and not heavy[3]
    assert rc.select_beam_faces(np.zeros(1), np.array([9000.]), np.zeros(1), **options)[3]


def _pushed_strength(section, axial, half_depth, about):
    """Peak moment of a fibre section at constant compression, from OpenSees itself."""
    ops.node(1, 0., 0., 0.)
    ops.node(2, 0., 0., 0.)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.fix(2, 0, 1, 1, 1, int(about == 6), int(about == 5))
    ops.element("zeroLengthSection", 1, 1, 2, section)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, -axial, 0., 0., 0., 0., 0.)
    ops.constraints("Plain")
    ops.numberer("Plain")
    ops.system("BandGeneral")
    ops.test("NormUnbalance", 1e-3, 100)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 1.)
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    ops.loadConst("-time", 0.)
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    ops.load(2, *[float(k == about) for k in range(1, 7)])
    ops.integrator("DisplacementControl", 2, about, .0001 / half_depth)
    ops.analysis("Static")
    best = 0.
    for _ in range(250):
        if ops.analyze(1):
            break
        best = max(best, ops.getTime())
    return best


@pytest.fixture
def space():
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    yield
    ops.wipe()


@pytest.mark.parametrize("axial", [2000., 12000.])
def test_designed_column_section_reaches_its_design_strength(space, axial):
    cage = next(c for c in rc.column_cages(1100., 56.) if c.area >= .01 * 1100 ** 2)
    built = model.DesignedModel(ops, dict(steel_fy_MPa=FY))
    bars = model.column_bars(1100., cage.per_side, cage.diameter, 56.)
    assert len(bars) == cage.count
    tag = built.section("COLUMN", 1100., 1100., FCK, bars, 40., 16., 100., cage.diameter, 5, 5)
    design = float(rc.moment_capacity(rc.column_curve(1100., cage, 56., FCK, FY), axial))
    assert 1. <= _pushed_strength(tag, axial, .55, 5) / design <= 1.9


def test_reported_bar_law_yields_at_the_design_strength(space):
    """The report of a run replays the bar stress from this law, so it must be the law of the model."""
    from components.nonlinear_time_history.material_states import replay

    law = model.DesignedModel(ops, dict(steel_fy_MPa=FY)).bar_law()
    elastic, yielded = replay([.5 * FY / 2e5, .01], *law)
    assert elastic == pytest.approx(.5 * FY * 1e3, rel=.02) and .95 * FY * 1e3 < yielded < 1.15 * FY * 1e3


def test_top_bars_of_the_model_resist_hogging(space):
    """More steel on top must give more strength for tension at the top, and the layout must hold every bar."""
    top, bottom, side = (5, 32., 1), (3, 20., 1), rc.side_bars(600., 800.)
    bars = model.beam_bars(600., 800., top, bottom, side, 50.)
    assert len(bars) == 5 + 3 + 2 * side[0]
    assert sum(a for _, z, a in bars if z > 300) == pytest.approx(rc.Face(*top).area)
    assert sum(a for _, z, a in bars if z < -300) == pytest.approx(rc.Face(*bottom).area)


def test_wall_section_forces_match_the_applied_loads(space, monkeypatch):
    """A 2 m wall, two shells wide and two high, with loads on its top edge."""
    nodes, shells = {}, []
    for k in range(3):
        for i in range(3):
            tag = 3 * k + i + 1
            nodes[str(tag)] = [6. + i, 6., 1.5 * k]
            ops.node(tag, *nodes[str(tag)])
    ops.fixZ(0., 1, 1, 1, 1, 1, 1)
    ops.section("ElasticMembranePlateSection", 1, 3e7, .2, .6, 0.)
    for k in range(2):
        for i in range(2):
            a = 3 * k + i + 1
            ops.element("ShellMITC4", 101 + len(shells), a, a + 1, a + 4, a + 3, 1)
            shells.append(dict(object="W", category="SHEAR WALL", nodes=[a, a + 1, a + 4, a + 3],
                               properties=dict(thickness=.6, material="M45")))
    from components.nonlinear_time_history import wall_boundary_mapping

    monkeypatch.setattr(wall_boundary_mapping, "node_derived_pier_layout", lambda *_: dict(openings=[], piers=[dict(
        id="X6_Z0-3_X6-8", start_xy_m=[6., 6.], end_xy_m=[8., 6.], source_shell_indices=[0, 1, 2, 3])]))
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(7, 100., 0., -500., 0., 0., 0.)
    ops.load(9, 50., 30., -200., 0., 0., 0.)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    sections = cuts.WallSections(ops, dict(nodes=nodes, shells=shells), "x", {"AREA:W": [101, 102, 103, 104]})
    values = sections.sample(ops)
    low, high = values[0][:6], values[1][:6]
    ops.reactions()
    base = np.sum([ops.nodeReaction(n) for n in (1, 2, 3)], axis=0)
    assert low[0] == pytest.approx(-700.) and base[2] == pytest.approx(700.)
    for at, arm in ((low, 3.), (high, 1.5)):
        assert abs(at[1]) == pytest.approx(150.) and abs(at[2]) == pytest.approx(30.)
        # Positive M compresses the +X end. The push does that; the 300 kN heavier load at the -X end works against it.
        assert at[4] == pytest.approx(150 * arm - 300)
        assert abs(at[5]) == pytest.approx(30 * arm)
    assert values[0][6] == pytest.approx(values[1][0])


def test_a_design_of_another_model_is_refused(tmp_path):
    path = tmp_path / reinforcement_design.DESIGN
    path.write_text('{"model_sha256": "a", "summary": {}}')
    assert model.load_design(path, "a")
    with pytest.raises(ValueError, match="another model"):
        model.load_design(path, "b")


def _moments(layers, monkeypatch):
    """Moment of a designed column section under 30 % axial load, at rising curvature."""
    monkeypatch.setattr(model, "COVER_LAYERS", layers)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    built = model.DesignedModel(ops, dict(steel_fy_MPa=FY, beams=[], columns=[], cover_mm=dict(BEAM=40., COLUMN=40.)))
    tag = built.section("COLUMN", 1100., 1100., FCK, model.column_bars(1100., 8, 25., 56.), 40., 12., 100., 25., 4, 4)
    assert (built.rows[-1]["cover_layers"], built.rows[-1]["core_fibres"]) == (layers, 256)
    ops.node(1, 0, 0, 0)
    ops.node(2, 0, 0, 0)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 0, 1, 1, 1, 1, 0)
    ops.element("zeroLengthSection", 1, 1, 2, tag)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, -.3 * 36e3 * 1.1 ** 2, 0, 0, 0, 0, 0)
    ops.constraints("Plain")
    ops.numberer("Plain")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-9, 50)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.)
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(1) == 0
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    ops.load(2, 0, 0, 0, 0, 0, 1.)
    out = []
    ops.integrator("DisplacementControl", 2, 6, 2e-4)
    for _ in range(60):
        assert ops.analyze(1) == 0
        out.append(ops.getLoadFactor(2))
    ops.wipe()
    return np.array(out)


def _beam_moments(fibres, monkeypatch):
    """Vertical bending moment of a designed 600 x 800 mm beam over one curvature cycle."""
    monkeypatch.setattr(model, "BEAM_FIBRES", fibres)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    built = model.DesignedModel(ops, dict(steel_fy_MPa=FY, beams=[], columns=[], cover_mm=dict(BEAM=40., COLUMN=40.)))
    bars = model.beam_bars(600., 800., (5, 25., 1), (4, 20., 1), (2, 16.), 52.)
    tag = built.section("BEAM", 600., 800., FCK, bars, 40., 12., 100., 20., 4, 4)
    assert built.rows[-1]["core_fibres"] == fibres[0] * fibres[1]
    ops.node(1, 0, 0, 0)
    ops.node(2, 0, 0, 0)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 0, 1, 1, 1, 0, 1)
    ops.element("zeroLengthSection", 1, 1, 2, tag)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 0, 0, 0, 0, 1., 0)
    ops.constraints("Plain")
    ops.numberer("Plain")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-9, 50)
    ops.algorithm("Newton")
    out = []
    for step, count in ((2e-4, 60), (-2e-4, 120), (2e-4, 60)):
        ops.integrator("DisplacementControl", 2, 5, step)
        ops.analysis("Static", "-noWarnings")
        for _ in range(count):
            assert ops.analyze(1) == 0
            out.append(ops.getLoadFactor(1))
    ops.wipe()
    return np.array(out)


def test_two_cover_layers_give_the_moments_of_eight(monkeypatch):
    chosen = model.COVER_LAYERS
    few, many = _moments(chosen, monkeypatch), _moments(8, monkeypatch)
    assert chosen < 8 and many.max() > 1000
    assert np.abs(few - many).max() < .02 * many.max()


def test_beam_grid_bends_vertically_like_a_full_grid(monkeypatch):
    chosen = model.BEAM_FIBRES
    few, many = _beam_moments(chosen, monkeypatch), _beam_moments((16, 48, 4), monkeypatch)
    assert chosen[0] * chosen[1] < 60 and np.abs(many).max() > 300
    assert np.abs(few - many).max() < .01 * np.abs(many).max()


def test_model_must_receive_steel_for_every_member():
    built = model.DesignedModel(None, dict(steel_fy_MPa=FY, beams=[], columns=[], cover_mm=dict(BEAM=40., COLUMN=40.)))
    with pytest.raises(ValueError, match="0 of 1"):
        built.frames(dict(frames=[dict(category="BEAM"), dict(category="BRACE")]))


def test_layouts_are_set_side_by_side(tmp_path):
    row = dict(group="Design", item="walls", clause="A 5", value="0 of 2", limit="0", result="PASS", note="")
    path = case_check.compare(dict(M0=[row], M1=[dict(row, value="1 of 2", result="FAIL")]), tmp_path / "all.csv")
    assert path.read_text(encoding="utf-8-sig").splitlines() == ["group,item,clause,source,M0,M1", "Design,walls,A 5,,0 of 2 PASS,1 of 2 FAIL"]


def test_check_table_lists_missing_runs_and_never_passes_them(tmp_path):
    rows = case_check.static_rows(tmp_path, "x") + case_check.design_rows(tmp_path, "x") + case_check.history_rows(tmp_path, "x")
    assert {r["result"] for r in rows} == {case_check.NOT_RUN, case_check.FAIL}
    assert [r["item"] for r in rows if r["result"] == case_check.FAIL] == ["Earthquake pairs with a full nonlinear run"]


@pytest.mark.parametrize("length", [2000., 4000., 6000.])
def test_ends_without_a_required_zone_get_code_hoops_and_confined_concrete(space, monkeypatch, length):
    """Same web bars, more strain capacity. The web panel and the bar ratio must stay as designed."""
    from components.nonlinear_time_history import wall_boundary_mapping

    zone = .2 * length
    row = dict(pier="P", fck_MPa=FCK, horizontal_ratio=.004, web_ratio=.005, end_ratio=0., end_bars=None, end_hoops=None, web_bars=[16., 150.],
               thickness_mm=600., end_zone_mm=zone)
    monkeypatch.setattr(wall_boundary_mapping, "node_derived_pier_layout", lambda *a: dict(piers=[dict(id="P", source_shell_indices=[0])]))
    hoops = reinforcement_design.end_zone_hoops(zone, 600., 16., FCK)
    assert hoops["ash_provided_mm2"] >= hoops["ash_needed_mm2"] and hoops["spacing_mm"] <= min(zone / 4, 8 * 16., 100.)
    design = dict(steel_fy_MPa=FY, walls=[row])
    plain = model.DesignedModel(ops, design)
    web, end = plain.walls({}, "x")[0]
    assert web == end and plain.added_ends == 0
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    built = model.DesignedModel(ops, design, confine_all_ends=True)
    web, end = built.walls({}, "x")[0]
    rows = {r["panel_tag"]: r for r in built.rows}
    assert web != end and built.added_ends == 1
    assert rows[web]["vertical_ratio"] == rows[end]["vertical_ratio"] == .005
    assert rows[end]["fcc_MPa"] > .8 * FCK and rows[end]["eps_cu"] > .0035
    assert rows[web]["eps_cr"] == rows[end]["eps_cr"] == pytest.approx(1e-4, rel=.3) and rows[web]["eps_c0"] == pytest.approx(.002, rel=.1)
    assert rows[web]["eps_cover_lost"] == .006
    assert rows[end]["eps_cc"] > rows[web]["eps_c0"]


def test_edge_panels_of_the_walls_are_saved_with_the_steel(tmp_path):
    (tmp_path / model.REPORT).write_text(json.dumps(dict(layouts=[])), encoding="utf-8")
    model.save_wall_edges(tmp_path, {7: [330000, 330001]})
    assert json.loads((tmp_path / model.REPORT).read_text(encoding="utf-8")) == dict(layouts=[], wall_edge_panels_by_shell={"7": [330000, 330001]})


def _core_actions(kind, thickness, shear, axial=-500.):
    """One pier or coupling beam with gravity and one earthquake pair."""
    from components.nbc105.reinforcement_design import Actions

    beam = kind == "COUPLING_BEAM"
    actions = Actions.__new__(Actions)
    actions.names, actions.signed = ["ULS_GRAVITY", "MRSM_ULS_E_X_PM"], [True, False]
    actions.walls = [dict(kind=kind, member="X6_Z0-2.3_X6-8", length_m="2", thickness_m=str(thickness), material="M45",
                          z_low_m="2.3" if beam else "0", z_high_m="3.8" if beam else "2.3")]
    actions.wall_g, actions.wall_e = np.zeros((2, 1, 2, 6)), np.zeros((2, 1, 2, 6))
    actions.wall_g[..., 0], actions.wall_e[1, ..., 1] = axial, shear
    return actions


def test_nbc_decides_the_coupling_beam_and_is_16700_is_a_side_reference():
    """Annex A 5.5 asks for diagonal steel and sets no maximum shear stress."""
    from components.nbc105.reinforcement_design import design_coupling_beams

    row = design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 2600.))[0]
    assert row["is_shear_use"] > 1.7 and row["diagonals_required"]
    assert row["reason"] == "" and row["reference_flags"] == "IS_16700_8_5_8_SHEAR"
    assert row["use"] == pytest.approx(row["diagonal_needed_mm2"] / row["diagonal_provided_mm2"]) and row["use"] <= 1
    high = design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 3300.))[0]
    assert high["reason"] == ""
    assert high["reference_flags"] == "IS_16700_8_5_8_SHEAR;SHEAR_STRESS_ABOVE_WALL_LIMIT"


@pytest.mark.parametrize("thickness, shear, reason", [
    (.5, 2600., ""), (.6, 2600., "WALL_LENGTH_TO_THICKNESS_LT_4"), (.5, 3500., "SECTION_TOO_SMALL_FOR_SHEAR")])
def test_nbc_decides_the_pier_and_is_16700_is_a_side_reference(thickness, shear, reason):
    """Annex A 5.1(3) and 5.2(3): length at least four thicknesses, stress up to 0.62 sqrt(fck)."""
    from components.nbc105.reinforcement_design import design_walls

    row = design_walls(_core_actions("PIER", thickness, shear, axial=500.))[0]
    assert row["is_shear_use"] > 1 and row["reference_flags"] == "IS_16700_8_5_8_SHEAR"
    assert row["reason"] == reason
    assert (row["use"] > 1) == (reason == "SECTION_TOO_SMALL_FOR_SHEAR")


def test_the_design_message_counts_nbc_failures_only(tmp_path, capsys):
    """A design saved before the rule keeps the IS flag in its reason."""
    path = tmp_path / reinforcement_design.DESIGN
    saved = dict(model_sha256="a", walls=[dict(reason="IS_16700_8_5_8_SHEAR"), dict(reason="WALL_LENGTH_TO_THICKNESS_LT_4;IS_16700_8_5_8_SHEAR")],
                 coupling_beams=[dict(reason="SHEAR_STRESS_ABOVE_WALL_LIMIT")],
                 summary=dict(walls=dict(not_satisfied=2), coupling_beams=dict(not_satisfied=1), beams=dict(not_satisfied=3)))
    path.write_text(json.dumps(saved))
    model.load_design(path, "a")
    assert json.loads(capsys.readouterr().out.split("rule:")[1]) == {"walls": 1, "beams": 3}


def test_one_direction_is_accepted_and_the_nbc_rule_for_both_is_named(tmp_path):
    """NBC 105:2025 9.3.2.3(c) asks for two analyses of each pair. The project checks one, because each run is long."""
    def finished(event, turn, full=True, **screens):
        folder = tmp_path / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / f"{event}_{turn}"
        folder.mkdir(parents=True, exist_ok=True)
        case = dict(completion_gate=dict(full_record_completed=full), max_floor_edge_drift_X=.006, max_floor_edge_drift_Y=.007, energy_balance_status="PASS")
        (folder / "Completed.json").write_text(json.dumps(dict(
            status="NONLINEAR_RC_PROCESS_FINISHED", level="NONLINEAR_RC", event=event, orientation=turn, limit_state="ULS", model_sha256="a",
            summary=dict(cases=[case]), wall_checks=dict(piers=225, beams=100, highest_pier_stress_ratio=2.13, beam_screens={}, pier_screens=screens))))
        return {r["item"]: r for r in case_check.history_rows(tmp_path, "a")}

    number, both = "Earthquake pairs with a full nonlinear run", "Pairs run in both directions (XY and YX)"
    rows = finished("Kobe", "XY", full=False)
    assert (rows[number]["value"], rows[number]["result"], rows[both]["result"]) == ("0", "FAIL", "NOT RUN")
    rows = finished("Kobe", "XY", STRESS_ABOVE_LIMIT=82, MORE_HORIZONTAL_STEEL=121, WITHIN_SCREEN=22)
    assert (rows[number]["value"], rows[number]["result"]) == ("1", "FAIL")
    assert (rows[both]["value"], rows[both]["result"], rows[both]["clause"]) == ("0 of 1", "REVIEW", "9.3.2.3(c)")
    assert "project check" in rows[both]["note"] and "Kobe XY" in rows[number]["note"]
    wall = rows["Kobe XY, wall shear"]
    assert wall["result"] == "FAIL" and wall["value"] == "82 of 225 piers above the stress limit, 121 need more horizontal steel"
    assert "Kobe XY, wall shear through the openings" not in rows           # this run saved no plane check
    finished("Northridge", "XY")
    rows = finished("Loma Prieta", "XY")
    assert (rows[number]["value"], rows[number]["result"], rows[both]["result"]) == ("3", "PASS", "REVIEW")
    for event in ("Kobe", "Northridge", "Loma Prieta"):
        rows = finished(event, "YX")
    assert (rows[both]["value"], rows[both]["result"]) == ("3 of 3", "PASS")


def test_horizontal_wall_steel_covers_the_shear_of_a_strong_wall():
    """The bars follow three times the analysis shear, up to the NBC stress limit. The NBC checks keep the analysis shear."""
    from components.nbc105.reinforcement_design import WALL_SHEAR_FACTOR, design_walls

    assert WALL_SHEAR_FACTOR == 3.
    plain, strong = (design_walls(_core_actions("PIER", .5, 700., axial=500.), shear_factor=f)[0] for f in (1., 3.))
    assert strong["horizontal_steel_shear_kN"] == pytest.approx(3 * plain["horizontal_steel_shear_kN"]) == pytest.approx(3 * strong["V_kN"])
    assert strong["horizontal_ratio"] > plain["horizontal_ratio"]
    assert (strong["shear_use"], strong["use"], strong["reason"]) == (plain["shear_use"], plain["use"], plain["reason"])
    # 3 x 2,000 kN is above the limit of this section, so the bars stop at the limit: 4.16 MPa x 0.8 x 0.5 m x 2 m.
    capped = design_walls(_core_actions("PIER", .5, 2000., axial=500.))[0]
    assert capped["horizontal_steel_shear_kN"] == pytest.approx(3327, rel=2e-3) and capped["reason"] == plain["reason"]


@pytest.mark.parametrize("thickness,length", [(500, 2000), (1000, 4000), (800, 6000), (1200, 6000)])
def test_bars_exist_up_to_the_nbc_wall_shear_limit(thickness, length):
    from components.nbc105 import rc_section_design as rc
    from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design

    given = dict(thickness_mm=thickness, wall_length_mm=length, fck_mpa=45., fy_mpa=500., vertical_ratio=.0025, horizontal_spacing_mm=100.,
                 rectangular=True)
    limit = rc_wall_shear_design(factored_shear_kn=1000., **given)
    most = 999. * limit["maximum_shear_strength_mpa"] / limit["shear_stress_mpa"]
    needed = rc_wall_shear_design(factored_shear_kn=most, **given)["required_horizontal_mm2"] / 100
    diameter, spacing = rc.horizontal_bars(needed, thickness, length)
    assert 2 * rc.bar_area(diameter) / spacing >= needed


def test_the_code_check_grades_whole_walls_through_their_openings(tmp_path):
    """NBC 105:2025 Annex A 5.6(1), p. 79."""
    folder = tmp_path / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / "Kobe_XY"
    folder.mkdir(parents=True)
    case = dict(completion_gate=dict(full_record_completed=True), max_floor_edge_drift_X=.006, max_floor_edge_drift_Y=.007, energy_balance_status="PASS")

    def row(over):
        walls = dict(piers=225, beams=100, highest_pier_stress_ratio=2.14, beam_screens={}, pier_screens=dict(STRESS_ABOVE_LIMIT=56), planes=125,
                     plane_screens=dict(STRESS_ABOVE_LIMIT=over) if over else {}, highest_plane_stress_ratio=1.19 if over else .97)
        (folder / "Completed.json").write_text(json.dumps(dict(
            status="NONLINEAR_RC_PROCESS_FINISHED", level="NONLINEAR_RC", event="Kobe", orientation="XY", limit_state="ULS", model_sha256="a",
            summary=dict(cases=[case]), wall_checks=walls)))
        return next(r for r in case_check.history_rows(tmp_path, "a") if r["item"] == "Kobe XY, wall shear through the openings")

    assert (row(12)["result"], row(12)["value"], row(12)["clause"]) == ("FAIL", "12 of 125 walls above the stress limit", "A 5.6(1)")
    assert "1.19" in row(12)["note"] and row(0)["result"] == "PASS"
