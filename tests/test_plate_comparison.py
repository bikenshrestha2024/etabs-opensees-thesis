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
    frozen = tmp_path / "frozen" / "REVIEW_40"
    for original in (base / "CaseStoreys.csv", base.parent / "REVIEW_41/KocaeliXY.csv"):
        dest = frozen.parent / original.parent.name / original.name
        dest.parent.mkdir(parents=True)
        dest.write_bytes(original.read_bytes())
    all_rows = panel.plate_windows(frozen)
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


def test_impact_checks_respect_direction_and_missing_capacity(tmp_path):
    one = dict(study="L5R40", layout="M5", method="NLTHA", axis="YX", member="Beam",
               check="Shear", ratio="", status="PENDING", location="", basis="Kocaeli")
    two = dict(one, axis="XY", ratio="1.14", status="REVIEW")
    three = dict(one, axis="XY", ratio="1.03", status="OVER")
    rows = [one, two, three]
    assert [tag for tag, _ in panel.impact_rows(rows, method="NLTHA", axis="YX")] == ["missing"]
    assert [tag for tag, _ in panel.impact_rows(rows, axis="XY")] == ["ref", "over"]
    assert not list(panel.impact_rows(rows, study="P36"))
    assert not list(panel.impact_rows(rows, layout="M6"))
    assert not list(panel.impact_rows(rows, member="Column"))
    mixed = [dict(two, event=event, part="1") for event in ("Kocaeli", "Gorkha")]
    selected, = panel.impact_rows(mixed, layout="M5", axis="XY", event="Gorkha")
    assert selected[0] == "ref" and selected[1][3:6] == ("Gorkha", "XY", "1")
    assert not list(panel.impact_rows(rows, event="Gorkha"))
    assert next(panel.impact_rows([one]))[1][3:6] == ("—", "YX", "—")
    for bad in [dict(one, status="WITHIN"), dict(one, status="WITHIN", ratio="1.03"),
                dict(three, ratio="0.99"), dict(three, ratio="nan"), dict(three, ratio="inf")]:
        with pytest.raises(ValueError):
            list(panel.impact_rows([bad]))

def test_kocaeli_index_requires_unique_complete_verified_storeys(tmp_path):
    import hashlib

    root = tmp_path / "REPORTS"
    folder = root / "REVIEW_40"
    (root / "REVIEW_42").mkdir(parents=True)
    base = batch.CODE / batch.REPORT
    for original in (base / "CaseStoreys.csv", base.parent / "REVIEW_41/KocaeliXY.csv"):
        dest = root / original.parent.name / original.name
        dest.parent.mkdir()
        dest.write_bytes(original.read_bytes())
    delta = root / "REVIEW_42/KocaeliDelta.csv"

    def write(layout, count):
        delta.write_bytes(("layout,event,axis,storey\n" + "".join(
            f"{layout},Kocaeli,XY,{j+1}\n" for j in range(count))).encode())
        digest = hashlib.sha256(delta.read_bytes()).hexdigest()
        (root / "INDEX.csv").write_text("file,sha256\nREVIEW_42/KocaeliDelta.csv," + digest)

    write("M2", 25)
    assert len(panel.plate_windows(folder)) == 44 * 25
    delta.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="catalogue"):
        panel.plate_windows(folder)
    write("M2", 24)
    with pytest.raises(ValueError, match="Incomplete"):
        panel.plate_windows(folder)
    write("M0", 25)
    with pytest.raises(ValueError, match="Duplicate"):
        panel.plate_windows(folder)


def test_trial_progress_requires_matching_complete_clock_and_signed_results(tmp_path, monkeypatch):
    import csv

    folder = batch.CODE / batch.REPORT
    table = folder.parent / "REVIEW_42/TrialWindows.csv"
    with table.open(encoding="utf-8-sig") as stream:
        jobs = list(csv.DictReader(stream))
    monkeypatch.setattr(panel, "_catalogue", lambda _, name: (
        [(42, table, batch.digest(table))] if name == "TrialWindows.csv" else []))
    study = tmp_path / "Study40"
    base = tmp_path / "Study42/Trials"
    job = jobs[1]
    assert job["layout"] == "M6"
    dry = base / "OtherInspected" / job["id"]
    dry.mkdir(parents=True)
    identity = json.dumps({"binding": {"job_sha256": job["job_sha256"]}})
    (dry / "Identity.json").write_text(identity)
    assert list(panel.trial_rows(folder, study))[1][1][7] == "Inspected"
    target = base / "Runs" / job["id"]
    (target / "run").mkdir(parents=True)
    (target / "Identity.json").write_text(identity)
    completed = target / "run/Completed.json"
    completed.write_text("{}")
    gate = dict(status="TRUNCATED_DIAGNOSTIC", accepted_states=3, full_record_completed=False,
                time_monotonic=True, accepted_channels_finite=True, achieved_time_s=float(job["duration_s"]))
    info = dict(gate=gate, run="run", completed_sha256=batch.digest(completed),
                identity_sha256=batch.digest(target / "Identity.json"), signed=dict(states=3, peak_matches=375))

    def status():
        (target / "Finished.json").write_text(json.dumps(info))
        return list(panel.trial_rows(folder, study))[1][1][7]

    assert status() == "Interval done"
    for key, value in [("accepted_states", 2), ("full_record_completed", True), ("time_monotonic", False),
                       ("accepted_channels_finite", False), ("achieved_time_s", float("nan"))]:
        info["gate"] = dict(gate, **{key: value})
        with pytest.raises(ValueError, match="completion"):
            status()
    info["gate"] = gate
    completed.write_text("changed")
    with pytest.raises(ValueError, match="completion"):
        status()


