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


def _publish(root, runs, checks):
    reports = next(p for p in root.parents if p.name == "REPORTS")
    folder = root / "T1_INTERACTION"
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


def test_progress_and_member_detail_agree(closed):
    root, saved, entry, _ = closed
    catalogue = review.Catalogue()
    assert catalogue.label(saved) == "1 over · 1 refs · 1 gaps"
    rows, pmm = review._checks(root, catalogue.sources[entry["job"]])
    assert pmm is None
    assert [r["status"] for r in rows] == ["WITHIN", "OVER", "REFERENCE", "REVIEW", "GAP", "NA"]
    assert rows[3] == dict(member="Steel plate", check="plate", status="REVIEW", ratio="1.34",
                           location="S1 / P2 at 47.1250 s", basis="Sampled")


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


def test_panel_follows_status_and_receipt_changes_without_reloading_every_tick(closed):
    from types import SimpleNamespace
    from components.ui.damper_review import ReviewPanel

    root, saved, _, _ = closed
    changes = []
    panel = SimpleNamespace(folder=root / "T1_INTERACTION", version=None, box="review",
                            book=SimpleNamespace(select=lambda: "review"),
                            refresh=lambda: changes.append(panel.states))
    states = {saved["folder"]: "RUNNING"}
    ReviewPanel.follow(panel, states)
    states[saved["folder"]] = "Interval done"
    ReviewPanel.follow(panel, states)
    ReviewPanel.follow(panel, states)
    (saved["folder"] / "Failed.json").write_text("{}", encoding="utf-8")
    ReviewPanel.follow(panel, states)
    assert [s[saved["folder"]] for s in changes] == ["RUNNING", "Interval done", "Interval done"]
