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


def test_members_beside_braces_follow_the_brace_strength_up_to_2_75():
    """NBC 105:2025 Annex B 6.2, p. 94: P and M only, ULS earthquake cases only, every segment of the member."""
    nodes = {"1": [0, 0, 0], "2": [3, 0, 0], "3": [6, 0, 0], "4": [3, 0, 3.8], "5": [9, 0, 0]}
    tube = dict(A=.01)                                                              # 345 MPa x 0.01 m2 = 3,450 kN at yield
    frames = [dict(category="BEAM", object="A", nodes=[1, 2]), dict(category="BEAM", object="A", nodes=[2, 3]),
              dict(category="BRACE", object="B", nodes=[1, 4], properties=tube), dict(category="BEAM", object="C", nodes=[3, 5])]
    payload = dict(nodes=nodes, frames=frames)
    actions = object.__new__(reinforcement_design.Actions)
    actions.names, actions.signed = ["ULS_GRAVITY", "ESM_ULS_E_X_PM", "ESM_SLS_E_X_PM"], [True, True, True]
    actions.frame_g = np.full((3, 4, 2, 6), 10.)
    actions.frame_e = np.full((3, 4, 2, 6), 4.)
    actions.frame_e[0] = 0
    place = {i: i for i in range(4)}
    assert reinforcement_design.beside_braces(payload, place) == {0, 1}
    for force, factor in ((1000., 2.75), (1725., 2.75), (2300., 1.375 * 1.5), (3450., 1.375), (5000., 1.375)):
        actions.frame_e[1, 2, :, 0] = force
        actions.frame_e[2, 2, :, 0] = 9000.                                         # an SLS force never sets the factor
        actions.adjacent = reinforcement_design.brace_factors(payload, actions, place)
        assert actions.adjacent == {0: pytest.approx(factor), 1: pytest.approx(factor)}
        beside, cases = actions.bending_sets(0, [0, 4, 3])
        assert beside[:, 0].max() == pytest.approx(10 + factor * 4) and beside[:, 1].max() == pytest.approx(10 + factor * 4)
        assert beside[:, 2].max() == pytest.approx(14)                              # torque keeps the ordinary factor
        assert set(cases[beside[:, 0] > 14.001]) == {1}                             # never gravity or SLS
    full, _ = actions.bending_sets(0, [0, 4, 3], factor=reinforcement_design.BRACE_NEIGHBOUR)
    assert full[:, 0].max() == pytest.approx(10 + 2.75 * 4)                         # the uncapped rule stays available for review
    plain, _ = actions.bending_sets(3, [0, 4, 3])
    assert plain.max() == pytest.approx(14)


def test_paired_column_bars_only_add_steel_beyond_one_layer():
    """Pairs in contact, NBC 105:2025 Annex A 4.2.2 ratio limits and one equivalent bar for the spacing."""
    for size in (1100., 1250., 1400.):
        cages = rc.column_cages(size, 56.)
        single = [c for c in cages if c.bundle == 1]
        pairs = [c for c in cages if c.bundle == 2]
        assert pairs and min(c.area for c in pairs) > max(c.area for c in single)
        assert max(c.area for c in cages) <= .04 * size ** 2 + 1e-6
        for c in pairs:
            assert c.count == 2 * (4 * c.per_side - 4) + 4 * c.corner and c.area == pytest.approx(c.count * rc.bar_area(c.diameter))
            pitch = (size - 2 * 56. - math.sqrt(2) * c.diameter) / (c.per_side - 1)
            assert pitch - math.sqrt(2) * c.diameter >= max(math.sqrt(2) * c.diameter, 40.)      # IS 456 26.3.2(a) with the equal-area bar
        assert max(c.area for c in cages) >= .037 * size ** 2
    big = rc.column_cages(1400., 56.)[-1]
    pull = -.87 * 500 * big.area / 1e3
    use = lambda axial: float(rc.column_use(big, [axial], [0.], [0.], size=1400., edge=56., fck=45., fy=500., height_mm=3800.)[0])
    assert use(.95 * pull) <= 1 < use(1.02 * pull)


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


