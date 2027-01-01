"""Closed Trial 1 reviews in Studio. [REF docs/source/tests/test_trial_interaction.py.md]"""
import csv
import hashlib
from collections import Counter

import pytest

from components.ui import trial_review as review
from components.ui.damper_review import _index, _interaction_rows, _review_rows, _review_status


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _publish(root, runs, checks, name="T1_INTERACTION"):
    reports = next(p for p in root.parents if p.name == "REPORTS")
    folder = root / name
    folder.mkdir(parents=True, exist_ok=True)
    index = []
    for name, rows in (("ClosedRuns.csv", runs), ("ClosedChecks.csv", checks)):
        path = folder / name
        _write_csv(path, rows)
        index.append(dict(file=path.relative_to(reports).as_posix(),
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    _write_csv(reports / "INDEX.csv", index)


def _receipt(tmp_path, place, entry):
    folder = tmp_path / "OutriggerBeams/T1" / place / "Runs" / entry["job"] / entry["run"]
    folder.mkdir(parents=True)
    for name in ("Finished", "Identity", "Inputs", "Completed"):
        path = (folder.parent if name in ("Finished", "Identity") else folder) / f"{name}.json"
        path.write_text(f'{{"file":"{name}"}}', encoding="utf-8")
        entry[name.lower() + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(folder=folder)


@pytest.fixture
def closed(tmp_path, monkeypatch):
    """Create a complete, indexed M5 receipt and six member checks on temporary storage."""
    root = tmp_path / "REPORTS/STUDIES/Demo"
    monkeypatch.setattr(review, "_report_root", lambda: root)
    run = "M5_Gorkha_XY_ULS_1"
    entry = dict(run=run, job="OutriggerBeamsT1_" + run, variant="Original", states="9",
                 samples="3", checks="6", screens="2", over="1", references_above="1", gaps="1")
    saved = _receipt(tmp_path, "Nonlinear", entry)
    checks = [
        dict(job=entry["job"], key=key, family=family, check=key, role=role, status=status,
             ratio=ratio, storey="1", object="P2", record_s="47.125", coverage="Sampled")
        for key, family, role, status, ratio in (
            ("shear", "Beam", "Screen", "WITHIN", "1"),
            ("hinge", "Coupling beam", "Screen", "OVER", "1.12"),
            ("strain", "Column", "Comparison", "WITHIN", "1"),
            ("plate", "Steel plate", "Comparison", "REVIEW", "1.34"),
            ("bars", "Shear wall", "Coverage", "GAP", ""),
            ("force", "FVD", "Coverage", "NA", ""),
        )
    ]
    _publish(root, [entry], checks)
    return root, saved, entry, checks


@pytest.mark.parametrize("ext", ("xlsx", "docx"))
def test_separate_b21_review_and_office_files(closed, tmp_path, monkeypatch, ext):
    _, _, entry, checks = closed
    root = tmp_path / "REPORTS/STUDIES/B21"
    monkeypatch.setattr(review, "_report_root", lambda: root)
    folder = root / "REVIEW_52"
    entry.update(layout="M5", variant="B21", event="Gorkha", axis="XY", plate="1.34", pmm="1",
                 job="OutriggerBeamsB21_" + entry["run"])
    saved = _receipt(tmp_path, tmp_path / "OutriggerBeams/B21/Nonlinear", entry)
    shared = _receipt(tmp_path, "Nonlinear_M0_M6", entry.copy())
    for r in checks:
        r.update(job=entry["job"])
    checks[2]["key"], checks[3]["key"] = "column_pmm_sample", "plate_NMV"
    _publish(root, [entry], checks, folder.name)
    assert review.Catalogue().label(saved) == "Check index"
    monkeypatch.setattr(review, "_B21_IDENTITY", entry["identity_sha256"])
    assert review._sources(root) == {}
    assert review.Catalogue().label(shared) == "Check receipt"
    assert review.Catalogue().label(saved) == "1 over · 1 refs · 1 gaps"
    rows = list(_review_rows(root, {saved["folder"]: "Interval done"}, current=True))
    from components.ui import trial_gorkha
    summary = trial_gorkha._Reader(tmp_path)._results(saved["folder"], {}, "Completed checks", "All")
    assert summary["values"]["Shear wall", "bars"] == "Missing data"
    assert summary["values"]["Steel plate", "plate"].startswith("Review 1.34000")
    assert trial_gorkha._indexed_summary(shared["folder"]) is None
    assert rows == [("M5 B21", "Gorkha XY", "Reviewed", "2", "1", "1", "1", "1.34000", "1.00000")]
    report = folder / ("Depth650_Review_52." + ext)
    report.write_bytes(b"verified")
    reports = tmp_path / "REPORTS"
    with (reports / "INDEX.csv").open("a", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerow((report.relative_to(reports).as_posix(), hashlib.sha256(report.read_bytes()).hexdigest()))
    assert review._b21_report(ext) == report
    report.write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        review._b21_report(ext)
    entry["plate"] = "1"
    _publish(root, [entry], checks, folder.name)
    assert review.Catalogue().label(saved) == "Check index"


def test_progress_and_member_detail_agree(closed):
    root, saved, entry, _ = closed
    catalogue = review.Catalogue()
    assert catalogue.label(saved) == "1 over · 1 refs · 1 gaps"
    rows, pmm = review._checks(root, catalogue.sources[entry["job"]])
    assert pmm is None
    assert [r["status"] for r in rows] == ["WITHIN", "OVER", "REFERENCE", "REVIEW", "GAP", "NA"]
    assert rows[3] == dict(member="Steel plate", check="plate", status="REVIEW", ratio="1.34",
                           location="S1 / P2 at 47.1250 s", basis="Sampled")


def test_interrupted_critical_motion_excludes_partial_device_peaks(tmp_path):
    from components.ui.damper_review import _activity

    row = {"Critical": True, "Status": "Ended early", "Pair": "Kocaeli", "Dir": "YX",
           "Time s": "2.00 / 5.50", "FVD kN": "999", "Stroke mm": "9"}
    text = _activity(tmp_path, [("M4", row)])
    assert "M4 T1 critical" in text and "2.00 / 5.50 s · incomplete, excluded" in text
    assert "999" not in text


def test_original_and_common_cannot_share_receipts_even_with_identical_files(closed, tmp_path):
    root, original, entry, checks = closed
    common = _receipt(tmp_path, "Nonlinear_M0_M6", entry.copy())
    assert review.Catalogue().label(common) == "Check receipt"
    _publish(root, [dict(entry, variant="Common")], checks)
    catalogue = review.Catalogue()
    assert catalogue.label(common) == "1 over · 1 refs · 1 gaps"
    assert catalogue.label(original) == "Check receipt"


def test_critical_and_common_receipts_are_separate_even_if_bytes_match(tmp_path):
    run = "M4_Kocaeli_YX_ULS_1"
    entry = dict(run=run, job="OutriggerBeamsT1_" + run)
    critical = _receipt(tmp_path, "Critical", entry)
    common = _receipt(tmp_path, "Nonlinear_M0_M6", entry.copy())
    assert not review._matches(critical, entry)
    assert not review._matches(critical, dict(entry, variant="Common"))
    assert not review._matches(common, dict(entry, variant="Critical"))
    assert review._matches(critical, dict(entry, variant="Critical"))


@pytest.mark.parametrize("name", ["../Finished.json", "../Identity.json", "Inputs.json", "Completed.json"])
def test_receipts_are_rechecked_even_with_cached_index(closed, name):
    _, saved, _, _ = closed
    catalogue = review.Catalogue()
    assert catalogue.label(saved) == "1 over · 1 refs · 1 gaps"
    (saved["folder"] / name).write_text("{}", encoding="utf-8")
    assert catalogue.label(saved) == "Check receipt"


@pytest.mark.parametrize("name", ["ClosedRuns.csv", "ClosedChecks.csv"])
def test_changed_report_bytes_are_rejected(closed, name):
    root, saved, _, _ = closed
    with (root / "T1_INTERACTION" / name).open("ab") as stream:
        stream.write(b"\n")
    assert review.Catalogue().label(saved) == "Check index"


@pytest.mark.parametrize("field", ["checks", "screens", "over", "references_above", "gaps", "samples", "states"])
def test_reindexed_inconsistent_counts_are_rejected(closed, field):
    root, saved, entry, checks = closed
    _publish(root, [dict(entry, **{field: "0"})], checks)
    assert review.Catalogue().label(saved) == "Check index"


@pytest.mark.parametrize("row,change", [
    (0, dict(key="hinge")), (1, dict(status="REVIEW")), (3, dict(status="OVER")),
    (0, dict(ratio="-1")), (1, dict(ratio="inf")), (2, dict(ratio="nan")),
    (4, dict(ratio="0")), (5, dict(status="WITHIN")), (0, dict(role="Estimate")),
])
def test_reindexed_invalid_member_data_are_rejected(closed, row, change):
    root, saved, entry, checks = closed
    checks[row].update(change)
    _publish(root, [entry], checks)
    assert review.Catalogue().label(saved) == "Check index"


def test_ambiguous_or_unbound_jobs_are_rejected(closed):
    root, saved, entry, checks = closed
    _publish(root, [entry, entry], checks)
    assert review.Catalogue().label(saved) == "Check index"
    _publish(root, [entry], checks + [dict(checks[0], job="Other")])
    assert review.Catalogue().label(saved) == "Check index"


def test_published_trial_one_counts():
    """Verify the first five published cases, including both M2 interaction references."""
    root = review._report_root()
    pins = _index(root / "T1_INTERACTION")
    names = {"ClosedRuns.csv", "ClosedChecks.csv"}
    if names.isdisjoint(pins):
        pytest.skip("The closed Trial 1 reports have not been indexed yet")
    assert names.issubset(pins)
    sources = review._sources(root)
    for layout, total, screens, refs, gaps in (
        ("M0", 44, 21, 11, 3), ("M1", 50, 23, 15, 3), ("M2", 46, 23, 11, 4),
        ("M3", 50, 23, 14, 3), ("M5", 38, 18, 11, 3),
    ):
        event = "Gorkha" if layout == "M5" else "Loma-Prieta"
        run = f"{layout}_{event}_XY_ULS_1"
        source = sources["OutriggerBeamsT1_" + run]
        assert source["run"] == run
        assert source["variant"] == ("Original" if layout == "M5" else "Common")
        rows, pmm = review._checks(root, source)
        assert pmm is None and len(rows) == total
        counts = Counter(r["status"] for r in rows)
        assert (counts["WITHIN"], counts["OVER"], counts["REVIEW"], counts["GAP"]) == (screens, 0, refs, gaps)
        if layout == "M2":
            plate = sorted(float(r["ratio"]) for r in rows
                           if r["member"] == "Steel plate" and r["status"] == "REVIEW")
            assert plate == pytest.approx([1.34241443, 1.34342461])


def test_interaction_summary_distinguishes_the_two_m5_variants():
    runs, options, members = _interaction_rows(review._report_root() / "T1_INTERACTION")
    assert len(runs) == 8 and len(options) == 9 and len(members) == 8
    assert all(r[2] == "Indexed" for r in runs)
    assert [(r[0], r[-1]) for r in runs if r[1] == "Gorkha XY"] == [
        ("M5 Original", "1.02667"), ("M5 L5R40", "1.29823")]
    assert [r for r in runs if r[1].startswith("Kocaeli")] == [
        ("M5 L5R40", "Kocaeli XY", "Indexed", "18", "0", "11", "—", "1.64333", "1.28143"),
        ("M5 L5R40", "Kocaeli YX", "Indexed", "18", "0", "9", "—", "1.36793", "1.06099")]
    assert options[2][1:4] == ("0.84414", "0.88567", "0.99389")
    assert options[-1][-1] == "Bound 0.87687"
    assert all(row[2].endswith(("No NLTHA", "No joint data")) for row in members)
    assert next(row[1] for row in members if row[0] == "Brace") == "Absent"


def test_summary_counts_live_critical_tests_separately_from_verified_completions(closed, tmp_path):
    root, saved, entry, checks = closed
    _publish(root, [dict(entry, layout="M5", event="Gorkha", axis="XY", plate="1.34", pmm=".9")], checks)
    paths = tmp_path / "OutriggerBeams/T1"
    states = {saved["folder"]: "Interval done",
              paths / "Critical/Runs/test/M2": "RUNNING",
              paths / "Critical/Runs/test/M4": "GRAVITY",
              paths / "Critical/Runs/test/M6": "PAUSED LIVE",
              paths / "Nonlinear_M0_M6/Runs/test/M0": "Interval done",
              paths / "Nonlinear_M0_M6/Runs/test/M1": "RUNNING"}
    rows = list(_review_rows(root, states))
    assert rows == [("M5 Original", "Gorkha XY", "Reviewed", "2", "1", "1", "1", "1.34000", "0.90000")]
    status = _review_status(rows, states)
    assert "1 of 2 completed intervals reviewed" in status
    assert "3 running (2 critical tests)" in status and "1 paused" in status
    for layout in ("M2", "M4", "M6"):
        states[paths / "Critical/Runs/test" / layout] = "Ended early"
    status = _review_status(rows, states)
    assert "3 ended early · no review" in status and "1 of 2 completed intervals reviewed" in status
    (saved["folder"] / "Inputs.json").write_text("{}", encoding="utf-8")
    rows = list(_review_rows(root, states))
    assert rows[0][2:] == ("Check receipt", *("—",) * 6)
    assert "0 of 2 completed intervals reviewed" in _review_status(rows, states)


def test_summary_rejects_changed_kocaeli_checks(monkeypatch):
    original = review.catalog._verified

    def read(path, digest):
        if path.name == "Impact.csv":
            raise ValueError("Changed Kocaeli checks")
        return original(path, digest)

    monkeypatch.setattr(review.catalog, "_verified", read)
    with pytest.raises(ValueError, match="Changed Kocaeli"):
        list(_review_rows(review._report_root(), {}))


def test_panel_reads_again_only_when_a_run_was_added(tmp_path):
    from types import SimpleNamespace
    from components.ui import size_results
    from components.ui.damper_review import ReviewPanel

    results = tmp_path / size_results.QUEUE / "Results"
    results.mkdir(parents=True)
    for name in size_results.TABLES:
        (results / f"{name}.csv").write_text("run\n" + "one\n" * 999, encoding="utf-8")
    changes = []
    panel = SimpleNamespace(outputs=tmp_path, version=None, box="review", book=SimpleNamespace(select=lambda: "review"),
                            refresh=lambda place, finished: changes.append((place, sorted(finished))))
    run = tmp_path / "OutriggerBeams/T3/Nonlinear_M0_M6/Runs/job/M0"
    old = tmp_path / "OutriggerBeams/T1/Critical/Runs/old/M2"                # an earlier trial is no run of today
    ReviewPanel.follow(panel, {run: "RUNNING", old: "Interval done"})
    ReviewPanel.follow(panel, {run: "GRAVITY", old: "Interval done"})
    assert changes == [(results, [])]
    ReviewPanel.follow(panel, {run: "Interval done", old: "Interval done"})
    ReviewPanel.follow(panel, {run: "Interval done", old: "Interval done"})
    assert changes[1:] == [(results, ["job"])]
    (results / "Checks.csv").write_text("run\n", encoding="utf-8")
    ReviewPanel.follow(panel, {run: "Interval done"})
    assert len(changes) == 3


def test_review52_sizes_by_storey(monkeypatch):
    """Keep the elastic and fixed-action sources distinct and reject unordered floors."""
    from components.ui import damper_review as panel

    root = review._report_root() / "REVIEW_52"
    summary, levels = panel._sizing52(root)
    assert len(summary) == 10 and len(levels) == 25
    assert levels[12][2:5] == ("M2 · 1110 END", "Bending", "0.98672")
    assert levels[24][2:5] == ("M6 · 517 END", "Hoop", "0.99661")
    assert levels[0][5:8] == ("55", "1.64333", "80")
    assert levels[1][8:] == ("0.86956", "0.99188")
    verified = panel.plate_comparison._verified

    def altered(path, pin):
        items = list(verified(path, pin))
        if path.name == "WallLevels52.csv":
            items[0] = items[-1]
        return items

    monkeypatch.setattr(panel.plate_comparison, "_verified", altered)
    with pytest.raises(ValueError, match="unordered"):
        panel._sizing52(root)


def test_review53_constraints_and_integrity(monkeypatch):
    from components.ui import damper_review as panel

    root = review._report_root() / "REVIEW_53"
    rows = panel._limits53(root)
    assert len(rows) == 14 and rows[0][2] == "1400 square · 56Ø40"
    assert "0.78028 / 0.84085" in rows[3][3]
    assert "482.6 × 21" in rows[4][2]
    assert all(r[-1].startswith("Open") for r in rows[7:11])
    verify = panel.plate_comparison._verified

    def damaged(path, pin):
        values = list(verify(path, pin))
        values[1] = values[0]
        return values

    monkeypatch.setattr(panel.plate_comparison, "_verified", damaged)
    with pytest.raises(ValueError, match="duplicate"):
        panel._limits53(root)


@pytest.fixture(params=(54, 55, 56, 57))
def sizing_review(tmp_path, request):
    number = request.param
    reports = tmp_path / "REPORTS"
    root = reports / f"STUDIES/Demo/REVIEW_{number}"
    root.mkdir(parents=True)
    ids = ("C1", "C2", "C3", "C4", "B1", "R1", "R2", "H1", "H2", "W1", "W2", "F1")
    statuses = ("Open · response",)
    if number >= 55:
        ids += ("D1",)
        statuses = ("OPEN", "LIMIT", "SCREEN", "CONCEPT", "EXCEEDS", "HOLD")
    rows = [{"id": key, "member": key, "level": "13", "option": "950 × 1150",
             "check": "Saved forces", "status": statuses[i % len(statuses)]} for i, key in enumerate(ids)]
    if number >= 55:
        rows[-1]["status"] = "HOLD"
    _write_csv(root / f"Decision{number}.csv", rows)
    for ext in ("docx", "xlsx"):
        (root / f"Depth650_Review_{number}.{ext}").write_bytes(ext.encode())
    _write_csv(reports / "INDEX.csv", [
        {"file": p.relative_to(reports).as_posix(), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in root.iterdir()
    ])
    return root, rows, number


def test_sizing_decisions_and_integrity(sizing_review, monkeypatch):
    from components.ui import damper_review as panel

    root, rows, number = sizing_review
    read = panel._SIZING_READERS[number]
    assert read(root) == [tuple(r[k] for k in ("member", "level", "option", "check", "status")) for r in rows]
    _write_csv(root / f"Decision{number}.csv", rows[:-1])
    with pytest.raises(ValueError, match="differs"):
        read(root)
    monkeypatch.setattr(panel.plate_comparison, "_verified", lambda *_: rows)
    rows[0]["id"] = rows[1]["id"]
    with pytest.raises(ValueError, match="duplicate"):
        read(root)
    rows[0]["id"] = "C1"
    rows[0]["status"] = " "
    with pytest.raises(ValueError, match="Missing size evidence"):
        read(root)
    if number >= 55:
        rows[0]["status"] = "PASS"
        with pytest.raises(ValueError, match=f"Unknown Review {number}"):
            read(root)


def test_review55_decisions_highlight_holds_without_grading_screen_as_pass():
    from components.ui import damper_review as panel

    assert panel._TAGS55 == {"OPEN": "missing", "LIMIT": "missing", "CONCEPT": "missing",
                             "EXCEEDS": "over", "HOLD": "over", "SCREEN": None}


def test_review57_opens_first_and_flags_hold_without_a_display(monkeypatch, tmp_path):
    import tkinter
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from components.ui import damper_review as panel

    assert panel.LATEST_SIZING_REVIEW == 57
    assert tuple(panel._SIZING_READERS) == (57, 56, 55, 54, 53)
    assert panel._SIZING_READERS[57] is panel._limits57
    assert panel._SIZING_READERS[56] is panel._limits56
    win = MagicMock()
    win.winfo_screenwidth.return_value = 1400
    win.winfo_screenheight.return_value = 900
    monkeypatch.setattr(tkinter, "Toplevel", lambda *_: win)
    for kind in ("Frame", "Label", "Button", "Panedwindow", "Notebook"):
        monkeypatch.setattr(panel.ttk, kind, MagicMock())
    grid = MagicMock()
    grid.get_children.return_value = ("c", "d")
    monkeypatch.setattr(panel, "_table", lambda *_: (MagicMock(), grid))
    monkeypatch.setattr(panel, "_fill", MagicMock())
    monkeypatch.setattr(panel, "_sizing52", MagicMock(side_effect=FileNotFoundError()))
    reader = MagicMock(return_value=[("C", "1", "M45", "Saved", "SCREEN"),
                                     ("D", "All", "Study", "Transfer open", "HOLD")])
    monkeypatch.setitem(panel._SIZING_READERS, 57, reader)
    root = tmp_path / "REPORTS" / "STUDIES" / "Demo"
    panel.ReviewPanel._sizes(SimpleNamespace(box=win, folder=root / "T1_INTERACTION"))
    reader.assert_called_once_with(root / "REVIEW_57")
    tabs = [call.kwargs["text"].strip() for call in panel.ttk.Notebook.return_value.add.call_args_list]
    assert tabs == ["Review 57", "Review 56", "Review 55", "Review 54", "Review 53"]
    grid.item.assert_called_once_with("d", tags=("over",))
    labels = [call.kwargs["text"] for call in panel.ttk.Label.call_args_list]
    assert any("M65 and M70 estimates are superseded" in label and "Trial 3" in label for label in labels)
    assert any("M45 (36 MPa unconfined)" in label and "limit is 50 MPa" in label
               and "Trial 3 elastic results" in label and "earlier nonlinear forces" in label for label in labels)
    hold, = [c.kwargs for c in panel.ttk.Label.call_args_list if c.kwargs["text"].startswith("HOLD")]
    assert "Transfer open" in hold["text"] and hold["foreground"] == "#782717"


def test_sizing_links_are_separate_and_verified(sizing_review, monkeypatch):
    from types import SimpleNamespace

    from components.ui import damper_review as panel

    root, _, number = sizing_review
    calls = []
    monkeypatch.setattr(panel.os, "startfile", calls.append, raising=False)
    obj = SimpleNamespace(folder=root.parent / "T1_INTERACTION",
                          status=SimpleNamespace(configure=lambda **kw: calls.append(kw["text"])))
    for ext in ("docx", "xlsx"):
        path = root / f"Depth650_Review_{number}.{ext}"
        panel.ReviewPanel._open(obj, ext, limits=True, revision=number)
        assert calls[-1] == str(path)
        path.write_bytes(b"altered")
        panel.ReviewPanel._open(obj, ext, limits=True, revision=number)
        assert "Changed report" in calls[-1]


def test_limits_reports_are_verified(monkeypatch):
    from types import SimpleNamespace
    from components.ui import damper_review as panel

    calls = []
    monkeypatch.setattr(panel.os, "startfile", calls.append, raising=False)
    root = review._report_root()
    obj = SimpleNamespace(folder=root/"T1_INTERACTION",
                          status=SimpleNamespace(configure=lambda **kw: calls.append(kw["text"])))
    for ext in ("docx", "xlsx"):
        panel.ReviewPanel._open(obj, ext, limits=True)
        assert calls[-1] == str(root/"REVIEW_53"/f"Depth650_Review_53.{ext}")
    monkeypatch.setattr(panel, "_index", lambda _: {"Depth650_Review_53.xlsx": "bad"})
    panel.ReviewPanel._open(obj, "xlsx", limits=True)
    assert "Changed report" in calls[-1]


def test_sizing_cli_requires_gui_and_only_opens_views(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from components.ui import trial_runs

    calls = []
    view = SimpleNamespace(show_member_review=lambda: calls.append("review"),
                           after_idle=lambda fn: fn(), show_sizing=lambda: calls.append("sizing"),
                           mainloop=lambda: calls.append("loop"))
    monkeypatch.setattr(trial_runs, "monitor", lambda *a, **k: view)
    with pytest.raises(SystemExit):
        trial_runs.main([str(tmp_path), "--sizing"])
    assert not calls
    trial_runs.main([str(tmp_path), "--gui", "--sizing"])
    assert calls == ["review", "sizing", "loop"]
