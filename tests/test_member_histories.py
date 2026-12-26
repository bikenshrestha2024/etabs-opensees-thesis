"""Member histories, nonlinear inventory and member states on a fibre column, a fibre beam and one wall element."""
import csv
import json

import numpy as np
import pytest

from components.model import beam_axial_release
from components.nonlinear_time_history import full_recorders as recorders, material_states, member_histories, member_states
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as BASE

ops = pytest.importorskip("openseespy.opensees")
HEIGHT, FY, E = 3.0, 500.0, 200000.0
BAR, CORE, COVER, SECTION, WEB, END = 11, 12, 13, 21, 31, 32
EC, ECC, ECU, SPALL = .003, .004, .02, .006          # strain limits of the cover and of the core below


def _analysis(*integrator):
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-8, 50)
    ops.algorithm("KrylovNewton")
    ops.integrator(*integrator)
    ops.analysis("Static", "-noWarnings")


@pytest.fixture
def model():
    """A column with a beam on top of it, and a wall element beside them. A push in X acts on both."""
    from components.nonlinear_time_history.designed_reinforcement import DesignedModel

    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in {1: (0, 0, 0), 2: (0, 0, HEIGHT), 3: (4, 0, HEIGHT), 4: (6, 0, 0), 5: (8, 0, 0), 6: (8, 0, HEIGHT), 7: (6, 0, HEIGHT)}.items():
        ops.node(tag, *map(float, xyz))
    for tag in (1, 4, 5):
        ops.fix(tag, *[1] * 6)
    ops.fix(3, 0, 1, 1, 1, 0, 1)
    for tag in (6, 7):
        ops.fix(tag, 0, 1, 0, 1, 0, 1)
    ops.uniaxialMaterial("Steel02", BAR, FY * 1e3, E * 1e3, .01, 18., .925, .15)
    ops.uniaxialMaterial("Concrete01", CORE, -45e3, -ECC, -30e3, -ECU)
    ops.uniaxialMaterial("Concrete01", COVER, -36e3, -EC, 0., -SPALL)
    ops.section("Fiber", SECTION, "-GJ", 1e5)
    ops.patch("rect", CORE, 8, 8, -.24, -.24, .24, .24)
    for corners in ((-.25, -.25, -.24, .25), (.24, -.25, .25, .25), (-.24, -.25, .24, -.24), (-.24, .24, .24, .25)):
        ops.patch("rect", COVER, *((1, 25) if corners[2] - corners[0] < .1 else (24, 1)), *corners)
    for y in (-.22, .22):
        for z in (-.22, .22):
            ops.fiber(y, z, 8e-4, BAR)
    ops.geomTransf("Linear", 1, 1., 0., 0.)
    ops.geomTransf("Linear", 2, 0., 0., 1.)        # as in the building: beams bend vertically about their local y axis
    ops.beamIntegration("Lobatto", 1, SECTION, 5)
    beam_axial_release.integrate(ops, 2, SECTION, beam_axial_release.START, modulus=3e7, area=.25)
    ops.element("forceBeamColumn", BASE, 1, 2, 1, 1)
    ops.element("forceBeamColumn", BASE + 1, 2, 3, 2, 2)
    built = DesignedModel(ops, dict(steel_fy_MPa=FY))
    ops.nDMaterial("FSAM", WEB, 0., built._steel("WEB"), built._steel("WEB"), built._concrete(45.), .004, .004, .2, .01)
    ops.element("E_SFI_MVLEM_3D", 101, 4, 5, 6, 7, 4, "-thick", *[.3] * 4, "-width", *[.5] * 4, "-mat", *[WEB] * 4, "-Density", 0.)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1., 0, 0, 0, 0, 0)
    ops.load(6, 1., 0, -1., 0, 0, 0)
    ops.load(7, 1., 0, -1., 0, 0, 0)
    _analysis("DisplacementControl", 2, 1, .002)
    layout = dict(fco_MPa=36., fcc_MPa=45., eps_cu=.012, eps_cr=1e-4, eps_c0=EC, eps_cover_lost=SPALL, eps_cc=ECC, cover_material_tag=COVER, core_material_tag=CORE,
                  fibre_points_m=dict(COVER=[.245, .24], CORE=[.21, .21], STEEL=[.22, .22]))
    report = dict(steel_fy_MPa=FY, steel_E_MPa=E, bar_material_tag=BAR, frame_section={"0": SECTION, "1": SECTION},
                  layouts=[dict(section_tag=SECTION, kind="COLUMN", **layout), dict(panel_tag=WEB, kind="WALL_WEB", eps_cr=1e-4, eps_c0=EC, eps_cover_lost=SPALL),
                           dict(panel_tag=END, kind="WALL_END_ZONE", eps_cr=2e-4, fcc_MPa=45., eps_cc=ECC, eps_cu=.012)], wall_panels_by_shell={"7": [WEB, END]},
                  wall_edge_panels_by_shell={"7": [WEB, END]})
    yield report
    ops.wipe()


