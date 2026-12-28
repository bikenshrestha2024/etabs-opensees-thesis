"""The search for the shortest useful piece of an earthquake pair."""
import numpy as np
import pandas as pd
import pytest

from components.nonlinear_time_history import peak_window, window_study as s


def _tables(storeys=3):
    """A small shear building: one mode per direction with a straight shape, equal floors of 3 m."""
    z = 3.0 * np.arange(1, storeys + 1)
    rows = []
    for mode, period, x, y in ((1, 2.0, 0, 1), (2, 1.0, 1, 0)):
        for role, px, py in (("master", 5, 4), ("x_min", 0, 0), ("x_max", 10, 8)):
            rows += [dict(mode=mode, period_s=period, node_role=role, x_m=px, y_m=py, z_m=h, ux_raw=x * h, uy_raw=y * h) for h in z]
    mass = (z.sum() ** 2) / (np.square(z).sum() * storeys) * 100
    part = pd.DataFrame(dict(UX_participation_percent=[0, mass], UY_participation_percent=[mass, 0]))
    weights = pd.DataFrame(dict(dead_load_kN=[1000.0] * storeys, other_live_load_kN=[100.0] * storeys, storage_live_load_kN=[0.0] * storeys, height_m=z))
    return pd.DataFrame(rows), part, weights


@pytest.fixture
def model():
    return s.building(*_tables())


def test_the_step_is_exact_for_a_constant_ground_acceleration():
    omega, dt, a = np.array([3.0, 40.0]), .02, 2.0
    step, state = s.exact_step(omega, dt, .05), np.zeros((2, 2))
    for _ in range(50):
        state = np.stack([step[:, i, 0] * state[0] + step[:, i, 1] * state[1] + step[:, i, 2] * a for i in (0, 1)])
    t, wd = 50 * dt, omega * np.sqrt(1 - .05 ** 2)
    exact = -a / omega ** 2 * (1 - np.exp(-.05 * omega * t) * (np.cos(wd * t) + .05 * omega / wd * np.sin(wd * t)))
    assert state[0] == pytest.approx(exact, rel=1e-9)


def test_the_base_shear_of_a_mode_is_its_mass_times_its_acceleration(model):
    mass = 3 * (1000 + 30) / s.GRAVITY_M_S2         # dead 1000 kN and 30% of 100 kN live on each of 3 floors
    assert model.mass_share["X"] == pytest.approx(6 / 7)
    assert model.shapes["X"]["shear"][0, 0] == pytest.approx(6 / 7 * mass * model.omega["X"][0] ** 2)
    assert model.shapes["X"]["drift"][0] == pytest.approx(np.full(3, model.shapes["X"]["drift"][0, 0])), "a straight shape has one drift"
    assert model.span == (10, 8)


def test_a_piece_that_is_the_whole_record_matches_and_a_later_one_starts_from_rest(model):
    rng = np.random.default_rng(1)
    x, y = rng.normal(size=(2, 1500))
    full = s.demands(model, (x, y), .02, [0], 1499, 1499)[0, 0]
    parts = s.demands(model, (x, y), .02, [0, 400], 1499, 100)
    assert (parts[-1, 0] <= full * (1 + 1e-9)).all() and (np.diff(parts, axis=0) >= 0).all()
    alone = s.demands(model, (x[400:], y[400:]), .02, [0], 1000, 100)
    assert parts[9, 1] == pytest.approx(alone[9, 0]), "nothing before the start is felt"


def test_both_directions_act_together(model):
    rng = np.random.default_rng(2)
    x, y = rng.normal(size=(2, 1000))
    names = list(s.QUANTITIES)
    both = s.demands(model, (x, y), .02, [0], 999, 999)[0, 0]
    only = s.demands(model, (x, 0 * y), .02, [0], 999, 999)[0, 0]
    for name in ("Drift, both directions", "Corner column force"):
        assert (both[names.index(name)] > only[names.index(name)]).all()
    assert both[0] == pytest.approx(only[0]) and only[1].max() == 0


