# lot_comparison.py

Compare one conventional, one FVD, and one BRB Stage 38 research run for a single registered Soil C pair and one variant and limit state. Supply the actual directories that contain `DIRECT_EXISTING_NLTHA_STATUS.json`, `RunConfig.json`, `isolated_model/`, and `XY/` and `YX/`. Managed runs normally place these under `02_RESULTS`.

```powershell
python -m components.nonlinear_time_history.lot_comparison `
  "path/to/conventional/02_RESULTS" "path/to/fvd/02_RESULTS" "path/to/brb/02_RESULTS" `
  --output "path/to/comparison.csv"
```

Use Module 33 to export the Excel comparison workbook. With no table selected, it includes global peaks, signed envelopes, coverage, synchronized base curves and device demands.

```powershell
python 33_COMPARE_OUTRIGGERS.py --lots "path/to/conventional/02_RESULTS" `
  "path/to/fvd/02_RESULTS" "path/to/brb/02_RESULTS" `
  --output "path/to/05_COMPARISONS/Kobe_ULS_Three_Lots.xlsx"
```

Use the same command with `--table curves --output "path/to/05_COMPARISONS/Kobe_ULS_Curves.csv"` to export all available force–displacement points. Both commands accept either extension. A single-table XLSX divides large tables at Excel's worksheet row limit. The destination folder must exist and each destination file must be new and outside the three run folders.

Use `--table response_curves` for one plot-ready table covering the same force–displacement pairs, local beam and column section-1 moment–curvature, and signed FVD force–velocity. Both axes carry channel names, numeric values, units and a reference convention. Group an Excel XY scatter series by lot, orientation, element, curve family and curve, and preserve its accepted time order. The table carries the accepted history and recorder SHA-256. Export large selections to CSV.

Section-1 y and z traces use the native local FiberSection3d moment in kNm and its matching curvature in 1/m, including the initial gravity state. The individual Stage 38 preview plot can show changes from that state. A section series that loses one of its paired channels during the record rejects publication. FVD velocity is projected node-to-node link velocity in m/s. The force sign follows the native recorder's sign status. Use the force–displacement series for BRB and conventional axial brace comparison. [Recorder channels and signs](component_response.py.md)

Add `--include-histories` to the three-lot XLSX command to include the accepted building, component and device histories and all available force–displacement curves alongside the default comparison sheets. For large runs, export an individual history to CSV with `--table building_history`, `--table component_history` or `--table device_history`.

### Export all checked response tables

```powershell
python 33_COMPARE_OUTRIGGERS.py --lots "conventional/02_RESULTS" "fvd/02_RESULTS" "brb/02_RESULTS" `
  --study-role-review "Storey3_ETABS_Role_Review.json" --output "05_COMPARISONS/Kobe_ULS_Study.zip"
```

The ZIP contains checked CSVs for global peaks, signed envelopes, coverage, building and member histories, device histories and demands, and the normalized response curves. The same output extension works with `--lot` for a single lot's histories, coverage, device demands and curves. `--short-trial` adds the branch-comparison table. The lot and the accepted XY/YX clock travel with each history, and the manifest identifies the analysis scope and duration, checked case fingerprints, row counts and CSV hashes. `NO_BOUND_ROWS` identifies tables for which the selected evidence has no rows. Per-element gaps appear in the coverage table. With `--study-role-review`, missing required recorder evidence still stops publication.

Use a new destination outside all Stage 38 result directories. The package uses the same accepted-history readers as the CSV and workbook commands. It hashes each CSV's UTF-8 bytes as they enter the ZIP64 member and runs the ZIP CRC check on the completed archive before publishing it. The manifest records the SHA-256 of the uncompressed CSV, including row endings and quoted fields. Allow disk space for the accepted solver histories and the compressed archive. Extracted tables can also be much larger than the archive. Use Excel's **Data → From Text/CSV** for tables within its row limit and preserve ETABS source IDs as text. The comparison summary contains local evidence paths.

Stage 38 can call this publisher directly after one verified XY/YX run. Its `--response-package` option checks the source lot before solving and creates a receipt linking the saved outcome to the ZIP. [Stage 38 integrated command](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-one-run-and-its-response-package-together)

### Require the study's role map and complete histories

```powershell
python 33_COMPARE_OUTRIGGERS.py --lots "conventional/02_RESULTS" "fvd/02_RESULTS" "brb/02_RESULTS" `
  --study-role-review "Storey3_ETABS_Role_Review.json" --output "05_COMPARISONS/Kobe_ULS_Study.xlsx"
```