PAYLOAD = dict(frames=[dict(category="COLUMN", object="C1"), dict(category="BEAM", object="B1")], base_z_m=0.,
               diaphragms=[dict(master_xyz=[1., 0., HEIGHT])])
FRAMES = dict(COLUMN=[BASE], BEAM=[BASE + 1])


def test_saved_histories_return_what_the_elements_reported(model, tmp_path):
    saved = member_histories.MemberHistories(ops, tmp_path, frames=FRAMES, walls=[101], source={BASE: "C1", BASE + 1: "B1", 101: "7"}, step_s=2.)
    seen = []
    for step in range(9):
        assert ops.analyze(1) == 0
        if saved.sample(float(step)):
            force, turn = ops.eleResponse(BASE, "basicForce"), ops.eleResponse(BASE, "chordRotation")
            seen.append((step, force[3], turn[3], ops.eleResponse(101, "Curvature")[0], ops.eleResponse(101, "RCPanel", 4, "panel_strain")[1]))
    saved.close()
    read = member_histories.SavedHistories(tmp_path)
    np.testing.assert_array_equal(read.time, [0, 2, 4, 6, 8])
    column, wall = read.member("COLUMN", "C1"), read.member("WALL", "7")
    np.testing.assert_allclose(np.column_stack([read.time, column["MY_I"], column["theta_y_I"], wall["curvature"], wall["last_vertical_strain"]]),
                               seen, rtol=1e-6)
    assert np.ptp(column["MY_I"]) > 10
    # A row that was only half written when the power went off is left out.
    with (tmp_path / member_histories.DATA).open("ab") as stream:
        stream.write(b"\0" * 6)
    assert len(member_histories.SavedHistories(tmp_path).time) == 5


def test_every_frame_force_is_saved_with_its_shear_torsion_and_axial_force(model, tmp_path):
    saved = member_histories.MemberHistories(ops, tmp_path, frames=FRAMES, walls=[101], source={BASE: "C1", BASE + 1: "B1"}, step_s=1.)
    seen = {BASE: [], BASE + 1: []}
    for step in range(6):
        assert ops.analyze(1) == 0
        saved.sample(float(step))
        for tag, rows in seen.items():
            rows.append(ops.eleResponse(tag, "localForce"))
    saved.close()
    read = member_histories.SavedHistories(tmp_path)
    for tag, category, name in ((BASE, "COLUMN", "C1"), (BASE + 1, "BEAM", "B1")):
        # OpenSees order at end I then J: N, Vy, Vz, T, My, Mz. Tension is positive at end J.
        got, want = read.member(category, name), np.array(seen[tag])
        for channel, place in dict(N=6, VY=1, VZ=2, T=9, MY_I=4, MZ_I=5, MY_J=10, MZ_J=11).items():
            np.testing.assert_allclose(got[channel], want[:, place], rtol=1e-6, atol=1e-9, err_msg=channel)
        assert np.ptp(got["VZ"]) > 1
    assert {"theta_z_I", "theta_z_J", "KZ_I", "KZ_J"} <= read.member("BEAM", "B1").keys()
    assert read.member("BEAM", "B1")["lengthening_m"][-1] == pytest.approx(beam_axial_release.lengthening(ops, BASE + 1, 4.), rel=1e-6)