@pytest.mark.parametrize("kind", ["shells", "beam elements"])
def test_coupling_beam_forces_are_the_same_with_shells_and_with_beam_elements(space, monkeypatch, kind):
    """A 2.0 x 1.5 m coupling beam held at its left face. The loads on its right face give both end sections by statics."""
    from components.model.lintel_beam_hinge import ELEMENT_TAG_BASE
    from components.nonlinear_time_history import wall_boundary_mapping

    nodes = {str(3 * k + i + 1): [8. + i, 6., 2.3 + 1.5 * k] for k in range(2) for i in range(3)}
    shells = [dict(object="H", category="SHEAR WALL", nodes=[a, a + 1, a + 4, a + 3], properties=dict(thickness=.6, material="M45")) for a in (1, 2)]
    monkeypatch.setattr(wall_boundary_mapping, "node_derived_pier_layout", lambda *_: dict(
        piers=[], openings=[dict(id="X6_Z0-2.3_gap8-10", header_shell_indices=[0, 1])]))
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    if kind == "shells":
        for tag, xyz in nodes.items():
            ops.node(int(tag), *xyz)
        ops.fixX(8., 1, 1, 1, 1, 1, 1)
        ops.section("ElasticMembranePlateSection", 1, 3e7, .2, .6, 0.)
        for tag, shell in enumerate(shells, 101):
            ops.element("ShellMITC4", tag, *shell["nodes"], 1)
        for tag, push in ((3, 25.), (6, 75.)):
            ops.load(tag, push, 15., -200., 0., 0., 0.)
        tags = [101, 102]
    else:
        for tag, x in enumerate((8., 9., 9., 10.), 11):
            ops.node(tag, x, 6., 3.05)
        ops.fix(11, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("Linear", 1, 0., 0., 1.)
        ops.uniaxialMaterial("Elastic", 1, 1e8)
        beams = [ELEMENT_TAG_BASE + 1, ELEMENT_TAG_BASE + 2, ELEMENT_TAG_BASE + 3]
        for tag, pair in zip(beams, ((11, 12), (13, 14))):
            ops.element("ElasticTimoshenkoBeam", tag, *pair, 3e7, 1.25e7, .9, .01, .016, .027, .75, .86, 1)
        ops.element("zeroLength", beams[2], 12, 13, "-mat", *[1] * 6, "-dir", 3, 1, 2, 4, 5, 6)
        ops.load(14, 100., 30., -400., 0., (75. - 25.) * .75, 0.)
        tags = beams
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    sections = cuts.WallSections(ops, dict(nodes=nodes, shells=shells), "x", {"AREA:H": tags})
    (left, right), = sections.sample(ops).reshape(1, 2, 6)
    for at, arm in ((left, 2.), (right, 0.)):
        assert at[:3] == pytest.approx([100., 400., -30.], abs=1e-3)
        assert at[4] == pytest.approx(-400. * arm - 37.5, abs=1e-3) and abs(at[5]) == pytest.approx(30. * arm, abs=1e-3)


def test_design_refuses_combinations_whose_coupling_beams_were_shells(tmp_path):
    """The size study models the coupling beams with beam elements. Force tables of the earlier shells must not be mixed in."""
    from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
    from components.nbc105.linear_foundation_combinations import WALL_ACTIONS

    def save(name, **receipt):
        stage = "05_MRSM" if name.startswith("MRSM") else "03_ESM"
        folder = tmp_path / stage / "RUNS/LINEAR_FOUNDATION_ULS" / name / "20261225" / "02_RESULTS"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / WALL_ACTIONS).touch()
        (folder / f"{name}.json").write_text(json.dumps(dict(model_sha256="a")))
        (folder / FOUNDATION_RECEIPT).write_text(json.dumps(dict(model_sha256="a", **receipt)))

    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps(dict(core_trial=dict(beam_shell_objects=["1"]))))
    save("ULS_GRAVITY", coupling_beam_basis="TBI")
    save("MRSM_ULS_E_X")
    with pytest.raises(ValueError, match="1 saved combinations have shell coupling beams"):
        reinforcement_design.combination_folders(tmp_path, "a")
    save("MRSM_ULS_E_X", coupling_beam_basis="TBI")
    assert sorted(reinforcement_design.combination_folders(tmp_path, "a")) == ["MRSM_ULS_E_X", "ULS_GRAVITY"]
    # The same model with a wall plate: tables from before the plate took its space from the concrete are refused as well.
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps(dict(core_trial=dict(beam_shell_objects=["1"], wall_plate_mm=36.))))
    save("ULS_GRAVITY", coupling_beam_basis="TBI", wall_concrete="BESIDE_PLATE")
    with pytest.raises(ValueError, match="1 saved combinations count concrete where the wall plates are"):
        reinforcement_design.combination_folders(tmp_path, "a")
    save("MRSM_ULS_E_X", coupling_beam_basis="TBI", wall_concrete="BESIDE_PLATE")
    assert len(reinforcement_design.combination_folders(tmp_path, "a")) == 2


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
    def part(kind, name, low, high):
        return dict(kind=kind, member=name, length_m="2", thickness_m=str(thickness), material="M45", z_low_m=low, z_high_m=high)
    actions.walls = [part("PIER", "X6_Z0-2.3_X6-8", "0", "2.3")] if not beam else [
        part(kind, "X6_Z2.3_gap8-10", "2.3", "3.8"), part("PIER", "X6_Z0-2.3_X6-8", "0", "2.3"), part("PIER", "X6_Z0-2.3_X10-12", "0", "2.3")]
    actions.wall_g, actions.wall_e = np.zeros((2, len(actions.walls), 2, 6)), np.zeros((2, len(actions.walls), 2, 6))
    actions.wall_g[..., 0], actions.wall_e[1, ..., 1] = axial, shear
    return actions


def test_nbc_decides_the_coupling_beam_and_is_16700_is_a_side_reference():
    """Annex A 5.5 asks for diagonal steel and sets no maximum shear stress."""
    from components.nbc105.reinforcement_design import design_coupling_beams

    row = design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 2600.))[0]
    assert row["is_shear_use"] > 1.7 and row["diagonals_required"]
    assert row["reason"] == "" and row["reference_flags"] == "IS_16700_8_5_8_SHEAR"
    # Only the part above the door: its own span and depth, never the length of the wall.
    assert (row["wall_line"], row["opening_m"], row["span_m"], row["depth_m"], row["width_matches_wall"]) == ("X6", [8., 10.], 2., 1.5, True)
    assert "wall_length_mm" not in row and "wall_length_over_thickness" not in row
    assert row["use"] == pytest.approx(row["diagonal_needed_mm2"] / row["diagonal_provided_mm2"]) and row["use"] <= 1
    high = design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 3300.))[0]
    assert high["reason"] == ""
    assert high["reference_flags"] == "IS_16700_8_5_8_SHEAR;SHEAR_STRESS_ABOVE_WALL_LIMIT"


