import json
from pathlib import Path


def test_prior_modal_numeric_digests_registered_as_compatible():
    root = Path(__file__).resolve().parents[1]
    compat = json.loads((root / "NUMERICAL_INPUT_COMPATIBILITY_V132.json").read_text(encoding="utf-8"))
    releases = [v["release"] for v in compat.values()]
    assert releases.count(135) == 4  # LF and CRLF digests of the two code states before the 2026-12-11/12 edits


def test_blank_reason_names_missing_modal_result(tmp_path):
    from components.inputs.analysis_autofill import _modal_mismatch_reason
    text = _modal_mismatch_reason(tmp_path, "ULS", "sha", "cfg", {"x"})
    assert text.startswith("PERIODS BLANK")