def _press(force_kN):
    """Load the column axially and keep the load, so its core and not only its cover is crushed by the push."""
    ops.remove("loadPattern", 1)
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    ops.load(2, 0., 0., -force_kN / 10, 0., 0., 0.)
    for node in (6, 7):         # a wall panel without any strain has no usable tangent
        ops.load(node, 0., 0., -10., 0., 0., 0.)
    _analysis("LoadControl", 1.)
    assert ops.analyze(10) == 0
    ops.loadConst("-time", 0.)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1., 0., 0., 0., 0., 0.)
    _analysis("DisplacementControl", 2, 1, .002)


def test_material_states_follow_the_strain_of_cover_core_and_steel(model, tmp_path):
    _press(5000.)
    points = dict(COVER=(COVER, .245, .24), CORE=(CORE, .21, .21), STEEL=(BAR, .22, .22))
    saved = member_histories.MemberHistories(ops, tmp_path, frames=FRAMES, source={BASE: "C1", BASE + 1: "B1"}, step_s=1.)
    lowest, highest, reached = dict.fromkeys(points, 0.), dict.fromkeys(points, 0.), {}
    limits = dict(COVER_AT_STRENGTH=("COVER", EC), COVER_LOST=("COVER", SPALL), CORE_AT_STRENGTH=("CORE", ECC), CORE_CRUSHED=("CORE", .012))
    for step in range(80):
        assert ops.analyze(1) == 0
        saved.sample(float(step))
        for name, (material, y, z) in points.items():
            strain = [ops.eleResponse(BASE, "section", s, "fiber", a * y, b * z, material, "stressStrain")[1]
                      for s in (1, 5) for a in (-1, 1) for b in (-1, 1)]
            lowest[name], highest[name] = min(lowest[name], *strain), max(highest[name], *strain)
        if max(highest["STEEL"], -lowest["STEEL"]) >= FY / E:
            reached.setdefault("STEEL_YIELDED", step)
        for event, (name, limit) in limits.items():
            if -lowest[name] >= limit:
                reached.setdefault(event, step)
    saved.close()
    assert {"STEEL_YIELDED", "COVER_AT_STRENGTH", "COVER_LOST", "CORE_AT_STRENGTH"} <= set(reached)      # the push reaches the later states
    row = next(r for r in material_states.members(member_histories.SavedHistories(tmp_path), model) if r["member"] == "C1")
    for name in points:
        assert row[f"{name.lower()}_compression_strain"] == pytest.approx(lowest[name], rel=1e-4)
        assert row[f"{name.lower()}_tension_strain"] == pytest.approx(highest[name], rel=1e-4)
    for event in material_states.EVENTS:
        if event != "CRACKED":
            assert row[f"{event}_s"] == reached.get(event), event
    assert row["CRACKED_s"] is not None and row["state"] == max(reached, key=list(material_states.EVENTS).index)


@pytest.mark.parametrize("edges, unconfined, confined", [([WEB, END], ["first"], ["last"]), ([END, WEB], ["last"], ["first"]), ([WEB, WEB], ["first", "last"], [])])
def test_each_wall_edge_is_judged_by_its_own_concrete(model, tmp_path, edges, unconfined, confined):
    """The web is plain concrete and the pier end is confined."""
    model["wall_edge_panels_by_shell"]["7"] = edges
    saved = member_histories.MemberHistories(ops, tmp_path, frames={}, walls=[101], source={101: "7"}, step_s=1.)
    _analysis("DisplacementControl", 6, 1, 2e-4)
    for step in range(20):
        assert ops.analyze(1) == 0
        saved.sample(float(step))
    saved.close()
    read = member_histories.SavedHistories(tmp_path)
    strain = {e: read.member("WALL", "7")[f"{e}_vertical_strain"] for e in ("first", "last")}
    assert strain["first"].max() > 1e-4 and strain["last"].min() < 0      # the push cracks one edge and presses the other
    row, = material_states.members(read, model)
    for name, some in (("cover", unconfined), ("core", confined), ("steel", ["first", "last"])):
        low = min([0., *(strain[e].min() for e in some)]) if some else None
        assert row[f"{name}_compression_strain"] == (pytest.approx(low) if some else None)
    cracked = np.logical_or.reduce([strain[e] >= limit for some, limit in ((unconfined, 1e-4), (confined, 2e-4)) for e in some])
    assert cracked.any() and row["CRACKED_s"] == read.time[cracked.argmax()] and row["state"] != "ELASTIC"


