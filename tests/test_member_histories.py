"""Member histories, nonlinear inventory and member states on a fibre column, a fibre beam and one wall element."""
import csv
import json

import numpy as np
import pytest

from components.nonlinear_time_history import full_recorders as recorders, member_histories, member_states
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as BASE

ops = pytest.importorskip("openseespy.opensees")
HEIGHT, FY, E = 3.0, 500.0, 200000.0
BAR, CORE, SECTION, WEB, END = 11, 12, 21, 31, 32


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
    ops.uniaxialMaterial("Concrete01", CORE, -45e3, -.003, -30e3, -.02)
    ops.section("Fiber", SECTION, "-GJ", 1e5)
    ops.patch("rect", CORE, 8, 8, -.25, -.25, .25, .25)
    for y in (-.22, .22):
        for z in (-.22, .22):
            ops.fiber(y, z, 8e-4, BAR)
    ops.geomTransf("Linear", 1, 1., 0., 0.)
    ops.geomTransf("Linear", 2, 0., 1., 0.)
    ops.beamIntegration("Lobatto", 1, SECTION, 5)
    ops.element("forceBeamColumn", BASE, 1, 2, 1, 1)
    ops.element("forceBeamColumn", BASE + 1, 2, 3, 2, 1)
    built = DesignedModel(ops, dict(steel_fy_MPa=FY))
    ops.nDMaterial("FSAM", WEB, 0., built._steel("WEB"), built._steel("WEB"), built._concrete(45.), .004, .004, .2, .01)
    ops.element("E_SFI_MVLEM_3D", 101, 4, 5, 6, 7, 4, "-thick", *[.3] * 4, "-width", *[.5] * 4, "-mat", *[WEB] * 4, "-Density", 0.)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1., 0, 0, 0, 0, 0)
    ops.load(6, 1., 0, -1., 0, 0, 0)
    ops.load(7, 1., 0, -1., 0, 0, 0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-8, 50)
    ops.algorithm("KrylovNewton")
    ops.integrator("DisplacementControl", 2, 1, .002)
    ops.analysis("Static", "-noWarnings")
    layout = dict(fco_MPa=36., fcc_MPa=45., eps_cu=.012)
    report = dict(steel_fy_MPa=FY, steel_E_MPa=E, bar_material_tag=BAR, frame_section={"0": SECTION, "1": SECTION},
                  layouts=[dict(section_tag=SECTION, kind="COLUMN", **layout), dict(panel_tag=WEB, kind="WALL_WEB"),
                           dict(panel_tag=END, kind="WALL_END_ZONE", **layout)], wall_panels_by_shell={"7": [WEB, END]})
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
    assert np.ptp(column["MY_I"]) > 10 and set(read.member("BEAM", "B1")) == {"MY_I", "MY_J", "theta_y_I", "theta_y_J"}
    # A row that was only half written when the power went off is left out.
    with (tmp_path / member_histories.DATA).open("ab") as stream:
        stream.write(b"\0" * 6)
    assert len(member_histories.SavedHistories(tmp_path).time) == 5


def _inventory(model, folder, **change):
    return member_states.inventory(ops, folder, **{**dict(frames=FRAMES, walls=[101], report=model, frame_tag_base=BASE), **change})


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
    model["layouts"][0]["fcc_MPa"] = 36.
    with pytest.raises(ValueError, match="not confined"):
        _inventory(model, tmp_path)
    model["wall_panels_by_shell"]["7"] = [WEB, WEB]
    assert "1 wall shells have no confined end panel" in _inventory(model, tmp_path, required=False)["problems"]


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
