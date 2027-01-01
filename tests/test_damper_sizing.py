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


def test_dampers_in_two_storeys_name_the_storey_of_each_largest_value(tmp_path):
    """In M6 the largest force can be at the cap level and the largest stroke at the outrigger level."""
    from components.nonlinear_time_history.record_demands import damper_demands

    legs = [dict(leg, axis="Y", storey=storey) for leg, storey in zip(_legs(), (13, 13, 25, 25))]
    row, = sizing.demand_rows("M6", legs, {700: (1396., .0161), 701: (1300., .010), 702: (1869., .0155), 703: (1700., .009)}, "past run")
    assert (row["storey"], row["force_storey"], row["stroke_storey"]) == ("13 and 25", 25, 13)
    result = tmp_path / "NONLINEAR_RC" / "XY"
    result.mkdir(parents=True)
    (tmp_path / "Inputs.json").write_text(json.dumps(dict(layout="M6", devices=legs, plan=dict(event="Chi-Chi", orientation="XY", limit_state="ULS"))), encoding="utf-8")
    (result / "Device_Demand_Summary.csv").write_text(
        "element_tag,peak_force_kN,peak_displacement_m\n700,1396,0.0161\n701,1300,0.010\n702,1869,0.0155\n703,1700,0.009\n", encoding="utf-8")
    force, stroke = damper_demands(tmp_path)
    assert force[:3] == ("damper_force", "25", "Y") and force[3:] == (pytest.approx(row["design_force_kN"]), 3000)
    assert stroke[:3] == ("damper_stroke", "13", "Y") and stroke[3:] == (pytest.approx(1.3 * 16.1 + 10), 125)


def test_a_leg_without_a_recorded_force_stops_the_table():
    with pytest.raises(ValueError, match="703"):
        sizing.demand_rows("M2", _legs(), {700: (1., 0.), 701: (1., 0.), 702: (1., 0.)}, "past run")


@pytest.mark.parametrize("problem", [
    "duplicate row", "duplicate assignment", "extra", "partial", "nonfinite", "negative",
    "wrong frame", "wrong kind", "wrong direction", "wrong event", "missing sample count", "missing row", "valid",
])
def test_saved_device_table_requires_one_matching_row_per_leg(tmp_path, problem):
    folder = tmp_path / "NONLINEAR_RC" / "XY"
    folder.mkdir(parents=True)
    legs = _legs()
    if problem == "duplicate assignment":
        legs.append(legs[0])
    card = dict(layout="M2", devices=legs,
                plan=dict(event="Kobe", orientation="YX" if problem == "wrong direction" else "XY", limit_state="ULS"))
    (tmp_path / "Inputs.json").write_text(json.dumps(card))
    summary = dict(completion_gate=dict(accepted_states=100), pair_id="Kocaeli" if problem == "wrong event" else "Kobe")
    (folder / "Case_Summary.json").write_text(json.dumps(summary))
    records = [[str(700+n), str(n), "FVD", "100", "1000", "0.01"] for n in range(4)]
    if problem == "duplicate row":
        records.append(["700", "0", "FVD", "100", "1", "0.001"])
    if problem == "extra":
        records.append(["704", "4", "FVD", "100", "100", "0.01"])
    if problem == "missing row":
        records.pop()
    for issue, column, value in [("partial", 3, "99"), ("nonfinite", 4, "nan"), ("negative", 5, "-0.01"),
                                 ("wrong frame", 1, "other"), ("wrong kind", 2, "BRB"), ("missing sample count", 3, "")]:
        if issue == problem:
            records[1][column] = value
    (folder / "Device_Demand_Summary.csv").write_text(
        "element_tag,source_frame,device_kind,samples,peak_force_kN,peak_displacement_m\n"
        + "".join(",".join(row) + "\n" for row in records))
    if problem == "valid":
        assert len(sizing.run_rows(tmp_path)) == 2
    else:
        with pytest.raises(ValueError):
            sizing.run_rows(tmp_path)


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


def test_published_r90_grid_retains_refined_envelope():
    from components.sections import retained_fvd
    values = {r["layout"]: r for r in retained_fvd.grid() if r["cd"] == 5200}
    assert set(values) == {"M2", "M4", "M6"}
    assert values["M4"]["reserve"] == pytest.approx(2716.421165)
    assert values["M2"]["travel"] == pytest.approx(48.958664)
    assert all(row["eligible"] for row in values.values())


def test_r90_selection_requires_matching_inputs(tmp_path, monkeypatch):
    import hashlib
    from types import SimpleNamespace
    from components.model.outrigger_layout import LOADS
    from components.model.common_sections import DAMPER
    from components.sections import retained_fvd as source

    root = tmp_path / "M2"
    root.mkdir()
    case = SimpleNamespace(root=root, model_sha256="aa", config_sha256="bb")
    legs = [dict(tag=1, parameters=DAMPER, node_i=123, node_j=456, storey=13)]
    case.payload = {"nodes": {"456": [1, 2, 49.4]}}
    receipt = dict(proposed=legs, active=False, layout="M2", selected=DAMPER,
                   identity=dict(model_sha256="aa", config_sha256="bb"))
    path = source.review_path(root, "aa")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(receipt))
    placement = hashlib.sha256(json.dumps(legs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    (root / LOADS).write_bytes(b"loads")
    table = ("layout,model,config,loads,placement,legs,Cd,K,alpha,peak_kN,stroke_mm,design_kN,travel_mm\n"
             f"M2,aa,bb,{hashlib.sha256(b'loads').hexdigest()},{placement},1,5200,{DAMPER['K']},0.4,2000,29,2800,49\n")
    monkeypatch.setattr(source, "REPORT", root)
    monkeypatch.setattr(source, "SELECTION_SHA", hashlib.sha256(table.encode()).hexdigest())
    (root / "Selection.csv").write_text(table)
    row, = sizing.case_rows(case, include_latest=False)
    assert (row["design_force_kN"], row["design_stroke_mm"], row["z_m"]) == (2800, 49, 49.4)
    case.config_sha256 = "other"
    assert source.selection(case) is None
    case.config_sha256 = "bb"
    legs[0]["node_i"] = 789
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="work points"):
        source.selection(case)
    (root / LOADS).write_bytes(b"other")
    with pytest.raises(ValueError, match="load audit"):
        source.selection(case)
    (root / "Selection.csv").write_text(table.replace("2800", "1800"))
    with pytest.raises(ValueError, match="Restore"):
        source.selection(case)


def test_retained_member_review_stays_separate_from_device_sizing():
    from components.sections import retained_fvd
    import csv
    with (retained_fvd.REPORT / "Selection.csv").open(encoding="utf8") as stream:
        record = next(r for r in csv.DictReader(stream) if r["layout"] == "M5")
    note = retained_fvd.label(record)
    assert "0.987" in note and "1.802" in note
    with pytest.raises(ValueError, match="disagree"):
        retained_fvd.column_review(dict(record, loads="different"))
    assert "MRSM" in note and "#90" in note and "#110" in note and "1.018" in note
    assert "MRSM" not in retained_fvd.label(dict(layout="M0", legs="0"))
