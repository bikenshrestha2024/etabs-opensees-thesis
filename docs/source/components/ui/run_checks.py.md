# Interaction and joints

[Module](../../../../components/ui/run_checks.py) · [Tests](../../../../tests/test_run_checks.py) · [Form](trial_runs.py.md) · [Results](size_results.py.md)

The tab shows the checks of finished runs with the final sizes. **Show** chooses the group. The dampers have [their own tab](damper_results.py.md).

Interaction means axial force and bending acting together in a column or wall. Joint means the block where a beam crosses a column, which is checked for shear. The text above the table uses the filtered rows and identifies missing evidence.

**Decided by** names the check that decides for a comparison in the same run, with PASS or FAIL and its ratio. The pairs are `DECIDED_BY` in [check_sources](../validation/check_sources.py.md). A comparison uses a design strength without confinement, a wall without its steel plate, or the first yield of steel, so a ratio above 1 is no failed member. If one of the deciding checks is missing, the column says “Not checked”. Governing rows say “this check”.

Yellow **Review >1** rows flag supplementary comparisons for review. The plate interaction comparison alone cannot establish yield or a pass. Read it with the recorded strain check. The form shows an exceeded limit or missing strain where applicable. Each reference page must match the saved run, motion, direction and part unambiguously.

| Show | Checks |
| --- | --- |
| Interaction and joints | Column axial force and bending in both directions, joint shear, wall shear, plate force and strain, and the separate plate interaction reference where available |
| Dampers | Force and stroke against the rating, with their margins |
| Published references | Supplementary comparisons from individual run pages. Amber marks ratios above unity or invalid readings. |
| All members | Governing checks only |

The reference count shows how many runs have matching published pages. To match, a page must identify the same short interval and part and agree with the combined table on shared check values at five-decimal precision. Duplicate checks or ambiguous pages are omitted. A comparison already present in the governing table appears only once. Missing reference pages convey no evidence about acceptance.

Filter by layout, earthquake, direction, **Bars**, member, check, storey or result. Choose **earlier** or **latest** to compare runs with the same beam reinforcement schedule. For Northridge YX, M0–M4 used earlier bars and M5–M6 used new bars. The line below the table gives the clause, page, limit, document, authors and DOI from [check_sources](../validation/check_sources.py.md).

The Bars column uses the schedule recorded in `Response.csv` for each run, including its supplementary comparisons. A dash means the schedule is unknown. A missing or duplicate run, a conflicting layout, earthquake, direction or part, or a blank schedule leaves the governing row visible without assigning it to either schedule. References still require a unique matching interval. Filtering leaves ratios and results unchanged.

**All checks of this run**, or a double-click, opens the [window of that run](trial_review.py.md).

The table refreshes when `Checks.csv` or `Response.csv` changes, or when the published runs directory changes. It does not open a running model.
