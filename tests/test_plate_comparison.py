"""Studio plate comparison tests with no Tk window or real analysis process."""
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.ui import plate_batch as batch
from components.ui import plate_comparison as panel


def test_archive_can_be_read_from_a_copy_with_windows_line_endings(tmp_path):
    for name in panel.PINS:
        data = (batch.CODE / batch.REPORT / name).read_bytes()
        (tmp_path / name).write_bytes(data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        assert panel.rows(tmp_path, name)
    assert {r["study"] for r in panel.rows(tmp_path, "M5.csv")} == set(batch.MODELS)
    path = tmp_path / "CaseStoreys.csv"
    path.write_bytes(path.read_bytes().replace(b"M0,", b"M9,", 1))
    with pytest.raises(ValueError, match="Unmatched"):
        panel.rows(tmp_path, path.name)


def test_archived_screen_and_combined_reference_are_separate():
    rows = panel.rows(batch.CODE / batch.REPORT, "CaseStoreys.csv")
    assert len(rows) == 42 * 25
    tag, row = next(panel.floors(rows, "M0", "Gorkha", "XY"))
    assert tag == "ref" and row[4] == "1.76812"
    assert row[-1].endswith("X12_Z0-2.5_X16-18@0")
    tag, row = list(panel.floors(rows, "M5", "Gorkha", "XY"))[1]
    assert tag == "over"
    assert row[:4] == (2, 55, "1.05182", "0.42080")
    assert row[7:9] == ("0.68846", "1/1")
    floors = list(panel.floors(rows))
    assert len(floors) == 25
    for _, row in floors:
        assert row[8] == "36/42"
        assert row[1] == (55 if row[0] <= 5 else 36)
        assert row[5] == (row[6] if row[0] <= 5 else row[4])
    gaps = list(panel.floors(rows, "M0", "Loma Prieta", "XY", flagged=True))
    assert len(gaps) == 25
    assert all(tag == "missing" and r[4:7] == ("—", "—", "—") and r[8] == "0/1"
               for tag, r in gaps)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf8")


@pytest.fixture
def study(tmp_path, monkeypatch):
    root = tmp_path / "outputs/Study40"
    key = "L5R40"
    model, logs, script = batch.paths(root, key)
    case = model / "Cases/M5"
    checks = case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks"
    header = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand/ULS_TBI_model_config.json"
    baseline = logs / "baselineReceipt.json"
    status = dict(model_sha256="model", config_sha256="config", status="FINISHED",
                  jobs=[dict(key=k, status="DONE") for k in ("GRAVITY", "LOAD_PATH", "MODAL_ULS")])
    write(checks / "01/Status.json", status)
    write(baseline, status)
    script.write_text("# test only", encoding="utf8")
    monkeypatch.setattr(batch, "MODELS", {key: ("Lower5", script.name, batch.digest(script), batch.digest(baseline))})
    monkeypatch.setattr(batch, "subprocess", Mock())
    status["jobs"] = [dict(key=k, status="DONE") for k in batch.KEYS]
    return SimpleNamespace(root=root, key=key, logs=logs, header=header, baseline=baseline,
                           active=checks / "02/Status.json", final=logs / "spectrumReceipt.json", status=status)


def test_snapshot_requires_verified_receipt_for_completion(study):
    s = study
    assert batch.snapshot(None, s.key)[1:] == ("Offline", {})
    assert batch.snapshot(s.root, s.key) == ("Pending", "Waiting", {})
    write(s.header, dict(lintels=[dict(vu_kN=i) for i in range(100)], nmodes=96))
    s.status["jobs"][-1]["status"] = "RUNNING"
    write(s.active, s.status)
    assert batch.snapshot(s.root, s.key)[:2] == ("99.0 kN", "MRSM")
    s.status["jobs"][-1]["status"] = "DONE"
    write(s.active, s.status)
    assert batch.snapshot(s.root, s.key)[1] != "Complete"
    write(s.final, s.status)
    assert batch.snapshot(s.root, s.key)[1] == "Complete"


@pytest.mark.parametrize("change", [{"model_sha256": "other"}, {"config_sha256": "other"}, {"jobs": []}])
def test_snapshot_rejects_other_model_or_missing_jobs(study, change):
    write(study.final, {**study.status, **change})
    with pytest.raises(ValueError, match="identity|stage mismatch"):
        batch.snapshot(study.root, study.key)


@pytest.mark.parametrize("count,modes", [(99, 96), (100, 48)])
def test_rejects_incomplete_coupling_inputs(study, count, modes):
    write(study.header, dict(lintels=[dict(vu_kN=10)] * count, nmodes=modes))
    with pytest.raises(ValueError, match="TBI"):
        batch.snapshot(study.root, study.key)


def test_gui_start_rejects_offline_changed_or_reserved_study(study):
    with pytest.raises(ValueError, match="unavailable"):
        batch.start(None)
    write(study.baseline, {})
    with pytest.raises(ValueError, match="baseline changed"):
        batch.start(study.root)
    lock = study.root / "Studio/Batch.lock"
    write(lock, 123)
    with pytest.raises(ValueError, match="reserved"):
        batch.start(study.root)
    assert batch.read(lock) == 123
    batch.subprocess.Popen.assert_not_called()


@pytest.mark.skipif(os.name != "nt", reason="Windows batch")
@pytest.mark.parametrize("problem,expected", [
    ("dispatch", "Old dispatch guards"), ("existing", "existing attempt"), ("coupling", "header receipts")
])
def test_batch_fails_closed_and_releases_reservation(study, monkeypatch, problem, expected):
    monkeypatch.setitem(sys.modules, "psutil", Mock())
    if problem == "existing":
        (study.logs / "spectrum.log").touch()
    if problem == "coupling":
        for folder in ("Depth650_4000", "Study33/TrialF"):
            write(study.root.parent / folder / "Cases/Nonlinear_Queue/PAUSE_STARTS", True)
    with pytest.raises(ValueError, match=expected):
        batch.run_batch(study.root, wait_limit=-1)
    assert not (study.root / "Studio/Batch.lock").exists()
    assert expected in batch.read(study.root / "Studio/Status.json")["message"]
    batch.subprocess.run.assert_not_called()


def test_reject_duplicate_stages_or_failed_final_status(study):
    write(study.final, {**study.status, "status": "FAILED"})
    assert batch.snapshot(study.root, study.key)[1] != "Complete"
    study.status["jobs"].append(study.status["jobs"][0])
    write(study.final, study.status)
    with pytest.raises(ValueError, match="stage mismatch"):
        batch.snapshot(study.root, study.key)


@pytest.mark.skipif(os.name != "nt", reason="Windows batch")
def test_headers_require_matching_script_and_batch_reservation(study, monkeypatch):
    monkeypatch.setitem(sys.modules, "psutil", Mock())
    lock = study.root / "Studio/Batch.lock"
    with pytest.raises(FileNotFoundError):
        batch.headers(study.root)
    write(lock, os.getpid())
    probe = study.logs.parent / "Header/proxy96.py"
    write(probe, {})
    write(probe.with_name("header.py"), {})
    with pytest.raises(ValueError, match="coupling scripts changed"):
        batch.headers(study.root)
    assert not lock.with_name("Headers.lock").exists()
    batch.subprocess.run.assert_not_called()


def test_offline_beams_and_axis_verification(monkeypatch, tmp_path):
    source = batch.CODE / batch.INPUT_FOLDER
    keys = [k for k in batch.MODELS if (source / (k + ".json")).is_file()]
    assert "L5R40" in keys
    for k in keys:
        info = batch.read(source / (k + "-receipt.json"))
        assert info["receipt_sha256"] == batch.digest(source / (k + ".json"))
        shears = batch.coupling_rows(None, k)
        assert len(shears) == 100
        assert shears[0]["vu_kN"] == info["peak_kN"]
    assert batch.snapshot(None, "L5R40")[:2] == ("2,797.4 kN", "Offline")
    sample = batch.read(source / "L5R40.json")
    monkeypatch.setattr(batch, "INPUT_FOLDER", tmp_path)
    assert batch.coupling_rows(None, "L5R40") == []
    file = tmp_path / "L5R40.json"

    def fixture(payload):
        write(file, payload)
        write(tmp_path / "L5R40-receipt.json", {"receipt_sha256": batch.digest(file)})

    fixture({**sample, "nmodes": 48})
    with pytest.raises(ValueError, match="mismatched"):
        batch.coupling_rows(None, "L5R40")
    fixture({**sample, "lintels": [sample["lintels"][0]] * 100})
    with pytest.raises(ValueError, match="locations"):
        batch.coupling_rows(None, "L5R40")
    sample["lintels"][0]["vu_kN"] += 20
    fixture(sample)
    with pytest.raises(ValueError, match="axis shear"):
        batch.coupling_rows(None, "L5R40")


def test_signed_kocaeli_supplement_adds_one_window_only(tmp_path):
    base = batch.CODE / batch.REPORT
    all_rows = panel.plate_windows(base)
    assert len(all_rows) == 43 * 25
    rows = list(panel.floors(all_rows))
    assert len(rows) == 25 and all(row[8] == "37/43" for _, row in rows)
    assert rows[0][1][4:7] == ("1.92890", "0.96443", "0.96443")
    assert len(list(panel.floors(all_rows, "M0", "Kocaeli", "XY"))) == 25
    assert not list(panel.floors(all_rows, "M1", "Kocaeli", "XY"))
    folder = tmp_path / "REVIEW_40"
    folder.mkdir()
    (folder / "CaseStoreys.csv").write_bytes((base / "CaseStoreys.csv").read_bytes())
    extra = tmp_path / "REVIEW_41"
    extra.mkdir()
    (extra / "KocaeliXY.csv").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Mismatched"):
        panel.plate_windows(folder)
