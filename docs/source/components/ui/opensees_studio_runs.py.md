# Linked analysis results

The [opening comparison](../model/core_review.py.md) adds links to member counts, brace joint changes, response, load cases and FVD host actions in a matched report.

The linked results include separate links to the [brace checks](../model/core_review.py.md) and their trial reinforcement when available. Older X-only dashboards retain their original link.

The linked review exposes OpenSees nodes and elements, section ranges and FVD pin actions when their matching tables exist. See [Save all 14 Studio projects](opensees_studio_run_all.py.md).

**Shared pier and opening checks** groups the same member ID across all seven layouts. The comparison refuses missing or duplicate layouts for any location.

**Shear by layout** links the paired ShearSummary table when available for this exact model. Inspect newly exceeded and cleared checks separately.

**Before and after shear** appears in the linked results when the matching snapshot contains a ShearChanges table. Use the [fixed header controls](opensees_studio_run_all.py.md) to generate that table from a fully paired run.

[Source](../../../../components/ui/opensees_studio_runs.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

Both Studio projects reference one local HTML companion for a selected
assembly. The workbench refreshes the report in the background from the
canonical case manifests for Gravity, Modal, ESM, MRSM, linear time history
and nonlinear time history. The report uses the assembly SHA-256 and the
owning export, validates manifest identities, and links to archived artifacts.
GUI outputs registered as separate files carry their own SHA-256. Historical
runs lacking assembly evidence remain available through their stage folders.

The project adapters publish geometry and materials for review. The HTML
links carry the solver evidence from the applicable thesis analysis and use
its recorded status. The FVD review status identifies whether the current
case has a saved solver override or an inactive Studio-only link.

The converter and both Studio Results viewers reuse the bounded preview reader to display saved case CSV and JSON artifacts. Selection checks the model and artifact identity through the saved-run discovery path. The preview limits are 250 CSV rows or 192 KiB for JSON, with the complete file available in the case folder.

Use the [model-check publisher](../../tools/publish_export_model_checks.py.md) to register the read-only slab weight audit under Gravity and the isolated combined Kobe trial under Nonlinear time history. Both entries verify the source EDB, configuration and assembly fingerprints. The converter and both Studio editions select the joint-weight or component-envelope table automatically. The full building and isolated trial appear under separate result identities.

The signed ETABS audit appears under **ETABS comparisons** when the source EDB, converted configuration and assembly hashes match. It previews the combination-sign table and also links the exact ETABS case selections, analysis run flags and native availability. It uses an input-review status and does not appear as a solver action. [Signed ETABS audit publisher](../../tools/publish_export_model_checks.py.md)

## W42 wall-only diagnostic

The converter and both Studio Analysis case lists open the same local W42 coupled-wall time-history controls. Saved metrics and signed histories appear in the standard Results viewers on the matching export. See the [model and source guide](../nonlinear_time_history/coupled_wall_history.py.md) for geometry, citations and limits.

## Live nonlinear time history

`publish_live_nltha_progress` writes a mutable progress receipt and refreshes the linked results page. The monitor supplies accepted time, target time, status and ETA from the solver receipts. `read_live_nltha_progress` checks the assembly, configuration and source EDB hashes and validates the display fields before the HTML renderer or either Studio's **Live nonlinear progress** panel uses them. The HTML renderer escapes the fields. Progress receipts and completed run artifacts have separate lifecycles. A case can display `Measuring` while its pace is uncertain.

A layout supervisor publishes its combined table with `batch=True` to each participating assembly. Both Studios read the same verified rows without rebuilding each model's HTML result index on every progress update. Once a single-run receipt is more than two minutes newer, the display uses that receipt.

## Preliminary full-domain Kobe startup

A preliminary 0.10-second startup uses the regular nonlinear time-history
case registry with the state `RESEARCH_RC_STARTUP_0P10S`. Its receipt
`Preliminary_Kobe_Startup.json` binds the model, configuration and source EDB
digests. The converter opens `Support_Reactions.csv` by default and provides
the other saved CSV files in the same preview. Both Studio editions discover
the same registered case and preview the same archived files. The solver
status refers to the 0.10-second startup. The final calibrated Kobe analysis
requires its own full-record case.

## Coupling-beam research pilot receipts

A `RESEARCH_RC_COUPLING_PILOT` result uses the receipt `Kobe_Coupling_Pilot.json`. The linked run index checks the receipt hash and the original ETABS, OpenSees model and configuration hashes. The converter opens the saved `Support_Reactions.csv` with the damper history available in the same preview. Both Studio editions use the shared Analysis and Results selectors for these published runs. The run manifest carries the solver outcome. A completed pilot and an incomplete pilot are both research evidence. Neither establishes engineering qualification of reinforcement, connections or dampers.

Published SLS combinations are listed beside the ULS ones.

## Linear recorder links

The linked results page in each Studio reads the latest local comparison only if its Sources table matches the selected model, configuration and case path. Rebuild the comparison after a rerun. The page links to storeys, recorder files, core checks, initial analysis and load combinations as available.

## Recorder audit and stiffness review

Both Studio companions link to ShearByMethod and the Excel and Word pair when available for a matching latest review. Generate reports from Run all checks and refresh linked results. Each companion checks layout, model hash and configuration hash.

## Section sizing and source wall

A matching Sections.csv adds a **Wall and coupling beam dimensions** link to each saved Studio companion. Refresh after exporting the report.

The M5 section alternatives link appears when the matched review includes Sizing.csv.

Open **NBC wall and coupling beam checks** in either companion to inspect the matched NBCDesign table. If a layout is missing, rerun Design and regenerate the matrix.

Both editions share **Code clauses and papers** and **Model hashes and solver files** in Linked analysis and results. A missing References.csv hides the citation link. A missing model or a different configuration requires rebuilding the matched review. Refresh the companion after publishing new results.
