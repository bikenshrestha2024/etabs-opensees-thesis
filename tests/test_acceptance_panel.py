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
    assert "over" in view.tree.item("1", "tags")
    view.layout.set("M1")
    view.interval.set("Kobe YX 2")
    view.bars.set("latest")
    view.table.set("Transfer")
    view._filter()
    assert len(view.tree.get_children()) == 1
    assert "S1" in view.detail.get("1.0", "end")
    copied = []
    monkeypatch.setattr(view.box, "clipboard_clear", lambda: None)
    monkeypatch.setattr(view.box, "clipboard_append", copied.append)
    view._copy()
    assert "Location" in copied[0] and "S1" in copied[0] and "1.00004" in copied[0]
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