def test_the_diagonals_of_a_coupling_beam_also_carry_the_axial_force():
    """Annex A 5.5(2): shear, bending and axial compression are resisted by the diagonal bars alone."""
    from components.nbc105.reinforcement_design import design_coupling_beams

    plain, pushed = _core_actions("COUPLING_BEAM", .6, 2600., axial=0.), _core_actions("COUPLING_BEAM", .6, 2600., axial=-200.)
    pushed.wall_e[1, ..., 0] = 2000.
    alone, both = design_coupling_beams(plain)[0], design_coupling_beams(pushed)[0]
    angle = math.radians(both["diagonal_angle_deg"])
    assert both["N_kN"] == 2200. and both["design_shear_kN"] == 2600.
    assert both["diagonal_needed_mm2"] == pytest.approx((2600e3 / math.sin(angle) + 2200e3 / math.cos(angle)) / (1.74 * 500))
    assert both["diagonal_provided_mm2"] > 1.3 * alone["diagonal_provided_mm2"]
    assert 0 < both["use"] <= 1 and both["reason"] == ""
    # The hinge of the nonlinear model gets the shear strength of the bars at their own angle.
    assert both["design_strength_kN"] == pytest.approx(1.74 * both["diagonal_provided_mm2"] * 500 * math.sin(angle) / 1e3)


def test_shear_and_axial_force_of_the_diagonals_come_from_the_same_combination():
    """The largest shear and the largest axial force of different combinations never act together."""
    from components.nbc105.combination_checks import _coupling_beams
    from components.nbc105.reinforcement_design import design_coupling_beams

    actions = _core_actions("COUPLING_BEAM", .6, 2600., axial=0.)
    alone = design_coupling_beams(actions)[0]
    actions.wall_e[0, ..., 0], actions.wall_e[0, ..., 1] = 2200., 300.
    row = design_coupling_beams(actions)[0]
    angle = math.radians(row["diagonal_angle_deg"])
    assert row["diagonal_bars"] == alone["diagonal_bars"]
    assert row["diagonal_needed_mm2"] == pytest.approx(2600e3 / math.sin(angle) / (1.74 * 500))
    assert (row["diagonal_case"], row["diagonal_V_kN"], row["diagonal_N_kN"]) == ("MRSM_ULS_E_X_PM", 2600., 0.)
    # The largest value of each force stays in the row, and the check of every combination agrees with the design.
    assert (row["N_kN"], row["design_shear_kN"]) == (2200., 2600.)
    place = next(_coupling_beams({}, [row], actions, {}))
    assert np.max(place) == pytest.approx(row["use"])


def test_each_end_of_a_coupling_beam_is_checked_with_its_own_forces():
    from components.nbc105.combination_checks import _coupling_beams
    from components.nbc105.reinforcement_design import design_coupling_beams

    actions = _core_actions("COUPLING_BEAM", .6, 0., axial=0.)
    actions.wall_e[1, 0, :, 1], actions.wall_e[1, 0, :, 0] = (2600., 300.), (0., 2200.)
    row = design_coupling_beams(actions)[0]
    assert (row["diagonal_V_kN"], row["diagonal_N_kN"]) == (2600., 0.)
    assert np.max(next(_coupling_beams({}, [row], actions, {}))) == pytest.approx(row["use"])


def test_the_diagonal_groups_fit_between_the_wall_bars_and_reach_their_anchorage():
    from components.nbc105.reinforcement_design import design_coupling_beams

    actions = _core_actions("COUPLING_BEAM", .6, 3200.)
    actions.wall_e[1, ..., 0] = 2300.
    row = design_coupling_beams(actions)[0]
    (count, db), (wide, deep), angle = row["diagonal_bars"], row["diagonal_cage_mm"], math.radians(row["diagonal_angle_deg"])
    assert 2 * wide + max(25, db) + 2 * row["wall_bar_face_mm"] <= 600
    assert 2000 * math.tan(angle) + deep / math.cos(angle) + 80 <= 1500 + 1e-6
    assert row["anchorage_mm"] + 56 + db / 2 <= min(row["seat_lengths_mm"]) == 2000
    assert count % row["diagonal_columns"] == 0 and row["diagonal_hoops_mm"][1] <= 100
    # Thicker bars in the wall beside the beam leave less room, so the cage gets narrower.
    pier = dict(pier="X6_Z0-2.3_X6-8", horizontal_bars=(32., 100.), web_bars=(32., 200.), end_bars=[12, 32.])
    tight = design_coupling_beams(actions, [pier])[0]
    assert tight["wall_bar_face_mm"] == 40 + 32 + 32 and tight["reason"] == ""
    assert 2 * tight["diagonal_cage_mm"][0] + max(25, tight["diagonal_bars"][1]) + 2 * 104 <= 600


def test_the_diagonal_groups_stay_beside_the_steel_plate_of_the_walls():
    """The diagonals run on into the piers, where the plate takes the middle of the wall. Each cage keeps clear of it."""
    from components.nbc105.reinforcement_design import design_coupling_beams

    actions = _core_actions("COUPLING_BEAM", .6, 3200.)
    actions.wall_e[1, ..., 0] = 2300.
    bare = dict(pier="X6_Z0-2.3_X6-8", horizontal_bars=(20., 100.), web_bars=(20., 100.), end_bars=[12, 32.])
    before, row = (design_coupling_beams(actions, [pier])[0] for pier in (bare, dict(bare, plate_mm=25.)))
    beside = lambda r: (600 - 25) / 2 - r["wall_bar_face_mm"] - r["diagonal_cage_mm"][0] - max(25, r["diagonal_bars"][1])
    assert before["wall_plate_mm"] == 0 and beside(before) < 0                        # this cage would run into the plate
    assert row["wall_plate_mm"] == 25 and row["reason"] == "" and row["use"] <= 1 and beside(row) >= 0