def test_axial_trial_is_separate_from_baseline():
    root = batch.CODE / batch.REPORT
    number, pairs = panel.axial_pair(root)
    assert number >= 44 and len(pairs) == 32
    assert {r["member"] for _, r in pairs} == {
        "Beam", "Column", "Steel plate", "FVD", "Brace", "Coupling beam", "Shear wall"
    }
    if number == 44:
        assert {r["key"] for _, r in pairs if r["status"] == "OVER"} == {
            "beam_shear", "beam_shear_torsion"
        }
        assert all(a["status"] != "OVER" for a, _ in pairs)
        assert sum(r["status"] == "NO DATA" for _, r in pairs) == 1


@pytest.mark.parametrize("mutation", ["duplicate", "wrong EA", "wrong model", "missing", "pass", "nan", "wrong axis"])
def test_axial_pair_rejects_wrong_evidence(monkeypatch, mutation):
    folder = batch.CODE / batch.REPORT
    original = panel._verified

    def altered(path, digest):
        data = original(path, digest)
        if path.name == "MemberYX.csv":
            if mutation == "duplicate":
                data[-1] = data[0]
            elif mutation == "wrong EA":
                data[0]["EA"] = "1.0"
            elif mutation == "wrong model":
                data[0]["model_sha256"] = "0" * 64
            elif mutation == "missing":
                data.pop()
            elif mutation == "pass":
                data[0].update(ratio="1.01", status="WITHIN")
            elif mutation == "wrong axis":
                data[0]["direction"] = "XY"
            else:
                data[0]["ratio"] = "nan"
        return data

    monkeypatch.setattr(panel, "_verified", altered)
    with pytest.raises(ValueError):
        panel.axial_pair(folder)

@pytest.mark.parametrize("field,value", [
    ("elapsed_s", "nan"), ("elapsed_s", "7.499"), ("relaxed", "1"), ("states", "1"),
    ("status", "RUNNING"), ("cuts", "374"), ("job_sha256", "a"*64), ("model_sha256", "a"*64),
    ("signed_sha256", "missing"), ("id", "wrong"),
])
def test_offline_trial_publication_checks(tmp_path, monkeypatch, field, value):
    job = dict(id="L5R40_M5_Kocaeli_XY_ULS_1", job_sha256="b"*64, model_sha256="c"*64, duration_s="7.5")
    rec = dict(job, status="TRUNCATED_DIAGNOSTIC", elapsed_s="7.5", states="3001",
               cuts="375", relaxed="0", completed_sha256="d"*64, signed_sha256="e"*64,
               archive_sha256="f"*64)
    entries = [(45, tmp_path, "d")]
    monkeypatch.setattr(panel, "_catalogue", lambda *_: entries)
    monkeypatch.setattr(panel, "_verified", lambda *_: [rec])
    assert panel._trial_publications(tmp_path, [job]) == {job["id"]: rec}
    entries.append((46, tmp_path, "d"))
    with pytest.raises(ValueError, match="duplicate"):
        panel._trial_publications(tmp_path, [job])
    entries.pop()
    rec[field] = value
    with pytest.raises(ValueError, match="publication"):
        panel._trial_publications(tmp_path, [job])


@pytest.mark.parametrize("field,value", [
    ("total_V_kN", "10000000"), ("rc_V_kN", "nan"), ("plate_mm", "99"),
    ("record", "missing"), ("record", "duplicate"), ("total_record_s", "22"),
    ("NMV_reference", "nan"), ("pier_screen", "-1"),
])
def test_published_signed_cut_checks(monkeypatch, field, value):
    folder = batch.CODE / batch.REPORT
    name = "L5R40_M5_Kocaeli_XY_ULS_1"
    data = panel.signed_cuts(folder, name)
    assert len(data) == 375 and all(tag != "over" for tag, _ in data)
    assert any(tag == "ref" for tag, _ in data)
    original = panel._verified

    def changed(path, digest):
        records = original(path, digest)
        if path.name == "L5Cuts.csv":
            if value == "missing":
                records.pop()
            elif value == "duplicate":
                records[-1] = records[0]
            else:
                records[0][field] = value
        return records

    monkeypatch.setattr(panel, "_verified", changed)
    with pytest.raises(ValueError):
        panel.signed_cuts(folder, name)


