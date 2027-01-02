# Interaction and joints

[Module](../../../../components/ui/run_checks.py) · [Tests](../../../../tests/test_run_checks.py) · [Form](trial_runs.py.md) · [Results](size_results.py.md)

The tab shows the checks of finished runs with the final sizes. **Show** chooses the group. The dampers have [their own tab](damper_results.py.md).

Interaction means axial force and bending acting together in a column or wall. Joint means the block where a beam crosses a column, which is checked for shear. The text above the table uses the filtered rows and identifies missing evidence.

**Decided by** gives the linked project screen for the same run. Its peak can occur at another location or time. The pairs are `DECIDED_BY` in [check_sources](../validation/check_sources.py.md). A missing deciding check gives “Not checked”. Governing rows say “this check”.

**Show → Strength paths** separates gross axial capacity from confined section interaction and confined strain. Select a row for its material basis. The project uses a 45 MPa cube, a 36 MPa plain cylinder and cage-dependent peaks. The combined workbook and Word report compare the matched pages with all saved runs.

Yellow **Review >1** rows flag supplementary comparisons for review. The plate interaction comparison alone cannot establish yield or a pass. Read it with the recorded strain check. The form shows an exceeded limit or missing strain where applicable. Each reference page must match the saved run, motion, direction and part unambiguously.

| Show | Checks |
| --- | --- |
| Interaction and joints | Column axial force and bending in both directions, joint shear, wall shear, plate force and strain, and the separate plate interaction reference where available |
| Dampers | Force and stroke against the rating, with their margins |
| Published references | Supplementary comparisons from individual run pages. Amber marks ratios above unity or invalid readings. |
| Saved review | Follow-up for each original ratio above one. The **Review >1** button clears filters and opens this group. |
| All members | Governing checks only |

**Finding** separates missing evidence, further ratios above unity and related checks within their screen. The original comparison remains visible even when the related screen is within its limit. Select a row for force, deformation, local and record time, source and the next check. The net RC value for a storey is the peak individual pier in that group. Transfer uses the sampled Review 58 comparison. See the [saved review](../../../validation/20261231_FINAL_RUNS/README.md) for definitions and coverage.

The form matches the archived result, model, page, element, storey, part, schedule and unrounded ratio. It verifies the reviewed CSV against its manifest. Missing, conflicting or duplicate matches stay open. The combined reports use the same records. No solver or live recorder is opened by the review.

The reference count shows how many runs have matching published pages. To match, a page must identify the same short interval and part and agree with the combined table on shared check values at five-decimal precision. Duplicate checks or ambiguous pages are omitted. A comparison already present in the governing table appears only once. Missing reference pages convey no evidence about acceptance.

Filter by layout, earthquake, direction, **Bars**, member, check, storey or result. Choose **earlier** or **latest** to compare runs with the same beam reinforcement schedule. For Northridge YX, M0–M4 used earlier bars and M5–M6 used new bars. The line below the table gives the clause, page, limit, document, authors and DOI from [check_sources](../validation/check_sources.py.md).

The Bars column uses the schedule recorded in `Response.csv` for each run, including its supplementary comparisons. A dash means the schedule is unknown. A missing or duplicate run, a conflicting layout, earthquake, direction or part, or a blank schedule leaves the governing row visible without assigning it to either schedule. References still require a unique matching interval. Filtering leaves ratios and results unchanged.

**All checks of this run**, or a double-click, opens the [window of that run](trial_review.py.md).

Selecting a column axial result shows the sampled, every-step and design-reference maxima when the [replay](../../../validation/20261231_FINAL_RUNS/Evidence/Columns.csv) matches the saved result. The lookup requires a verified CSV, a unique run, the recorded bars and interval, and the same governing sampled object and ratio. The same data populate **Column replay** in Excel.

The table refreshes when `Checks.csv` or `Response.csv` changes, or when the published runs directory changes. It does not open a running model.

A marked comparison of the plate alone or of the coupling beam shear also shows the value of the whole section in the same run (`section_text`, from [Sections.csv](size_results.py.md)).

**Bars** also offers **paired**, the [third set of bars](../../../validation/20270102_PAIR_BARS/README.md) of the runs from Kobe on.
