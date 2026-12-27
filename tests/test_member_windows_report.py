"""Peak times and intervals of the member study. [REF docs/source/tests/test_member_windows_report.py.md]"""
import json

import numpy as np
import pytest

from components.nonlinear_time_history import member_windows_report as r

LENGTHS, STARTS = np.arange(3, 7.0), np.array([0.0, 5.0, 20.0])


def _share(good):
    """length x start x demand, all poor apart from the listed (length, start, demand)."""
    share = np.full((len(LENGTHS), len(STARTS), 2), .5)
    for n, s, d in good:
        share[n:, s, d] = 1.2
    return share


def test_one_interval_is_used_when_it_shows_everything():
    got = r.one_or_two(_share([(1, 1, 0), (1, 1, 1), (0, 0, 0), (0, 2, 1)]), LENGTHS, STARTS)
    assert got["intervals"] == [(5.0, 4.0)] and got["met"]


def test_two_intervals_are_used_when_no_single_one_is_enough():
    got = r.one_or_two(_share([(1, 0, 0), (0, 2, 1)]), LENGTHS, STARTS)
    assert got["intervals"] == [(0.0, 4.0), (20.0, 3.0)] and got["met"]


def test_two_intervals_never_overlap():
    share = _share([(3, 0, 0), (0, 1, 1)])                  # 0 to 6 s and 5 to 8 s would do, but they overlap
    assert r.one_or_two(share, LENGTHS, STARTS)["share"] == pytest.approx(.5)


def test_the_best_choice_is_returned_and_marked_when_nothing_is_enough():
    got = r.one_or_two(_share([(1, 0, 0)]), LENGTHS, STARTS)
    assert not got["met"] and got["share"] == pytest.approx(.5)


def test_near_peak_times_are_joined_and_the_most_common_comes_first():
    assert r.groups([7.6, 7.8, 37.7, 7.5, 38.1], gap_s=1.0) == [(7.5, 7.8, 3), (37.7, 38.1, 2)]


def _run(tmp_path, layout, case, peak):
    keys = {}
    for order in ("XY", "YX"):
        line = np.zeros((500, 2), "f4")
        line[int(peak / .02), 0], line[int(peak / .02) + 100, 0], line[50, 1] = 10, 9.5, 4
        keys |= {f"Kobe|{order}|value": np.array([10, 6, 4], "f4"), f"Kobe|{order}|time_s": np.array([peak, 3.0, 1.0], "f4"), f"Kobe|{order}|line": line,
                 f"Kobe|{order}|whole": np.ones((2, 2, 2), "f4"), f"Kobe|{order}|parts": np.ones((2, 2, 2), "f4")}
    np.savez(tmp_path / f"Tower_{layout}_{case}.npz", actions=np.array(["Beam shear", "Base shear X"]), action=np.array(["Beam shear", "Beam shear", "Base shear X"]),
             member=np.array(["12", "40", "base"]), storey=np.array([3, 22, 1]), model_sha256=np.array("ab" * 32), periods_s=np.ones(6), lengths_s=np.array([3.0, 4.0]),
             **{"Kobe|starts_s": np.array([0.0, 5.0])}, **keys)


def test_every_layout_and_part_of_the_height_gets_its_peak_time(tmp_path):
    for layout, peak in (("M0", 5.0), ("M1", 5.2)):
        _run(tmp_path, layout, "expected", peak)
    _run(tmp_path, "M0", "softer", 6.8)
    runs = r.gather(tmp_path)
    assert [(x.building, x.layout, x.case) for x in runs] == [("Tower", "M0", "expected"), ("Tower", "M0", "softer"), ("Tower", "M1", "expected")]
    rows = r.peak_rows(runs)
    beam = next(x for x in rows if (x["layout"], x["case"], x["order"], x["action"]) == ("M1", "expected", "XY", "Beam shear"))
    assert beam["peak_s"] == pytest.approx(5.2) and beam["member"] == "12" and beam["storey"] == 3 and beam["also_s"] == "7.2"
    low, high = [x for x in r.height_rows(runs) if (x["layout"], x["order"], x["action"], x["case"]) == ("M0", "XY", "Beam shear", "expected")]
    assert (low["storeys"], low["peak_s"], high["storeys"], high["peak_s"]) == ("1-5", 5, "21-25", 3)
    line = next(x for x in r.summary_rows(rows) if (x["order"], x["action"]) == ("XY", "Beam shear"))
    assert line["from_s"] == pytest.approx(5.0) and line["to_s"] == pytest.approx(5.2) and line["layouts"] == "2 of 2"


