"""Steel plates inside the concrete walls: one panel against hand values, forces of a pier, and the shear limit.

[REF docs/source/tests/test_wall_steel_plates.py.md]
"""
import json
import math

import numpy as np
import pytest

from components.nonlinear_time_history import aci_wall_shear as rule
from components.nonlinear_time_history import wall_coupling_checks as checks
from components.nonlinear_time_history import wall_steel_plates as plates

LENGTH, HEIGHT, THICK = .4, 1.5, .025       # m


def _panel(ops, turn):
    """One plate between a fixed base and a top that only moves sideways. ``turn`` lets the nodes rotate in the plane."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    nodes = {n: xyz for n, xyz in enumerate(((0., 0., 0.), (LENGTH, 0., 0.), (LENGTH, 0., HEIGHT), (0., 0., HEIGHT)), 1)}
    for n, xyz in nodes.items():
        ops.node(n, *xyz)
        ops.fix(n, int(n < 3), 1, 1, 1, int(not turn), 1)
    return plates.place(ops, {7: [1, 2, 3, 4]}, {7: THICK})


@pytest.mark.parametrize("turn", (True, False))
def test_one_plate_yields_in_shear_at_the_hand_value(turn):
    """V = Fy / √3 × t × l, also when the wall holds the in-plane rotation of the nodes. A plain shell gives 1.8 times this."""
    ops = pytest.importorskip("openseespy.opensees")
    assert _panel(ops, turn) == {7: plates.TAG_BASE + 7} == plates.placed(ops)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in (3, 4):
        ops.load(n, 1., 0., 0., 0., 0., 0.)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-9, 50)
    ops.algorithm("Newton")
    ops.integrator("DisplacementControl", 3, 1, 1e-5)
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(1) == 0
    stiffness = 2 * ops.getTime() / ops.nodeDisp(3, 1)
    assert stiffness == pytest.approx(plates.E / 2.6 * THICK * LENGTH / HEIGHT, rel=.002 if turn else .06)
    assert ops.analyze(1199) == 0
    yield_shear = plates.FY * 1e3 / math.sqrt(3) * THICK * LENGTH
    assert ops.nodeDisp(3, 1) / HEIGHT == pytest.approx(.008) and 2 * ops.getTime() == pytest.approx(yield_shear, rel=.002)
    ops.wipe()


def test_a_plate_needs_a_wall_and_a_sensible_thickness():
    with pytest.raises(ValueError, match="10 mm"):
        plates.thicknesses([dict(pier="a", plate_mm=6.)], {"a": [0]})
    assert plates.thicknesses([dict(pier="a", plate_mm=20.), dict(pier="b"), dict(pier="c", plate_mm=0)], {"a": [3, 5], "b": [4], "c": [6]}) == {3: .02, 5: .02}


def test_the_pier_force_holds_the_plate_and_names_its_share(tmp_path, monkeypatch):
    from tests.test_wall_coupling_checks import _loaded_pier

    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops)
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {"X0_Z0-3.5_X0-4": range(6)})
    plates.place(ops, {k: s["nodes"] for k, s in enumerate(payload["shells"])}, dict.fromkeys(range(6), .02))
    ops.pattern("Plain", 2, 1)                       # 30 kN more, shared by wall and plate
    for n in (10, 11, 12):
        ops.load(n, 10., 0., 0., 0., 0., 0.)
    assert ops.analyze(1) == 0
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    pier.sample(0.)
    np.testing.assert_allclose(np.abs(pier.latest[:, 0]), 60., rtol=1e-6)
    np.testing.assert_allclose(np.abs(pier.latest[:, 2]), [60. * 3.5, 60. * 2.5, 60. * 1.], rtol=1e-6)
    part = np.abs(pier.latest[:, 6])
    assert (part > 1.).all() and (part < 30.).all()
    # The plate alone in balance: what it carries down through a cut is what its own nodes give.
    for cut, (n, m) in enumerate(pier.latest[:, 7:9]):
        own = [(tag, start) for tag, start, at, kind in zip(np.array(pier.tags)[pier.rows], pier.start, pier.cut, pier.part) if at == cut and kind == 2]
        force = lambda tag, start: ops.eleResponse(int(tag), "globalForce") or ops.eleResponse(int(tag), "globalForces")
        x = lambda tag, start: ops.nodeCoord(int(ops.eleNodes(int(tag))[start // 6]), 1)
        assert n == pytest.approx(sum(force(t, s)[s + 2] for t, s in own), abs=1e-6)
        assert m == pytest.approx(sum((x(t, s) - 2.) * force(t, s)[s + 2] - force(t, s)[s + 4] for t, s in own), abs=1e-6)
    cut = json.loads((tmp_path / checks.SECTIONS).read_text())["cuts"][0]
    assert max(map(abs, cut["shear_kN"])) == pytest.approx(60.) and max(map(abs, cut["plate_shear_kN"])) == pytest.approx(part[0])
    parts = cut["at_peak_shear_kN"]
    assert parts["total"] == pytest.approx(pier.latest[0, 0])
    assert parts["plate"] == pytest.approx(pier.latest[0, 6])
    assert parts["rc"] + parts["plate"] + parts["link"] == pytest.approx(parts["total"])
    assert cut["rc_shear_kN"] == pytest.approx([parts["rc"]] * 2)
    ops.wipe()


def test_composite_uses_same_signed_cut_and_never_assigns_unknown_links_to_rc():
    """[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]"""
    from components.nonlinear_time_history.composite_shear import split_cut

    cut = dict(pier="Y12", z_m=4., shear_kN=[-13., 4.], plate_shear_kN=[-10., 5.],
               peak_shear_time_s=.018, link_shear_kN=[0., 0.])
    def split(**kwargs):
        return split_cut(dict(cut, **kwargs), np.array([0., .02, .04]), np.array([2., -12., 4.]),
                         np.array([5., -4., -10.]), 41.)
    row = split()
    assert (row["total_kN"], row["plate_kN"], row["rc_kN"]) == (-12., -4., -8.)
    assert row["record_s"] == pytest.approx(41.02)
    assert row["plate_fraction"] == pytest.approx(1/3)
    assert row["sampled_max_abs_residual_kN"] == 14.
    assert row["all_step_total_abs_kN"] == 13.
    assert row["all_step_record_s"] == pytest.approx(41.018)
    assert row["at_all_step_peak"] is False
    linked = split(link_shear_kN=[-1., 2.])
    assert linked["residual_kN"] == -8.
    assert linked["rc_kN"] is linked["link_kN"] is None
    assert linked["status"] == "RC_PLUS_LINK"
    assert split(link_shear_kN=None)["rc_kN"] is None
    with pytest.raises(ValueError):
        split(plate_shear_kN=[-5., 8.])
    with pytest.raises(ValueError):
        split(shear_kN=[-9., 8.])
    with pytest.raises(ValueError):
        split(peak_shear_time_s=float("nan"))
    with pytest.raises(ValueError):
        split(plate_shear_kN=None)


def test_composite_no_share_for_zero_total_and_missing_histories_rejected(tmp_path):
    """[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]"""
    from components.nonlinear_time_history.composite_shear import split_cut, sampled_cuts
    cut = dict(pier="X", z_m=0., shear_kN=[0., 0.], plate_shear_kN=[-5., 5.], peak_shear_time_s=0.)
    zero = np.zeros(2)
    assert split_cut(cut, [0., .02], zero, [1., 1.], 0.)["plate_fraction"] is None
    with pytest.raises(ValueError):
        split_cut(cut, [0., .02], zero, [1., np.nan], 0.)
    with pytest.raises(ValueError):
        split_cut(cut, [0., 0.], zero, [1., 1.], 0.)
    with pytest.raises(FileNotFoundError):
        sampled_cuts(tmp_path, 0., .02, 2)


def test_net_rc_diagnostic_neither_amplifies_forces_nor_extends_bar_equation():
    """[REF NBC 105:2025 Annex A §5.2, docs/source/components/nonlinear_time_history/composite_shear.py.md]"""
    from components.nonlinear_time_history.composite_shear import rc_reference

    wall = dict(length_mm=6000., thickness_mm=600., plate_mm=36., fck_MPa=45.,
                horizontal_bars=[20., 150.], vertical_steel_mm2=30000.)
    high = rc_reference(wall, 550., 15517.96875)
    assert high["net_rc_mm"] == 564.
    assert high["rc_peak_stress_MPa"] == pytest.approx(5.7321102061)
    assert high["rc_reference_MPa"] == pytest.approx(.62 * math.sqrt(45.))
    assert high["rc_bars_mm2_per_spacing"] is None
    low = rc_reference(dict(wall, plate_mm=55.), 550., 10.)
    assert low["rc_bars_mm2_per_spacing"] == pytest.approx(.0025 * 545. * 150.)
    assert rc_reference(wall, 550., None)["rc_peak_stress_MPa"] is None


def test_composite_cuts_match_by_name_and_elevation_even_when_envelopes_reordered(tmp_path):
    """[REF docs/source/components/nonlinear_time_history/composite_shear.py.md]"""
    from components.nonlinear_time_history import member_histories as mh
    from components.nonlinear_time_history.composite_shear import sampled_cuts

    group = dict(category="PIER", first=0, members=["P@0", "P@2.5"], channels=[*mh.PIER, "V_PLATE_kN"])
    index = dict(data=mh.DATA, columns=15, groups=[group], first_column="time_s", units="kN, m, rad, s",
                 number="float32, little endian", step_s=.02)
    (tmp_path / mh.INDEX).write_text(json.dumps(index))
    data = np.zeros((2, 15), dtype="<f4")
    data[1, [0, 1, 7, 8, 14]] = [.02, 10, -1, -5, -4]
    data.tofile(tmp_path / mh.DATA)
    cuts = [dict(pier="P", z_m=z, peak_shear_time_s=.02, shear_kN=v, plate_shear_kN=[-4., 0.],
                 link_shear_kN=link) for z, v, link in [(2.5, [-5., 0.], [-1., 2.]), (0., [0., 10.], [0., 0.])]]
    path = tmp_path / checks.SECTIONS
    path.write_text(json.dumps(dict(cuts=cuts, samples=9, through_s=.02)))
    a, b = sampled_cuts(tmp_path, 2., .02, 9)
    assert a["rc_kN"] == 11 and a["plate_fraction"] == -.1 and a["at_all_step_peak"]
    assert b["rc_kN"] is None and b["residual_kN"] == -1
    cuts[0]["z_m"] = 0
    path.write_text(json.dumps(dict(cuts=cuts, samples=9, through_s=.02)))
    with pytest.raises(ValueError, match="duplicate"):
        sampled_cuts(tmp_path, 2., .02, 9)


def test_the_plate_alone_carries_the_factored_shear():
    """AISC 341 Eq. H6-1: 0.9 × 0.6 Fy Asp against 1.3 times the mean. The concrete is not added."""
    planes = [dict(plane="X6_Z0-2.3_X6-18", storey=1, area=4.8, limit=.62 * math.sqrt(45))]
    piers = [dict(pier=f"X6_Z0-2.3_X{a}-{b}", storey=1, shear_kN=6000., length_mm=(b - a) * 1e3, thickness_mm=600., limit=.62 * math.sqrt(45))
             for a, b in ((6, 8), (10, 14), (16, 18))]
    ratios = {p["pier"]: .0105 for p in piers}
    bare = rule.rows(planes, piers, {("X", 1): 18000.}, ratios, 500.)
    found = rule.rows(planes, piers, {("X", 1): 18000.}, ratios, 500., {piers[0]["pier"]: 30., piers[1]["pier"]: 30., piers[2]["pier"]: 5.})
    allowed = .9 * .6 * plates.FY * 30 / 600 / 1.3
    assert allowed == pytest.approx(7.165, abs=.001)
    by_name = {r["member"]: r for r in found}
    assert by_name[piers[0]["pier"]]["limit_MPa"] == pytest.approx(allowed) and by_name[piers[0]["pier"]]["decides"] == "plate"
    assert by_name[piers[0]["pier"]]["use"] == pytest.approx(5 / allowed)
    # A thin plate leaves the decision to the concrete, which loses only the space of the plate.
    alone = {r["member"]: r for r in bare}[piers[2]["pier"]]
    assert by_name[piers[2]["pier"]]["decides"] == alone["decides"]
    assert by_name[piers[2]["pier"]]["limit_MPa"] == pytest.approx(alone["limit_MPa"] * 595 / 600)
    assert by_name["All X walls"]["limit_MPa"] == pytest.approx(allowed * (30 * 6 + 5 * 2) / (30 * 8))


def test_recorders_keep_the_plates_with_the_walls(tmp_path, monkeypatch):
    """Storey shear of the walls holds the plates, the pier history names their share, and their stress peaks are saved."""
    from types import SimpleNamespace

    from components.nonlinear_time_history import full_recorders, member_energy, member_histories
    from tests.test_wall_coupling_checks import _loaded_pier

    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops)
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {"X0_Z0-3.5_X0-4": range(6)})
    plates.place(ops, {k: s["nodes"] for k, s in enumerate(payload["shells"])}, dict.fromkeys(range(6), .02))
    assert ops.analyze(1) == 0
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    pier.sample(0.)
    found = member_histories.MemberHistories(ops, tmp_path, frames={}, piers=pier)
    assert found.sample(0.)
    found.close()
    names, channels, data = member_histories.SavedHistories(tmp_path).group("PIER")
    assert list(channels)[-6:] == ["V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm", "V_OUT_PLATE_kN", "M_OUT_PLATE_kNm", "T_PLATE_kNm"]
    np.testing.assert_allclose(data[0, 0, -6:], pier.latest[0, 6:], rtol=1e-5)
    # The plate has the nodes of the wall, so each of its parts follows from the same nodal forces.
    own = [(ops.eleResponse(pier.tags[row], "globalForce"), start, arm) for row, start, arm, part in zip(pier.rows, pier.start, pier.arm, pier.part) if part == 2]
    assert own and {pier.tags[row] for row, part in zip(pier.rows, pier.part) if part == 2} <= set(plates.placed(ops).values())
    assert pier.latest[0, 9] == pytest.approx(sum(f[s + 1] for f, s, _ in own), abs=1e-6)
    assert pier.latest[0, 10] == pytest.approx(sum(f[s + 3] for f, s, _ in own), abs=1e-6)
    assert pier.latest[0, 11] == pytest.approx(sum(a * f[s + 1] + f[s + 5] for f, s, a in own), abs=1e-6)
    pier.save()
    cut = json.loads((tmp_path / checks.SECTIONS).read_text())["cuts"][0]
    assert {"plate_shear_out_kN", "plate_moment_out_kNm", "plate_torsion_kNm"} <= set(cut)
    payload.update(frames=[], base_z_m=0., diaphragms=[dict(master_xyz=[0., 0., 3.5])])
    peaks = SimpleNamespace(rows=[])
    peaks.add = lambda *a, read: peaks.rows.append(a)
    whole = full_recorders.FullRecorders(ops, payload, tmp_path, wall_tags=dict(enumerate(range(1, 7))), supports=[1, 2, 3], peaks=peaks)
    state = whole.storey_actions()[0]
    assert abs(state[0, full_recorders.GROUPS.index("walls"), 0]) == pytest.approx(30.) and state[0, full_recorders.GROUPS.index("links"), 0] == pytest.approx(0., abs=1e-6)
    assert [r for r in peaks.rows if r[0].startswith("Wall_Plate_Peak_Force") and len(r[1]) == 6]
    assert member_energy.kinds(whole)[plates.TAG_BASE] == "Wall steel plates"
    ops.wipe()


def _wall_shells(plate=.025):
    """Two wall shells and one door header of the exported model, M45 and 600 mm."""
    concrete = dict(property="Wall", material="M45", thickness=.6, E=33541e3, nu=.2, weight=25.)
    return [dict(object="1", category="SHEAR WALL", nodes=[1, 2, 3, 4], properties=dict(concrete, steel_plate_m=plate)),
            dict(object="2", category="SHEAR WALL", nodes=[4, 3, 6, 5], properties=dict(concrete, steel_plate_m=plate)),
            dict(object="9", category="SHEAR WALL", nodes=[2, 7, 8, 3], properties=concrete)]


def test_one_setting_gives_every_wall_its_plate_and_leaves_the_door_headers():
    trial = dict(wall_plate_mm=25., beam_shell_objects=["9"])
    assert plates.of_wall(trial, "SHEAR WALL", "1") == .025
    assert plates.of_wall(trial, "SHEAR WALL", 9) == plates.of_wall(trial, "FLOOR", "4") == plates.of_wall({}, "SHEAR WALL", "1") == 0.
    with pytest.raises(ValueError, match="10 mm"):
        plates.of_wall(dict(trial, wall_plate_mm=6.), "SHEAR WALL", "1")
    with pytest.raises(ValueError, match="coupling beams"):
        plates.of_wall(dict(wall_plate_mm=25.), "SHEAR WALL", "1")


def test_taper_uses_registered_object_and_storey_without_header_or_fallback():
    """[REF docs/source/tests/test_wall_steel_plates.py.md]"""
    trial = dict(wall_plate_mm=36, beam_shell_objects=[9], plate_by_object_mm={"3":55,"4":40},
                 plate_schedule_mm=[55,40])
    cfg = dict(core_trial=trial, storey_heights_mm=[4000,3800])
    nodes = {k:(0,0,z) for k,z in enumerate([0,4,7.8])}
    shells = [dict(object=k, nodes=[i,i+1], properties=dict(thickness=.6,
              steel_plate_m=plates.of_wall(trial,"SHEAR WALL",k))) for i,k in enumerate([3,4])]
    assert plates.of_wall(trial,"SHEAR WALL",9)==0.
    plates.validate_schedule(cfg,nodes,shells)
    with pytest.raises(ValueError,match="Missing"):
        plates.of_wall(trial,"SHEAR WALL",5)
    trial["plate_schedule_mm"].reverse()
    with pytest.raises(ValueError,match="storey"):
        plates.validate_schedule(cfg,nodes,shells)
    trial["plate_by_object_mm"]["9"]=36
    with pytest.raises(ValueError,match="coupling"):
        plates.of_wall(trial,"SHEAR WALL",9)


def test_the_steel_replaces_concrete_in_the_weight():
    with_plate, _, header = (s["properties"] for s in _wall_shells())
    assert plates.wall_weight(header) == pytest.approx(.6 * 25.)
    assert plates.wall_weight(with_plate) == pytest.approx(.575 * 25. + .025 * plates.WEIGHT)


def test_the_elastic_plate_takes_the_share_of_its_stiffness():
    """Wall and plate share their nodes, so the plate force follows from the wall force. That is how the member checks read it."""
    ops = pytest.importorskip("openseespy.opensees")
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, (x, z) in enumerate(((0., 0.), (2., 0.), (2., 1.9), (0., 1.9), (0., 3.8), (2., 3.8)), 1):
        ops.node(n, x, 0., z)
        ops.fix(n, *([1] * 6 if n < 3 else [0, 1, 0, 1, 0, 1]))
    shells, factor = _wall_shells()[:2], .5
    E, height = plates.net_concrete(shells[0]["properties"]["E"], .6, .025)
    ops.section("ElasticMembranePlateSection", 1, E * factor, .2, height, 0.)
    parts = {0: [101], 1: [102]}
    for index, (tag,) in parts.items():
        ops.element("ShellMITC4", tag, *shells[index]["nodes"], 1)
    placed = plates.place_elastic(ops, shells, parts)
    assert placed == {0: [plates.TAG_BASE], 1: [plates.TAG_BASE + 1]}
    assert [list(ops.eleNodes(tags[0])) for tags in placed.values()] == [s["nodes"] for s in shells]
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for n in (5, 6):
        ops.load(n, 500., 0., -4000., 0., 0., 0.)
    ops.constraints("Plain"), ops.numberer("RCM"), ops.system("UmfPack"), ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.), ops.analysis("Static", "-noWarnings")
    assert ops.analyze(1) == 0

    def cut(tag):
        force = np.reshape(ops.eleResponse(tag, "forces"), (4, 6))[:2]
        return np.array([force[:, 0].sum(), force[:, 2].sum(), (force[:, 2] * [-1., 1.]).sum() - force[:, 4].sum()])

    wall, plate = cut(102), cut(plates.TAG_BASE + 1)
    np.testing.assert_allclose(np.abs((wall + plate)[:2]), [1000., 8000.], rtol=1e-8)
    share = plates.elastic_share(shells[0]["properties"], factor)
    assert plate[0] / wall[0] == pytest.approx(share["V"], rel=.01)
    assert share["N"] >= plate[1] / wall[1] > .9 * share["N"]             # a little more than the real share, on the safe side
    assert share["N"] >= plate[2] / wall[2] > .85 * share["N"]
    ops.wipe()


def test_the_wall_design_checks_the_plate_and_keeps_the_bars_for_the_concrete():
    from components.nbc105.combination_checks import pier_uses
    from components.nbc105.reinforcement_design import design_walls
    from tests.test_reinforcement_design import _core_actions

    actions = _core_actions("PIER", .6, 700., axial=500.)
    plain = design_walls(actions)[0]
    assert "plate_mm" not in plain
    actions.plates = {plain["pier"]: (25., dict(V=.46, N=.52))}
    row = design_walls(actions)[0]
    assert {k: row[k] for k in ("web_bars", "end_bars", "V_kN", "reason")} == {k: plain[k] for k in ("web_bars", "end_bars", "V_kN", "reason")}
    # Horizontal bars follow the largest shear that the concrete beside the plate may carry.
    assert row["horizontal_needed_mm2_per_m"] == pytest.approx(plain["horizontal_needed_mm2_per_m"] * 575 / 600, rel=.02)
    capacity = .9 * .6 * plates.FY * 25. * row["length_mm"] / 1e3
    assert row["plate_mm"] == 25. and row["plate_shear_kN"] == pytest.approx(capacity) and row["plate_shear_use"] == pytest.approx(.46 * row["V_kN"] / capacity)
    assert 0 < row["plate_use"] < 1
    actions.plates = {plain["pier"]: (25., dict(V=60., N=.52))}
    weak = design_walls(actions)[0]
    assert "STEEL_PLATE_SHEAR" in weak["reason"] and weak["plate_use"] > 1 and pier_uses(weak, actions, [0]).max() > 1


def test_the_elastic_plate_is_checked_as_a_full_plastic_strip():
    """Shear against Eq. H6-1. Axial force and bending against a rectangle whose yield stress is lowered by the shear."""
    row = dict(length_mm=2000., thickness_mm=600., plate_mm=25.)
    fy, area = .9 * plates.FY, 2000. * 25.
    real = plates.elastic_use(row, n=np.array([1.1 * plates.FY * area / 1e3]), m=np.zeros(1), v=0., expected=True)[1]
    assert real.max() == pytest.approx(1.)                  # expected yield 1.1 Fy without a safety factor, AISC 341-22 Table A3.2
    shear = plates.elastic_use(row, n=np.zeros(1), m=np.zeros(1), v=.9 * .6 * plates.FY * area / 1e3)[0]
    assert shear["plate_shear_use"] == pytest.approx(1.)
    axial = plates.elastic_use(row, n=np.array([-fy * area / 1e3, 0.]), m=np.zeros(2), v=0.)[0]
    bending = plates.elastic_use(row, n=np.zeros(1), m=np.array([fy * 25. * 2000. ** 2 / 4 / 1e6]), v=0.)[0]
    assert axial["plate_use"] == pytest.approx(1.) and bending["plate_use"] == pytest.approx(1.) and axial["plate_shear_use"] == 0.
    both = plates.elastic_use(row, n=np.array([.5 * fy * area / 1e3]), m=np.array([.75 * fy * 25. * 2000. ** 2 / 4 / 1e6]), v=0.)[0]
    assert both["plate_use"] == pytest.approx(1.)
    assert plates.elastic_use(row, n=np.array([.5 * fy * area / 1e3]), m=np.zeros(1), v=.5 * shear["plate_shear_kN"])[0]["plate_use"] > .25


def test_the_plate_takes_its_space_from_the_concrete():
    """Two concrete leaves with the plate between them: same area and same second moment of area as the leaves."""
    E, height = plates.net_concrete(30e6, .6, .036)
    assert E * height == pytest.approx(30e6 * .564) and E * height ** 3 == pytest.approx(30e6 * (.6 ** 3 - .036 ** 3))
    assert plates.net_concrete(30e6, .6, 0.) == (30e6, .6)
    net, options = plates.nonlinear_concrete(.6, .036)
    assert net == pytest.approx(.564) and options[0] == "-ThickMod" and (options[1] * net) ** 3 == pytest.approx(.63 ** 3 * (.6 ** 3 - .036 ** 3))
    assert plates.nonlinear_concrete(.6, 0.) == (.6, [])
    assert plates.concrete_only(600., 36., .01, None) == pytest.approx((564., .01 * 600 / 564, None))
    with pytest.raises(ValueError, match="thicker"):
        plates.net_concrete(30e6, .03, .036)


def test_the_strength_of_the_wall_counts_only_its_own_concrete():
    """The bars keep their area. The stress is on the concrete beside the plate."""
    from components.nbc105.combination_checks import pier_uses
    from components.nbc105.reinforcement_design import design_walls
    from tests.test_reinforcement_design import _core_actions

    actions = _core_actions("PIER", .6, 700., axial=500.)
    plain = design_walls(actions)[0]
    actions.plates = {plain["pier"]: (36., dict(V=0., N=0.))}
    row = design_walls(actions)[0]
    assert row["net_mm"] == 564. and row["thickness_mm"] == 600. and "net_mm" not in plain
    assert row["shear_stress_MPa"] == pytest.approx(plain["shear_stress_MPa"] * 600 / 564)
    assert row["edge_stress_MPa"] == pytest.approx(plain["edge_stress_MPa"] * 600 / 564)
    assert row["vertical_steel_mm2"] == plain["vertical_steel_mm2"] and row["bending_use"] >= plain["bending_use"]
    assert pier_uses(row, actions, [0]).max() >= pier_uses(plain, actions, [0]).max()


def test_the_nonlinear_wall_loses_the_space_of_the_plate_in_its_plane_only():
    """The strips of 564 mm lower shear and axial stiffness by 6%. Out of plane the two leaves are as stiff as the whole wall."""
    ops = pytest.importorskip("openseespy.opensees")

    def stiffness(thickness, options):
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        for n, (x, z) in enumerate(((0., 0.), (2., 0.), (2., 1.9), (0., 1.9)), 1):
            ops.node(n, x, 0., z)
            ops.fix(n, *([1] * 6 if n < 3 else [0] * 6))
        ops.uniaxialMaterial("SteelMPF", 2, 5e5, 5e5, 2e8, .01, .01, 20., .925, .15)
        ops.uniaxialMaterial("ConcreteCM", 3, -37350., -.0022, 3.3e7, 7., 1.035, 4400., 2e-4, 1.2, 10000., "-GapClose", 0)
        ops.nDMaterial("FSAM", 4, 0., 2, 2, 3, .005, .01, .2, .012)
        ops.element("E_SFI_MVLEM_3D", 1, 1, 2, 3, 4, 5, "-thick", *[thickness] * 5, "-width", *[.4] * 5, "-mat", *[4] * 5, "-Density", 0., *options)
        ops.timeSeries("Linear", 1)
        ops.constraints("Plain"), ops.numberer("RCM"), ops.system("UmfPack"), ops.test("NormDispIncr", 1e-12, 50), ops.algorithm("Newton")
        found = []
        for tag, (direction, load) in enumerate(((1, 1.), (3, -1.), (2, 1.)), 1):
            ops.reset()
            ops.setTime(0.)
            ops.pattern("Plain", tag, 1)
            for n in (3, 4):
                ops.load(n, *[load if k == direction else 0. for k in range(1, 7)])
            ops.integrator("LoadControl", 1.), ops.analysis("Static", "-noWarnings")
            assert ops.analyze(1) == 0
            found.append(2 / abs(ops.nodeDisp(3, direction)))
            ops.remove("loadPattern", tag)
        ops.wipe()
        return np.array(found)

    ratio = stiffness(*plates.nonlinear_concrete(.6, .036)) / stiffness(.6, [])
    np.testing.assert_allclose(ratio, [.94, .94, 1.], atol=.002)
