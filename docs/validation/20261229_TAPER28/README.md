# Review 28 · composite shear, brace basis and geometry

[Results and member decisions](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28/README.md) · [Studio projects](StudioProjects.zip) · [Revit IFC files](RevitIFC.zip) · [Brace calculation](../20261228_TAPER17/BraceBasis/README.md)

Run `python -B docs/validation/20261229_TAPER28/verify28.py` from the checkout with assertions enabled. This reads the evidence, report index, recorded force summaries, three new release readbacks, earlier snapshot and project hashes offline. The 31st window is M2 Chi-Chi XY, committed at 7ffdeecb. Large motion archives stay in the project release. Use Windows.csv and the corresponding receipts for retrieval.

## Scope of the integration

The two Studio file formats share the P36 source models and the same NLTHA form. Use tabs 13 and 14 to compare bar centres, schematic wall and diagonal groups, plate gauges and replacement devices. The project archive contains the 14 geometry projects and their sidecars with relative case paths. To run analysis, use the complete registered cases and runtime. The ZIP on its own provides geometry for review only.

Extract the coordination ZIP. In Revit choose Insert → Link IFC and select a single profile and layout. Keep the shared project origin. Check level alignment and the central plate between two concrete solids. The IFC has been checked for duplicate physical IDs, dangling references, counts and model links. No native RVT import, fabrication clearance or structural validation is implied. Preview50 IFC files are gauge previews with no solver provenance. Assembly.csv records the independent model hashes.

## Repeatability and limits

The study scripts mirror the working outputs tree, including its dependencies on earlier case exports and report templates. The assembly templates replace the local output path with `${OUTPUTS}`. Reconstruct it before comparing the recorded configuration digests. Use new empty folders and the archived inputs for a new study. Never overwrite the measured P36 records.

The revised CHS basis requires an explicit configuration identifier. The isolated engine checks the five-level plate schedule. The original modal and spectrum stages requested 96 modes. The combination stage had a separate default of 48. The one-worker review checks the model and config hashes before starting. New demand results require separate receipts. Use the 32 physical supports and reconcile full dead plus live load independently of seismic weight. No new ETABS equivalence was established.

The raw bar comparison remains in the evidence for audit. The GUI suppresses invalid extrapolation. Existing cut recovery does not impute simultaneous peaks. New recordings retain signed components at the governing step. Supplementary AISC H6 applies to qualifying boundary systems. Neither an assumed perfect bond nor a numerical check proves the embedded plate connection.

## M0 combination coverage and recovery

[The first M0 ULS attempt](M0_ModeCoverage.json) saved 17 static combinations. Its 48-mode spectrum calculation reached 93.89764409% in X and 89.99268072% in Y. The latter falls short by 0.00731928 percentage points. [NBC 105:2025 §7.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63) requires at least 90% in each direction and specifies the frequency cutoff and missing-mass treatment. Do not round to a pass. This is a modal coverage issue in a separate elastic study. It does not change the nonlinear solver count or determine a member resistance.

The [recovery controller](Study28/Preview50/Build/recover28.py) waits for the original study to finish, checks its assembly and configuration and permits only a missing spectrum combination caused by this coverage test. It preserves the first logs and static results and requests 96 modes in a separate spectrum output. It checks the receipt for both axes before continuing the six remaining layouts in series with the same explicit combination setting. The original M0 attempt and subsequent receipts must be cited separately. A queued retry has no numerical result yet.

For a fresh study, isolate.py sets the combination request to 96. The optional --reproduce48 switch is for replaying the first attempt. Keep all attempts in separate study folders. Never run the recovery controller on a fresh successful export.

The [96-mode ULS modal run](M0_Modal_ULS.json) first crosses 90% at mode 8 in X and mode 61 in Y. Its final X/Y values are 95.2945% and 93.1288%. The first 48 modes in this separate extraction give 93.8991% and 89.9911%. Those values differ slightly from the combination extraction. Both calculations identify inadequate Y coverage at 48 modes. Do not substitute the standalone modal values into a combination receipt.

The [400 direction, case and storey rows](M0_Drift_ULS.csv) give peak static design drifts of 0.6807% and 1.1400% at storeys 10 and 15. See the Preview50 M0 worksheet and page 9 of the report. The archived office script expects M0_ModeCoverage.json in its working Study28 folder alongside the other study inputs. Run preview_office.py on the assembled v20tabs.json before the spreadsheet renderer.