def test_a_member_without_a_bar_choice_can_be_saved(tmp_path):
    """The first redesign with the axial force stopped here, because a table does not take an infinite use."""
    from components.inputs.output_contract import write_table

    row = reinforcement_design.design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 12000.))[0]
    rows = reinforcement_design.table_rows([row, dict(reason="COLUMN_WEAK;NO_HOOP_CHOICE", hoops_use=math.inf, use=math.inf)])
    assert rows[0]["use"] == "UNAVAILABLE_NO_DIAGONAL_BAR_CHOICE"
    assert rows[1]["use"] == rows[1]["hoops_use"] == "UNAVAILABLE_NO_HOOP_CHOICE"
    write_table(tmp_path / "Coupling_Beam_Design.csv", rows[:1], columns=tuple(rows[0]))
    with pytest.raises(ValueError):                              # any other infinite value still stops the run
        write_table(tmp_path / "x.csv", reinforcement_design.table_rows([dict(reason="", use=math.inf)]), columns=("reason", "use"))


def test_horizontal_wall_bars_stay_thin_enough_for_the_diagonals_beside_them():
    """20 mm at 125 replaces 25 mm at 200: slightly more steel, and 5 mm more room on each side for the diagonal bars."""
    needed = 2 * rc.bar_area(25) / 200
    assert rc.horizontal_bars(needed, 600., 2000.) == (20., 125.)
    assert 2 * rc.bar_area(20) / 125 >= needed
    assert rc.horizontal_bars(2 * rc.bar_area(25) / 150, 600., 2000.) == (25., 150.)       # no 20 mm choice is enough here
    assert rc.horizontal_bars(2 * rc.bar_area(16) / 150, 600., 2000.) == (16., 150.)


def test_a_coupling_beam_without_a_bar_group_that_fits_is_reported():
    from components.nbc105.reinforcement_design import design_coupling_beams

    row = design_coupling_beams(_core_actions("COUPLING_BEAM", .5, 12000.))[0]
    assert row["diagonal_bars"] is None and row["use"] == math.inf and "NO_DIAGONAL_BAR_CHOICE" in row["reason"]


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
    assert (rows[both]["value"], rows[both]["result"], rows[both]["clause"]) == ("0 of 1", "REVIEW", "main code §9.3.2.3(c)")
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


def test_horizontal_wall_bars_carry_the_largest_shear_the_section_may_take():
    """Every wall gets the bars of the NBC stress limit, so an earthquake cannot need more. The NBC checks keep the analysis shear."""
    from components.nbc105.reinforcement_design import design_walls

    small, large = (design_walls(_core_actions("PIER", .5, v, axial=500.))[0] for v in (70., 700.))
    limit = small["shear_stress_limit_MPa"] * .8 * 500 * 2000 / 1e3
    assert small["horizontal_steel_shear_kN"] == pytest.approx(limit, rel=2e-3) == large["horizontal_steel_shear_kN"]
    assert small["horizontal_bars"] == large["horizontal_bars"] and small["horizontal_ratio"] > .008
    assert small["shear_use"] == pytest.approx(large["shear_use"] / 10)
    assert not small["reason"] and not large["reason"]


def test_horizontal_wall_steel_can_follow_a_chosen_multiple_of_the_shear():
    """A chosen factor sizes the bars for that many times the analysis shear, up to the NBC stress limit."""
    from components.nbc105.reinforcement_design import design_walls

    plain, strong = (design_walls(_core_actions("PIER", .5, 700., axial=500.), shear_factor=f)[0] for f in (1., 3.))
    assert strong["horizontal_steel_shear_kN"] == pytest.approx(3 * plain["horizontal_steel_shear_kN"]) == pytest.approx(3 * strong["V_kN"])
    assert strong["horizontal_ratio"] > plain["horizontal_ratio"]
    assert (strong["shear_use"], strong["use"], strong["reason"]) == (plain["shear_use"], plain["use"], plain["reason"])
    # 3 x 2,000 kN is above the limit of this section, so the bars stop at the limit: 4.16 MPa x 0.8 x 0.5 m x 2 m.
    capped = design_walls(_core_actions("PIER", .5, 2000., axial=500.))[0]
    assert capped["horizontal_steel_shear_kN"] == pytest.approx(3327, rel=2e-3) and capped["reason"] == plain["reason"]


def _pier_stack(storeys, shear=700., axial=-12000.):
    """One pier over several storeys with the same forces in each."""
    actions = _core_actions("PIER", .6, shear, axial)
    actions.walls = [dict(actions.walls[0], member=f"X6_Z{k}-{k + 1}_X6-8", z_low_m=str(k), z_high_m=str(k + 1)) for k in range(storeys)]
    actions.wall_g, actions.wall_e = (np.repeat(a, storeys, axis=1) for a in (actions.wall_g, actions.wall_e))
    return actions


def test_all_walls_can_have_the_same_chosen_bars():
    """A chosen setup is used in every pier, by storey, and every pier is still checked with it."""
    from components.nbc105.reinforcement_design import design_walls

    low = dict(storeys=2, web=(20., 100.), end_bars=(12, 32.), horizontal=(25., 125.), hoop_mm=16.)
    high = dict(storeys=None, web=(16., 125.), end_bars=(18, 16.), horizontal=(20., 100.), hoop_mm=12.)
    rows = design_walls(_pier_stack(3), setup=(low, high))
    assert [tuple(r["web_bars"]) for r in rows] == [(20., 100.), (20., 100.), (16., 125.)]
    assert [tuple(r["end_bars"]) for r in rows] == [(12, 32.), (12, 32.), (18, 16.)]
    assert [tuple(r["horizontal_bars"]) for r in rows] == [(25., 125.), (25., 125.), (20., 100.)]
    assert [r["end_hoops"]["hoop_mm"] for r in rows] == [16., 16., 12.] and rows[0]["end_hoops"]["ash_provided_mm2"] == pytest.approx(np.pi * 64)
    assert rows[0]["end_ratio"] == pytest.approx(12 * np.pi * 16 ** 2 / (400 * 600))
    assert rows[0]["horizontal_ratio"] == pytest.approx(2 * np.pi * 12.5 ** 2 / (125 * 600))
    assert all(r["use"] <= 1 and r["reason"] == "WALL_LENGTH_TO_THICKNESS_LT_4" for r in rows)   # one short pier alone, not a matter of bars
    long = _pier_stack(1)
    long.walls[0].update(length_m="6", member="Y6_Z0-1_X6-12")
    assert tuple(design_walls(long, setup=(low, high))[0]["end_bars"]) == (36, 32.)           # the same bars per length of wall end


