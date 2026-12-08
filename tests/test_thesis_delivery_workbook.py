import json

import pytest
from openpyxl import load_workbook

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
    assert workbook.sheetnames == ["Start here", "Saved runs", "Matched records", "Literature", "Files"]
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
