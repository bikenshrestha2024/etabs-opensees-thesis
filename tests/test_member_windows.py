"""Peak times of every member type and the interval of a record that shows them. [REF docs/source/tests/test_member_windows.py.md]"""
from pathlib import Path

import numpy as np
import pytest

from components.linear_time_history.member_check import modal_history
from components.nonlinear_time_history import member_windows as m

DT = .01
TIME = np.arange(0, 12, DT)
PULSE = np.where((TIME > 5) & (TIME < 6.5), 3 * np.sin(2 * np.pi * (TIME - 5) / 1.5), .02 * np.sin(9 * TIME))
PAIR = [PULSE, .4 * PULSE]


def _tower(legs=0, **change):
    omega = np.array([3.0, 8.0])
    unit = np.zeros((2, 1, 2, 6))
    unit[:, 0, 0, 0] = 9.0, 30.0                            # one member, axial force at end I
    values = dict(omega=omega, factors=np.array([[1., .4], [.2, .8]]), unit=unit, residual=np.zeros((2, 1, 2, 6)),
                  phi=np.ones((2, 1, 3)), base=np.ones((2, 2)), leg_shape=np.full((2, legs), .5), leg_residual=np.zeros((2, legs)),
                  leg_local=np.eye(legs) * 1e-6, pull=np.zeros((legs, 1, 2, 6)))
    return m.Tower(**(values | change))


def test_without_dampers_the_modes_follow_the_exact_history():
    got = m.respond(_tower(), PAIR, DT, [0], len(TIME) - 1, damping=.05)
    want = modal_history(np.array([3., 8.]), _tower().factors, PAIR, DT, damping=.05)
    np.testing.assert_allclose(got.modal[:, 0], want[np.round(got.time / DT).astype(int)], atol=1e-9)


def test_a_damper_follows_the_maxwell_law_and_takes_energy_out():
    from scipy.integrate import solve_ivp

    law = dict(Cd=400., alpha=.4, K=2e5)
    tower = _tower(1, omega=np.array([3.0]), factors=np.array([[1.], [0.]]), unit=np.zeros((1, 1, 2, 6)), phi=np.ones((1, 1, 3)),
                   base=np.ones((2, 1)), leg_shape=np.array([[.05]]))
    got = m.respond(tower, PAIR, DT, [0], len(TIME) - 1, damping=.025, law=law)
    soft = 1 / law["K"] + 1e-6

    def rate(t, y):
        force = (.05 * y[0] - y[2]) / soft
        return [y[1], -9 * y[0] - 2 * .025 * 3 * y[1] - np.interp(t, TIME, PULSE) - .05 * force, np.sign(force) * (abs(force) / law["Cd"]) ** 2.5]

    want = solve_ivp(rate, (0, TIME[-1]), [0, 0, 0], method="LSODA", t_eval=got.time, rtol=1e-8, atol=1e-10, max_step=.005).y
    force = (.05 * want[0] - want[2]) / soft
    assert np.abs(got.force[:, 0, 0] - force).max() < .01 * np.abs(force).max()
    assert np.abs(got.stroke[:, 0, 0] - want[2]).max() < .01 * np.abs(want[2]).max()
    free = m.respond(tower._replace(leg_shape=np.zeros((1, 1))), PAIR, DT, [0], len(TIME) - 1, damping=.025, law=law)
    assert np.abs(got.modal).max() < np.abs(free.modal).max()


def test_a_trial_starts_from_rest_at_its_own_sample():
    late = m.respond(_tower(), PAIR, DT, [0, 400], 500, damping=.05)
    alone = m.respond(_tower(), [p[400:] for p in PAIR], DT, [0], 500, damping=.05)
    np.testing.assert_allclose(late.modal[:, 1], alone.modal[:, 0], atol=1e-12)
    assert np.all(late.modal[0] == 0)


def test_the_peak_time_and_the_other_high_moments_are_named():
    time = np.arange(0, 10, .1)
    use = np.exp(-(time - 4) ** 2 * 8) + .93 * np.exp(-(time - 7) ** 2 * 8)
    found = m.moments(time, use[:, None])
    assert found["peak_s"][0] == pytest.approx(4.0) and found["value"][0] == pytest.approx(1.0)
    assert [round(t, 1) for t in found["others_s"][0]] == [7.0]