def test_a_pier_that_needs_more_than_the_chosen_bars_is_named():
    from components.nbc105.reinforcement_design import design_walls

    weak = dict(storeys=None, web=(12., 200.), end_bars=(6, 16.), horizontal=(12., 200.), hoop_mm=12.)
    assert "HORIZONTAL_BARS" in design_walls(_pier_stack(1), setup=(weak,))[0]["reason"]
    bent = _pier_stack(1)
    bent.wall_e[1, ..., 4] = 9000.
    assert "SECTION_TOO_SMALL_FOR_BENDING" in design_walls(bent, setup=(weak,))[0]["reason"]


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

    assert (row(12)["result"], row(12)["value"], row(12)["clause"]) == ("FAIL", "12 of 125 walls above the stress limit", "Annex A §5.6(1)")
    assert "1.19" in row(12)["note"] and row(0)["result"] == "PASS"


def test_aci_decides_the_wall_shear_of_a_nonlinear_run(tmp_path):
    """The stress limit of Annex A 5.2 belongs to the bar design. A run with the ACI check keeps that limit as a side value."""
    folder = tmp_path / "07_NONLINEAR_TIME_HISTORY" / "DAMPED_OUTRIGGER" / "Kobe_XY"
    folder.mkdir(parents=True)
    case = dict(completion_gate=dict(full_record_completed=True), max_floor_edge_drift_X=.006, max_floor_edge_drift_Y=.007, energy_balance_status="PASS")
    walls = dict(piers=225, beams=100, highest_pier_stress_ratio=2.14, beam_screens={}, pier_screens=dict(STRESS_ABOVE_LIMIT=56), planes=125,
                 plane_screens=dict(STRESS_ABOVE_LIMIT=12), highest_plane_stress_ratio=1.19, aci_wall_shear_use=dict(PIER=1.04, STOREY=.8))
    (folder / "Completed.json").write_text(json.dumps(dict(
        status="NONLINEAR_RC_PROCESS_FINISHED", level="NONLINEAR_RC", event="Kobe", orientation="XY", limit_state="ULS", model_sha256="a",
        summary=dict(cases=[case]), wall_checks=walls)))
    rows = [r for r in case_check.history_rows(tmp_path, "a") if "wall shear" in r["item"]]
    nbc, aci = [r for r in rows if r["clause"].startswith("Annex A §5")], [r for r in rows if r["clause"].startswith("ACI")]
    assert [r["result"] for r in nbc] == ["REVIEW", "REVIEW"] and all("ACI 318-25 decides" in r["note"] for r in nbc)
    assert [r["result"] for r in aci] == ["REVIEW", "PASS"] and all("p. 630" in r["source"] for r in aci)


def test_the_case_check_has_a_row_for_the_steel_plates(tmp_path, monkeypatch):
    def rows(**plate):
        wall = dict(pier="X6_Z0-2.3_X6-8", length_mm=2000., thickness_mm=600., length_over_thickness=3.3, wall_length_over_thickness=20., reason="", **plate)
        path = tmp_path / "design.json"
        path.write_text(json.dumps(dict(summary={}, walls=[wall, dict(wall, pier="X6_Z2.3-3.8_X6-8")])))
        monkeypatch.setattr(case_check, "latest_design", lambda root, sha: path)
        return [r for r in case_check.design_rows(tmp_path, "a") if r["item"] == "Steel plates in the walls"]

    assert rows() == []
    good, = rows(plate_mm=25., plate_shear_use=.4, plate_use=.7)
    assert (good["value"], good["result"], good["clause"]) == ("25 mm, highest use 0.70", "PASS", "AISC 341-22 Eq. H6-1") and "9.1-126" in good["source"]
    assert rows(plate_mm=25., plate_shear_use=1.2, plate_use=.7)[0]["result"] == "FAIL"


def test_the_case_check_compares_other_codes_without_letting_them_decide(tmp_path, monkeypatch):
    """The whole wall shear on the plate alone, and the coupling beams against ACI 318-25."""
    def rows(shear, stress):
        wall = dict(pier="X6_Z0-2.3_X6-8", length_mm=2000., thickness_mm=600., length_over_thickness=3.3, wall_length_over_thickness=20., reason="",
                    is_shear_use=.9, plate_mm=25., plate_shear_use=.1, plate_use=.5, plate_shear_kN=9315., V_kN=shear, plate_share=dict(V=.5, N=.5))
        beam = dict(beam="X6_Z28.9_gap8-10", reason="", is_shear_use=1.8, fck_MPa=45., shear_stress_MPa=stress)
        path = tmp_path / "design.json"
        path.write_text(json.dumps(dict(summary=dict(walls=dict(designed=1), coupling_beams=dict(designed=1)), walls=[wall], coupling_beams=[beam])))
        monkeypatch.setattr(case_check, "latest_design", lambda root, sha: path)
        return {r["item"]: r for r in case_check.design_rows(tmp_path, "a")}

    found = rows(3105., 3.59)                            # the concrete part. The plate holds half as much, so the wall holds 4,657.5 kN
    plate, beam = found["Whole wall shear on the steel plate alone"], found["coupling beams by ACI 318-25"]
    assert (plate["value"], plate["result"]) == ("highest use 0.50", "PASS") and "X6_Z0-2.3_X6-8" in plate["note"]
    assert (beam["value"], beam["result"]) == ("0 of 1 over limit, highest use 0.85", "PASS") and "p. 365" in beam["source"]
    old = json.loads((tmp_path / "design.json").read_text())
    del old["walls"][0]["plate_share"]                   # a design saved before the share was stored has no such row
    (tmp_path / "design.json").write_text(json.dumps(old))
    assert "Whole wall shear on the steel plate alone" not in {r["item"] for r in case_check.design_rows(tmp_path, "a")}
    found = rows(8000., 4.5)
    assert found["Whole wall shear on the steel plate alone"]["result"] == "REVIEW" == found["coupling beams by ACI 318-25"]["result"]


