"""TDD regression for actual per-run 07_EXPORT_ZIP ownership (no ETABS/OpenSees)."""
from __future__ import annotations
import json
import sys
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from components.inputs.review_zip_paths import review_zip_directory
from components.ui.organized_results import publish_mrsm_review
from components.ui.history_review_tools import export_review_zip
from components.validation.seismic_review_bundle import bundle_seismic_review


def _run(tmp_path, stage="05_MRSM"):
    project=tmp_path/"export";project.mkdir(exist_ok=True)
    run=project/stage/"RUNS"/"ULS"/"example"/"20261122T164706_test"
    for child in ("00_INPUT_SOURCE","02_RESULTS","06_REVIEW","07_EXPORT_ZIP"):
        (run/child).mkdir(parents=True,exist_ok=True)
    (run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").write_text(
        '{"schema":"ETABS_OPENSEES_OUTPUT_CASE_V1","stage":"'+stage+'"}',
        encoding="utf8")
    return project,run


def test_resolves_existing_run_zip_from_nested_solver_folder(tmp_path):
    _project,run=_run(tmp_path)
    assert review_zip_directory(run/"02_RESULTS")==run/"07_EXPORT_ZIP"
    assert review_zip_directory(run/"02_RESULTS"/"Seismic_Review_Packages")==run/"07_EXPORT_ZIP"
    assert review_zip_directory(run/"06_REVIEW"/"Organized_Results")==run/"07_EXPORT_ZIP"


def test_mrsm_seismic_bundle_zip_goes_to_run_owned_zip_folder(tmp_path):
    project,run=_run(tmp_path)
    (project/"OpenSees_Complete_Model_Config_V118.json").write_text("{}",encoding="utf8")
    (run/"02_RESULTS"/"MRSM_Results_V132.json").write_text(
        '{"X_E0":{"force_scale":1.0}}',encoding="utf8")
    (run/'02_RESULTS'/'ULS_X_E0_Support_Reactions_V132.csv').write_text('tag,rz\n1,2',encoding='utf8')
    (run/'06_REVIEW'/'SAVED_CASE_COMPLETENESS.json').write_text('{"verified":6}',encoding='utf8')
    (run/'01_LOGS').mkdir()
    (run/'01_LOGS'/'MRSM_worker.log').write_text('saved solver log',encoding='utf8')
    metadata=run/'02_RESULTS'/'00_PROCESSING_METADATA'
    metadata.mkdir()
    (metadata/'MRSM_Results.processing.json').write_text('{}',encoding='utf8')
    (run/"02_RESULTS"/".mrsm_pending.xlsx.tmp").write_bytes(b"unfinished workbook")
    foreign=project/'02_MODEL'/'REBUILDS'/'OTHER'
    foreign.mkdir(parents=True)
    (foreign/'OpenSees_Complete_Model_Config_V118.json').write_text('{"other": true}',encoding='utf8')
    result=bundle_seismic_review(project,run/"02_RESULTS",method="MRSM",
                                include_comparison_template=False)
    from_run = bundle_seismic_review(project, run, method="MRSM",
                                    include_comparison_template=False)
    assert from_run == result
    path=Path(result["zip"])
    assert path.parent==run/"07_EXPORT_ZIP"
    assert path.is_file()
    assert Path(result["folder"]).parent==run/"06_REVIEW"/"Seismic_Review_Packages"
    with ZipFile(path) as z:
        assert "REVIEW_MANIFEST.json" in z.namelist()
        assert any(name.endswith('/MRSM_worker.log') for name in z.namelist())
        assert 'OpenSees_Direct/ULS_X_E0_Support_Reactions_V132.csv' in z.namelist()
        assert '06_REVIEW/SAVED_CASE_COMPLETENESS.json' in z.namelist()
        assert not any('processing.json' in name or '/OTHER/' in name
                       or name.endswith(".xlsx.tmp") for name in z.namelist())


def test_mrsm_organized_zip_goes_to_seventh_run_folder(tmp_path):
    _project,run=_run(tmp_path)
    (run/"02_RESULTS"/"MRSM_Results_V132.json").write_text(
        '{"X_E0":{"force_scale":1.0}}',encoding="utf8")
    (run/"02_RESULTS"/".mrsm_pending.xlsx.tmp").write_bytes(b"unfinished workbook")
    result=publish_mrsm_review(run/"02_RESULTS")
    path=Path(result["zip_files"]["MRSM_RUN"])
    assert path.parent==run/"07_EXPORT_ZIP"
    assert path.exists()
    assert Path(result["folder"]).parent==run/"06_REVIEW"/"Organized_Results"
    with ZipFile(path) as z:
        assert "MRSM/02_RESULTS/MRSM_Results_V132.json" in z.namelist()
        assert not any(name.endswith(".xlsx.tmp") for name in z.namelist())

    from_run = publish_mrsm_review(run)
    archive_from_run = Path(from_run["zip_files"]["MRSM_RUN"])
    assert archive_from_run.parent == path.parent
    assert Path(from_run["folder"]).parent == Path(result["folder"]).parent
    with ZipFile(path) as from_results, ZipFile(archive_from_run) as from_root:
        name = "MRSM/02_RESULTS/MRSM_Results_V132.json"
        assert from_root.read(name) == from_results.read(name)


