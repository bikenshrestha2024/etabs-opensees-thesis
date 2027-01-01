# Interaction and joints, and dampers

[Module](../../../../components/ui/run_checks.py) · [Tests](../../../../tests/test_run_checks.py) · [Form](trial_runs.py.md) · [Results](size_results.py.md)

Both tabs show one table: every check of every finished run with the final sizes, highest first. They differ in what **Show** is set to at the start.

| Show | Checks |
| --- | --- |
| Interaction and joints | Column axial force and bending in both directions, joint shear, wall shear, plate force and strain, and the separate plate interaction reference where available |
| Dampers | Force and stroke against the rating, with their margins |
| Published references | Supplementary comparisons from individual run pages. Amber marks ratios above unity or invalid readings. |
| All members | Governing checks only |

The reference count shows how many runs have matching published pages. To match, a page must identify the same short interval and part and agree with the combined table on shared check values at five-decimal precision. Duplicate checks or ambiguous pages are omitted. A comparison already present in the governing table appears only once. Missing reference pages convey no evidence about acceptance.

Filters: layout, earthquake, direction, member, check, storey and result. The line below the table gives the full source of the marked check from [check_sources](../validation/check_sources.py.md): clause, page, limit, document, authors and DOI.

**All checks of this run**, or a double-click, opens the [window of that run](trial_review.py.md).

The rows come from `Checks.csv` beside the queue. The publisher writes it after each finished run, and the table reads it again when it changes. No record of a running model is opened.