def test_a_beam_across_the_plane_of_a_brace_is_not_beside_it():
    """A brace pushes along its own plane. It reaches a beam at right angles to that plane only through the joint, a column always."""
    nodes = {"1": [0, 0, 0], "2": [3, 0, 0], "3": [-3, 0, 0], "4": [3, 0, 3.8], "5": [0, 6, 0], "6": [0, 0, -3.8], "7": [2, 2, 0], "8": [0, 9, 0]}
    tube = dict(A=.01)
    names = [("BEAM", "in line", [1, 2]), ("BEAM", "next bay", [3, 1]), ("BEAM", "across", [1, 5]), ("BEAM", "skew", [1, 7]), ("COLUMN", "below", [6, 1])]
    frames = [dict(category=c, object=o, nodes=n) for c, o, n in names] + [dict(category="BRACE", object="B", nodes=[1, 4], properties=tube)]
    payload, place = dict(nodes=nodes, frames=frames), {i: i for i in range(6)}
    assert reinforcement_design.beside_braces(payload, place) == {0, 1, 3, 4}
    actions = object.__new__(reinforcement_design.Actions)
    actions.names, actions.signed = ["ESM_ULS_E_X_PM"], [True]
    actions.frame_g, actions.frame_e = np.zeros((1, 7, 2, 6)), np.full((1, 7, 2, 6), 1725.)
    assert set(reinforcement_design.brace_factors(payload, actions, place)) == {0, 1, 3, 4}
    # A second brace in the plane of the beam at its far joint, twice as hard worked per area on its own level.
    frames.append(dict(category="BRACE", object="C", nodes=[5, 8], properties=dict(A=.005)))
    nodes["8"] = [0, 9, 3.8]
    factors = reinforcement_design.brace_factors(payload, actions, {i: i for i in range(7)})
    assert factors[2] == pytest.approx(1.375) == factors[0]                         # one level has one theta, from its hardest worked brace


def test_brace_connection_is_stronger_than_the_brace():
    """NBC 105:2025 Annex B 3.1(c), Eq. 3.1, p. 87: Rd >= 1.1 x 1.25 x Ry. SHS 450 x 20 gives 34,400 mm2 x 345 MPa = 11,868 kN."""
    inertia = (.45 ** 4 - .41 ** 4) / 12
    brace = dict(category="BRACE", object="1", nodes=[1, 2], length=4.8, brace_layout="V", properties=dict(A=.0344, Iy=inertia, Iz=inertia, section="450*450*20 SHS"))
    actions = object.__new__(reinforcement_design.Actions)
    actions.frame_g, actions.frame_e = np.zeros((1, 1, 2, 6)), np.full((1, 1, 2, 6), 5000.)
    row, = reinforcement_design.design_braces(dict(nodes={"1": [0, 0, 45.6], "2": [3, 0, 49.4]}, frames=[brace]), actions, {0: 0})
    assert row["connection_kN"] == pytest.approx(1.375 * 11868) and row["connection_kN"] > row["tension_kN"]
    # The floor beam takes the horizontal part of the raised force, never more than the brace can carry.
    assert row["floor_pull_kN"] == pytest.approx(5000 * 3 / 4.8)
    assert row["floor_steel_mm2"] == pytest.approx(row["floor_pull_kN"] * 1e3 / (.87 * 500))
    actions.adjacent = {5: 2.75}
    row, = reinforcement_design.design_braces(dict(nodes={"1": [0, 0, 45.6], "2": [3, 0, 49.4]}, frames=[brace]), actions, {0: 0})
    assert row["floor_pull_kN"] == pytest.approx(11868 * 3 / 4.8)


def test_a_tube_with_welded_ribs_takes_the_curve_of_a_welded_box():
    """IS 800:2007 Table 10, printed p. 44: hot rolled hollow section a, welded box section b."""
    def strength(section):
        brace = dict(category="BRACE", object="1", nodes=[1, 2], length=4.84, properties=dict(A=.0312, Iy=5.7e-4, Iz=5.7e-4, section=section))
        actions = object.__new__(reinforcement_design.Actions)
        actions.frame_g, actions.frame_e = np.zeros((1, 1, 2, 6)), np.full((1, 1, 2, 6), 5000.)
        row, = reinforcement_design.design_braces(dict(nodes={"1": [0, 0, 45.6], "2": [3, 0, 49.4]}, frames=[brace]), actions, {0: 0})
        return row["buckling_alpha"], row["buckling_kN"]
    plain, ribbed = strength("350*350*20 SHS"), strength("350*350*20 SHS ribs 100*12")
    assert (plain[0], ribbed[0]) == (.21, .34) and ribbed[1] < plain[1]