def _saved_mrsm_case():
    return {
        "limit_state": "ULS", "axis": "X", "model_sha256": "a" * 64,
        "unscaled_modal_base_shear_kN": 100, "reference_ESM_base_shear_kN": 120,
        "force_scale": 1.2, "scaled_modal_base_shear_kN": 120,
        "mass_participation_percent": 95, "status": "synthetic response",
        "modal_rows": [],
        "stories": [{"story_number": 1, "height_m": 3.8, "scaled_story_shear_kN": 120,
                     "elastic_drift_ratio": .001, "design_drift_ratio": .004}],
    }


def test_mrsm_saved_report_stays_with_the_exact_run(tmp_path, monkeypatch):
    from openpyxl import load_workbook
    from components.response_spectrum import reports

    project, run = _run(tmp_path)
    output = run / "02_RESULTS"
    saved_result = output / "MRSM_Results_V132.json"
    case = _saved_mrsm_case()
    saved_result.write_text(json.dumps({"X_E0": case}), encoding="utf-8")
    other = run.with_name("other") / "02_RESULTS" / saved_result.name
    other.parent.mkdir(parents=True)
    other.write_text(json.dumps({"X_E0": dict(case, model_sha256="b" * 64)}), encoding="utf-8")

    with pytest.raises(ValueError, match="incompatible MRSM"):
        reports.saved_cases(project)
    assert reports.saved_cases(run) == reports.saved_cases(output) == [(saved_result, "X_E0", case)]
    monkeypatch.setattr(reports, "figures", lambda _cases: [])
    workbook_path = Path(reports.export_reports(run))
    assert workbook_path.parent == output
    wb = load_workbook(workbook_path, read_only=True)
    try:
        assert wb["Case summary"]["M6"].value == str(saved_result)
    finally:
        wb.close()

    full_review = bundle_seismic_review(project, run, method="MRSM", include_comparison_template=False)
    organized_review = publish_mrsm_review(run)
    expected_workbook = workbook_path.read_bytes()
    with ZipFile(full_review["zip"]) as full, ZipFile(organized_review["zip_files"]["MRSM_RUN"]) as organized:
        assert full.read(f"OpenSees_Direct/{workbook_path.name}") == expected_workbook
        assert organized.read(f"MRSM/03_EXCEL/{workbook_path.name}") == expected_workbook

    saved_result.unlink()
    assert reports.saved_cases(run) == reports.saved_cases(output) == []
    with pytest.raises(ValueError, match="No saved MRSM_Results"):
        reports.export_reports(run)


@pytest.mark.parametrize("failure", ["interrupted", "invalid_zip", "invalid_workbook_xml", "missing_sheet"])
def test_mrsm_failed_workbook_save_preserves_previous_report(tmp_path, monkeypatch, failure):
    from openpyxl import Workbook, load_workbook
    from components.response_spectrum import reports

    _, run = _run(tmp_path)
    output = run / "02_RESULTS"
    result = output / "MRSM_Results_V132.json"
    case = _saved_mrsm_case()
    result.write_text(json.dumps({"X_E0": case}), encoding="utf-8")
    monkeypatch.setattr(reports, "figures", lambda _cases: [])
    target = Path(reports.export_reports(run))
    previous_workbook = target.read_bytes()
    case["stories"][0]["design_drift_ratio"] = .005
    result.write_text(json.dumps({"X_E0": case}), encoding="utf-8")
    result_bytes = result.read_bytes()
    attempted = []

    def broken_save(_workbook, path):
        path = Path(path)
        attempted.append(path)
        if failure == "invalid_workbook_xml":
            with ZipFile(path, "w") as archive:
                archive.writestr("[Content_Types].xml", b"")
                archive.writestr("xl/workbook.xml", b"")
        elif failure == "missing_sheet":
            complete = BytesIO()
            simple = Workbook()
            simple.remove(simple.active)
            for name in _workbook.sheetnames:
                simple.create_sheet(name)
            save_workbook(simple, complete)
            with ZipFile(complete) as source, ZipFile(path, "w") as archive:
                for name in source.namelist():
                    if name != "xl/worksheets/sheet1.xml":
                        archive.writestr(name, source.read(name))
        else:
            path.write_bytes(b"incomplete XLSX container")
        if failure == "interrupted":
            raise OSError("interrupted MRSM workbook save")

    error, pattern = (
        (OSError, "interrupted MRSM") if failure == "interrupted" else (ValueError, "invalid XLSX")
    )
    save_workbook = Workbook.save
    with monkeypatch.context() as failures:
        failures.setattr(Workbook, "save", broken_save)
        with pytest.raises(error, match=pattern):
            reports.export_reports(output)
    assert target.read_bytes() == previous_workbook
    staged, = attempted
    assert staged != target and staged.parent == target.parent
    assert staged.name.endswith(".xlsx.tmp")
    assert not staged.exists()
    assert result.read_bytes() == result_bytes

    assert Path(reports.export_reports(run)) == target
    assert target.read_bytes() != previous_workbook
    workbook = load_workbook(target, read_only=True, data_only=True)
    try:
        assert workbook["Case summary"]["I6"].value == .005
        assert workbook["Case summary"]["M6"].value == str(result)
    finally:
        workbook.close()


