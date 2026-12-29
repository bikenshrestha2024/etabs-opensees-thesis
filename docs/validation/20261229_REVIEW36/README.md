# Review 36 evidence

Run `python -B docs/validation/20261229_REVIEW36/verify36.py` from an intact checkout with the full [review](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_36/README.md) and REPORTS index. This reads portable evidence only. Data hashes are in Evidence.csv. The numerical source files remain under their individual GitHub release links.

## Reproduction scope

Use pre-existing frozen inputs in an isolated copy for the following steps. The working directories use exclusive creation. The private source model, result and history directories are required. No solver is invoked.

1. `readback36.py` validates the release ZIP and two reports. `advance.py 39` and `review36.py` extend the previous 38-window working set after verified publication. The prior Study34 templates and Study35 tables are required. Use the script directory layout in Study36 next to the other private studies. `latest36.py` reads M3 and M4 Chi-Chi YX from the two completed local histories. The 40th result is outside the 39-row historical index at this cutoff.
2. Run the [sizing tools](../../../tools/preview50_sizing/README.md) for the assignment, support, fixed-force and straight-bar checks. The 184 Trial F zone overrides and the 188 for each alternative have different schedules. The alternatives retain the original force inputs, with four changes to end zones on two beams. Projection results use moved bars and may not be treated as a new section-strength calculation.
3. The [coverage audit](../../../tools/preview50_wall/README.md) maps the M5 accepted clock to signed samples. Source hashes in Coverage.json refer to the native record. GorkhaCut.json retains the prior envelope bounds. An isolated 24-component recorder prototype is covered by synthetic tests. It has no live solver connection. The [motion check](../../../tools/preview50_queue/README.md) uses 14 P36 controls, each compared with the same event, orientation and part as its held target.
4. To regenerate the deliverables, provide copies of the report CSVs in the Office/Release working directory. Run report.py, render.mjs with the spreadsheet runtime dependency root and pack.py with the spreadsheet skill path. The workbook includes live formulas for the M5 total shear check. Production Office files remain immutable.

## Operating status

On 29 December the user paused new starts. Only the existing dispatcher was suspended to avoid pausing in-flight processes. Its status table stops updating while suspended. Use individual run logs, accepted clocks and native completion gates for subsequent progress. Both case groups have a separate PAUSE_STARTS marker. This flag is respected by the updated Studio. A suspended older dispatcher cannot load code changes. Do not wake it with its original waiting list to test a different model. The geometry check cannot establish actual nonlinear bar placement, validated wall action, coupling forces, or device suitability.
