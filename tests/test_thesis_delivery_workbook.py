import json

import pytest
from openpyxl import load_workbook

from components.inputs.output_contract import create_case_run, record_case_status
from tools.build_thesis_delivery_workbook import main


def test_private_workbook_keeps_saved_statuses_and_current_registers(tmp_path):
    evidence = tmp_path / "evidence"
    attachments = tmp_path / "attachments"
    short = evidence / "short" / "02_RESULTS"
    short.mkdir(parents=True)
    attachments.mkdir()
    unknown = evidence / "unreadable"
    unknown.mkdir()
    filename = "DIRECT_EXISTING_NLTHA_STATUS.json"
    (unknown / filename).write_text("invalid JSON", encoding="utf-8")
    saved = short / filename
    saved.write_text(json.dumps({
        "status": "EXPLORATORY_TRUNCATED_TRIAL_ONLY",
        "independently_checked_case_histories": {
            "XY": {"last_time_s": 0.05}, "YX": {"last_time_s": 0.05},
        },
    }), encoding="utf-8")
    (short / "NLTHA_Response_Package.json").write_text("{}", encoding="utf-8")
    (attachments / "=sample.pdf").touch()
    output = tmp_path / "Thesis.xlsx"

    args = ["--evidence-root", str(evidence), "--attachments-root", str(attachments),
            "--output", str(output)]
    main(args)
    workbook = load_workbook(output)
    assert workbook.sheetnames == ["Start here", "Input provenance", "Saved runs", "Managed runs", "Matched records", "Literature", "Files"]
    provenance = list(workbook["Input provenance"].values)
    headers, *records = provenance
    by_id = {row[headers.index("Check ID")]: dict(zip(headers, row)) for row in records}
    assert by_id["RV-PROV-WINDOWS"]["Byte check"] == "RECEIPT_NOT_AVAILABLE"
    assert by_id["RV-PROV-FULLTABLE"]["Byte check"] == "MATCHED_LFS_OBJECT"
    assert by_id["RV-PROV-FULLTABLE"]["Windows transfer binding"] == "NOT_VERIFIED"
    assert by_id["RV-PROV-FULLTABLE"]["Public SHA-256"].startswith("9ca7f5c1")
    runs = workbook["Saved runs"]
    assert [runs.cell(2, col).value for col in range(1, 6)] == [
        "short/02_RESULTS", "EXPLORATORY_TRUNCATED_TRIAL_ONLY", 0.05, 0.05, "Open receipt",
    ]
    assert runs["F2"].hyperlink.target == saved.as_uri()
    assert runs["B3"].value == "UNREADABLE_STATUS"
    assert runs["C3"].value is None
    input_name = next(cell for cell in workbook["Files"]["C"] if cell.value == "=sample.pdf")
    assert input_name.data_type == "s"
    assert workbook["Matched records"].max_row == 17
    assert workbook["Literature"].max_row > 100
    workbook.close()

    published = output.read_bytes()
    with pytest.raises(FileExistsError):
        main(args)
    assert output.read_bytes() == published


def test_register_connects_managed_manifests_and_local_artifacts(tmp_path):
    root = tmp_path / "evidence"
    root.mkdir()
    run = create_case_run(root, "SOFTWARE_DIAGNOSTICS", "LITERATURE_INVENTORY_AUDIT", state="SOURCE_ONLY")
    manifest = record_case_status(run, "INCOMPLETE")
    guide = run / "02_RESULTS/READ_FIRST.md"
    guide.write_text("# Fixture report\n", encoding="utf-8")
    history = run / "02_RESULTS/accepted_history.csv.gz"
    history.touch()
    model_script = run / "00_INPUT_SOURCE/model.py"
    model_script.touch()

    invalid = create_case_run(root, "SOFTWARE_DIAGNOSTICS", "SAVED_CASE_REVIEW", state="SOURCE_ONLY")
    invalid_manifest = invalid / "00_INPUT_SOURCE/CASE_MANIFEST.json"
    data = json.loads(invalid_manifest.read_text(encoding="utf-8"))
    data.update(run_id="different", structural_acceptance="VERIFIED_BY_ENGINEERING_REVIEW")
    invalid_manifest.write_text(json.dumps(data), encoding="utf-8")
    (root / "independent.md").touch()
    output = tmp_path / "Index.xlsx"

    main(["--evidence-root", str(root), "--output", str(output)])
    book = load_workbook(output)
    try:
        start_link = next(row[1].hyperlink for row in book["Start here"].iter_rows(min_row=2)
                          if row[0].value == "Managed runs")
        assert start_link.location == "'Managed runs'!A1"
        sheet = book["Managed runs"]
        headers, good, bad = list(sheet.values)
        good_values = dict(zip(headers, good))
        bad_values = dict(zip(headers, bad))
        assert good_values["Run path"] == run.relative_to(root).as_posix()
        assert good_values["Manifest check"] == "VALID"
        assert good_values["Solver status"] == "INCOMPLETE"
        assert good_values["Engineering state"] == "NOT_VERIFIED"
        assert sheet.cell(2, headers.index("Manifest") + 1).hyperlink.target == manifest.as_uri()
        assert bad_values["Manifest check"] == "CHECK_FAILED"
        assert bad_values["Engineering state"] == "NOT_VERIFIED"
        assert "RUN_ID_MISMATCH" in bad_values["Issues"]
        files = book["Files"]
        guide_row = next(row for row in files.iter_rows(min_row=2) if row[2].value == guide.name)
        assert guide_row[5].value == good_values["Run path"]
        assert guide_row[5].hyperlink.target == manifest.as_uri()
        unrelated = next(row for row in files.iter_rows(min_row=2) if row[2].value == "independent.md")
        assert unrelated[5].value is None
        history_row = next(row for row in files.iter_rows(min_row=2) if row[2].value == history.name)
        assert history_row[4].hyperlink.target == history.as_uri()
        script_row = next(row for row in files.iter_rows(min_row=2) if row[2].value == model_script.name)
        assert script_row[4].value == "Path only"
        assert script_row[4].hyperlink is None
        assert script_row[5].value == good_values["Run path"]
    finally:
        book.close()
