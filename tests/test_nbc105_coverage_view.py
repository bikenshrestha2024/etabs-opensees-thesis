"""NBC 105:2025 coverage summary for the GUI: counts only, never an approval."""

from components.nbc105.coverage_view import GROUP_ORDER, coverage_summary, open_totals


def test_summary_covers_every_clause_and_annex_and_never_certifies():
    summary = coverage_summary()
    assert [row["group"] for row in summary["groups"]] == list(GROUP_ORDER)
    assert summary["approval"] == "NOT_CERTIFIED_SOURCE_AND_NATIVE_EVIDENCE_OPEN"
    assert summary["register"]["certified"] is False
    assert summary["total_sections"] == len(summary["sections"]) == sum(row["sections"] for row in summary["groups"])
    assert summary["total_sections"] >= 235
    assert summary["gates"] and all(gate["status"] == "OPEN" for gate in summary["gates"])
    assert summary["annex_c"]["status"] == "VERIFIED_SOURCE_DATASET"


def test_every_section_row_names_its_evidence_and_groups_are_consistent():
    summary = coverage_summary()
    assert all(row["evidence"].strip() and row["page"] >= 1 for row in summary["sections"])
    for group in summary["groups"]:
        rows = [r for r in summary["sections"] if r["group"] == group["group"]]
        assert len(rows) == group["sections"]
        assert group["with_test"] == sum(1 for r in rows if r["test"])


def test_status_line_counts_open_rows_and_gates():
    summary = coverage_summary()
    line = open_totals(summary)
    opened = sum(summary["register"]["open_external"].values())
    assert f"{opened} of {summary['register']['rows']} register rows open" in line
    assert f"{len(summary['gates'])} mandatory gates open" in line
    assert line.startswith("NOT_CERTIFIED")