The review JSON uses `scope: SOURCE_ROLE_REVIEW_ONLY`, the `etabs_workbook_sha256` of the reviewed reference, and `display_member_roles` mapping ETABS unique frame IDs to CO, BT and CT. The reader compares that entire map to the original staged source members with their recorded roles. An assigned FVD or BRB replaces its source brace in the response inventory and retains the original ETABS ID and role. The workbook records the review file SHA-256 alongside the declared ETABS workbook SHA-256. The review is a check of IDs and roles. Geometric and native source equivalence have their own checks.

Use `--component-history all` in Stage 38. Study mode compares the complete recorder target inventory to the staged beams, columns, braces and wall panels. For both orientations it checks accepted building displacement and drift, the six summed support reactions and base-shear curve, required component channels, and the active device force, stroke and velocity histories and demand table. Missing required channels reject publication even if the file manifest claims they were recorded. Native section, strain and fatigue diagnostics keep their available-channel status.

The default three-lot XLSX still uses compact comparison sheets. Study mode checks all required time histories even if a compact report omits them. Use `--include-histories` to include those histories in Excel or `--table component_history --output Component_History.csv` for a streamed table. The same study check works with `--lot` and with the explicit `--short-trial` scope.

The default comparison requires the full-duration Stage 38 numerical-screen status. It reopens both accepted histories and checks their original hashes, case summaries, completion gates, and bidirectional input command evidence. The locked A/B fingerprint comes from the committed waveform register and the staged input evidence. The reader can work after the original waveform paths are unavailable. A legacy solver-generated element map inside `isolated_model` is treated as derived output when it is absent from the source receipts. An input element map declared in those receipts must still match its hash.

If Stage 38 recorded ETABS import completion, the status and preflight must agree and the recorded report SHA-256 must match the isolated assembly report. Every available source EDB SHA-256 must agree across the lots. Independent transfers can have different import receipt hashes. Global peaks in CSV and Excel include those three fingerprints per lot, with blank fields for historical evidence that predates this record. A response ZIP manifest carries the available fingerprints in `etabs_import_completion_by_lot`.

### Export topology candidates and the wall base cut

Use the existing topology-candidate CSV with the completed Storey 3 comparison. Run both exports from the repository root with fresh destinations outside the solver results.

```powershell
python 33_COMPARE_OUTRIGGERS.py --lot conventional $results --short-trial `
  --brace-role-candidates $candidateCsv --include-wall-base-cut --output $responseZip
python 33_COMPARE_OUTRIGGERS.py --lot conventional $results --short-trial `
  --table wall_base_cut --output $wallWorkbook
```

The candidate CSV must cover every unsegmented source brace. The reader checks the assembled model and connectivity SHA-256, the ordered ETABS I/J names, the corresponding assembled solver nodes, section and category. Conflicting staged roles reject publication. Reports mark these labels as topology candidates and record the CSV digest. The candidate and reviewed-role options are mutually exclusive. The staged data and accepted histories retain their original identities.

The same candidate and wall-cut options work in Stage 38 with `--response-package` for a new solve or `--package-results` for a completed pair. New solves check the requested source mappings and wall-base geometry in preflight and enable full component recording. [Integrated run and response ZIP](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-one-run-and-its-response-package-together)

