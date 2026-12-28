"""Studio member screens. [REF docs/source/tests/test_member_checks.py.md]"""
import csv
import hashlib
import tkinter as tk
from tkinter import ttk

import pytest

from components.ui import member_checks as ui


def _input(path, monkeypatch):
    file = path / 'REPORTS' / ui.DATA
    file.parent.mkdir(parents=True)
    base = dict.fromkeys(ui.FIELDS, "")
    base.update(method="NLTHA", state="ULS", member="Beam", layout="M6", source="Checks.csv", run="original",
                earthquake="Loma Prieta", direction="XY", part="1", model_sha256="model",
                role="Screen", status="WITHIN", ratio="0.6", basis="beam", remark="")
    with file.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(base))
        w.writeheader()
        w.writerows([base, dict(base, status="REVIEW", ratio="1.1", role="Comparison"),
                     dict(base, member="Column", status="OVER", ratio="1.2", run="another"),
                     dict(base, member="Steel plate", status="NO DATA", ratio="", role="Coverage"),
                     dict(base, member="Brace", status="N/A", ratio="", role="Coverage")])
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    monkeypatch.setattr(ui.report_folder, "index_rows", lambda root: {ui.DATA: {"sha256": digest}})
    return file


def test_filter_sort_digest_and_tampering(tmp_path, monkeypatch):
    """[REF docs/source/tests/test_member_checks.py.md]"""
    file = _input(tmp_path, monkeypatch)
    def read(digest):
        return ui._indexed([tmp_path / "REPORTS"], {"M6": digest})
    assert not read("different")
    assert set(r["status"] for r in read("model")) == set(ui.ORDER)
    file.write_bytes(file.read_bytes() + b" ")
    with pytest.raises(ValueError):
        read("model")


def test_panel_uses_exact_run_and_distinguishes_missing(tmp_path, monkeypatch):
    """[REF docs/source/tests/test_member_checks.py.md]"""
    _input(tmp_path, monkeypatch)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk requires a display")
    root.withdraw()
    try:
        panel = ui.Panel(ttk.Frame(root), lambda: [("M6", tmp_path / "M6", "model")])
        panel.load("original")
        assert len(panel.table.get_children()) == 4
        assert "0 over limit" in panel.counts.get() and "1 missing" in panel.counts.get()
        panel.controls["member"].set("Steel plate")
        panel._filter()
        assert len(panel.table.get_children()) == 1
        panel.load("unreviewed")
        assert not panel.table.get_children() and "no verdict" in panel.note.get()
        panel._reset()
        assert "1 over limit" in panel.counts.get()
    finally:
        root.destroy()


def test_method_scope_and_reference_column(tmp_path, monkeypatch):
    """[REF docs/source/tests/test_member_checks.py.md]"""
    file = _input(tmp_path, monkeypatch)
    with file.open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    for method in ("ESM", "MRSM"):
        rows.append(dict(rows[0], method=method, earthquake="", direction="", part="", run=method))
    with file.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    monkeypatch.setattr(ui.report_folder, "index_rows", lambda root: {ui.DATA: {"sha256": digest}})
    data = ui._indexed([tmp_path / "REPORTS"], {"M6": "model"})
    assert len(data) == 7
    for r in data:
        values = dict(zip(ui.FIELDS, ui._values(r)))
        if r["role"] == "Screen":
            assert values["ref_ratio"] == "—" and float(values["ratio"]) == float(r["ratio"])
        elif r["role"] == "Comparison":
            assert values["ratio"] == "—" and values["ref_ratio"] == "1.100000"
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk requires a display")
    root.withdraw()
    try:
        panel = ui.Panel(ttk.Frame(root), lambda: [("M6", tmp_path / "M6", "model")])
        panel.load("original")
        for method in ("ESM", "MRSM"):
            panel.method.set(method)
            panel._switch()
            assert [r["method"] for r in panel.data] == [method]
            assert panel.source is None
        panel.load("original")
        assert panel.method.get() == "NLTHA" and len(panel.data) == 4
    finally:
        root.destroy()
