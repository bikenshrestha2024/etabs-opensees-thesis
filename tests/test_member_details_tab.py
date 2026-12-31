"""The tab with strengths, cover, bars, drawings and curves of every member. No solver is started."""
from __future__ import annotations

import tkinter as tk
from concurrent.futures import Future
from pathlib import Path
from tkinter import ttk

import pytest

from components.nbc105 import member_details as details
from components.ui import member_details_tab as mdt
from components.ui import member_drawings as drawings


class Now:
    """Does the work at once, in place of the worker thread."""

    def submit(self, call, *args):
        done = Future()
        done.set_result(call(*args))
        return done


@pytest.fixture
def tab(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("No display")
    root.withdraw()
    book = ttk.Notebook(root)
    monkeypatch.setattr(mdt, "finished", lambda outputs: [dict(name="run_a", layout="M5", event="Gorkha", orientation="XY", part=1, root=tmp_path), dict(name="run_b", layout="M0", event="Kobe", orientation="YX", part=1, root=tmp_path)])
    monkeypatch.setattr(mdt.member_loops, "folder", lambda root, name, way: tmp_path / name)
    calls = []
    monkeypatch.setattr(mdt.member_loops, "read", lambda place, member, zone, run: calls.append((place.name, member["member"], zone, run)) or None)
    made = mdt.MemberDetails(book, tmp_path, Now())
    made.calls = calls
    yield made
    root.destroy()


def cells(tab):
    return {tuple(tab.data.item(i, "values")[:2]): tab.data.item(i, "values")[2] for i in tab.data.get_children()}


def test_every_family_can_be_chosen_and_shows_its_strengths(tab):
    tab.open()
    assert tuple(tab.boxes["Type"]["values"]) == ("Beam", "Column", "Shear wall", "Coupling beam")      # M0 has no braces and no dampers
    found = cells(tab)
    assert found["Concrete", "Cube strength (grade)"] == "45 MPa (M45)" and found["Concrete", "Cylinder strength, unconfined"].startswith("36 MPa")
    assert ("Concrete", "Confined strength inside the hoops") in found and ("Cover", "Clear cover to the hoop") in found
    tab.choose(Layout="M5")
    assert "Steel brace" in tab.boxes["Type"]["values"]
    tab.choose(Type="Steel brace")
    assert cells(tab)["Size", "Round tube"] == "406.4 × 20 mm" and tab.values["Storey"].get() == "13"


def test_the_choices_follow_the_layout_and_the_type(tab):
    tab.open()
    tab.choose(Layout="M6", Type="Damper", Storey="25")
    names = tab.boxes["Member"]["values"]
    assert set(names) == {m["member"] for m in details.members("M6", "Damper", 25)} and str(tab.boxes["Zone"]["state"]) == "disabled"
    tab.choose(Layout="M0")                                                   # no dampers here, so the first type is shown
    assert tab.values["Type"].get() == "Beam" and str(tab.boxes["Zone"]["state"]) == "readonly"


def test_a_storey_stays_when_only_the_layout_changes(tab):
    tab.open()
    tab.choose(Type="Column", Storey="7")
    name = tab.values["Member"].get()
    tab.choose(Layout="M4")
    assert (tab.values["Storey"].get(), tab.values["Member"].get()) == ("7", name)


def test_only_finished_runs_of_the_layout_are_offered(tab):
    tab.open()
    assert list(tab.boxes["Earthquake run"]["values"]) == [mdt.NO_RUN, "M0 Kobe YX"]
    tab.choose(Layout="M5", Type="Beam", View="Hysteresis")
    assert tab.values["Earthquake run"].get() == mdt.NO_RUN and not tab.calls
    tab.choose(**{"Earthquake run": "M5 Gorkha XY"})
    assert tab.calls[-1][0] == "run_a" and tab.calls[-1][2:] == ("START", "M5 Gorkha XY")
    assert "no record" in tab.note.cget("text")


def test_nothing_is_drawn_before_the_tab_is_opened(tab):
    assert tab.canvas is None and not tab.data.get_children()


def test_the_sheet_scales_with_the_window(tab):
    tab.open()
    for width, height in ((1000, 600), (1500, 800), (700, 700)):
        tab.fit(tab.figure, tab.canvas, drawings.SHEET["Overview"], width, height)
        inches = tab.figure.get_size_inches()
        assert tab.figure.dpi * inches[0] == pytest.approx(width) and tab.figure.dpi * inches[1] == pytest.approx(height)
        assert inches[0] >= 9.8 - 1e-6 and inches[1] >= 8.6 - 1e-6           # never less room than the drawings need


def test_the_picture_can_be_saved(tab, tmp_path):
    tab.open()
    tab.choose(View="Section")
    target = tmp_path / "beam.png"
    tab.save(target)
    assert target.stat().st_size > 5000


def test_the_report_opens_from_the_tab(tab, monkeypatch):
    opened = []
    monkeypatch.setattr(mdt.os, "startfile", opened.append, raising=False)
    tab.report("xlsx"), tab.report("docx")
    assert [Path(p).name for p in opened] == ["Member_Details_M0-M6.xlsx", "Member_Details_M0-M6.docx"] and all(Path(p).is_file() for p in opened)
    monkeypatch.setattr(mdt, "REPORT", Path("missing"))
    tab.report("xlsx")
    assert len(opened) == 2 and "not found" in tab.note.cget("text").lower()
