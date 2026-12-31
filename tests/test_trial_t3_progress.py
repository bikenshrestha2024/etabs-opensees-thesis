"""Read-only T3 receipt counts. [REF docs/source/components/ui/trial_gorkha.py.md]"""

import json

import pytest

from components.ui import trial_gorkha as monitor
from components.ui import trial_t3_reports as reports
from test_trial_t3_reports import closed  # noqa: F401  shared synthetic final receipt


@pytest.fixture
def prepared(closed, monkeypatch):
    """Bind only our fixture's job to its synthetic identity."""
    digest = json.loads((closed.parent / "Finished.json").read_bytes())["identity_sha256"]
    jobs = [(layout, job, digest if job == closed.parent.name else pin)
            for layout, job, pin in monitor._t3_jobs()]
    monkeypatch.setattr(monitor, "_t3_jobs", lambda: jobs)
    return closed


def test_real_register_rejects_another_identity_and_changed_register(tmp_path, closed, monkeypatch):
    assert "check receipt M2" in monitor.progress(tmp_path)
    assert "final receipts 0/7" in monitor.progress(tmp_path)
    monkeypatch.setattr(monitor, "_T3_REGISTER", closed / "Inputs.json")
    assert monitor.progress(tmp_path) == "T3 · Check Review 57 input register"


def test_receipt_updates_independently_of_background_and_saved_queue(tmp_path, prepared):
    note = tmp_path / "OutriggerBeams/B21/Progress.json"
    note.parent.mkdir()
    note.write_text('{"status":"WAITING"}')
    root = prepared.parents[2]
    queue = root / "Queue.json"
    queue.write_text('{"runs":[{"state":"RUNNING"}]}')
    hold = root / "PAUSE_STARTS"
    hold.write_text("hold")
    receipt = prepared.parent / "Finished.json"
    saved = receipt.read_bytes()
    receipt.unlink()
    assert "final receipts 0/7" in monitor.progress(tmp_path)
    receipt.write_bytes(saved)
    line = monitor.progress(tmp_path)
    assert line.startswith("B21 · WAITING\nT3 final receipts 1/7 · local reports 1")
    assert "no receipt M0, M1, M3, M4, M5, M6" in line
    assert "snapshot" in line and "pass" not in line.lower()
    assert queue.read_text() == '{"runs":[{"state":"RUNNING"}]}' and hold.read_text() == "hold"


def test_pending_local_reports_and_bad_card_keep_final_receipt(tmp_path, prepared):
    card = reports.report_files(prepared)[0]
    saved = card.read_bytes()
    card.unlink()
    assert "local report pending M2" in monitor.progress(tmp_path)
    card.write_bytes(saved)
    assert "local reports 1" in monitor.progress(tmp_path)
    card.write_text("{}")
    line = monitor.progress(tmp_path)
    assert "final receipts 1/7 · local reports 0" in line and "check report M2" in line


def test_bad_receipt_or_failure_marker_cannot_reuse_cached_success(tmp_path, prepared):
    assert "final receipts 1/7" in monitor.progress(tmp_path)
    failure = prepared / "Failed.json"
    failure.write_text("{}")
    assert "failure marker M2" in monitor.progress(tmp_path)
    failure.unlink()
    receipt = prepared.parent / "Finished.json"
    saved = json.loads(receipt.read_bytes())
    saved["cuts"]["peak_matches"] = 374
    receipt.write_text(json.dumps(saved, indent=2))
    assert "final receipts 0/7" in monitor.progress(tmp_path)
    assert "check receipt M2" in monitor.progress(tmp_path)


def test_unchanged_refresh_uses_cached_receipt(tmp_path, prepared):
    line = monitor.progress(tmp_path)
    hits = monitor._t3_receipt.cache_info().hits
    assert monitor.progress(tmp_path) == line
    assert monitor._t3_receipt.cache_info().hits == hits + 1