def test_walls_of_a_run_without_panel_data_get_no_state(model, tmp_path):
    """Such a run must not call its walls uncracked."""
    saved = member_histories.MemberHistories(ops, tmp_path, frames={}, walls=[101], source={101: "7"}, step_s=1.)
    saved.sample(0.)
    saved.close()
    del model["wall_edge_panels_by_shell"]
    assert material_states.members(member_histories.SavedHistories(tmp_path), model) == []


@pytest.mark.parametrize("edges, state", [([WEB, END], member_states.CRUSHED), ([END, WEB], member_states.YIELDED), ([END, END], member_states.YIELDED)])
def test_strain_screen_uses_the_limit_of_each_wall_edge(model, tmp_path, edges, state):
    """The first edge is pressed past the limit of plain concrete, which a confined edge still carries."""
    recorder = recorders.FullRecorders(ops, PAYLOAD, tmp_path, wall_tags={7: 101}, supports=[1, 4, 5], bar_material=BAR, yield_strain=FY / E)
    assert ops.analyze(1) == 0
    recorder.sample(.1)
    recorder.save(restart=False)
    index = json.loads((tmp_path / recorders.INDEX).read_text(encoding="utf-8"))
    for edge, low in (("First", -.007), ("Last", -.001)):
        file = next(r for r in index["native"] if r["file"].startswith(f"Wall_Peak_{edge}_Panel_Strain_"))
        peaks = np.zeros((3, len(file["channels"])))
        peaks[0, 1] = low
        np.savetxt(tmp_path / file["file"], peaks)
    model["wall_edge_panels_by_shell"]["7"] = edges
    row = next(r for r in member_states.states(tmp_path, model)["rows"] if r["category"] == "WALL")
    assert row["compression_strain"] == -.007 and row["state"] == state


def test_an_unloaded_member_stays_elastic(model, tmp_path):
    saved = member_histories.MemberHistories(ops, tmp_path, frames=FRAMES, source={BASE: "C1", BASE + 1: "B1"}, step_s=1.)
    saved.sample(0.)
    saved.close()
    rows = material_states.members(member_histories.SavedHistories(tmp_path), model)
    assert {r["state"] for r in rows} == {"ELASTIC"} and all(r["CRACKED_s"] is None for r in rows)


def test_stress_loop_is_rebuilt_from_the_saved_strain(model, tmp_path):
    saved = member_histories.MemberHistories(ops, tmp_path, frames=FRAMES, source={BASE: "C1", BASE + 1: "B1"}, step_s=1.)
    seen = []
    for step in range(40):
        ops.integrator("DisplacementControl", 2, 1, .002 if step < 25 else -.002)
        assert ops.analyze(1) == 0
        saved.sample(float(step))
        seen.append(ops.eleResponse(BASE, "section", 1, "fiber", .21, .21, CORE, "stressStrain"))
    saved.close()
    read = member_histories.SavedHistories(tmp_path)
    strain = material_states.strain(read.member("COLUMN", "C1"), "I", .21, .21)
    np.testing.assert_allclose(strain, np.array(seen)[:, 1], rtol=1e-4, atol=1e-8)
    stress = material_states.replay(strain, "Concrete01", -45e3, -ECC, -30e3, -ECU)
    np.testing.assert_allclose(stress, np.array(seen)[:, 0], atol=45.)