def test_the_plan_names_the_records_and_the_exact_seconds(tmp_path):
    chosen = {("Kobe", "XY"): dict(intervals=[(1.28, 6.5), (25.12, 12.5)], share=.96, met=True)}
    r.write_plan(tmp_path / "Intervals.json", chosen, dict(Kobe=dict(A="1" * 64, B="2" * 64)), {("Kobe", "XY", 1): 2, ("Kobe", "XY", 2): 1})
    plan = json.loads((tmp_path / "Intervals.json").read_text(encoding="utf-8"))
    first, second = plan["intervals"]
    assert (first["event"], first["order"], first["part"], first["start_s"], first["duration_s"], first["end_s"]) == ("Kobe", "XY", 1, 1.28, 6.5, 7.78)
    assert (first["rank"], second["rank"]) == (2, 1) and second["part"] == 2 and first["component_in_X"] == "A" and first["record_sha256"]["A"] == "1" * 64


def test_a_later_interval_is_added_only_when_one_interval_misses_a_late_peak(tmp_path):
    _run(tmp_path, "M0", "expected", 5.0)
    run, = r.gather(tmp_path)
    data = {k: run.data[k] for k in run.data.files}
    late = np.array([[[1, .3], [.2, 1]], [[1, .4], [.2, 1]]], "f4")              # length x start x action
    data |= {"Kobe|XY|whole": late, "Kobe|XY|parts": late}
    np.savez(tmp_path / "Tower_M0_expected.npz", **data)
    runs = r.gather(tmp_path)
    got = r.choose(runs, "Kobe")
    assert got["Kobe", "YX"]["intervals"] == [(0.0, 3.0)] and got["Kobe", "YX"]["met"]
    assert got["Kobe", "XY"]["intervals"] == [(0.0, 3.0), (5.0, 3.0)] and got["Kobe", "XY"]["met"]        # both are chosen together
    rows = r.shown(runs, got)
    beam = next(x for x in rows if (x["order"], x["action"]) == ("XY", "Beam shear"))
    assert beam["both"] == 1 and beam["value"] == 10


def test_the_earthquake_with_the_largest_value_comes_first(tmp_path):
    _run(tmp_path, "M0", "expected", 5.0)
    run, = r.gather(tmp_path)
    data = {k: run.data[k] for k in run.data.files}
    data["Kobe|YX|value"] = np.array([8, 6, 4], "f4")
    np.savez(tmp_path / "Tower_M0_expected.npz", **data)
    runs = r.gather(tmp_path)
    first, second = [x for x in r.governing(r.shown(runs, r.choose(runs, "Kobe")), r.peak_rows(runs)) if x["action"] == "Beam shear"]
    assert (first["order"], first["part"], second["order"]) == ("XY", 1, "YX") and second["part"] == pytest.approx(.8) and first["from_s"] == 5


def test_a_second_interval_is_left_out_when_it_adds_little():
    share = _share([])
    share[:, 0], share[:, 2, 0], share[:, 2, 1] = (.95, .91), .5, .94
    assert r.one_or_two(share, LENGTHS, STARTS, worth=.01)["intervals"] == [(0.0, 3.0)]
    assert r.one_or_two(share, LENGTHS, STARTS, worth=.004)["intervals"] == [(0.0, 3.0), (20.0, 3.0)]


def test_a_longer_interval_must_show_enough_more():
    share = _share([])
    share[0, 0], share[3, 0] = .80, .82
    got = r.one_or_two(share, LENGTHS, STARTS, worth=.01)                # 2% for 3 s more
    assert got["intervals"] == [(0.0, 3.0)] and got["share"] == pytest.approx(.8) and got["poorest"] in (0, 1)
    assert r.one_or_two(share, LENGTHS, STARTS, worth=.005)["intervals"] == [(0.0, 6.0)]


def test_one_odd_demand_does_not_decide():
    share = np.full((len(LENGTHS), len(STARTS), 100), .5)
    share[:, 0], share[:, 0, 0] = 1.0, .5                    # one of a hundred demands is shown badly
    share[:, 1], share[:, 1, 0] = .8, .6                     # this start shows that one better and all others worse
    assert r.one_or_two(share, LENGTHS, STARTS)["intervals"] == [(0.0, 3.0)]