@pytest.fixture
def sizing_catalogue(tmp_path):
    import csv

    root = tmp_path / "REPORTS"
    folder = root / "REVIEW_40"
    folder.mkdir(parents=True)
    beam = dict(model="L5R40 M5", case="ESM", member="Beam", check="Shear and torsion",
                assigned="1168 mm", trial="1225 mm", baseline="1.025477", proposed="0.938",
                status="WITHIN", basis="Storey 13, sensitivity only")
    data = [dict(beam, member="Steel plate", case="Kocaeli XY", baseline="1.1",
                 status="REFERENCE", proposed="1.03", assigned="55 mm", trial="60 mm"),
            beam, dict(beam, case="MRSM", status="OVER", proposed="1.0000001"),
            dict(beam, model="P36 M2", member="FVD", case="20 P36 windows",
                 status="PENDING", baseline="", proposed=""),
            dict(beam, member="Column", status="MISSING", baseline="0.84", proposed="")]

    def register(number, rows):
        review = root / f"REVIEW_{number}"
        review.mkdir()
        trial = review / "SizingTrials.csv"
        with trial.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=panel.SIZING_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        for ext in ("docx", "xlsx"):
            (review / f"Depth650_Review_{number}.{ext}").write_bytes(f"{number}-{ext}".encode())
        index = root / "INDEX.csv"
        header = not index.exists()
        with index.open("a", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            if header:
                writer.writerow(("file", "sha256"))
            for path in review.iterdir():
                writer.writerow((path.relative_to(root).as_posix(), batch.digest(path)))
        return trial

    return folder, data, register


def test_sizing_distinguishes_zero_demand_from_absent_data(sizing_catalogue):
    folder, data, register = sizing_catalogue
    data[1].update(member="Brace", check="Extension after yield", baseline="0.0", proposed="")
    register(46, data)
    _, records = panel.sizing_trials(folder)
    shown, = panel.sizing_rows(records, member="Brace")
    assert shown[1][6:8] == ("0.0", "—")


def test_sizing_preserves_baseline_flags_and_separates_models(sizing_catalogue):
    folder, data, register = sizing_catalogue
    register(46, data)
    number, records = panel.sizing_trials(folder)
    assert number == 46
    assert [r["member"] for r in records] == sorted(r["member"] for r in data)
    rows = list(panel.sizing_rows(records))
    assert [tag for tag, _ in rows] == ["normal", "over", "missing", "missing", "ref"]
    assert rows[0][1][6:9] == ("↑ 1.025477", "0.938000", "WITHIN")
    assert rows[1][1][7] == "↑ 1.0000001"
    assert rows[3][1][6:8] == ("—", "—")
    assert list(panel.sizing_rows(records, member="Beam", case="ESM")) == rows[:1]
    assert list(panel.sizing_rows(records, model="P36 M2", status="PENDING")) == rows[3:4]
    assert not list(panel.sizing_rows(records, model="P36 M2", member="Beam"))


@pytest.mark.parametrize("field,value", [
    ("baseline", "nan"), ("proposed", "-1"), ("baseline", "inf"), ("proposed", "-0.00001"),
    ("status", "APPROVED"), ("proposed", "1.000001"), ("member", ""), ("basis", " "),
])
def test_invalid_sizing_trials_are_rejected(sizing_catalogue, field, value):
    folder, data, register = sizing_catalogue
    data[1][field] = value
    register(46, data)
    with pytest.raises(ValueError):
        panel.sizing_trials(folder)


def test_sizing_rejects_duplicate_or_unverified_supplements(sizing_catalogue):
    folder, data, register = sizing_catalogue
    register(46, data)
    trial = register(47, data + [data[0]])
    with pytest.raises(ValueError, match="Duplicate"):
        panel.sizing_trials(folder)
    trial.write_bytes(b"edited")
    with pytest.raises(ValueError, match="catalogue"):
        panel.sizing_trials(folder)


@pytest.mark.parametrize("extension", ["docx", "xlsx"])
def test_sizing_report_is_bound_to_its_review(sizing_catalogue, extension):
    folder, data, register = sizing_catalogue
    register(46, data)
    number, _ = panel.sizing_trials(folder)
    register(47, data)
    assert panel.sizing_trials(folder)[0] == 47
    path = panel._review_report(folder, number, extension)
    assert path == folder.parent / "REVIEW_46" / f"Depth650_Review_46.{extension}"
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        panel._review_report(folder, number, extension)
