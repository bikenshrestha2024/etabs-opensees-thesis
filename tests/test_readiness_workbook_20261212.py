from components.model.readiness_workbook import review_row_status


def test_row_status_never_approves_and_flags_placeholders():
    f = [{"path": "x"}]
    assert review_row_status(False, "", "", "", f) == "OPEN"
    assert review_row_status(True, "a", "a", "2026-12-12", f) == "PLACEHOLDER_ENTRY"
    assert review_row_status(True, "Drawing S-101 rev B", "", "2026-12-12", f) == "INCOMPLETE_REVIEW"
    assert review_row_status(True, "Drawing S-101 rev B", "Reviewer X", "2026-12-12", f) == "READY_FOR_SIGN_OFF"
    assert review_row_status(True, "Drawing S-101 rev B", "Reviewer X", "2026-12-12", []) == "INCOMPLETE_REVIEW"
