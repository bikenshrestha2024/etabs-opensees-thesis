"""Form 46 diagnostic review. [REF docs/source/tests/test_acceptance_panel.py.md]"""
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

import pytest

from components.ui import acceptance_panel as panel


def test_ratios_and_zero():
    for field in ("Demand D/C", "Ratio", "RC ratio", "Plate ratio"):
        assert panel._over({field: "1.00004"})
        for value in (1, 0, None, "", "unavailable"):
            assert not panel._over({field: value})
    assert not panel._over({"Load": 3000})
    assert panel._cell(0.0) == "0"
    assert panel._cell(None) == "—"


@pytest.mark.parametrize("number, text", [(0, "0.00000"), (1, "1.00000"), (.7710032, "0.77100"),
                                          ("1.000001", "1.000001"), (.999999, "0.999999")])
def test_review_ratios_preserve_crossings(number, text):
    assert panel._ratio_cell(number) == text


@pytest.fixture
def screen(monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(str(exc))
    root.withdraw()
    try:
        book = ttk.Notebook(root)
        book.add(ttk.Frame(book), text="Other")
        book.pack()
        calls = []
        rows = [dict(Layout="M0", Interval="Kobe XY 1", Bars="earlier", Run="A", Ratio=0),
                dict(Layout="M1", Interval="Kobe YX 2", Bars="latest", Run="B", Ratio=1.00004)]
        def read():
            calls.append(1)
            return {"Decision": rows, "Transfer": [dict(rows[1], Location="S1")],
                    "Member assessment": [dict(rows[0],Member="Beam",Status="Proxy only"),
                                          dict(rows[1],Member="Column",Status="Above reference")]}
        monkeypatch.setattr(panel, "_load", read)
        monkeypatch.setattr(panel, "Thread", lambda target, args, daemon: SimpleNamespace(start=lambda: target(*args)))
        view = panel.AcceptancePanel(book)
        view.refresh()
        assert not calls
        book.select(view.box)
        view._selected()
        view._finish()
        assert calls == [1]
        yield view
    finally:
        root.destroy()


def test_filter_details_and_copy(screen, monkeypatch):
    view = screen
    assert len(view.tree.get_children()) == 2
    assert tuple(view.bars["values"]) == ("All", "Earlier", "Line bars")
    assert view.tree.set("1", "Bars") == "Line bars"
    assert "over" in view.tree.item("1", "tags")
    view.layout.set("M1")
    view.interval.set("Kobe YX 2")
    view.bars.set("Line bars")
    view.table.set("Transfer")
    view._filter()
    assert len(view.tree.get_children()) == 1
    assert "S1" in view.detail.get("1.0", "end")
    copied = []
    monkeypatch.setattr(view.box, "clipboard_clear", lambda: None)
    monkeypatch.setattr(view.box, "clipboard_append", copied.append)
    view._copy()
    assert "Location" in copied[0] and "S1" in copied[0] and "1.00004" in copied[0]
    assert "Line bars" in copied[0] and view._row()["Bars"] == "latest"
    view.bars.set("earlier")
    view._filter()
    assert not view.tree.get_children()
    assert "S1" not in view.detail.get("1.0", "end")
    assert "No matching" in view.note.get()


def test_member_filter_is_specific_to_assessment(screen):
    screen.table.set("Member assessment")
    screen.member.set("Beam")
    screen._filter()
    assert len(screen.rows)==1 and "review" in screen.tree.item("0","tags")
    screen.table.set("Decision")
    screen._filter()
    assert len(screen.rows)==2 and screen.member.instate(["disabled"])
    screen.table.set("Member assessment")
    screen._reset()
    assert len(screen.rows)==2 and screen.member.get()=="All"


def test_building_review_project_and_reference_counts(screen, monkeypatch):
    saved = {"Layout": "M1", "Interval": "Kobe YX 2", "Bars": "latest", "Design": "Open",
             "Project D/C": .771003212345678, "Net RC D/C": 1.000001, "FVD force D/C": None,
             "Whole wall D/C": .93826, "Tension path D/C": 1.03, "Section review": "Matched",
             "Evidence": "Short interval · transfer and native strains"}
    quick = {**saved, "Layout": "M2", "Net RC D/C": None, "Evidence": "Quick summary only"}
    pending = {**quick, "Layout": "M4", "Whole wall D/C": None, "Tension path D/C": None,
               "Section review": "Pending", "Project D/C": 1.000002}
    screen.tables["Building review"] = [saved, quick, pending]
    screen.table.set("Building review")
    screen._filter()
    tree = screen.tree
    assert tree.set("0", "Project D/C") == "0.77100"
    assert tree.set("0", "Project check") == "Within limit"
    assert tree.set("0", "Net RC D/C") == "1.000001"
    assert tree.set("0", "Refs > 1") == "2" and "over" in tree.item("0", "tags")
    assert tree.set("0", "FVD force D/C") == "Absent"
    assert tree.set("1", "FVD force D/C") == "Pending"
    assert tree.set("1", "Refs > 1") == "1 (partial)"
    assert tree.set("2", "Refs > 1") == "Pending"
    assert tree.set("2", "Project check") == "Above limit"
    assert "1 above project limit" in screen.note.get() and "3 reference flags" in screen.note.get()
    assert "2 partial or pending" in screen.note.get()
    assert str(saved["Project D/C"]) in screen.detail.get("1.0", "end")
    copied = []
    monkeypatch.setattr(screen.box, "clipboard_clear", lambda: None)
    monkeypatch.setattr(screen.box, "clipboard_append", copied.append)
    screen._copy()
    assert str(saved["Project D/C"]) in copied[0]
    assert "Refs > 1" not in saved and saved["FVD force D/C"] is None
    screen.layout.set("M2")
    screen._filter()
    assert "1 reference flag" in screen.note.get() and "0 above project limit" in screen.note.get()
    assert len(screen.rows) == 1


def test_transfer_by_schedule_limits_filters_to_layout(screen):
    rows = [{"Layout": "M1", "Schedule": "earlier", "Project D/C": .8, "Transfer D/C": .9},
            {"Layout": "M0", "Schedule": "latest", "Project D/C": .85, "Transfer D/C": 1.000001}]
    screen.tables["Transfer by schedule"] = rows
    screen.layout.set("M1")
    screen.interval.set("Kobe YX 2")
    screen.bars.set("latest")
    screen.table.set("Transfer by schedule")
    screen._filter()
    assert screen.interval.instate(["disabled"]) and screen.bars.instate(["disabled"])
    assert screen.layout.instate(["readonly"])
    assert len(screen.rows) == 1 and screen.tree.set("0", "Transfer D/C") == "0.90000"
    assert screen.tree.set("0", "Refs > 1") == "0"
    screen._reset()
    assert len(screen.rows) == 2 and screen.tree.set("1", "Refs > 1") == "1"


def test_frame_paging_and_source_selection(screen):
    screen.tables["Frame fibres"] = [dict(Layout="M0",Member="Beam",ID=str(i)) for i in range(601)]
    screen.table.set("Frame fibres")
    screen._filter()
    assert len(screen.tree.get_children())==600 and screen._row()["ID"]=="0"
    screen._turn(1)
    assert len(screen.tree.get_children())==1 and screen._row()["ID"]=="600"
    screen.frame_id.set("12")
    assert screen.page==0 and len(screen.rows)==1 and screen._row()["ID"]=="12"
    screen._reset()
    screen.table.set("Decision")
    screen._filter()
    assert screen._row()["Run"]=="A"


def test_missing_evidence_and_reports(screen, monkeypatch):
    opened = []
    monkeypatch.setattr(panel, "_report", lambda ext: "saved." + ext)
    monkeypatch.setattr(panel.os, "startfile", opened.append, raising=False)
    screen._open("xlsx")
    screen._open("docx")
    assert opened == ["saved.xlsx", "saved.docx"]
    def missing():
        raise ValueError("Missing snapshot")
    monkeypatch.setattr(panel, "_load", missing)
    screen.refresh()
    screen._finish()
    assert "Missing snapshot" in screen.note.get()
    assert not screen.tree.get_children()