def test_wall_length_rule_counts_the_connected_wall_with_its_openings():
    """NBC 105:2025 Annex A 5.1(3), p. 76, asks for length / thickness >= 4 of a wall. 5.6(1), p. 79, treats a wall with openings as one wall."""
    names = [("PIER", "X6_Z0-2.3_X6-8"), ("PIER", "X6_Z0-2.3_X10-14"), ("PIER", "X6_Z0-2.3_X16-18"), ("PIER", "Y6_Z0-3.8_X6-12"),
             ("COUPLING_BEAM", "X6_Z2.3_gap8-10"), ("COUPLING_BEAM", "X6_Z2.3_gap14-16"), ("PIER", "X9_Z0-2.3_X6-8"), ("PIER", "X9_Z0-2.3_X10-14")]
    walls = [dict(kind=k, member=m) for k, m in names]
    found = reinforcement_design.connected_lengths(walls)
    assert found == {"X6_Z0-2.3_X6-8": 12000., "X6_Z0-2.3_X10-14": 12000., "X6_Z0-2.3_X16-18": 12000., "Y6_Z0-3.8_X6-12": 6000.,
                     "X9_Z0-2.3_X6-8": 2000., "X9_Z0-2.3_X10-14": 4000.}                 # no coupling beam, so the piers stand alone
    sizes = dict(fck=45, width=600, depth=2000, force=1000, axial_min=5)
    assert reinforcement_design.core_limits(**sizes)["core_flags"] == "WALL_LENGTH_TO_THICKNESS_LT_4"
    assert reinforcement_design.core_limits(**sizes, wall_length=12000)["core_flags"] == ""
    assert reinforcement_design.core_limits(**sizes, wall_length=2300)["core_flags"] == "WALL_LENGTH_TO_THICKNESS_LT_4"


def test_check_table_judges_the_connected_wall_and_lists_the_single_pier_for_review(tmp_path, monkeypatch):
    from components.nbc105 import case_check
    pier = dict(length_mm=2000., thickness_mm=600., length_over_thickness=2000 / 600)
    saved = tmp_path / "design.json"
    monkeypatch.setattr(case_check, "latest_design", lambda root, sha: saved)

    def results(**more):
        saved.write_text(json.dumps(dict(summary={}, walls=[dict(pier, **more)])), encoding="utf-8")
        return {r["item"]: r["result"] for r in case_check.design_rows(tmp_path, "x")}

    assert results(wall_length_mm=12000., wall_length_over_thickness=20.) == {
        "Wall length over thickness": case_check.PASS, "Single pier over thickness": case_check.REVIEW}
    assert results() == {"Wall length over thickness": case_check.FAIL}              # a design saved earlier has only the pier


def test_a_coupling_beam_is_compared_with_the_walls_it_joins():
    """NBC 105:2025 Annex A 5.5(1), p. 78: coupling beams connect coplanar walls. A beam wider than its wall has no full seat."""
    def pier(name, thickness, low=0., high=2.3):
        return dict(kind="PIER", member=name, thickness_m=thickness, z_low_m=low, z_high_m=high)
    beam = dict(kind="COUPLING_BEAM", member="X6_Z2.3_gap8-10", thickness_m=.6, z_low_m=2.3, z_high_m=3.8)
    walls = [pier("X6_Z0-2.3_X6-8", .6), pier("X6_Z0-2.3_X10-14", .6), pier("X6_Z3.8-6.1_X6-8", .3, 3.8, 6.1), pier("X12_Z0-2.3_X6-8", .3), beam]
    assert reinforcement_design.joined_walls(walls, beam) == (600., 600.)
    assert reinforcement_design.joined_walls(walls, beam, seats=True) == (2000., 4000.)
    walls.append(dict(beam, member="X6_Z2.3_gap14-16"))
    assert reinforcement_design.joined_walls(walls, beam, seats=True) == (2000., 2000.)
    assert [reinforcement_design.diagonal_anchorage_mm(g, 32) for g in (30, 35, 40, 45)] == [2160, 1920, 1728, 1728]
    assert reinforcement_design.beam_width_flag(600., (600., 600.)) == ""
    assert reinforcement_design.beam_width_flag(500., (600., 600.)) == ""               # narrower is reported, not failed
    assert reinforcement_design.beam_width_flag(600., (500., 1000.)) == "COUPLING_BEAM_WIDER_THAN_WALL"
    assert reinforcement_design.beam_width_flag(600., (600.,)) == "COUPLING_BEAM_WITHOUT_TWO_WALLS"


def test_slabs_and_dampers_join_the_summary():
    """A saved design without them, or a layout without dampers, keeps its old groups."""
    design = {g: [] for g in ("beams", "columns", "joints", "walls", "coupling_beams", "braces")}
    assert "slabs" not in reinforcement_design.summarize(design) and "dampers" not in reinforcement_design.summarize(design)
    design["slabs"] = [dict(slab="7", use=.9, reason="", z_m=3.8), dict(slab="8", use=1.2, reason="DEFLECTION", z_m=7.6)]
    design["dampers"] = [dict(axis="X", use=.8, reason="", z_m=None)]
    found = reinforcement_design.summarize(design)
    assert found["slabs"] == dict(designed=2, not_satisfied=1, reasons=dict(DEFLECTION=1), highest_use=1.2, highest_use_member="8", highest_use_z_m=7.6)
    assert found["dampers"]["not_satisfied"] == 0 and found["dampers"]["highest_use_member"] == "X"


def test_slab_design_needs_the_saved_floor_loads(tmp_path):
    from types import SimpleNamespace
    payload = dict(frames=[dict(category="BEAM", physical_width_m=.48), dict(category="COLUMN", physical_width_m=1.1)], shells=[], nodes={})
    assert reinforcement_design.design_slabs(SimpleNamespace(root=tmp_path, payload=payload)) == []

def test_supplementary_brace_curve_and_material_limits():
    from components.nbc105.reinforcement_design import brace_strengths
    hot = brace_strengths(27117, 27.5, 345., .21)
    cold = brace_strengths(27117, 27.5, 345., .49)
    assert hot[0] == cold[0] == pytest.approx(8504.8772727)
    assert cold[1] < hot[1]
    with pytest.raises(ValueError):
        brace_strengths(27117, -1, 345., .49)