The wall cut table selects every shear-wall panel whose lower edge lies on the source base elevation. At each accepted state it translates the native six-component lower-edge action from that edge's midpoint to global `(0, 0, base_z_m)` and sums the signed actions. Initial gravity is included. Missing base panels or missing recorded force/moment components reject this table. Compare the same cut and origin in every lot. Foundation reaction sums and this wall-only cut refer to different sets of actions. [Native wall recorder](component_response.py.md)

### Export one verified lot

```powershell
python 33_COMPARE_OUTRIGGERS.py --lot conventional "path/to/Kobe/02_RESULTS" `
  --short-trial --output "path/to/05_COMPARISONS/Kobe_Conventional_0p05s.xlsx"
```

Use `fvd` or `brb` for the corresponding active-device lot. The reader applies the selected lot's source, recorder, duration and XY/YX checks before publication. Omit `--short-trial` for full-duration evidence. A single-lot workbook carries `SINGLE_LOT` and the full-duration or diagnostic analysis scope. It contains coverage, building history, component history, device history, force–displacement and device demand. A single-lot CSV requires an explicit `--table`. A sheet for an unavailable recorder reports its unavailable status.

Building history includes signed roof, floor and interstorey displacement in m, interstorey drift ratios, summed gravity-relative base and support reactions, and recorded ground acceleration. It calculates interstorey displacement from consecutive accepted diaphragm translations in the source elevation order, using the recorder's fixed base reference for the first floor. Reaction forces are in kN and moments are in kNm. Component history includes local I/J forces, shear and bending moments for frame members, axial force and extension for braces, and wall panel bottom-edge actions and edge translations. For a recorded four-channel beam or column fiber section 1, it exposes the synchronous native My/Mz and y/z curvature as numeric columns alongside the original vectors. Device history includes signed axial force, travel, velocity, and any recorded BRB core strain or fatigue with their qualifications. Per-lot clocks, source and accepted-history digests follow each history.

### Compare a short diagnostic window

```powershell
python 33_COMPARE_OUTRIGGERS.py --lots "path/to/conventional/02_RESULTS" `
  "path/to/fvd/02_RESULTS" "path/to/brb/02_RESULTS" --short-trial `
  --output "path/to/05_COMPARISONS/Northridge_0.05s_Diagnostic.xlsx"