def test_native_peaks_hold_cover_and_core_stress(model, tmp_path):
    recorder = recorders.FullRecorders(ops, PAYLOAD, tmp_path, wall_tags={7: 101}, supports=[1, 4, 5], bar_material=BAR, yield_strain=FY / E, steel_report=model)
    low = [0., 0.]
    for step in range(20):
        assert ops.analyze(1) == 0
        for k, (material, y, z) in enumerate(((COVER, .245, .24), (CORE, .21, .21))):
            low[k] = min(low[k], ops.eleResponse(BASE, "section", 1, "fiber", y, z, material, "stressStrain")[0])
        recorder.sample(.1 * (step + 1))
    recorder.close()
    for k, file in enumerate((f"Column_Peak_Cover_I_Top_{COVER}.out", f"Column_Peak_Core_I_Top_{CORE}.out")):
        _, peak = recorders.read_peaks(tmp_path, file)
        assert peak[0][0, 0] == pytest.approx(low[k], rel=1e-4) and low[k] < -1e3
    row, peak = recorders.read_peaks(tmp_path, "Wall_Peak_First_Panel_SteelY_4.out")
    assert row["channels"] == ["steel_strain", "steel_stress_kN_m2"] and abs(peak[2]).max() > 0


@pytest.mark.parametrize("along", ("X", "Y"))
def test_coupling_beam_forces_are_named_by_the_direction_of_the_beam(tmp_path, along):
    """A 2 m beam in four parts with a hinge at mid-span. One end is fixed and known loads act on the other end."""
    at = lambda s: (s, 0., 0.) if along == "X" else (0., s, 0.)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, s in {1: 0., 2: .5, 3: 1., 4: 1., 5: 1.5, 6: 2.}.items():
        ops.node(tag, *at(s))
    ops.fix(1, *[1] * 6)
    ops.geomTransf("Linear", 1, 0., 0., 1.)
    for tag, (a, b) in enumerate(((1, 2), (2, 3), (4, 5), (5, 6)), 1):
        ops.element("ElasticTimoshenkoBeam", tag, a, b, 3e7, 1.2e7, .2, .01, .01, .01, .16, .16, 1)
    ops.uniaxialMaterial("Elastic", 1, 1e5)
    ops.uniaxialMaterial("Elastic", 2, 1e9)
    ops.element("zeroLength", 5, 3, 4, "-mat", 1, *[2] * 5, "-dir", 3, 1, 2, 4, 5, 6)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(6, *((30., 7., 50., 4., 0., 0.) if along == "X" else (7., 30., 50., 0., 4., 0.)))
    ops.system("UmfPack")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(1) == 0
    saved = member_histories.MemberHistories(ops, tmp_path, frames={}, hinges={"S1": 5})
    saved.sample(0.)
    saved.close()
    read = member_histories.SavedHistories(tmp_path)
    got = {k: abs(float(v[0])) for k, v in read.member("COUPLING BEAM", "S1").items()}
    # One metre from the loads: bending is shear times one metre.
    assert got == pytest.approx(dict(V_kN=50., N_kN=30., V_OUT_kN=7., T_kNm=4., M_kNm=50., M_OUT_kNm=7., slip_m=50. / 1e5), rel=1e-4)
    assert next(g for g in read.index["groups"] if g["category"] == "COUPLING BEAM")["length_m"] == [pytest.approx(2.)]
    ops.wipe()


def _inventory(model, folder, **change):
    return member_states.inventory(ops, folder, **{**dict(frames=FRAMES, walls=[101], report=model, frame_tag_base=BASE, beam_axial=beam_axial_release.START), **change})


