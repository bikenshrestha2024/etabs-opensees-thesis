"""Read-only desktop and Studio links for the local M6 paired drift study."""

import json

import pytest

from tools.kobe_recovery import stress_review, stress_tab


@pytest.fixture
def folder(tmp_path):
    case = tmp_path / "KobeReversal/Original/XY_1"
    case.mkdir(parents=True)
    return case


def receipt():
    return {
        "axis": "XY",
        "divisions": 1,
        "through_s": 3.6,
        "accepted_s": 1.5,
        "peak_drift_pct": 0.31,
        "retries": 7,
        "elapsed_s": 90,
        "status": "DYNAMIC",
    }


def test_latest_complete_scan_row_while_writer_is_appending(tmp_path, folder):
    path = folder / "Wall_Scan.csv"
    path.write_text("time_s,passed\n" + "0,True\n" * 1500 + "2.005,True\n2.01,Tr")
    row, case = stress_tab.reversal_rows(tmp_path)[0]
    assert case == folder and row[:3] == ("Original", "XY · 10", "Scan only")
    assert row[3] == "2.005 / —" and row[4:] == ("—", "—", "—")
    (folder / "Progress.json").write_text(json.dumps(receipt()))
    row, _ = stress_tab.reversal_rows(tmp_path)[0]
    assert row[2:] == ("Dynamic", "2.005 / 3.6", "0.3100", 7, "90.0")


def test_final_receipt_wins_and_requires_balance(tmp_path, folder):
    data = receipt()
    (folder / "Progress.json").write_text(json.dumps(data))
    data.update(complete=True, accepted_s=3.6, balanced=False)
    report = folder / "Report.json"
    report.write_text(json.dumps(data))
    assert stress_tab.reversal_rows(tmp_path)[0][0][2] == "Review"
    data.update(balanced=True)
    report.write_text(json.dumps(data))
    assert stress_tab.reversal_rows(tmp_path)[0][0][2:4] == (
        "Local complete",
        "3.6 / 3.6",
    )
    data.update(accepted_s=2.0)
    report.write_text(json.dumps(data))
    assert stress_tab.reversal_rows(tmp_path)[0][0][2] == "Review"


def test_bad_receipt_isolated_from_other_orientation(tmp_path, folder):
    (folder / "Report.json").write_text("{")
    paired = folder.parent / "YX_2"
    paired.mkdir()
    (paired / "Progress.json").write_text(
        json.dumps(dict(receipt(), axis="YX", divisions=2))
    )
    (folder.parent / "old").mkdir()
    rows = {folder: row for row, folder in stress_tab.reversal_rows(tmp_path)}
    assert len(rows) == 2 and rows[folder][2] == "Check files"
    assert rows[paired][1:3] == ("YX · 5", "Dynamic")
    (folder / "Report.json").write_text(json.dumps(dict(receipt(), axis="YX")))
    rows = {path: row for row, path in stress_tab.reversal_rows(tmp_path)}
    assert rows[folder][2] == "Check files" and rows[paired][2] == "Dynamic"


@pytest.mark.parametrize("group", ["Series90", "Smooth90", "Smooth90Replay"])
def test_subdivision_labels_and_paired_order(tmp_path, group):
    base = tmp_path / "KobeReversal" / group
    for n in (1, 2, 4, 8, 16, 32, 64):
        for axis in ("XY", "YX"):
            case = base / f"{axis}_{n}"
            case.mkdir(parents=True)
            r = dict(receipt(), axis=axis, divisions=n)
            (case / "Progress.json").write_text(json.dumps(r))
    (base / "XY_3").mkdir()
    rows = stress_tab.reversal_rows(tmp_path)
    assert [row[:3] for row, _ in rows] == [
        (group, f"{axis} · {step}", "Dynamic")
        for step in ("0.15625", "0.3125", "0.625", "1.25", "2.5", "5", "10")
        for axis in ("XY", "YX")
    ]


def test_replay_is_separate_from_local_completion(tmp_path):
    case = tmp_path / "KobeReversal/Series90Replay/XY_8"
    case.mkdir(parents=True)
    r = dict(receipt(), divisions=8, complete=True, accepted_s=3.6, balanced=True)

    def status():
        (case / "Report.json").write_text(json.dumps(r))
        return stress_tab.reversal_rows(tmp_path)[0][0][2]

    assert status() == "Review"
    r.update(replay_identical=True, replay_source_sha256="a" * 64, sha256="a" * 64)
    assert status() == "Hash matches"
    r.update(sha256="b" * 64)
    assert status() == "Hash differs"
    r.update(replay_identical=False, complete=False, accepted_s=2.9)
    assert status() == "Replay stopped"


def test_local_filter_keeps_four_rows_and_pairs(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display unavailable")
    window.withdraw()
    try:
        data = tmp_path / "Joint_Review/Consistency/KobeReversal"
        for name in ("Series90", "Smooth90", "Smooth90Replay"):
            for case in ("XY_4", "YX_4", "XY_8", "YX_8"):
                (data / name / case).mkdir(parents=True)
        monkeypatch.setattr(stress_tab, "snapshot", lambda _: ([], []))
        callbacks = []
        monkeypatch.setattr(
            ttk.Frame, "after", lambda self, ms, fn: callbacks.append((ms, fn))
        )
        frame = stress_tab.stress_tab(
            ttk.Notebook(window), tmp_path / "Fitted_Kobe", lambda: None
        )
        children = [
            w for child in frame.winfo_children() for w in child.winfo_children()
        ]
        selector = next(w for w in children if isinstance(w, ttk.Combobox))
        table = next(w for w in children if isinstance(w, ttk.Treeview))
        assert int(table["height"]) == 4 and len(table.get_children()) == 12
        selector.set("Smooth90")
        selector.event_generate("<<ComboboxSelected>>")
        assert len(table.get_children()) == 4
        assert callbacks[0][0] == 5000
        callbacks[0][1]()
        assert {table.item(i, "values")[0] for i in table.get_children()} == {
            "Smooth90"
        }
    finally:
        window.destroy()


def test_studio_link_only_for_published_page(tmp_path):
    page = tmp_path / "Reversal/Review.html"
    assert "Reversal/Review.html" not in stress_review.render(tmp_path)
    page.parent.mkdir()
    page.touch()
    assert "Reversal/Review.html" not in stress_review.render(tmp_path)
    page.write_text("<title>Opening 462</title>")
    assert stress_tab.reversal_file(tmp_path) == page
    assert '<a href="Reversal/Review.html">Opening 462</a>' in stress_review.render(
        tmp_path
    )


@pytest.mark.parametrize("bad", ["nan", "inf", "-1", "junk"])
def test_bad_scan_is_not_a_station(tmp_path, folder, bad):
    (folder / "Wall_Scan.csv").write_text(f"time_s,passed\n{bad},True\n")
    assert stress_tab.reversal_rows(tmp_path)[0][0][2] == "Check files"


def test_interrupted_worker_does_not_look_live(tmp_path, folder, monkeypatch):
    p = folder / "Progress.json"
    p.write_text(json.dumps(receipt()))
    monkeypatch.setattr(stress_tab.time, "time", lambda: p.stat().st_mtime + 121)
    assert stress_tab.reversal_rows(tmp_path)[0][0][2] == "No update >2 min"
    scan = folder / "Wall_Scan.csv"
    scan.write_text("time_s,passed\n1.51,True\n")
    monkeypatch.setattr(stress_tab.time, "time", lambda: scan.stat().st_mtime + 1)
    assert stress_tab.reversal_rows(tmp_path)[0][0][2] == "Dynamic"