def _demands(**change):
    unit = np.zeros((2, 3, 2, 6))
    unit[:, 0, :, 4], unit[:, 0, :, 5] = 3., 4.             # beam with both moments
    unit[0, 1, :, 0], unit[1, 1, :, 4] = 1.69, 1.3 ** 3 / 6  # column: 1 MPa from each mode
    unit[0, 2, :, 0], unit[1, 2, :, 5] = 1.2, .4             # pier 2.0 x 0.6 m: 1 MPa from each mode
    tower = _tower(1, unit=unit, residual=np.zeros((2, 3, 2, 6)), pull=np.zeros((1, 3, 2, 6)), phi=np.stack([np.full((2, 3), 1.), np.full((2, 3), 2.)], 1) * [1, 0, 0])
    frames = [dict(object="7", category="BEAM", z_m=8.), dict(object="9", category="COLUMN", z_m=4.)]
    walls = [dict(member="A", kind="PIER", z_high_m=2.5, length_m=2., thickness_m=.6)]
    corner = np.array([[1., 1.], [-1., -1.]])
    return m.demand_rows(tower, frames, walls, [4., 8.], [corner, corner], column_m=1.3)


def test_forces_that_act_together_are_joined_before_the_peak_is_read():
    d = _demands()
    state = np.zeros((2, 1, 2), "f4")
    state[1, 0] = 1., -1.
    found = m.Response(np.array([0, .01]), state, state, np.zeros((2, 1, 2)), np.full((2, 1, 1), -7.), np.full((2, 1, 1), .03), np.zeros((2, 1, 1)))
    value, at = m.largest(d, found, [2])
    name = [f"{a}|{w}" for a, w in zip(d.action, d.member)] + ["Damper force|0", "Damper stroke|0"]
    got = dict(zip(name, value[0]))
    assert got["Beam moment|7"] == 0                         # the two modes cancel
    assert got["Column axial force and both moments|9"] == pytest.approx(2.)
    assert got["Wall axial force and moment|A"] == pytest.approx(2.)
    assert got["Damper force|0"] == 7 and got["Damper stroke|0"] == pytest.approx(.03)
    assert at[0][name.index("Wall axial force and moment|A")] == 1


def test_every_demand_knows_its_storey_and_a_choice_keeps_the_order():
    d = _demands()
    assert {(a, int(s)) for a, s in zip(d.action, d.storey) if a[:4] in ("Beam", "Wall")} == {("Beam moment", 2), ("Beam shear", 2), ("Wall shear and plate", 1), ("Wall axial force and moment", 1)}
    rng = np.random.default_rng(1)
    found = m.Response(np.arange(5) * .01, *(rng.normal(size=(5, 2, n)).astype("f4") for n in (2, 2, 2, 1, 1, 1)))
    whole = m.largest(d, found, [2])[0]
    pick = [3, 8, len(d.action), len(d.action) + 1]
    np.testing.assert_allclose(m.largest(d, found, [2], only=pick, block=1)[0], whole[:, pick], rtol=1e-6)


def test_a_softened_mode_follows_its_curve_and_aims_at_the_earlier_peak():
    soft = m.Softening(np.array([0]), np.array([1.0]), .25, .5)
    mode, path = m._Peaks((1, 1), soft), []
    for u in (.5, 1., 3., 2., -1., -2., 3., 4.):
        path.append(round(float(mode.move(np.array([[u]]))[0, 0]), 4))
    unload = 1 / 3 ** .5
    zero = 3 - 1.5 / unload                                                    # displacement where the force is back at zero
    assert path[:3] == [.5, 1., 1.5]
    assert path[3] == pytest.approx(1.5 - unload, abs=1e-4)
    assert path[4] == pytest.approx(-1.0) and path[5] == pytest.approx(-1.25)   # the other side was still new
    assert path[6] == pytest.approx(1.5) and path[7] == pytest.approx(1.75)     # back to the earlier peak, then on along the curve
    assert zero < 3


