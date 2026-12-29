"""Studio member screens. [REF docs/source/tests/test_member_checks.py.md]"""
import csv
import hashlib
from pathlib import Path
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


def test_legacy_solid_rc_references_and_invalid_fallback_stay_separate():
    """[REF docs/source/tests/test_member_checks.py.md]"""
    fail = dict(method="NLTHA", key="wall_bars", check="Bar fallback", demand="1200", capacity="628",
                status="OVER", role="Screen", ratio="1.91", basis="historical", remark="review")
    for key, label in (("wall_bars", "Bar fallback"), ("wall_bars_concrete", "RC bars, extrapolation"),
                       ("wall_bars_concrete", "RC only, horizontal bars")):
        shown = ui._wall_display(dict(fail, key=key, check=label))
        assert shown["status"] == "NO DATA" and shown["ratio"] == shown["demand"] == shown["capacity"] == ""
        assert "1.91" in shown["remark"] and "review" in shown["remark"]
    real = dict(fail, key="wall_shear_pier", check="Pier shear")
    assert ui._wall_display(real)["status"] == "OVER"
    assert ui._wall_display(real)["ratio"] == "1.91"
    assert ui._wall_display(dict(fail, method="MRSM")) == dict(fail, method="MRSM")
    assert fail["ratio"] == "1.91"


def test_composite_record_and_cut_identity(tmp_path):
    """[REF docs/source/tests/test_member_checks.py.md]"""
    common = dict(run="G1", model_sha256="one", layout="M5", earthquake="Gorkha", direction="XY", part="1", storey="2")
    row = dict(common, method="NLTHA", object="Y12, plate alone", ratio="1.0518", key="wall_shear_pier", basis="test")
    cut = dict(common, pier="Y12", z_m="4", screen_ratio="1.0518", status="RC_RESOLVED", total_kN="-8", plate_kN="-6",
               residual_kN="-2", rc_kN="-2", link_kN="0", record_s="47.465", all_step_total_abs_kN="10", all_step_record_s="47.4575")
    path = tmp_path / ui.COMPOSITE
    path.parent.mkdir(parents=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(cut))
        writer.writeheader()
        writer.writerow(cut)
    index = {ui.COMPOSITE: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}}
    data = ui._composite_notes(tmp_path, index)
    note = ui._wall_display(row, data["one", "G1"])["basis"]
    assert "75.00%" in note and "47.465" in note and "47.4575" in note and "RC -2.0" in note
    assert "75.00%" not in ui._cut_note(row, dict(cut, model_sha256="another"))
    assert "75.00%" not in ui._cut_note(row, dict(cut, pier="Y18"))
    with pytest.raises(ValueError):
        ui._cut_note(row, dict(cut, rc_kN="-6"))
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        ui._composite_notes(tmp_path, index)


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


def test_newest_review_is_used_once_and_fails_closed(tmp_path, monkeypatch):
    """[REF docs/source/tests/test_member_checks.py.md]"""
    src = _input(tmp_path, monkeypatch)
    roots = [tmp_path / "REPORTS", tmp_path / "other" / "REPORTS"]
    row = next(csv.DictReader(src.open(encoding="utf8")))
    row.update(key="wall_shear_pier", check="Whole pier shear", member="Shear wall", basis="Signed sample")

    def install(root, n, entries):
        rel = Path(ui.DATA).parents[1] / f"REVIEW_{n}" / "ReviewChecks.csv"
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("w", encoding="utf8", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=list(row))
            w.writeheader()
            w.writerows(entries)
        (root / "INDEX.csv").write_text(
            f"file,sha256\n{rel.as_posix()},{hashlib.sha256(dst.read_bytes()).hexdigest()}\n", encoding="utf8"
        )
        return dst

    def get():
        return ui._indexed(roots, {"M6": "model"})

    install(roots[0], 9, [dict(row, run="previous")])
    newest = install(roots[1], 10, [row])
    assert get() == [row]
    newest.write_bytes(newest.read_bytes() + b" ")
    with pytest.raises(ValueError, match="differs"):
        get()
    install(roots[1], 10, [row, row])
    with pytest.raises(ValueError, match="Duplicate"):
        get()
    install(roots[1], 10, [dict(row, key="wall_bars", check="Bar fallback")])
    with pytest.raises(ValueError, match="extrapolation"):
        get()
    install(roots[1], 10, [row])
    install(roots[0], 10, [dict(row, ratio="0.8")])
    with pytest.raises(ValueError, match="another Studio"):
        get()
