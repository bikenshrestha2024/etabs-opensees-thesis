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
    cut = json.loads((tmp_path / checks.SECTIONS).read_text())["cuts"][0]
    assert max(map(abs, cut["shear_kN"])) == pytest.approx(60.) and max(map(abs, cut["plate_shear_kN"])) == pytest.approx(part[0])
    ops.wipe()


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
    # A thin plate does not lower the limit of the reinforced concrete wall.
    assert by_name[piers[2]["pier"]] == {r["member"]: r for r in bare}[piers[2]["pier"]]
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
    assert channels[-1] == "V_PLATE_kN" and data[0, 0, -1] == pytest.approx(pier.latest[0, 6], rel=1e-5)
    payload.update(frames=[], base_z_m=0., diaphragms=[dict(master_xyz=[0., 0., 3.5])])
    peaks = SimpleNamespace(rows=[])
    peaks.add = lambda *a: peaks.rows.append(a)
    whole = full_recorders.FullRecorders(ops, payload, tmp_path, wall_tags=dict(enumerate(range(1, 7))), supports=[1, 2, 3], peaks=peaks)
    state = whole.storey_actions()[0]
    assert abs(state[0, full_recorders.GROUPS.index("walls"), 0]) == pytest.approx(30.) and state[0, full_recorders.GROUPS.index("links"), 0] == pytest.approx(0., abs=1e-6)
    assert [r for r in peaks.rows if r[0].startswith("Wall_Plate_Peak_Force") and len(r[1]) == 6]
    assert member_energy.kinds(whole)[plates.TAG_BASE] == "Wall steel plates"
    ops.wipe()