def test_softening_changes_nothing_before_the_bend_and_slows_the_building_after_it():
    tower = _tower()
    wide = m.Softening(np.array([0]), np.array([1e6]), .3, .3)
    plain, same = (m.respond(tower, PAIR, DT, [0], len(TIME) - 1, soft=s) for s in (None, wide))
    np.testing.assert_allclose(same.modal[::1], plain.modal[: len(same.modal)], atol=2e-4)
    low = m.respond(tower, PAIR, DT, [0], len(TIME) - 1, soft=wide._replace(limit=np.array([.05])))
    crossings = lambda r: (np.diff(np.sign(r.modal[700:, 0, 0])) != 0).sum()
    assert crossings(low) < crossings(plain)
    assert np.abs(low.strength[:, 0, 0]).max() < np.abs(low.modal[:, 0, 0]).max()


def _found(tower):
    return dict(height_m=[4.0] * tower.phi.shape[1], corners_m=[[[3, 2], [-3, 2], [3, -2], [-3, -2]]] * tower.phi.shape[1])


def test_the_bend_of_every_softened_mode_lies_at_the_same_storey_drift():
    tower = _tower()
    soft = m.softening(tower, _found(tower), drift=.002, modes=1)
    corners = np.array(_found(tower)["corners_m"][0], float)
    shape = tower.phi[0] * soft.limit[0]
    x, y = shape[:, None, 0] - shape[:, None, 2] * corners[None, :, 1], shape[:, None, 1] + shape[:, None, 2] * corners[None, :, 0]
    drift = max(np.abs(np.diff(z, axis=0, prepend=0)).max() / 4 for z in (x, y))
    assert drift == pytest.approx(.002)


def test_a_softened_mode_gives_its_lower_force_to_members_and_its_full_movement_to_drifts():
    state, half = np.full((2, 1, 1), 2.0, "f4"), np.full((2, 1, 1), 1.0, "f4")
    none, ground = np.zeros((2, 1, 0), "f4"), np.zeros((2, 1, 2), "f4")
    found = m.Response(np.array([0, .01]), state, half, ground, none, none, none)
    rows = np.array([[3, 0, 0], [3, 0, 0]], "f4")
    demands = m.Demands(rows, np.array([0, 1]), np.array([False, False]), ["Beam shear", "Storey drift X"], ["a", "b"], np.array([1, 1]))
    np.testing.assert_allclose(np.concatenate(list(m.histories(demands, found)), 2)[0, 0], [3, 6])


def test_the_demands_that_lead_are_picked_in_every_part_of_the_height():
    action, storey = ["Beam shear"] * 6 + ["Base shear X"], np.array([1, 2, 3, 23, 24, 25, 1])
    assert set(m.leaders(np.array([5, 9, 7, 1, 2, 3, 4.0]), action, storey, bands=2, top=2)) == {1, 2, 4, 5, 6}


def test_a_trial_is_compared_with_the_full_record_by_action_and_by_height():
    tower, starts, lengths = _tower(), np.array([0, 200]), np.array([1.0, 3.0])
    demands = m.Demands(np.array([[1, 0, 0]], "f4"), np.array([0]), np.array([False]), ["Beam shear"], ["a"], np.array([1])) if len(tower.omega) == 1 else \
        m.Demands(np.eye(len(tower.omega), len(tower.omega) + 2 + tower.leg_shape.shape[1], dtype="f4"), np.arange(len(tower.omega)),
                  np.zeros(len(tower.omega), bool), ["Beam shear"] * len(tower.omega), list("ab")[:len(tower.omega)], np.arange(1, len(tower.omega) + 1))
    full = m.respond(tower, PAIR, DT, [0], len(TIME) - 1)
    top = m.largest(demands, full)[0][0]
    whole, parts = m.shares(tower, demands, (), PAIR, DT, starts, lengths, top, np.arange(len(top)), bands=2)
    assert whole.shape == (2, 2, 1) and parts.shape == (2, 2, 1)
    assert (whole[1] >= whole[0] - 1e-6).all() and (parts <= whole + 1e-6).all()
    inside = np.abs(full.modal[full.time <= 1.0 + 1e-9, 0]).max(0)
    assert whole[0, 0, 0] == pytest.approx(inside.max() / top.max(), rel=2e-2)


