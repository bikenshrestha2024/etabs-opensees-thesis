# Review 28 · composite shear, brace basis and geometry

[Results and member decisions](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28/README.md) · [Studio projects](StudioProjects.zip) · [Revit IFC files](RevitIFC.zip) · [Brace calculation](../20261228_TAPER17/BraceBasis/README.md)

Run `python -B docs/validation/20261229_TAPER28/verify28.py` from the checkout with assertions enabled. This reads the evidence, report index, recorded force summaries, three new release readbacks, earlier snapshot and project hashes offline. The 31st window is M2 Chi-Chi XY, committed at 7ffdeecb. Large motion archives stay in the project release. Use Windows.csv and the corresponding receipts for retrieval.

## Scope of the integration

The two Studio file formats share the P36 source models and the same NLTHA form. Use tabs 13 and 14 to compare bar centres, schematic wall and diagonal groups, plate gauges and replacement devices. The project archive contains the 14 geometry projects and their sidecars with relative case paths. To run analysis, use the complete registered cases and runtime. The ZIP on its own provides geometry for review only.

Extract the coordination ZIP. In Revit choose Insert → Link IFC and select a single profile and layout. Keep the shared project origin. Check level alignment and the central plate between two concrete solids. The IFC has been checked for duplicate physical IDs, dangling references, counts and model links. No native RVT import, fabrication clearance or structural validation is implied. Preview50 IFC files are gauge previews with no solver provenance. Assembly.csv records the independent model hashes.

## Repeatability and limits

The study scripts mirror the working outputs tree, including its dependencies on earlier case exports and report templates. The assembly templates replace the local output path with `${OUTPUTS}`. Reconstruct it before comparing the recorded configuration digests. Use new empty folders and the archived inputs for a new study. Never overwrite the measured P36 records.

The revised CHS basis requires an explicit configuration identifier. The isolated engine checks the five-level plate schedule and requests 96 modes for each new layout. The one-worker review checks the model and config hashes before starting. New demand results require separate receipts. Use the 32 physical supports and reconcile full dead plus live load independently of seismic weight. No new ETABS equivalence was established.

The raw bar comparison remains in the evidence for audit. The GUI suppresses invalid extrapolation. Existing cut recovery does not impute simultaneous peaks. New recordings retain signed components at the governing step. Supplementary AISC H6 applies to qualifying boundary systems. Neither an assumed perfect bond nor a numerical check proves the embedded plate connection.
