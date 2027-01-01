"""Trial 3 evidence reader. [REF docs/source/tests/test_trial_evidence62.py.md]"""

import csv
import hashlib
import pytest

from components.ui import trial_evidence62 as panel


def _fixture(tmp_path, modify):
    base = tmp_path / "REPORTS"
    folder = base / "Study"
    folder.mkdir(parents=True)
    p = folder / "Decisions62.csv"
    rows = panel._comparison(panel._FOLDER)
    modify(rows)
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    (base / "INDEX.csv").write_text(
        f"file,sha256\nStudy/{p.name},{h}\n", encoding="utf8"
    )
    return folder


def test_confinement_does_not_clear_the_plate_or_fill_missing_cases():
    rows = panel._comparison(panel._FOLDER)
    assert len(rows) == 32
    assert all(r["M1"] == r["M3"] == "Pending" for r in rows)
    assert all(r["M0"] == "Absent" for r in rows if r["group"] in {"Brace", "FVD"})
    assert all(r["M6"] != "Absent" for r in rows)
    assert [r["M2"] for r in rows if r["kind"] == "Witness"] == ["1.072108"]
    assert sum(map(panel._highlight, rows)) == 12
    assert not any(panel._highlight(r) for r in rows if r["kind"] == "Screen")


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows[0].update(M1="0"),
        lambda rows: rows[2].update(M4="NaN"),
        lambda rows: rows[1].update(M6="-1"),
        lambda rows: rows[-1].update(M5="0.0"),
        lambda rows: rows.__setitem__(0, rows[1]),
        lambda rows: rows.pop(),
    ],
)
def test_malformed_snapshot_is_rejected_even_when_indexed(tmp_path, change):
    folder = _fixture(tmp_path, change)
    with pytest.raises(ValueError):
        panel._comparison(folder)


def test_updated_snapshot_must_match_index(tmp_path):
    folder = _fixture(tmp_path, lambda rows: None)
    assert len(panel._comparison(folder)) == 32
    with (folder / "Decisions62.csv").open("ab") as f:
        f.write(b"stale")
    with pytest.raises(ValueError):
        panel._comparison(folder)


def test_seven_layouts_use_separate_confined_comparisons():
    rows = panel._comparison(panel._CURRENT, current=True)
    assert all("Pending" not in row.values() for row in rows)
    assert [rows[i]["M1"] for i in (4, 5)] == ["1.005860", "0.734910"]
    assert [r["M1"] for r in rows[:3]] == ["0.77100", "0.77100", "0.35817"]
    assert all(r["M1"] == r["M3"] == "Absent" for r in rows if r["group"] == "FVD")
    assert sum(map(panel._highlight, rows)) == 17


def test_render_without_starting_monitor():
    import tkinter as tk
    from tkinter import ttk

    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display unavailable")
    try:
        root.withdraw()
        tab = panel.panel(root)
        (grid,) = [
            child
            for parent in tab.winfo_children()
            for child in parent.winfo_children()
            if isinstance(child, ttk.Treeview)
        ]
        assert len(grid.get_children()) == 39
        (button,) = [
            child
            for parent in tab.winfo_children()
            for child in parent.winfo_children()
            if isinstance(child, ttk.Checkbutton)
        ]
        button.invoke()
        assert len(grid.get_children()) == 17
        button.invoke()
        assert len(grid.get_children()) == 39
    finally:
        root.destroy()