def test_showing_too_much_is_as_wrong_as_showing_too_little():
    assert s.match(np.array([.8, 1.0, 1.2, 3.0])) == pytest.approx([.8, 1.0, .8, 0])


def test_a_window_never_starts_on_a_pulse():
    dt, t = .01, np.arange(4000) * .01
    x, y = np.sin(3 * t) * np.exp(-((t - 15) / 5) ** 2), np.sin(3 * t) * np.exp(-((t - 16) / 5) ** 2)
    found = s.quiet_starts((x, y), dt)
    assert len(found) > 5
    assert all(abs(x[k]) / abs(x).max() + abs(y[k]) / abs(y).max() < s.QUIET for k in found)


def test_seconds_go_to_the_pair_that_decides():
    """The first pair has the largest demand and needs 5 s. The second is complete after the shortest length."""
    full = np.stack([np.full((1, 6, 2), 10.0), np.full((1, 6, 2), 4.0)])
    grow = np.minimum(np.arange(1, 17) / 10, 1.0)
    first = np.broadcast_to((10 * grow)[None, :, None, None, None], (1, 16, 1, 6, 2))
    second = np.full((1, 16, 1, 6, 2), 4.0)
    path = s.spend(full, [first, second])
    total, value, gain, steps, at = path[-1]
    assert steps == [10, s.SHORTEST] and value == pytest.approx(1.0) and total == (10 + s.SHORTEST) * s.END_STEP
    assert path[0][2] is None and all(p[2] > 0 for p in path[1:]), "every added second must help"


def test_the_named_windows_hold_the_asked_rule_and_the_chosen_one(monkeypatch):
    from components.inputs import records

    row, dt = peak_window.STUDIED["Kobe"], .01
    series = {}
    for name, at, size in zip("AB", row["peak_s"], row["peak_g"]):
        series[name] = np.zeros(4000)
        series[name][round(at / dt)] = size
    monkeypatch.setattr(records, "_read_peer_text_record", lambda path: (series[path], dt, "g", None))
    found = s.named_windows({"Kobe": ["A", "B"]})
    assert found["2 s before to the ground peak"]["Kobe"] == pytest.approx((1.72, 2.96))
    assert found["Chosen"]["Kobe"] == peak_window.pieces("Kobe", "XY")[0]
    assert found["2 s before to 3 s after"]["Kobe"][0] <= 1.72


def test_the_study_writes_its_tables_and_figures(tmp_path, monkeypatch, model):
    from components.inputs import records

    row, dt, rng = peak_window.STUDIED["Kobe"], .01, np.random.default_rng(3)
    series = {}
    for name, at, size in zip("AB", row["peak_s"], row["peak_g"]):
        series[name] = .05 * rng.normal(size=2500) * np.exp(-((np.arange(2500) * dt - 6) / 4) ** 2)
        series[name][round(at / dt)] = size
    monkeypatch.setattr(records, "_read_peer_text_record", lambda path: (series[path], dt, "g", None))
    linked = {"Kobe": ["A", "B"]}
    named = s.named_windows(linked)
    results = {"Kobe": [s.try_pair(("Kobe", ["A", "B"], model, 1.0, turned, {n: w["Kobe"] for n, w in named.items()})) for turned in (False, True)]}
    full = np.stack([[r["full"] for r in results["Kobe"]]])
    path = s.spend(full, [np.stack([r["tried"] for r in results["Kobe"]])], limit_s=8)
    made, scores = s.write(linked, named, results, path, {"Kobe": results["Kobe"][0]["starts"]}, tmp_path / "new")
    assert {p.name for p in made.iterdir()} == {"Window_Study.xlsx", "01_Sweet_Spot.png", "02_Chosen_Windows.png"}
    assert 0 < scores["Chosen"]["single"] <= 1
    with pytest.raises(FileExistsError):
        s.write(linked, named, results, path, {"Kobe": results["Kobe"][0]["starts"]}, tmp_path / "new")
