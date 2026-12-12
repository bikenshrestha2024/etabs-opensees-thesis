from components.model.readiness_workbook import review_row_status


def test_row_status_never_approves_and_flags_placeholders():
    f = [{"path": "x"}]
    assert review_row_status(False, "", "", "", f) == "OPEN"
    assert review_row_status(True, "a", "a", "2026-12-12", f) == "PLACEHOLDER_ENTRY"
    assert review_row_status(True, "Drawing S-101 rev B", "", "2026-12-12", f) == "INCOMPLETE_REVIEW"
    assert review_row_status(True, "Drawing S-101 rev B", "Reviewer X", "2026-12-12", f) == "READY_FOR_SIGN_OFF"
    assert review_row_status(True, "Drawing S-101 rev B", "Reviewer X", "2026-12-12", []) == "INCOMPLETE_REVIEW"


def test_workbook_has_one_linked_sheet_per_readiness_check(tmp_path, monkeypatch):
    import json
    from openpyxl import load_workbook
    from components.model import readiness_gui, readiness_workbook
    from components.model.readiness import READINESS_CHECK_KEYS

    model = tmp_path / "nonlinear.py"
    model.touch()
    draft = tmp_path / "draft.json"
    draft.write_text(json.dumps({"approved_for_nltha": False, "checks": {}}), encoding="utf-8")
    item = {"status": "AVAILABLE_NOT_REVIEWED", "hint": "Exported evidence",
            "files": [{"path": "topology.json", "sha256": "a" * 64, "bytes": 42, "model_identity": "NOT_ASSERTED"}]}
    monkeypatch.setattr(readiness_gui, "evidence_inventory", lambda model: {"checks": {READINESS_CHECK_KEYS[0]: item}})
    monkeypatch.setattr(readiness_workbook, "_add_main_sheets", lambda *args: None)

    path = readiness_workbook.export_review_workbook(model, tmp_path / "readiness.xlsx", draft)
    book = load_workbook(path)
    try:
        checklist = book["Review checklist"]
        for row, (key, tab) in enumerate(zip(READINESS_CHECK_KEYS, readiness_workbook.CHECK_SHEETS, strict=True), start=5):
            assert book[tab]["B3"].value == tab
            assert book[tab]["B5"].value == key
            assert checklist.cell(row, 2).hyperlink.location == f"'{tab}'!B2"
        assert book[readiness_workbook.CHECK_SHEETS[0]]["D13"].value == 42
    finally:
        book.close()
    assert json.loads(draft.read_text(encoding="utf-8"))["approved_for_nltha"] is False
