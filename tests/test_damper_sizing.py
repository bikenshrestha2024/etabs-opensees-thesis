"""Size of the fluid viscous dampers against their largest force and stroke."""
import json

import pytest

from components.sections import damper_sizing as sizing

CARD = dict(Cd=5200., K=362478., alpha=.4)


def _legs():
    return [dict(tag=700 + n, axis=axis, storey=13, node_i=n, node_j=90 + n // 2, source_frame=str(n), parameters=CARD)
            for n, axis in enumerate(("X", "X", "Y", "Y"))]


def test_design_force_adds_the_property_and_speed_margins():
    """1.15 x Cd x (1.3 v)^0.4, with v taken from the recorded force so that the series spring does not raise it."""
    assert sizing.design_force(1874., CARD) == pytest.approx(1.15 * 1.3 ** .4 * 1874.)
    assert sizing.piston_speed(5200., CARD) == pytest.approx(1.)


def test_one_row_per_direction_with_the_hardest_worked_leg():
    demand = {700: (1500., .015), 701: (1800., .012), 702: (2600., .020), 703: (100., .001)}
    x, y = sizing.demand_rows("M2", _legs(), demand, "past run")
    assert (x["axis"], x["legs"], x["peak_force_kN"], x["peak_stroke_mm"]) == ("X", 2, 1800., 15.)
    assert x["design_force_kN"] == pytest.approx(sizing.design_force(1800., CARD)) and x["design_stroke_mm"] == pytest.approx(1.3 * 15 + 10)
    assert x["use"] == pytest.approx(x["design_force_kN"] / 3000) and x["reason"] == ""
    assert y["use"] > 1 and y["reason"] == "FORCE_ABOVE_RATING"
    assert x["beam_pull_each_side_kN"] == pytest.approx(x["design_force_kN"] * 3 / sizing.LEG_LENGTH)      # two legs, shared by two beam halves
    assert x["post_axial_kN"] == pytest.approx(x["design_force_kN"] * 3.8 / sizing.LEG_LENGTH)


def test_a_leg_without_a_recorded_force_stops_the_table():
    with pytest.raises(ValueError, match="703"):
        sizing.demand_rows("M2", _legs(), {700: (1., 0.), 701: (1., 0.), 702: (1., 0.)}, "past run")


def test_a_saved_run_gives_force_and_stroke_by_leg(tmp_path):
    result = tmp_path / "NONLINEAR_RC" / "XY"
    result.mkdir(parents=True)
    (tmp_path / "Inputs.json").write_text(json.dumps(dict(layout="M2", devices=_legs(), plan=dict(event="Kobe", orientation="XY", limit_state="ULS"))), encoding="utf-8")
    (result / "Device_Demand_Summary.csv").write_text(
        "element_tag,peak_force_kN,peak_displacement_m\n" + "".join(f"{700 + n},{1000 + n},0.01\n" for n in range(4)), encoding="utf-8")
    rows = sizing.run_rows(tmp_path)
    assert [(r["axis"], r["peak_force_kN"]) for r in rows] == [("X", 1001.), ("Y", 1003.)]
    assert rows[0]["demand_from"] == "Nonlinear run, Kobe XY ULS"


def test_study_row_uses_the_reviewed_grid():
    review = dict(layout="M2", proposed=_legs(), selected=CARD, grid=[
        dict(layout="M2", cd=5200., force=2645., travel=41.75, reserve=2938., eligible=True), dict(layout="M4", cd=5200., force=1., travel=1., reserve=1., eligible=True)])
    row, = sizing.study_rows(review)
    assert (row["axis"], row["legs"], row["design_force_kN"]) == ("X and Y", 4, 2938.)
    assert row["design_stroke_mm"] == pytest.approx(1.3 * 31.75 + 10) and row["use"] == pytest.approx(2938 / 3000)
    assert sizing.study_rows(dict(review, proposed=[])) == []
