"""Read-only NBC 105:2025 coverage summary for the Studio and main GUI forms.

[REF docs/source/components/nbc105/coverage_view.py.md]

Combines the heading-level source index and the sentence-level normative register
that already exist (`compliance_coverage.full_audit`). It adds no code-compliance
claim: every figure is a count of what the project has indexed, tested or still
has open. The status is always NOT_CERTIFIED while the mandatory gates are open.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from components.nbc105 import compliance_coverage as coverage

GROUP_ORDER = tuple(str(i) for i in range(1, 11)) + ("A", "B", "C")


def group_title(group):
    """Format the register heading for a clause or annex.

    [REF docs/source/components/nbc105/coverage_view.py.md]
    """
    return f"Annex {group}" if group in ("A", "B", "C") else f"Clause {group}"


def coverage_summary():
    """Return overall status, per-group counts, mandatory gates and the section list.

    [REF docs/source/components/nbc105/coverage_view.py.md]
    """
    records = coverage.read_source_index()
    audit = coverage.full_audit(records)
    register = audit["normative_register"]
    by_group = defaultdict(list)
    for row in records:
        by_group[row["group"]].append(row)
    groups = []
    for group in GROUP_ORDER:
        rows = by_group[group]
        reg = register.get("by_clause", {}).get(group, {})
        groups.append(dict(
            group=group, title=group_title(group), sections=len(rows),
            with_test=sum(1 for r in rows if r["test_ref"]),
            approved=sum(1 for r in rows if r["approval"] != "OPEN"),
            register_rows=reg.get("rows"),
            register_tested=reg.get("IMPLEMENTED_AND_TESTED"),
            register_manual=reg.get("MANUAL_PROJECT_CHECK"),
            module=next((r["canonical_module"] for r in rows if r["canonical_module"]), None)))
    sections = [dict(id=r["id"], group=r["group"], title=r["title"], page=r["printed_page"], approval=r["approval"],
                     test=r["test_ref"], module=r["canonical_module"] or r.get("reference_helper"),
                     evidence=r["evidence_required"]) for r in records]
    return dict(
        standard=audit["standard"], approval=audit["approval"], total_sections=audit["total_indexed_sections"],
        status_counts=audit["source_status_counts"], scope=audit["index_scope"], explanation=audit["explanation"],
        gates=[dict(name=name, status="OPEN") for name in audit["mandatory_gates"]],
        register=dict(status=register["status"], certified=register["certified"], rows=register["rows"],
                      dispositions=register["disposition_counts"], open_external=register["open_external_rows"]),
        annex_c=audit["annex_c_table_c1"], groups=groups, sections=sections)


def open_totals(summary):
    """One line for status bars: how many register rows still need project or external evidence.

    [REF docs/source/components/nbc105/coverage_view.py.md]
    """
    reg = summary["register"]
    return (f"{summary['approval']} · {sum(reg['open_external'].values())} of {reg['rows']} register rows open "
            f"(manual project check, external data, deferred design or untested) · "
            f"{len(summary['gates'])} mandatory gates open")