def test_grade_trial_keeps_wall_choices_independent():
    initial = rc.wall_choices(2000., 500., 400.)
    selected = rc.wall_choices(2000., 500., 400., practical=True)
    assert max(row[-1] for row in selected) <= .04
    assert any(row[3] and row[3][:2] == (16, 25.) for row in selected)
    assert max(row[-1] for row in initial) > .04
    assert rc.wall_choices(2000., 500., 400.) == initial


def test_column_grade_requires_an_explicit_supported_value():
    with pytest.raises(ValueError, match="500"):
        reinforcement_design.design_columns({}, None, {}, [], column_fy=600.)


@pytest.mark.parametrize("fck,tau,maximum", [(30, .66, 3.5), (35, .67, 3.7), (40, .68, 4.), (45, .68, 4.)])
def test_concrete_trial_shear_grade(fck, tau, maximum):
    assert rc.table_19(1., fck) == pytest.approx(tau)
    assert rc.table_20(fck) == maximum
    with pytest.raises(ValueError, match="shear tables"):
        rc.table_19(1., 32)


def test_a_third_bar_at_each_corner_closes_the_gap_below_the_steel_limit():
    """Whole rows of pairs stop at 3.7% steel. NBC 105:2025 Annex A §4.2.2(c), printed p. 65, allows 4%."""
    from components.nonlinear_time_history import designed_reinforcement as model
    for size, bars in ((1100., 60), (1250., 76)):
        cages = rc.column_cages(size, 56.)
        top = cages[-1]
        assert top.corner == 1 and top.count == bars and .039 < top.area / size ** 2 <= .04
        assert not any(c.corner for c in cages if c.area < max(c.area for c in cages if not c.corner))    # lighter columns keep their bars
        saved = rc.saved_cage(dict(bars_per_side=top.per_side, bar_mm=top.diameter, bundle=top.bundle, corner_bars=top.corner))
        assert saved == top and rc.saved_cage(dict(bars_per_side=8, bar_mm=25.)) == rc.Cage(8, 25.)
        fibres = model.column_bars(size, top.per_side, top.diameter, 56., top.bundle, top.corner)
        assert sum(a for *_, a in fibres) == pytest.approx(top.area)
        corner = max(y for y, *_ in fibres)
        assert sorted({round(a / rc.bar_area(top.diameter)) for y, z, a in fibres if abs(y) == abs(z) == corner}) == [3]
        # Pure tension: every bar yields.
        plain = rc.Cage(top.per_side, top.diameter, top.bundle)
        pull = [-rc.STEEL_FACTOR * 500. * c.area / 1e3 for c in (plain, top)]
        assert rc.moment_capacity(rc.column_curve(size, top, 56., 45., 500.), np.array([.98 * pull[0]]))[0] > \
            2 * rc.moment_capacity(rc.column_curve(size, plain, 56., 45., 500.), np.array([.98 * pull[0]]))[0]
    assert rc.bar_text(dict(bars=76, bar_mm=32., bundle=2, corner_bars=1)) == "76 T32 in pairs, 3 at each corner"
    assert rc.bar_text(dict(bars=72, bar_mm=32., bundle=2)) == "72 T32 in pairs" and rc.bar_text(dict(bars=28, bar_mm=25.)) == "28 T25"


def test_a_brace_buckles_between_the_faces_of_the_beams():
    """NBC 105:2025 Annex B §1, p. 82: effective length between points of restraint. ASCE/SEI 41-17 §9.5.2.3.2, p. 125: end to end of the brace."""
    inertia = .000522059
    brace = dict(category="BRACE", object="1", nodes=[1, 2], length=float(np.hypot(3, 3.8)), brace_layout="Inverted V",
                 properties=dict(A=.026416, Iy=inertia, Iz=inertia, section="350*350*16 SHS ribs 90*14"))
    beam = lambda name, a, b, depth: dict(category="BEAM", object=name, nodes=[a, b], physical_depth_m=depth, properties=dict(A=.48))
    nodes = {"1": [0, 0, 45.6], "2": [3, 0, 49.4], "3": [6, 0, 49.4], "4": [0, 5, 45.6], "5": [6, 0, 45.6]}
    actions = object.__new__(reinforcement_design.Actions)
    actions.frame_g, actions.frame_e = np.zeros((1, 1, 2, 6)), np.full((1, 1, 2, 6), 7617.6)
    design = lambda *beams: reinforcement_design.design_braces(dict(nodes=nodes, frames=[brace, *beams]), actions, {0: 0})[0]
    plain = design(beam("across", 1, 4, 2.))
    assert plain["effective_length_m"] == plain["length_m"] and plain["use"] > 1, "a beam across the plane does not hold the brace"
    row = design(beam("top", 2, 3, 1.), beam("foot", 1, 5, 1.), beam("across", 1, 4, 2.))
    assert row["length_m"] == plain["length_m"] and row["effective_length_m"] == pytest.approx(row["length_m"] * 2.8 / 3.8)
    assert row["slenderness"] == pytest.approx(plain["slenderness"] * 2.8 / 3.8)
    # Hand: KL/r 25.38, lambda 0.3355, curve b 0.34, chi 0.951, 0.951 x 8,285 = 7,879 kN
    assert row["buckling_kN"] == pytest.approx(7879, rel=2e-3) and row["use"] == pytest.approx(.967, abs=2e-3) and not row["reason"]


def test_the_summary_of_the_common_design_counts_the_braces_too():
    from components.nbc105.common_design import not_satisfied

    members = dict(beams=[dict(reason="")], columns=[], walls=[dict(reason="SHEAR")], coupling_beams=[])
    made = dict(M1=dict(braces=[dict(reason="BRACE_TOO_SMALL"), dict(reason="")]), M0=dict(braces=[]))
    assert not_satisfied(members, made) == {"walls": 1, "M1 braces": 1}
