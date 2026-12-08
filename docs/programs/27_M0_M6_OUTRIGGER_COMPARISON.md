# Stage 06 — controlled M0–M6 seismic response comparisons

Once all seven model variations have complete experimental and numerical input validation, use 33_COMPARE_OUTRIGGERS.py with M0_M6_Comparison_Manifest.json. The manifest must list one entry per variant M0–M6, source geometry/mass/record-settings SHA256 invariants, distinct model export SHA, outrigger floor lists, and paths to explicit case summary JSON files.

Every case summary must identify pair_id, ULS/SLS, XY/YX, record SHA, finite full-duration evidence and comparable peak metrics. The comparator rejects missing pairs, partial runs, inconsistent input hashes and missing sources. It computes numerical maxima and separate ULS/SLS pair-level aggregation and reductions relative to M0; it never grants design or device acceptance.

**Not yet supplied:** Seven independently reconstructed ETABS exports with actual M0–M6 geometry/devices, at least three paired motions for ULS and SLS, full-converged bidirectional Kobe and others, and reviewed component calibration. The research-only comparison will fail closed until these exist.

Reference: NBC 105:2025 Section 9.3.2.1; Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711. Do not transfer published FVD reduction percentages.

Additional integrity gate: every case summary must contain a matching variant_id and the exact source model SHA-256 specified for that variant in the manifest. Cross-assignment of M2 results to M4 is blocked even when motions match.

Each variant must have different model export bytes. Renaming or copying an export cannot establish a separate variant. The comparison report also refuses destinations that alias the input manifest or any referenced case summary.

## Output publication follow-up (2026-12-04)
The launcher uses `components.inputs.output_contract.atomic_json` after the existing source-overwrite checks. Failed serialization retains the previous derived report; canonical JSON has sorted keys and a trailing newline, with unchanged numeric values and schema. This is not verification of source model bytes. Regression: `tests/verify_variant_comparison.py`.

## Published benchmark context (2026-12-05)

```text
python 33_COMPARE_OUTRIGGERS.py M0_M6_Comparison_Manifest.json --literature-context
```

The optional flag adds a separate `literature_context` object using the existing canonical L011 irregular-composite FVD study (CSS/ESS), L024 scaled-steel FVD study (four PGA levels), and L015 coupled-wall frequency comparisons. It runs only after the existing full-duration source-identity comparison succeeds; the project results, aggregation, failure gates, and default report schema are unchanged. Published response ratios, units, source IDs and locators are preserved, with no cross-study ranking, extrapolation or acceptance thresholds. Source and project cases have distinct structural systems and records. No automatic project transfer. The exact helper results and opt-in isolation are tested by `tests/verify_variant_comparison.py`.

## 2026-12-06 — completed-case and excitation consistency (Module 33)

Require the existing exploratory writer's outer `status=COMPLETED_EXPLORATORY_RECORD`, `diagnostic_excitation=XY` (simultaneous two-component input, independent of XY/YX orientation), and completion gate's Boolean `time_monotonic=true` before aggregation. Contradictory, missing or malformed declarations fail closed even when the other nested completion flags look valid. Older incomplete summaries remain historical evidence and are not automatically upgraded. All duration, source SHA, case matching, metric, aggregation, and research-only approval checks remain unchanged. This verifies declared summary consistency only, not raw recorder contents, actual applied commands, model bytes or native convergence. Regression: `tests/verify_variant_comparison.py`.


## Conventional, FVD and BRB runs

Use `33_COMPARE_OUTRIGGERS.py --lots CONVENTIONAL FVD BRB --output Comparison.xlsx` for one registered record pair, structural variant and limit state. Supply the three completed Stage 38 `02_RESULTS` directories in that order. Select `--table curves` for all bound synchronized force–displacement pairs. The workbook includes signed storey, support and component extrema, device demands, coverage and base curves by default. [Three-lot evidence requirements and export commands](../source/components/nonlinear_time_history/lot_comparison.py.md)

For a model with generic source brace categories, `--brace-role-candidates` adds source-bound provisional CO, BT and CT labels to the component report. Use `--include-wall-base-cut` to add signed wall-base force and moment histories about a shared origin, or `--table wall_base_cut` to export the cut by itself. [Source binding and cut convention](../source/components/nonlinear_time_history/lot_comparison.py.md#export-topology-candidates-and-the-wall-base-cut)


The checked-in third-storey ETABS workbook provides reference envelopes for the paired Kobe FNA cases. Use the source case type, original response units and beam coverage when reviewing those values. The three-device-lot exporter needs the corresponding full Stage 38 accepted histories. [Verified evidence inventory](../validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#existing-project-evidence-recheck)

The tracked Kobe pair can be used for Stage 38 after a hash-verified Git checkout. The archived conventional model passed an isolated input preflight with its recovered configuration. The three device lots still need source-reviewed assignments and full-record XY/YX results. [Waveform checkout and checks](../ground_motions/seismomatch_20261104/RUNBOOK.md#tracked-waveform-checkout)

For a workflow check, add `--short-trial` to `--lots`. Supply completed Stage 38 XY/YX trials with the same requested endpoint for all three lots. The export labels the diagnostic scope and duration in every table. [Short-trial comparison](../source/components/nonlinear_time_history/lot_comparison.py.md#compare-a-short-diagnostic-window)

Use `--lot conventional RESULTS --short-trial --output Case.xlsx` to inspect one saved XY/YX trial before the replacement lots are available. Use `--include-histories` with the complete three-lot workbook for signed building, component and device histories on each lot's accepted clock. For the Storey 3 study model, match the ETABS object IDs and brace roles before comparing lots. [Study model reconciliation](../validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#storey-3-etabs-source-and-brace-assignment)

The V138 startup archives contain Storey 3/25 geometry and 0.050 s Kobe XY/YX displacement histories. They require the missing source handoff before a fresh Stage 38 run. Use the archived histories for their recorded displacement and drift channels, and use the current Stage 38 recorder for reaction, component and device histories on the complete matching source. [V138 archive evidence](../validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#storey-3-v138-archive-recheck)

Use `--study-role-review Storey3_ETABS_Role_Review.json` to require the reviewed CO/BT/CT source IDs and recorded response coverage in both orientations. Add `--include-histories` for the detailed Excel tables. For a compact comparison report, Module 33 checks the same saved histories and publishes the summary and coverage sheets. [Study export contract](../source/components/nonlinear_time_history/lot_comparison.py.md#require-the-studys-role-map-and-complete-histories)

Use `.zip` as the output extension to publish the checked histories, curves, envelopes and coverage together as CSV tables with a case and table manifest. [Response package command](../source/components/nonlinear_time_history/lot_comparison.py.md#export-all-checked-response-tables)

Select `--table response_curves` for a plot-ready Excel or CSV table with force–displacement, section moment–curvature and FVD force–velocity on the accepted clocks. Each series retains the original member ID, solver tag, axis units and channel reference. [Response curve format](../source/components/nonlinear_time_history/lot_comparison.py.md)
