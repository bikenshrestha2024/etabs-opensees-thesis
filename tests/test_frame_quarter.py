import pytest
from components.nbc105 import frame_quarter as q


def test_reference_is_the_scaled_whole_building_shear():
    assert q.target(120, [70, 140, 125]) == 35
    assert q.target(120, [90, 85, 80]) == 30
    for bad in [[], [90, 85], [1, float("nan"), 2]]:
        with pytest.raises(ValueError):
            q.target(120, bad)


def test_equilibrium_is_not_member_acceptance():
    assert q.verdict([dict(ratio=1.01)]) == "EXCEEDS"
    assert q.verdict([dict(ratio=.95)]) == "WITHIN SCREEN"
    for bad in [[], [dict(ratio=float("nan"))]]:
        with pytest.raises(ValueError):
            q.verdict(bad)


def test_spans_require_columns_at_both_ends():
    d = dict(frames=[dict(nodes=[1, 2], category="COLUMN"), dict(nodes=[3, 4], category="COLUMN"),
                     dict(nodes=[2, 5], category="BEAM"), dict(nodes=[5, 4], category="BEAM"),
                     dict(nodes=[2, 6], category="BEAM")])
    assert q.retained(d, [dict(segments=[2, 3]), dict(segments=[4])]) == {0, 1, 2, 3}


def test_two_studios_and_window_use_one_isolated_solver(tmp_path):
    import sys
    from components.ui.opensees_studio_run_all import frame_quarter_command
    parent = tmp_path / "Study 480"
    assert frame_quarter_command(parent) == [
        sys.executable, "-u", "-X", "utf8", "-m", q.__name__, str(parent), "--open"]


def test_signed_concurrency_without_annex_b():
    # A pair stays signed even if the intact design has a neighbouring brace.
    import numpy as np
    actions = q.design.Actions.__new__(q.design.Actions)
    actions.frame_g = np.full((1, 1, 2, 6), 10.)
    actions.frame_e = np.array([[[[1., -2., 3., 4., 5., 6.]] * 2]])
    actions.names = ["ESM_ULS_E_X_PM_PARALLEL_XEplus"]
    actions.signed = [True]
    actions.adjacent = {}
    values, _ = actions.bending_sets(0, [0, 4, 3], at=.5)
    assert sorted(map(tuple, values)) == [(9., 5., 6.), (11., 15., 14.)]


def test_table_distinguishes_count_and_ratio():
    summary = dict(layout="M0", beams_over=12, columns_over=0, X_peak=1.2, Y_peak=1.4,
                   family="Beam", member="27", check="P-M-T", status="EXCEEDS")
    table = q.page([summary], [dict(layout="M0", axis=a, target_kN=220.) for a in "XY"])
    assert "EXCEEDS" in table and "1.400" in table and "Beam 27" in table
    assert "Members.csv" in table and "Balance.csv" in table


def _actions():
    import numpy as np
    actions = q.design.Actions.__new__(q.design.Actions)
    actions.names = ["ULS_GRAVITY", "ESM_ULS_E_X_PM_PARALLEL_XEplus", "MRSM_ULS_E_X_PM_PARALLEL_XEplus"]
    actions.signed = [True, True, False]
    actions.frame_g, actions.frame_e = np.full((3, 2, 2, 6), 10.), np.full((3, 2, 2, 6), 4.)
    actions.wall_g, actions.wall_e = np.full((3, 1, 2, 6), 7.), np.full((3, 1, 2, 6), 3.)
    return actions


def test_the_design_gets_the_frame_alone_as_extra_combinations():
    import numpy as np
    actions = _actions()
    q.add_cases(actions, {5: 0, 9: 1}, {9}, {"XEplus": np.full((1, 2, 6), 25.)})
    assert actions.names[3:] == ["FRAME25_ULS_E_X_PM_PARALLEL_XEplus"] and actions.signed[3:] == [True]
    q.add_cases(actions, {5: 0, 9: 1}, {9}, {"XEplus": np.full((1, 2, 6), 5.)}, q.SWAY_CASES)
    assert actions.names[4:] == ["FRAME25_PD_ULS_E_X_PM_PARALLEL_XEplus"]
    assert (actions.frame_g[3] == 10.).all() and (actions.wall_g[3] == 7.).all()
    assert (actions.frame_e[3, 1] == 25.).all()                      # a member of the frame
    assert not actions.frame_e[3, 0].any() and not actions.wall_e[3].any()      # a beam that ends on a wall, and the walls
    assert (actions.frame_e[:3] == 4.).all()                         # the whole building stays as it was
    actions.adjacent = {1: 2.}                                       # the brace rule belongs to the whole building
    values, cases = actions.bending_sets(1, [0, 4, 5])
    assert values[cases == 3].max() == 35.


def test_the_share_follows_the_larger_shear_of_the_saved_records(tmp_path):
    import json
    folders = {"ESM_ULS_A": tmp_path / "e", "MRSM_ULS_A": tmp_path / "m", "ULS_GRAVITY": tmp_path / "e"}
    axes = {a: dict(base_shear_kN=v, adopted_s=2.) for a, v in (("X", 400.), ("Y", 300.))}
    for name, extra in (("e", {}), ("m", dict(modal=dict(cases={f"{a}_{s}": dict(scaled_base_shear_kN=v) for a, v in (("X", 390.), ("Y", 360.))
                                                                for s in ("Eminus", "Eplus")})))):
        (tmp_path / name).mkdir()
        (tmp_path / name / q.SOURCE).write_text(json.dumps(dict(model_sha256="abc", esm_axes=axes, site=dict(soil="C"), **extra)))
    source, demands = q.saved_demands(folders, "abc")
    assert demands == {"X": 100., "Y": 90.} and source["site"] == dict(soil="C")
    with pytest.raises(ValueError):
        q.saved_demands(folders, "another model")


def test_second_order_forces_follow_a_cantilever(monkeypatch):
    """One 4 m column with 2,000 kN of floor load and 100 kN sideways: base moment H·h + P·u, u = H / (3EI/h³ - P/h)."""
    import numpy as np
    ops = pytest.importorskip("openseespy.opensees")
    e, i, h, load, push = 3e7, 1e-3, 4., 2000., 100.

    def domain(ops, data, keep, groups, *, second_order=False):
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        xyz = {1: (0., 0., 0.), 2: (0., 0., h)}
        for n, at in xyz.items():
            ops.node(n, *at)
        ops.fix(1, *[1] * 6)
        ops.geomTransf("PDelta" if second_order else "Linear", 1, 0., 1., 0.)
        ops.element("elasticBeamColumn", q.FRAME_SOLVER_TAG_BASE, 1, 2, .5, e, e / 2, i, i, i, 1)
        return [1], xyz

    monkeypatch.setattr(q, "domain", domain)
    data = dict(frames=[dict(category="COLUMN", nodes=[1, 2], properties=dict(A=.5, E=e))])
    got = q.sway_forces(ops, data, {0}, [dict(master_tag=2, master_xyz=(0., 0., h))], [load],
                        {"XEplus": {2: np.array([push, 0., 0., 0., 0., 0.])}})["XEplus"]
    ops.wipe()
    sway = push / (3 * e * i / h**3 - load / h)
    assert abs(got[0, 0, 4:]).max() == pytest.approx(push * h + load * sway, rel=1e-4)
    assert abs(got[0, :, 0]).max() == pytest.approx(0., abs=1.)       # the floor load itself is not counted twice
