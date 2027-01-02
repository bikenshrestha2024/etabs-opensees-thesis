"""The comparison of M0 to M6 in the form and in the reports. [REF docs/source/components/ui/layout_comparison.py.md]"""
import pytest

from components.nonlinear_time_history import layout_effects as effects
from components.ui import layout_comparison as compare
from components.ui import size_results as sizes


def _rows(events=("Kobe", "Gorkha")):
    """M1 to M6 lower the top by 1 to 6 %, and the column force rises by twice as much. D/C ratios do not change."""
    out = []
    for event in events:
        for k in range(7):
            row = {m.key: 100.0 for m in effects.MEASURES} | dict(top_X_mm=100.0 - k, column_force_kN=100.0 + 2 * k)
            out.append(row | dict(run=f"M{k}_{event}", layout=f"M{k}", event=event, direction="XY", part="1", bars="new", start_s="1", length_s="5"))
    return out


def test_first_view_has_one_line_for_every_measure_and_names_the_lowest():
    heads, rows = compare.table(_rows(), compare.VIEWS[0])
    assert heads == ("Measure", "Group", "M1", "M2", "M3", "M4", "M5", "M6", "Lowest") and len(rows) == len(effects.MEASURES)
    assert rows[0] == ("Top displacement X", "Movement", "-1.0", "-2.0", "-3.0", "-4.0", "-5.0", "-6.0", "M6")
    assert next(r for r in rows if r[0].startswith("Column axial"))[-1] == "M0"
    assert next(r for r in rows if r[0] == "Base shear X")[-1] == "—"                                      # no layout changes it


def test_second_view_gives_mean_range_count_and_words():
    heads, rows = compare.table(_rows(), compare.VIEWS[1])
    assert heads == ("System", "Measure", "Mean change (%)", "Lowest (%)", "Highest (%)", "Lower in", "Reading")
    assert ("Conventional outrigger truss", "Top displacement X", "-1.0", "-1.0", "-1.0", "2 of 2", "Lower in every interval") in rows


def test_third_view_shows_both_ways_to_weigh_the_column_force():
    heads, rows = compare.table(_rows(), compare.VIEWS[2])
    assert heads == ("Goal", "M1", "M2", "M3", "M4", "M5", "M6", "Best")
    assert [r[0] for r in rows[-2:]] == ["Mean of all goals", "Mean without the column force"]
    assert rows[-2][-1] == "M0" and rows[-1][-1] == "M6"


def test_sentences_name_the_intervals_the_choice_and_its_price():
    text = " ".join(compare.sentences(_rows()))
    assert "2 intervals" in text and "Kobe XY" in text and "Gorkha XY" in text
    assert "M6 has the lowest movement score" in text and "column" in text
    assert compare.sentences([]) == ["No interval is finished in all seven layouts with equal bars yet."]


def test_sentences_stay_short_and_keep_abbreviations():
    rows = [r | {m.key: 100.0 - 3 * n * int(r["layout"][1]) for n, m in enumerate(effects.MEASURES)} for r in _rows()]
    line = next(t for t in compare.sentences(rows) if t.startswith("Conventional outrigger truss"))
    assert line.count("%") == compare.NAMED and "lowers most: " in line and "D/C ratio, coupling beams (−72.0 %)" in line and " -" not in line and "d/C" not in line


@pytest.mark.parametrize("view", compare.VIEWS)
def test_every_view_draws_with_a_legend(view):
    fig = compare.figure(_rows(), view)
    assert fig.legends or any(ax.get_legend() for ax in fig.axes)
    fig.canvas.draw()
    assert compare.figure([], view).axes == []


def test_results_tab_offers_the_three_views_with_confined_strength():
    assert sizes.VIEWS[-3:] == compare.VIEWS
    assert all(sizes.STRENGTH[v] == sizes.REAL for v in compare.VIEWS) and all(sizes.STRENGTH[v] == sizes.DESIGN for v in sizes.METHODS)
    rows = _rows()
    response = [{k: str(r[k]) for k in ("run", "layout", "event", "direction", "part", "bars", "start_s", "length_s", "top_X_mm", "top_Y_mm", "drift_X_percent", "drift_Y_percent", "base_shear_X_kN", "base_shear_Y_kN")} for r in rows]
    extra = [{k: str(v) for k, v in r.items() if k == "run" or k in {m.key for m in effects.MEASURES}} for r in rows]
    data = dict(Response=response, Layouts=extra, Checks=[])
    assert sizes.table(data, compare.VIEWS[0])[1][0][2] == "-1.0"
    assert len(sizes.table(data, compare.VIEWS[1], "Kobe XY")[1]) > 0 and sizes.table(data, compare.VIEWS[1], "Kobe XY")[1][0][-1] == "One interval only"
    assert sizes.table(data, compare.VIEWS[0], "Landers")[1] == []
