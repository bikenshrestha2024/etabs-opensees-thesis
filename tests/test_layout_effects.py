"""What the outrigger, the belt, the cap and the dampers change in M0 to M6. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
import csv
import math

import pytest

from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history import layout_effects as effects


def _write(path, heads, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        out = csv.writer(file)
        out.writerow(heads)
        out.writerows(rows)


@pytest.fixture
def case(tmp_path):
    """Three saved steps. The first one holds the gravity forces only."""
    saved = tmp_path / "NONLINEAR_RC/XY"
    heads, rows = ["time_s"], [[0.0], [1.0], [2.0]]
    for storey, factor in ((1, 1.0), (12, .5)):
        for group, moment, shear in (("total", (0, 1000, -2000), (0, 300, -500)), ("walls", (0, 600, -500), (0, 350, -400))):
            for name, values, unit in (("MY", moment, "kNm"), ("MX", [2 * v for v in moment], "kNm"), ("VX", shear, "kN"), ("VY", [3 * v for v in shear], "kN")):
                heads.append(f"S{storey}_{group}_{name}_{unit}")
                for row, value in zip(rows, values):
                    row.append(factor * value)
    _write(saved / "Storey_Forces_History.csv", heads, rows)
    _write(saved / "Building_Nonlinear_history.csv", ["time_s", "Storey_1_UX_absolute_accel_m_s2", "Storey_2_UX_absolute_accel_m_s2", "Storey_1_UY_absolute_accel_m_s2", "Storey_2_UY_absolute_accel_m_s2",
                                                     "Storey_1_RZ_rad", "Storey_2_RZ_rad"], [[0, 0, 0, 0, 0, 0, 0], [1, -GRAVITY_M_S2, 2, 1, 1, .001, .002], [2, 1, GRAVITY_M_S2 / 2, 1, -GRAVITY_M_S2 / 4, .001, -.003]])
    _write(saved / "Column_Axial_History.csv", ["time_s", "C1_S1_N_kN", "C2_S1_N_kN"], [[0, 12000, -3000], [1, 12500, -2000], [2, 11000, -3500]])
    _write(saved / "Energy_Balance.csv", ["time_s", "input_kJ", "rayleigh_kJ"], [[0, 0, 0], [2, 1000, 250]])
    _write(saved / "Energy_By_Member_Kind.csv", ["time_s", "Beams_kJ", "Columns_kJ", "Walls_kJ", "Wall steel plates_kJ", "Links_kJ", "Steel braces_kJ", "Dampers_kJ"], [[0] * 8, [2, 200, 100, 100, 20, 7, 30, 50]])
    return tmp_path


def test_measures_of_one_run(case):
    found = effects.measures(case)
    assert found["overturning_X_kNm"] == 2000 and found["overturning_Y_kNm"] == 4000                     # MY bends the building in X
    assert found["core_base_X_kNm"] == 600 and found["core_below_X_kNm"] == 300                           # largest of the walls, at any moment
    assert found["core_share_X_percent"] == 25                                                            # 500 of 2,000 at the moment of the largest total
    assert found["wall_shear_X_kN"] == 400 and found["wall_shear_Y_kN"] == 1200
    assert found["acceleration_X_g"] == 1 and found["acceleration_Y_g"] == .25
    assert found["column_force_kN"] == 1000                                                               # change from gravity, not the whole force
    assert found["twist_mrad"] == 3
    assert found["members_energy_kJ"] == 450 and found["members_share_percent"] == 45                     # without dampers and rigid links
    assert found["damping_share_percent"] == 25 and found["damper_share_percent"] == 5


def test_a_layout_without_dampers_gets_no_share(case):
    saved = case / "NONLINEAR_RC/XY/Energy_By_Member_Kind.csv"
    _write(saved, ["time_s", "Beams_kJ"], [[0, 0], [2, 10]])
    assert effects.measures(case)["damper_share_percent"] is None


def _run(layout, event="Kobe", direction="XY", part="1", bars="new", **values):
    return dict(run=f"{layout}_{event}_{direction}_{part}", layout=layout, event=event, direction=direction, part=part, bars=bars, start_s="1", length_s="5", **values)


def test_only_equal_intervals_and_bars_are_compared():
    rows = [_run("M0", drift=1.0), _run("M1", drift=.9), _run("M0", "Gorkha", drift=2.0), _run("M1", "Gorkha", drift=2.2, bars="paired"), _run("M1", "Landers", drift=5.0), _run("M0", part="2", drift=1.0),
            dict(_run("M1", part="2", drift=3.0), length_s="6")]
    pairs = effects.pairs(rows, "M1", "M0")
    assert [(a["run"], b["run"]) for a, b in pairs] == [("M1_Kobe_XY_1", "M0_Kobe_XY_1")]
    found = effects.change(pairs, "drift")
    assert found["count"] == 1 and math.isclose(found["mean"], -10) and found["lower"] == 1


def test_change_gives_mean_range_and_count_and_leaves_out_missing_values():
    rows = [r for k, (a, b) in enumerate(((1.0, .9), (1.0, .96), (2.0, 2.1), (1.0, None))) for r in (_run("M0", part=str(k), drift=a), _run("M1", part=str(k), drift=b))]
    found = effects.change(effects.pairs(rows, "M1", "M0"), "drift")
    assert found["count"] == 3 and found["lower"] == 2
    assert [round(found[k], 6) for k in ("mean", "low", "high")] == [-3, -10, 5]
    assert effects.change([], "drift") is None


@pytest.mark.parametrize("values, text", (((-5, -3, -4, -2), "Lower in every interval"), ((5, 3, 4, 2), "Higher in every interval"), ((-5, -3, -4, 1), "Mostly lower"), ((5, 3, 4, -1), "Mostly higher"),
                                          ((-5, 5, -4, 4.9), "No clear effect"), ((-.3, -.2, -.1, -.4), "No clear effect"), ((-5, -9, -8, 40), "No clear effect"), ((-5,), "One interval only")))
def test_reading_says_when_an_effect_is_not_clear(values, text):
    rows = [r for k, v in enumerate(values) for r in (_run("M0", part=str(k), drift=100.0), _run("M1", part=str(k), drift=100.0 + v))]
    assert effects.reading(effects.change(effects.pairs(rows, "M1", "M0"), "drift")) == text


def test_belt_cap_and_dampers_take_every_pair_that_differs_only_in_them():
    assert effects.SYSTEMS["Conventional outrigger truss"] == (("M1", "M0"),)
    assert effects.SYSTEMS["Belt truss"] == (("M3", "M1"), ("M4", "M2"))
    assert effects.SYSTEMS["Cap truss"] == (("M5", "M3"), ("M6", "M4"))
    assert effects.SYSTEMS["Damped outrigger"] == (("M2", "M0"),)
    assert effects.SYSTEMS["Dampers in place of steel braces"] == (("M2", "M1"), ("M4", "M3"), ("M6", "M5"))
    rows = [_run(m, top_X_mm=v) for m, v in zip(("M1", "M2", "M3", "M4"), (100.0, 100.0, 90.0, 80.0))]
    found, = [r for r in effects.systems(rows) if r["system"] == "Belt truss" and r["measure"] == "top_X_mm"]
    assert found["intervals"] == 2 and math.isclose(found["mean_percent"], -15) and found["reading"] == "Lower in every interval"


def test_layouts_are_compared_with_m0_only_where_all_seven_are_finished():
    rows = [_run(f"M{k}", top_X_mm=100.0 - k) for k in range(7)] + [_run(f"M{k}", "Gorkha", top_X_mm=100.0 + k) for k in range(6)]
    rows += [_run(f"M{k}", "Landers", top_X_mm=100.0, bars="new" if k else "earlier") for k in range(7)]                          # other bars in M0
    assert effects.complete(rows) == [("Kobe", "XY", "1")]
    found = {r["system"]: r for r in effects.layouts(rows) if r["measure"] == "top_X_mm"}
    assert list(found) == ["M1", "M2", "M3", "M4", "M5", "M6"]
    assert math.isclose(found["M6"]["mean_percent"], -6) and found["M6"]["intervals"] == 1
    assert effects.best(rows)["top_X_mm"] == ("M6", "M5")
    assert effects.complete([]) == [] and effects.layouts([]) == [] and effects.best([]) == {}


def test_best_names_m0_when_every_other_layout_is_worse():
    assert effects.best([_run(f"M{k}", column_force_kN=100.0 + k) for k in range(7)])["column_force_kN"] == ("M0", "M1")


def test_balance_weighs_every_group_once_and_shows_what_the_column_force_changes():
    values = dict(M0=(100.0, 100.0, 100.0, 100.0), M1=(90.0, 80.0, 90.0, 130.0))
    rows = []
    for k in range(7):
        x, y, shear, column = values.get(f"M{k}", (110.0, 110.0, 110.0, 110.0))
        rows.append(_run(f"M{k}", top_X_mm=x, top_Y_mm=y, base_shear_X_kN=shear, column_force_kN=column))
    found = effects.balance(rows)
    assert math.isclose(found["M1"]["Movement"], -15) and math.isclose(found["M1"]["Forces at the base"], -10) and math.isclose(found["M1"]["Column force"], 30)
    assert math.isclose(found["M1"]["all"], 5 / 3) and math.isclose(found["M1"]["without column force"], -12.5)
    assert effects.winner(found, "all") == "M0" and effects.winner(found, "without column force") == "M1"                     # M0 is the line at zero
    assert effects.balance([]) == {}


def test_choice_is_repeated_without_each_interval():
    rows = [_run(f"M{k}", event, top_X_mm=100.0 - (k if event == "Kobe" else (k == 1))) for event in ("Kobe", "Gorkha") for k in range(7)]
    assert effects.steadiness(rows, "all") == {"M1": 1, "M6": 1}


def test_joined_rows_take_each_number_from_its_own_table():
    response = [dict(_run("M1"), top_X_mm="10", top_Y_mm="20", drift_X_percent="1", drift_Y_percent="2", base_shear_X_kN="3", base_shear_Y_kN="4")]
    extra = [dict(run=response[0]["run"], twist_mrad="2.5", damper_share_percent="")]
    checks = [dict(run=response[0]["run"], member=m, use=u) for m, u in (("Beams", ".5"), ("Beams", ".7"), ("Columns", ".6"))]
    row, = effects.joined(response, extra, checks)
    assert row["top_X_mm"] == 10 and row["twist_mrad"] == 2.5 and row["damper_share_percent"] is None
    assert row["use_Beams"] == .7 and row["use_Columns"] == .6 and row["use_Joints"] is None


def test_every_measure_has_a_name_a_unit_and_a_reason():
    assert len({m.key for m in effects.MEASURES}) == len(effects.MEASURES) >= 24
    assert all(m.name and m.group in effects.GROUPS and m.why for m in effects.MEASURES)
    made = {f"{q}_{a}_{u}" for q, u in (("top", "mm"), ("drift", "percent"), ("base_shear", "kN")) for a in "XY"}
    assert made <= {m.key for m in effects.MEASURES}


def test_steel_of_the_trusses_comes_from_the_member_list():
    found = {m: effects.added(m) for m in ("M0", "M1", "M2", "M5", "M6")}
    assert found["M0"] == dict(braces=0, steel_t=0, dampers=0) and found["M2"] == dict(braces=0, steel_t=0, dampers=20)
    area = math.pi / 4 * (.4064 ** 2 - .3664 ** 2)
    assert found["M1"]["braces"] == 20 and math.isclose(found["M1"]["steel_t"], 20 * 4.8415 * area * 7.85, rel_tol=2e-3)
    assert found["M5"]["braces"] == 112 and found["M6"]["braces"] == 72 and found["M6"]["dampers"] == 40
