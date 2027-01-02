"""Filters above a table of the run form. [REF docs/source/components/ui/table_filters.py.md]"""
import tkinter as tk

import pytest

from components.ui import table_filters as filters

ROWS = [dict(Layout="M0", Earthquake="Kobe", Direction="XY", Storey="2"), dict(Layout="M1", Earthquake="Kobe", Direction="YX", Storey="13"),
        dict(Layout="M1", Earthquake="Chi-Chi", Direction="XY", Storey="13")]


def test_the_rows_that_fit_every_choice_stay():
    assert filters.kept(ROWS, {"Layout": "M1", "Earthquake": "All"}) == ROWS[1:]
    assert filters.kept(ROWS, {"Layout": "M1", "Direction": "XY"}) == ROWS[2:]
    assert filters.kept(ROWS, {"Layout": "M5"}) == []


def test_the_choices_follow_the_rows_and_numbers_are_sorted_as_numbers():
    assert filters.options(ROWS, "Storey") == ["2", "13"]
    assert filters.options(ROWS, "Earthquake") == ["Kobe", "Chi-Chi"]         # the order of the table stays
    assert filters.options([dict(Layout="M5"), dict(Layout="M0")], "Layout") == ["M0", "M5"]


@pytest.fixture
def window():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No Tk display")
    root.withdraw()
    yield root
    root.destroy()


def test_the_bar_keeps_a_choice_while_its_rows_are_there(window):
    calls = []
    bar = filters.Filters(window, ("Layout", "Earthquake"), lambda: calls.append(1))
    bar.offer(ROWS)
    bar.choose(Layout="M1")
    assert calls and [r["Earthquake"] for r in bar.keep(ROWS)] == ["Kobe", "Chi-Chi"]
    bar.offer(ROWS)
    assert bar.value("Layout") == "M1"
    bar.offer(ROWS[:1])                                                       # no M1 left
    assert bar.value("Layout") == "All" and bar.keep(ROWS[:1]) == ROWS[:1]
    bar.choose(Layout="M0", Earthquake="Kobe")
    bar.clear()
    assert bar.keep(ROWS) == ROWS
    with pytest.raises(KeyError):
        bar.choose(Colour="red")


def test_schedule_choices_keep_machine_tags_and_original_rows(window):
    rows = [dict(Bars=tag) for tag in ("latest", "new", "earlier", "paired", "original")]
    bar = filters.Filters(window, ("Bars",), lambda: None)
    bar.offer(rows)
    assert tuple(bar.lists["Bars"]["values"]) == ("All", "Line bars", "Earlier", "Paired", "Original")
    for choice in ("Line bars", "latest", "new"):
        bar.choose(Bars=choice)
        assert bar.value("Bars") == "Line bars"
        assert [r["Bars"] for r in bar.keep(rows)] == ["latest", "new"]
    bar.choose(Bars="Paired")
    assert bar.keep(rows) == [rows[3]]
    bar.offer(rows[:3])
    assert bar.value("Bars") == "All"