def test_a_long_record_keeps_the_starts_with_the_strongest_shaking_after_them():
    time = np.arange(0, 80, DT)
    quake = np.sin(7 * time) * np.exp(-((time - 40) / 6) ** 2) + .05 * np.sin(5 * time)
    some, every = m.search_starts([quake, quake], DT, most=8), m.search_starts([quake, quake], DT, most=500)
    assert len(some) == 8 < len(every) and set(some) <= set(every) and (np.diff(some) > 0).all()
    assert ((some * DT > 24) & (some * DT < 44)).all()


def test_every_frame_piece_gets_its_height_and_a_changed_order_is_refused():
    raw = dict(nodes={"1": [0, 0, 0.0], "2": [0, 0, 4.0], "3": [6, 0, 4.0]},
               frames=[dict(object="7", category="COLUMN", nodes=[1, 2], properties=dict(A=1.69)), dict(object="8", category="BEAM", nodes=[2, 3], properties=dict(A=.84))])
    frames = [dict(tag=100001, object="7", category="COLUMN"), dict(tag=100002, object="8", category="BEAM")]
    got = m.place(frames, raw)
    assert [f["z_m"] for f in got["frames"]] == [4, 4] and got["column_m"] == 1.3
    with pytest.raises(ValueError, match="order"):
        m.place([dict(frames[1], tag=100001)], raw)


def test_the_solver_pulls_both_ends_of_a_leg_towards_each_other():
    from components.nbc105 import linear_foundation_combinations as solver

    along = solver._leg_directions([(1, 2)], {1: (0, 0, 0), 2: (3, 0, 4)})
    np.testing.assert_allclose(along, [[.6, 0, .8]])
    load = solver._leg_pull((1, 2), along[0])
    np.testing.assert_allclose(load[1], [.6, 0, .8, 0, 0, 0])
    np.testing.assert_allclose(load[2], -load[1])


def test_the_rows_of_the_legs_are_split_from_the_member_rows():
    from components.nbc105 import linear_foundation_combinations as solver

    values = np.arange(2 * 5 * 6.0).reshape(2, 5, 6)
    members, stretch = solver._split_legs(values, 2)
    assert members.shape == (2, 3, 6)
    np.testing.assert_allclose(stretch, values[:, 3:, 0])
    assert solver._split_legs(values, 0)[0] is values


def test_the_command_line_saves_the_modes_and_runs_every_layout_and_case(tmp_path, monkeypatch, capsys):
    from components.nonlinear_time_history import window_study

    for name in ("M0", "M6", "Other"):
        (tmp_path / "Tower" / "Cases" / name).mkdir(parents=True)
    monkeypatch.setattr(m, "save_modes", lambda root, target, site=None: Path(target).parent.mkdir(parents=True, exist_ok=True) or np.savez(target, x=1) or target)
    assert m.main(["modes", str(tmp_path / "Tower" / "Cases"), str(tmp_path / "work"), "--name", "Tower"]) == 0
    assert sorted(p.name for p in (tmp_path / "work" / "modes").iterdir()) == ["Tower_M0.npz", "Tower_M6.npz"]
    asked = []
    monkeypatch.setattr(window_study, "_records", lambda root: {"Kobe": ["A", "B"]})
    monkeypatch.setattr(m, "run_layout", lambda path, records, case, target, events=None: asked.append((Path(target).name, case, events)) or target)
    (tmp_path / "work" / "runs").mkdir()
    (tmp_path / "work" / "runs" / "Tower_M0_expected.npz").write_text("")                  # finished before
    assert m.main(["find", str(tmp_path / "work"), "--records", str(tmp_path), "--case", "expected", "--case", "softer", "--workers", "0"]) == 0
    assert sorted(asked) == [("Tower_M0_softer.npz", "softer", None), ("Tower_M6_expected.npz", "expected", None), ("Tower_M6_softer.npz", "softer", None)]
