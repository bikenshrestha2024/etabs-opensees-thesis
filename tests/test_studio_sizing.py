"""Depth650 review tab, single-source model and IFC integrity checks."""

import csv
import hashlib
import tkinter as tk
from tkinter import ttk

import pytest

from components.ui import assignment_tabs as tabs


def _review(root, number, **changes):
    folder = root / tabs.geo.REVIEW.parent / f"REVIEW_{number}"
    folder.mkdir(parents=True)
    row = {
        "model": "P36",
        "layout": "M3",
        "method": "NLTHA",
        "member": "Plate",
        "check": "Shear",
        "status": "REVIEW",
        "ratio": "1.05",
        "location": "Storey 2",
        "source": "Gorkha XY",
        "action": "Review transfer",
        "model_sha256": "a" * 64,
    }
    other = dict(row, model="Preview50", method="MRSM", status="HOLD", ratio="", model_sha256="b" * 64)
    links = [
        {
            "profile": r["model"],
            "layout": "M3",
            "file": r["model"] + "_M3.ifc",
            "sha256": hashlib.sha256(b"geometry").hexdigest(),
            "model_sha256": "" if r is other else r["model_sha256"],
        }
        for r in [row, other]
    ]
    index = root / "REPORTS" / "INDEX.csv"
    fresh = not index.exists()
    with index.open("a", newline="", encoding="utf-8") as output:
        ledger = csv.writer(output)
        if fresh:
            ledger.writerow(["file", "sha256"])
        for filename, records in (("Sizing.csv", [dict(row, **changes), other]), ("IFC.csv", links)):
            target = folder / filename
            with target.open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=records[0])
                w.writeheader()
                w.writerows(records)
            ledger.writerow(
                [target.relative_to(index.parent).as_posix(), hashlib.sha256(target.read_bytes()).hexdigest()]
            )
    return folder


def test_newest_indexed_review_wins_across_roots(tmp_path):
    roots = (tmp_path / "local", tmp_path / "copy")
    _review(roots[0], 99)
    newest = _review(roots[1], 100, ratio="1.08")
    folder, rows = tabs._read_sizing(roots, "M3", "a" * 64)
    assert folder == newest
    assert [x["ratio"] for x in rows] == ["1.08", ""]
    assert [x["ifc"] for x in rows] == ["P36_M3.ifc", "Preview50_M3.ifc"]
    assert rows[1]["status"] == "HOLD"
    assert tabs._read_sizing(roots, "M3", "b" * 64)[0] == newest
    with pytest.raises(ValueError, match="open model"):
        tabs._read_sizing(roots, "M3", "d" * 64)


@pytest.mark.parametrize("name", ["Sizing.csv", "IFC.csv"])
def test_newest_digest_failure_cannot_revert(tmp_path, name):
    _review(tmp_path, 1)
    newest = _review(tmp_path, 2)
    (newest / name).write_text("changed")
    with pytest.raises(ValueError, match="REVIEW_2"):
        tabs._read_sizing([tmp_path], "M3", "a" * 64)


def test_conflicting_indexed_copies_block_display(tmp_path):
    _review(tmp_path / "local", 32)
    _review(tmp_path / "copy", 32, ratio="1.06")
    with pytest.raises(ValueError, match="another copy"):
        tabs._read_sizing([tmp_path / "local", tmp_path / "copy"], "M3", "a" * 64)


@pytest.mark.parametrize(
    "fields",
    [
        {"model_sha256": "d" * 64},
        {"layout": "M9"},
        {"status": "PASS"},
        {"ratio": "nan"},
        {"ratio": "inf"},
        {"source": ""},
    ],
)
def test_invalid_sizing_must_stay_unavailable(tmp_path, fields):
    _review(tmp_path, 10, **fields)
    with pytest.raises(ValueError):
        tabs._read_sizing([tmp_path], "M3", "a" * 64)


def test_sizing_tab_is_lazy_filtered_and_clears_stale_rows(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk requires a display")
    root.withdraw()
    try:
        folder = _review(tmp_path, 32)
        monkeypatch.setattr(tabs, "__file__", str(tmp_path / "components/ui/assignment_tabs.py"))
        book = ttk.Notebook(root)
        book.add(ttk.Frame(book), text="Progress")
        ui = tabs.add_sizing_tab(book, tmp_path / "M3", "M3", model_sha256="a" * 64)
        root.update()
        assert not ui.rows
        book.select(ui.page)
        root.update()
        assert len(ui.table.get_children()) == 2
        ui.filters["method"].set("MRSM")
        ui._filter()
        assert len(ui.table.get_children()) == 1
        assert ui.table.set(ui.table.get_children()[0], "status") == "HOLD"
        opened = []
        monkeypatch.setattr(tabs, "open_folder", lambda path, **kw: opened.append(path))
        ifc = tmp_path / "REPORTS" / "AssignmentIFC" / "Preview50_M3.ifc"
        ifc.parent.mkdir()
        ifc.write_bytes(b"wrong revision")
        ui._locate()
        assert not opened and "unavailable" in ui.detail.cget("text")
        ifc.write_bytes(b"geometry")
        ui._locate()
        assert opened == [ifc.parent]
        (folder / "Sizing.csv").write_text("stale")
        ui._load()
        assert not ui.rows and not ui.table.get_children()
        assert "REVIEW_32" in ui.note.cget("text")
    finally:
        root.destroy()
