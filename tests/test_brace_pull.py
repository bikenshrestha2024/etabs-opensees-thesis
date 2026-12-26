"""The beam above an inverted V pair carries the pull that is left when one brace has buckled. NBC 105:2025 Annex B §6.1, printed p. 93."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from components.nbc105 import common_design, rc_section_design as rc, reinforcement_design as rd

AREA = .026416
SINE = 3.8 / math.hypot(3, 3.8)
PULL = (1 - rd.BUCKLED_SHARE) * 345e3 * AREA * SINE


def _payload(braces=True, columns=True):
    """One 6 m beam of four pieces between two 1.1 m columns, and two braces that meet in its middle from below."""
    nodes = {str(k): [1.5 * k, 0., 3.8] for k in range(5)} | {"10": [0., 0., 0.], "11": [6., 0., 0.]}
    beam = dict(category="BEAM", object="B", physical_width_m=.55, physical_depth_m=1., properties=dict(E=5e6 * math.sqrt(45), A=.48),
                basis=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])
    frames = [dict(beam, nodes=[k, k + 1], start=1.5 * k, end=1.5 * (k + 1), length=1.5) for k in range(4)]
    if columns:
        frames += [dict(category="COLUMN", object=f"C{n}", nodes=[low, top], start=0., end=3.8, length=3.8, physical_width_m=1.1, physical_depth_m=1.1,
                        properties=dict(E=5e6 * math.sqrt(45), A=1.21)) for n, (low, top) in enumerate(((10, 0), (11, 4)))]
    if braces:
        frames += [dict(category="BRACE", object=f"D{n}", nodes=pair, properties=dict(A=AREA)) for n, pair in enumerate(([10, 2], [2, 11]))]
    return dict(nodes=nodes, frames=frames, shells=[])


class _Actions:
    """Even gravity of 40 kN/m and 1,300 kNm from the earthquake both ways."""
    names, signed, adjacent = ["ESM_ULS_E_X_PM"], [True], {}

    def __init__(self, count, pulls):
        self.pulls = pulls
        self.frame_g, self.frame_e = np.zeros((1, count, 2, 6)), np.zeros((1, count, 2, 6))
        self.frame_e[..., 4] = 500.

    def gravity_shear(self, at):
        found = np.zeros((len(at), 2, 6))
        found[..., 2] = [[120. - 60. * k, 60. - 60. * k] for k in range(4)]
        return [found]

    def bending_sets(self, index, components, *, at=None, factor=None):
        return np.array([[0., 1300., 0.], [0., -1300., 0.]]), np.zeros(2, int)


def _beams(payload):
    place = {i: i for i in range(len(payload["frames"]))}
    pulls = rd.brace_pulls(payload, place)
    return pulls, rd.design_beams(payload, _Actions(len(place), pulls), place)


def test_the_pull_is_what_the_buckled_brace_no_longer_balances():
    payload = _payload()
    place = {i: i for i in range(len(payload["frames"]))}
    assert rd.brace_pulls(payload, place) == {2: pytest.approx(PULL)}
    dampers_only = {i: k for i, k in place.items() if payload["frames"][i]["category"] != "BRACE"}
    assert rd.brace_pulls(payload, dampers_only) == {}                       # braces that dampers replace are not solved and pull nothing


def test_both_beam_pieces_beside_the_apex_form_one_zone():
    zones = {tuple(s["segments"]): s["zones"] for s in rd.beam_zones(_payload(), {2})}
    assert zones == {(0, 1, 2, 3): ["START", "MIDDLE", "MIDDLE", "END"]}
    assert rd.beam_zones(_payload())[0]["zones"] == ["START", "START", "END", "END"]             # without braces the end zones meet there


def test_the_bottom_bars_at_the_apex_close_the_mechanism():
    _, plain = _beams(_payload(braces=False))
    pulls, beams = _beams(_payload())
    rows = {b["zone"]: b for b in beams}
    left = right = 3 - .55
    carried = (rows["START"]["Mr_hogging_kNm"] * right + rows["END"]["Mr_hogging_kNm"] * left) / (left + right) + rows["MIDDLE"]["Mr_sagging_kNm"]
    asked = PULL * left * right / (left + right) + rows["MIDDLE"]["brace_pull_gravity_kNm"]
    assert carried >= asked and rows["MIDDLE"]["segments"] == [1, 2] and not rows["MIDDLE"]["reason"]
    assert rows["MIDDLE"]["brace_pull_kN"] == pytest.approx(PULL) and rows["MIDDLE"]["brace_pull_use"] == pytest.approx(asked / carried)
    before = next(b for b in plain if 1 in b["segments"])
    assert rc.Face(*rows["MIDDLE"]["bottom"]).area > 1.2 * rc.Face(*before["bottom"]).area and "brace_pull_kN" not in before


def test_the_share_after_buckling_belongs_to_the_common_brace(monkeypatch):
    """The common brace in growing cycles up to the limit of ANSI/AISC 342-22 Table C3.4. Another tube needs its own share, so it fails here.

    The share comes from the largest pull in the earthquake trials. The brace in tension has not fully yielded at that moment, so the share may
    lie a little above what the other brace keeps at its limit.
    """
    ops = pytest.importorskip("openseespy.opensees")
    import test_buckling_braces as rig
    from components.model.common_sections import ROUND_MM
    from components.nonlinear_time_history import buckling_braces as braces

    monkeypatch.setattr(rig, "END", (3., 0., 3.8))                 # the braces of the building, 4.841 m between the joints
    tube = [v / 1000 for v in ROUND_MM]
    area, inertia = braces.round_section(*tube)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for node, place in ((1, (0, 0, 0)), (2, rig.END), (3, rig.END)):
        ops.node(node, *place)
    ops.fix(1, *[1] * 6)
    ops.fix(3, *[1] * 6)
    ops.fix(2, 0, 1, 0, 1, 1, 1)
    ops.uniaxialMaterial("Steel01", 1, 345e3, 2e8, .01)
    ops.element("corotTruss", rig.BASE, 2, 1, area, 1)
    frame = dict(object="1", category="BRACE", hinged_brace=True, nodes=[2, 1], physical_width_m=tube[0],
                 properties=dict(A=area, Iy=inertia, Iz=inertia, E=2e8, G=7.7e7, round_m=tube))
    brace, = braces.install_buckling_braces(ops, dict(frames=[frame]), fy=345e3)
    limits = braces.deformation_limits(brace, brace["length_m"] * 2.8 / 3.8)
    allowed = (limits["buckling_mm"] + limits["shortening_mm"]) / 1e3
    path = rig.drive(brace, [.004, -.008, .006, -.012, .010, -.018, .014, -.001 - allowed], step=2e-4)
    ops.wipe()
    most, kept = 0., []
    for extension, force in path:
        if -extension > most:
            most = -extension
            kept.append((most, -force / brace["yield_kN"]))
    at_limit = max((m, k) for m, k in kept if m <= allowed)[1]
    assert at_limit == pytest.approx(.495, abs=.01) and 0 < rd.BUCKLED_SHARE - at_limit < .05


@pytest.mark.parametrize("factor,over_limit", [(.95, False), (1., True)])
def test_the_top_bars_at_the_ends_grow_when_the_middle_is_full(factor, over_limit):
    weak = _payload()
    weak["frames"] = [dict(f, physical_width_m=.48) for f in weak["frames"]]          # a narrow beam has no room for more bars in the middle
    place = {i: i for i in range(len(weak["frames"]))}
    actions = _Actions(len(place), {2: factor * PULL})
    actions.bending_sets = lambda *a, **k: (np.array([[0., 300., 0.], [0., -300., 0.]]), np.zeros(2, int))
    rows = {b["zone"]: b for b in rd.design_beams(weak, actions, place)}
    # The full pull closes the flexural mechanism, but reversal places the
    # two-layer bottom cage in tension. More stirrups cannot fix the stress cap.
    # Both factors include the margins MESH_MOMENT and MESH_SHEAR for the floor mesh.
    issues = {k: r["reason"] for k, r in rows.items() if r["reason"]}
    assert issues == ({"MIDDLE": "SECTION_TOO_SMALL_FOR_SHEAR"} if over_limit else {})
    h = rows["MIDDLE"]["hoops"]
    assert (h["stress_MPa"] > h["stress_limit_MPa"]) == over_limit
    if over_limit:
        assert h["stress_MPa"] == pytest.approx(4.11751, abs=1e-5)
        assert h["provided_mm2_per_m"] > h["needed_mm2_per_m"]
    actions.pulls = {}
    before = {b["zone"]: b for b in rd.design_beams(weak, actions, place)}
    assert rows["MIDDLE"]["brace_pull_use"] <= 1
    for zone in ("START", "END"):
        assert rc.Face(*rows[zone]["top"]).area > rc.Face(*before[zone]["top"]).area
        assert rc.Face(*rows[zone]["bottom"]).area >= .5 * rc.Face(*rows[zone]["top"]).area         # Annex A §4.1.2(d)


def test_a_beam_that_cannot_close_the_mechanism_is_reported(monkeypatch):
    monkeypatch.setattr(rd, "BUCKLED_SHARE", -.5)
    _, beams = _beams(_payload())
    assert [b["reason"] for b in beams if b["zone"] == "MIDDLE"] == ["SECTION_TOO_SMALL_FOR_BRACE_PULL;SECTION_TOO_SMALL_FOR_SHEAR"]


def test_hoops_carry_half_of_the_pull_and_sit_as_close_as_at_a_hinge():
    _, beams = _beams(_payload())
    for row in beams:
        assert row["V_brace_pull_kN"] > PULL / 2 and row["hoops"]["spacing_mm"] <= 100.
        assert row["hoops"]["stress_MPa"] >= row["V_brace_pull_kN"] * 1e3 / (550 * 960)


def test_all_layouts_take_the_largest_pull_of_any_layout():
    parts = {name: SimpleNamespace(payload=None, place={0: 0}, history=None, actions=SimpleNamespace(
        adjacent={}, names=[name], signed=[True], frames=[None], walls=[], plates={}, frame_g=np.zeros((1, 1, 2, 6)), frame_e=np.zeros((1, 1, 2, 6)),
        wall_g=np.zeros((1, 0)), wall_e=np.zeros((1, 0)), pulls=pulls)) for name, pulls in (("M0", {}), ("M1", {5: 100.}), ("M3", {5: 90., 6: 80.}))}
    assert common_design.CommonActions(parts, [0]).pulls == {5: 100., 6: 80.}


def test_the_combination_check_uses_the_zones_and_hoops_of_the_design():
    from components.nbc105 import combination_checks
    payload = _payload()
    place = {i: i for i in range(len(payload["frames"]))}
    actions = _Actions(len(place), rd.brace_pulls(payload, place))
    actions.frame_g[..., 2] = 100.
    beams = rd.design_beams(payload, actions, place)
    uses = [float(u[0]) for u in combination_checks._beams(payload, beams, actions, place)]
    assert len(uses) == 3 and max(uses) <= 1
    middle = next(b for b in beams if b["zone"] == "MIDDLE")
    assert middle["apex_node"] == 2
    actions.frame_e[...] = 0
    actions.bending_sets = lambda *a, **k: (np.zeros((1, 3)), np.zeros(1, int))
    row = dict(middle, hoops=dict(middle["hoops"], use=1.))
    quiet = list(combination_checks._beams(payload, [beams[0], row, beams[2]], actions, place))
    assert float(quiet[1][0]) == pytest.approx(100. / middle["V_brace_pull_kN"])


def test_beam_bars_keep_a_small_margin_for_the_floor_mesh():
    """The 1.5 m mesh gives a little less support moment than a fine one, so the bars are chosen for 0.5% more."""
    _, beams = _beams(_payload())
    assert rd.MESH_MOMENT == 1.005
    assert all(0 < max(b["use_hogging"], b["use_sagging"]) <= 1 / rd.MESH_MOMENT + 1e-9 for b in beams)


def test_hoops_keep_a_small_margin_for_the_loads_that_go_straight_to_the_column_node(monkeypatch):
    """On the 1.5 m mesh the load within 0.75 m of the column centre never passes through the beam. The column face is only 0.55 m away."""
    asked, choose = [], rc.select_beam_hoops
    monkeypatch.setattr(rc, "select_beam_hoops", lambda shear, *a, **k: asked.append(shear) or choose(shear, *a, **k))
    _, beams = _beams(_payload())
    assert rd.MESH_SHEAR == 1.02 and len(asked) == len(beams)
    assert all(v >= 1.02 * max(b["V_analysis_kN"], b["V_capacity_kN"]) - 1e-6 for v, b in zip(asked, beams))
