"""Display evidence only. [REF docs/source/components/ui/assignment_tabs.py.md]"""

import json
import math
import time
import tkinter as tk
from collections import Counter
from tkinter import ttk
from types import SimpleNamespace

import pytest

from components.ui import assignment_geometry as geometry
from components.ui import assignment_tabs as tabs


def test_snapshot_is_bound_to_separate_designs():
    data = geometry.read_snapshot()
    assert Counter(p["kind"] for p in data["frames"] + data["panels"]) == {
        "COLUMN": 450,
        "BEAM": 750,
        "COUPLING": 100,
        "WALL": 225,
        "SLAB": 350,
    }
    assert len(data["sections"]) == 2553
    for i, (chs, fvd) in enumerate([(0, 0), (20, 0), (0, 20), (56, 0), (36, 20), (112, 0), (72, 40)]):
        record = data["layouts"][f"M{i}"]
        assert record["model_sha256"] != record["trial_model_sha256"]
        legs = record["legs"]
        assert Counter(r["kind"] for r in legs) == Counter(CHS=chs, FVD=fvd)
        assert len({r["object_id"] for r in legs}) == len(legs)
        assert all(n == 2 for n in Counter(tuple(r["b"]) for r in legs).values())
        for r in legs:
            assert math.dist(r["a"], r["b"]) == pytest.approx(math.hypot(3, 3.8))
            assert r["b"][2] == {13: 51.8, 25: 99.6}[r["storey"]]
            if r["kind"] == "FVD":
                assert math.dist(*r["host"]) == pytest.approx(math.hypot(6, 3.8))
                assert r["b"] not in r["host"]


def test_all_bars_and_plate_schedule():
    data = geometry.read_snapshot()
    rows = data["sections"]
    assert len({(r["component"], r["object_id"], r["zone"]) for r in rows}) == len(rows)
    for n, row in enumerate(rows):
        floor = int(row["storey"])
        if row["component"] == "Shear wall":
            assert tabs._plate(row, 0) == 36
            assert tabs._plate(row, 1) == ([55, 55, 45, 45] + [36] * 21)[floor - 1]
            assert tabs._plate(row, 2) == ([55, 55, 50, 45, 40] + [36] * 20)[floor - 1]
        if row["component"] in ("Beam", "Column"):
            for variant in (0, 1):
                bars = data["bars"][data["indices"][n][variant]]
                assert len({(x, y) for x, y, _ in bars}) == len(bars)
                assert all(0 < d <= 40 for _, _, d in bars)
                if row["component"] == "Column":
                    schedule = row[("applied_rebar", "trial_rebar")[variant]]
                    assert len(bars) == {"A": 20, "B": 28, "C": 48, "D": 56}[schedule[0]]


def test_rejects_unmatched_review_tables(tmp_path):
    review = tmp_path / geometry.REVIEW
    review.mkdir(parents=True)
    for key in ("Manifest", "LayoutDevices", "SectionDetail"):
        (review / f"{key}.csv").write_text("stale\n")
    with pytest.raises(ValueError, match="differs"):
        geometry.read_snapshot(tmp_path)


def _window():
    # Windows may need a moment to release the preceding test's Tcl interpreter.
    for _ in range(5):
        try:
            return tk.Tk()
        except tk.TclError:
            time.sleep(0.2)
    pytest.skip("Tk needs a display")


def test_hidden_tabs_do_not_write_or_start_jobs(tmp_path):
    root = _window()
    try:
        root.withdraw()
        book = ttk.Notebook(root)
        book.add(ttk.Frame(book), text="Start")
        ui = tabs.add_assignment_tabs(book, tmp_path, "M6")
        assert len(book.tabs()) == 3 and ui.data is None
        book.select(1)
        root.update()
        assert ui.data and ui.layout.get() == "M6"
        for component in ("Column", "Shear wall", "Beam", "Coupling beam"):
            ui.member.set(component)
            ui._filter()
            ui._section()
            assert ui.cage.find_all()
        book.select(2)
        root.update()
        ui.level.set("13")
        ui._draw()
        assert ui.scene.find_withtag("CHS") and ui.scene.find_withtag("FVD")
        assert not ui.scene.find_withtag("HOST")
        ui.layer.set("Replaced hosts")
        ui._draw()
        assert len(ui.scene.find_withtag("HOST")) == 20
        ui.layout.set("M0")
        ui._draw()
        assert not ui.scene.find_withtag("HOST")
        ui.layer.set("Plates only")
        ui._draw()
        assert len(ui.scene.find_withtag("PLATE")) == 9
        x, y, *_ = ui.scene.coords(ui.scene.find_withtag("PLATE")[-1])
        ui._open_cage(SimpleNamespace(x=x, y=y))
        root.update()
        assert book.select() == book.tabs()[1] and ui.member.get() == "Shear wall"
        assert "P36" in ui.detail.cget("text")
        ui.level.set("1")
        ui.version.set(tabs.VERSIONS[1])
        ui.find.set("")
        ui._filter()
        assert "P55" in ui.detail.cget("text")
        assert not list(tmp_path.iterdir())
    finally:
        root.destroy()


def test_shared_depth650_form_embeds_both_views(tmp_path, monkeypatch):
    from components.ui import studio_damped_nltha as studio

    root = _window()
    try:
        root.withdraw()
        folder = tmp_path / "M0"
        folder.mkdir()
        config = folder / "Config.json"
        config.write_text(
            json.dumps(
                {
                    "member_scope": {"study": "Depth650_4000"},
                    "outrigger_layout": {"variant": "M0", "damped": False},
                }
            )
        )
        record = geometry.read_snapshot()["layouts"]["M0"]
        digest = record["model_sha256"]
        case = SimpleNamespace(
            root=folder,
            config_path=config,
            model_path=config,
            model_sha256=digest,
            config_sha256=record["config_sha256"],
            source_edb_sha256=None,
        )
        monkeypatch.setattr(studio, "start_queue", lambda *a, **kw: pytest.fail("Unexpected dispatch"))
        tab = ttk.Frame(root)
        studio.build_tab(
            tab,
            case,
            lambda: {"M0": {"root": folder, "identity": {"model_sha256": digest}}},
            lambda action: action,
        )
        (book,) = [w for w in tab.winfo_children() if isinstance(w, ttk.Notebook)]
        assert [book.tab(p, "text").strip().split()[0] for p in book.tabs()] == ["5", "11", "12", "13", "14", "15", "16"]
        for n in (3, 4, 5, 0):
            book.select(n)
            root.update()
        assert not any(isinstance(w, tk.Toplevel) for w in root.winfo_children())
    finally:
        root.destroy()