def test_the_average_of_all_demands_decides_between_two_equal_worst_cases():
    share = np.full((len(LENGTHS), len(STARTS), 4), .5)
    share[:, 1, 1:] = .9                                     # the poorest demand is the same, the others are shown better
    assert r.one_or_two(share, LENGTHS, STARTS)["intervals"] == [(5.0, 3.0)]


def test_an_interval_runs_on_past_a_peak_that_follows_its_end():
    lengths = np.arange(3, 16.01, .5)
    assert r.past_peaks([(1.0, 5.5)], [3.8, 7.2, 7.8, 9.0], lengths) == [(1.0, 7.5)]              # 7.8 s and 0.3 s more, on the grid of lengths
    assert r.past_peaks([(1.0, 5.5)], [3.8, 9.0], lengths) == [(1.0, 5.5)]                        # 9.0 s is too far away
    assert r.past_peaks([(1.0, 5.5), (7.0, 3.0)], [7.8], lengths) == [(1.0, 5.5), (7.0, 3.0)]     # the next interval has it


def test_the_interval_that_shows_most_of_the_largest_values_is_run_first():
    row = lambda event, action, value, *each: dict(building="T", layout="M0", case="expected", event=event, order="XY", action=action, value=value, each=each, main=each[0], both=max(each))
    rows = [row("Kobe", "Beam shear", 10, .2, .3), row("Kobe", "Base shear X", 4, .5, 1.0), row("Gorkha", "Beam shear", 8, 1.0), row("Gorkha", "Base shear X", 3, .4)]
    got = r.run_order(rows)
    assert [(x["event"], x["part"]) for x in got] == [("Kobe", 2), ("Gorkha", 1), ("Kobe", 1)]
    assert [round(x["average"], 3) for x in got] == [.65, .9, .9] and got[1]["lowest"] == pytest.approx(.8)


def test_the_report_holds_the_intervals_the_times_and_the_commands(tmp_path):
    from openpyxl import load_workbook
    import docx

    done = tmp_path / "runs"
    done.mkdir()
    for layout in ("M0", "M1"):
        _run(done, layout, "expected", 5.0)
    out = r.write(done, tmp_path / "report", dict(Kobe=dict(A="1" * 64, B="2" * 64)), events=("Kobe",))
    assert sorted(p["rank"] for p in json.loads((out / "Intervals.json").read_text(encoding="utf-8"))["intervals"]) == [1, 2]
    names = {p.name for p in out.iterdir()}
    assert {"Peak_Times_and_Intervals.xlsx", "Peak_Times_and_Intervals.docx", "Intervals.json", "Intervals.csv", "Peak_Times.csv", "Peak_Times_by_Height.csv"} <= names
    book = load_workbook(out / "Peak_Times_and_Intervals.xlsx", data_only=True)
    assert book.sheetnames[:2] == ["Intervals", "Peak times"]
    cells = [c.value for row in book["Intervals"].iter_rows() for c in row]
    assert "--event \"Kobe\" --orientation XY --start 0 --duration 3" in cells
    text = "\n".join(p.text for p in docx.Document(out / "Peak_Times_and_Intervals.docx").paragraphs)
    assert "9.3" in text and str(tmp_path) not in text


def test_a_building_that_had_no_part_in_the_choice_is_shown_beside_it(tmp_path):
    from openpyxl import load_workbook
    import docx

    done, other = tmp_path / "runs", tmp_path / "other"
    done.mkdir(), other.mkdir()
    _run(done, "M0", "expected", 5.0)
    _run(other, "M1", "expected", 5.0)
    (other / "Tower_M1_expected.npz").rename(other / "Newer_M1_expected.npz")
    hashes = dict(Kobe=dict(A="1" * 64, B="2" * 64))
    out = r.write(done, tmp_path / "report", hashes, events=("Kobe",), other=other)
    rows = list(load_workbook(out / "Peak_Times_and_Intervals.xlsx", data_only=True)["Other building"].iter_rows(values_only=True))
    assert [x[:3] for x in rows if x[0] == "Newer"] == [("Newer", "Kobe", "XY"), ("Newer", "Kobe", "YX")]
    text = "\n".join(p.text for p in docx.Document(out / "Peak_Times_and_Intervals.docx").paragraphs)
    assert "Newer had no part in the choice" in text
    plain = r.write(done, tmp_path / "plain", hashes, events=("Kobe",))
    assert "Other building" not in load_workbook(plain / "Peak_Times_and_Intervals.xlsx").sheetnames