```

Each lot must have its own completed XY/YX Stage 38 truncated result with the same positive requested duration. The reader verifies the accepted endpoint independently for each orientation and checks the same input identities used in the full-record comparison. Mixed full and trial evidence or different trial endpoints stop comparison. Every trial output row carries `TRUNCATED_DIAGNOSTIC` and `analyzed_duration_s`, including single-table CSV and XLSX. Peaks and percentage changes refer to the selected window. Use `--component-history all` in each trial for exact same-member coverage.

Use `--short-trial --table hysteresis` for a reversal screen of every available force–displacement curve. The table reports sample count, stroke reversals, overlapping branch count, and the maximum force gap and its displacement. A blank gap means no overlapping branches were available. Keep the same signed force convention when interpreting an individual curve. For global base shear, inertia and damping can separate the branches. For an FVD, a viscous loop is expected. Use the local material or section channels to determine inelastic steel behavior. [Curve review method](component_response.py.md)

All lots must use the same explicit variant ID and staged source file set and content except for `OpenSees_Element_Overrides_V125.json`. Project IDs such as `THIRD_STOREY_STEEL` are valid. The conventional model has no active FVD or BRB. The FVD and BRB lots each need their corresponding active overrides on source braces. The CSV reports the active counts and solver tags. If the FVD and BRB placements differ, such as outermost FVDs compared with BRBs at all selected locations, the comparison measures the combined effect of device type and placement. The reader also compares the 32 support tags, supplemental geometry and reinforcement identity, structural material settings, damping method and ratio, and transient controls. Rayleigh coefficients can differ when each model's modal frequencies differ.

The CSV contains a row per metric and orientation. It reports absolute peaks for roof displacement in m, interstorey drift as a ratio, base shear in kN, and roof torsion in rad. A negative signed percentage means a decrease from the conventional magnitude. The percentage stays blank when the conventional magnitude is zero. Each row includes local paths and SHA-256 digests for its accepted histories and case summaries. Supplemental links cover storey and component envelopes, device histories and demands, component coverage and curves, synchronized base shear and roof displacement, and the support gravity state. Links appear only when the checked case summary records their digests and the files match. A bound file that changed or disappeared blocks the comparison. Older unbound recorder fields are blank. The CSV destination must be new and outside all three evidence folders.

To compare signed storey, support reaction and component envelopes, use the same command with `--table envelopes` and a different output filename. This joins exact story/direction/quantity pairs and exact source namespace, object, solver tag and component channel. The table includes each lot's minimum, maximum and corresponding accepted times. Each bound extremum must map onto the corresponding building history's actual accepted-time grid. Unmeasured or replaced channels remain blank and carry `PARTIAL` coverage. The support rows summarize each recorded gravity-relative sum over the physical supports, including the three force and three nodal-moment components when recorded. A sum of nodal moments excludes the force lever arms to a common origin. Use the separately verified common-cut workflow for overturning moment or wall-pier resultants. The current building history carries the summed support reactions. It does not contain a time history at each individual support.

The curves table uses signed force in kN, displacement in m and the case's accepted time in s. It includes roof displacement versus base shear, frame/truss axial force versus projected extension, wall panel bottom-edge shear versus top-to-bottom edge translation and FVD/BRB axial force versus projected device travel. The reader checks each curve's times against that lot's accepted clock and checks the base curve against the actual roof and base-shear channels. It verifies device identity and selected component identity when converting their bound histories. Each lot keeps its own accepted time grid. Peak times and samples can differ between lots. Device force sign is reported as recorded, with its verification status. For Excel scatter plots, use displacement as X and force as Y and select one orientation and source object per series.

The coverage table reports available categories, recorder selection mode and selected or assigned solver tags by lot and orientation. For current recorder files, it reports complete selected-element counts and lists any required channels missing at one or more accepted states. Legacy recorder manifests retain their existing rows and show that per-sample coverage is unknown. An available signed envelope can still describe observed samples where the coverage sheet flags missing channels. Use `--component-history all` in each Stage 38 run when exact same-member comparison is needed across lots. Representatives can change when a brace is replaced. Devices retain the original source frame and its explicit brace role where available. A generic brace retains role `BR`. The device-demand sheet keeps force, stroke, velocity, signed work and optional literature diagnostics in their original units and reports the original sign/fatigue qualification fields.

Comparison output is staged before exclusive publication. A mismatched or incomplete bound curve stops publication, leaving the original evidence and other exports intact.

The reader checks consistency of saved numerical evidence for the selected pair. It does not provide experimental qualification, ETABS equivalence, code acceptance, or a multi-record design conclusion.

[Stage 38 source guide](direct_existing_model.py.md) · [Source handoff](source_model_handoff.py.md) · [Acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## Verify a transferred Stage 38 ZIP

`verify_linked_response_package` reads the Stage 38 status and receipt alongside the published ZIP. It hashes the archive as a single file and checks the internal manifest's scope, case identities and XY/YX endpoints against the recorded histories. The original or relocated ZIP may be supplied without updating the receipt. The command checks published evidence identity. Stage 38 and Module 33 already verify the native histories during publication. Numerical sensitivity and physical validation have their own evidence. [Stage 38 command](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md)

The verifier checks any archived ETABS transfer fingerprints against the receipt-bound solver status. It returns the saved transfer record when available, including for older ZIPs that omitted it from their manifests.