def test_history_manual_zip_goes_to_sibling_seventh_run_folder(tmp_path):
    _project,run=_run(tmp_path,"07_NONLINEAR_TIME_HISTORY")
    (run/"02_RESULTS"/"Nonlinear_Time_History_RunConfig.json").write_text(
        '{"trial_duration_s":0}',encoding="utf8")
    result,manifest=export_review_zip(run/"02_RESULTS","nonlinear")
    assert Path(result).parent==run/"07_EXPORT_ZIP"
    assert manifest["status"]=="REVIEW_EVIDENCE_NOT_ENGINEERING_ACCEPTANCE"


def test_legacy_noncanonical_root_gets_local_seventh_folder(tmp_path):
    root=tmp_path/"legacy_results";root.mkdir()
    assert review_zip_directory(root)==root/"07_EXPORT_ZIP"


@pytest.fixture
def native_eq_export(tmp_path, monkeypatch):
    from tools.ETABS_EQX_EQY_PDELTA_EXPORT import main

    edb = tmp_path / "fixture.edb"
    edb.write_bytes(b"synthetic model identity")
    sap = SimpleNamespace(GetModelFilename=lambda: str(edb), GetPresentUnits=lambda: 6)
    adapter = SimpleNamespace(connect_etabs=lambda: SimpleNamespace(SapModel=sap))
    monkeypatch.setitem(sys.modules, "OpenSees_Project_Inputs_V123", adapter)

    def extract(_sap, out, *, log):
        (out / "base_fixture.csv").write_bytes(b"fixture,1\n")
        return {"selected_eq_case_names": ["EQX"], "failed_case_or_table_queries": 0}

    monkeypatch.setattr(
        "components.validation.etabs_eq_pdelta_native_extract.export_eq_pdelta_native_evidence",
        extract,
    )
    output = tmp_path / "selected"
    return output, lambda: main(output)


def test_native_eq_zip_matches_local_manifest_and_stays_in_owning_folder(native_eq_export):
    _, publish = native_eq_export
    out = publish()
    manifest = (out / "UPLOAD_MANIFEST.json").read_bytes()
    archive = out / "07_EXPORT_ZIP" / (out.name + "_UPLOAD.zip")
    with ZipFile(archive) as zipped:
        rows = json.loads(manifest)["files"]
        assert {entry["name"] for entry in rows} == {
            "ETABS_Active_Source_Identity.json", "ETABS_EQ_Extraction.log", "base_fixture.csv",
        }
        assert set(zipped.namelist()) == {"UPLOAD_MANIFEST.json", *(row["name"] for row in rows)}
        assert zipped.read("UPLOAD_MANIFEST.json") == manifest
        for row in rows:
            payload = zipped.read(row["name"])
            assert payload == (out / row["name"]).read_bytes()
            assert len(payload) == row["size"]
            assert sha256(payload).hexdigest() == row["sha256"]


def test_native_eq_exports_in_one_second_keep_separate_evidence(native_eq_export, monkeypatch):
    _, publish = native_eq_export
    timestamps = iter((datetime(2026, 12, 7, 12, 0, 0, 1), datetime(2026, 12, 7, 12, 0, 0, 2)))
    monkeypatch.setattr("tools.ETABS_EQX_EQY_PDELTA_EXPORT.datetime",
                        SimpleNamespace(now=lambda: next(timestamps)))
    first = publish()
    earlier, = (first / "07_EXPORT_ZIP").glob("*.zip")
    previous = earlier.read_bytes()
    second = publish()
    assert first.name == "ETABS_EQ_PDelta_Evidence_20261207_120000"
    assert second.name == first.name + "_2"
    assert earlier.read_bytes() == previous
    assert len(list((second / "07_EXPORT_ZIP").glob("*.zip"))) == 1


@pytest.mark.parametrize("failure", ["interrupted", "changed_payload"])
def test_native_eq_zip_failure_preserves_extraction_without_publishing(
    native_eq_export, monkeypatch, failure,
):
    output, publish = native_eq_export
    write = ZipFile.write

    def fail(archive, source, arcname):
        if arcname == "base_fixture.csv" and failure == "changed_payload":
            archive.writestr(arcname, b"fixture,2\n")
            return
        write(archive, source, arcname)
        if arcname == "base_fixture.csv":
            raise OSError("Interrupted compression")

    monkeypatch.setattr(ZipFile, "write", fail)
    with pytest.raises(OSError, match="Interrupted compression|ZIP member"):
        publish()
    out, = output.iterdir()
    assert (out / "base_fixture.csv").read_bytes() == b"fixture,1\n"
    assert (out / "ETABS_EQ_Extraction_Error.log").is_file()
    assert list((out / "07_EXPORT_ZIP").iterdir()) == []