def test_inventory_accepts_only_nonlinear_and_confined_members(model, tmp_path):
    found = _inventory(model, tmp_path)
    assert found["status"] == "ALL_NONLINEAR_AND_CONFINED"
    assert {r["category"]: r["nonlinear"] for r in found["members"]} == {
        "BEAM": 1, "COLUMN": 1, "WALL": 1, "COUPLING BEAM": 0, "STEEL BRACE": 0, "DAMPER": 0}
    ops.element("elasticBeamColumn", BASE + 2, 1, 3, .25, 3e7, 1.25e7, .01, .005, .005, 1)
    with pytest.raises(ValueError, match="1 COLUMN elements are elastic"):
        _inventory(model, tmp_path, frames=dict(FRAMES, COLUMN=[BASE, BASE + 2]))
    with pytest.raises(ValueError, match="1 STEEL BRACE elements are elastic"):
        _inventory(model, tmp_path, braces=[BASE + 2])
    assert found["beam_axial"] == dict(ratio=beam_axial_release.START, released_beams=1, beams=1)
    with pytest.raises(ValueError, match="beam axial release"):
        _inventory(model, tmp_path, beam_axial=beam_axial_release.HELD)
    model["layouts"][0]["fcc_MPa"] = 36.
    with pytest.raises(ValueError, match="not confined"):
        _inventory(model, tmp_path)
    model["wall_panels_by_shell"]["7"] = [WEB, WEB]
    assert "1 wall shells have no confined end panel" in _inventory(model, tmp_path, required=False)["problems"]


def test_inventory_requires_matching_plain_core_evidence_for_comparison(model, tmp_path):
    requested = {"COLUMN": False, "BEAM": False}
    with pytest.raises(ValueError, match="plain core"):
        _inventory(model, tmp_path, frame_cores=requested)
    section = model["layouts"][0]
    law = ["Concrete01", -36000., -.002, 0., -.004]
    section.update(fcc_MPa=36., core_material_tag=COVER, core_law=law, cover_law=law)
    assert _inventory(model, tmp_path, frame_cores=requested)["status"] == "UNCONFINED_COMPARISON"
    with pytest.raises(ValueError, match="not confined"):
        _inventory(model, tmp_path)
    with pytest.raises(ValueError, match="axial release"):
        _inventory(model, tmp_path, frame_cores=requested, beam_axial=beam_axial_release.HELD)


def test_states_follow_the_strain_of_the_corner_bars(model, tmp_path):
    recorder = recorders.FullRecorders(ops, PAYLOAD, tmp_path, wall_tags={7: 101}, supports=[1, 4, 5], bar_material=BAR, yield_strain=FY / E)
    strain = lambda: max(abs(ops.eleResponse(BASE, "section", 1, "fiber", y, z, BAR, "stressStrain")[1]) for y in (-.22, .22) for z in (-.22, .22))
    largest = 0.
    for step in range(30):
        assert ops.analyze(1) == 0
        largest = max(largest, strain())
        recorder.sample(.1 * (step + 1))
        if step in (4, 29):
            recorder.save(restart=step < 29)
            rows = {r["category"]: r for r in member_states.states(tmp_path, model)["rows"]}
            assert rows["COLUMN"]["yield_ratio"] == pytest.approx(largest * E / FY, rel=1e-4)
            assert (rows["COLUMN"]["state"] == "ELASTIC") == (largest < FY / E)
    assert largest > FY / E
    assert rows["COLUMN"]["first_yield_before_s"] == pytest.approx(3.) and rows["COLUMN"]["storey"] == rows["WALL"]["storey"] == 1
    summary = member_states.write(tmp_path, model)
    assert summary["status"] == "WRITTEN" and sum(summary["members"]["COLUMN"].values()) == 1
    table = list(csv.DictReader((tmp_path / member_states.STATES).open(encoding="utf-8-sig")))
    assert {r["member"] for r in table} == {"C1", "B1", "7"}
    assert json.loads((tmp_path / recorders.INDEX).read_text(encoding="utf-8"))["through_s"] == pytest.approx(3.)


@pytest.mark.parametrize("tension, compression, state", [
    (.001, -.001, "ELASTIC"), (.003, 0., "YIELDED"), (0., -.003, "YIELDED"), (0., -.02, "CORE_STRAIN_LIMIT")])
def test_state_limits(tension, compression, state):
    assert member_states._limit_state(tension, compression, FY / E, .012) == state
