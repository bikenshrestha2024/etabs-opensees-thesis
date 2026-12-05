# load_path_formulas.py — source documentation

2026-11-10 extension: `recovered_vertical_transfers(payload, elevations_m)`
uses recorded six-DOF global element resisting forces (kN/kN-m). It sums lower
faces of elements crossing a horizontal mesh interface just above a given
elevation. Direct loads at/below that interface are separate. It is not an
arbitrary within-element section-cut interpolation. `vertical_joint_balance`
reports signed element Fz minus applied Fz minus support Rz at every joint.
Free-joint residuals are not foundation reactions. Both require complete frame
and shell vectors and reject incomplete old results. These functions read data
only and never modify the solver. The native isolated primary-case regression
recorded 14262 vectors and closed 11097 vertical joint balances within 4e-10 kN.

**Python source:** [components/gravity/load_path_formulas.py](../../../../components/gravity/load_path_formulas.py)
**Git baseline content SHA:** 245bd43de57522753fe561a705ccd742d75de851
**Subsystem:** Gravity-load and support equilibration
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the gravity implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-08 correction: full gravity vs seismic preload formula tabs

The `Slab_Load_Path_Formulas_V141.xlsx` generator formerly populated
the visible `Surface load formulas` Gravity factor (column G) directly
from `cfg.gravity_factors` (typically Live 0.3), even when the native
gravity GUI used the runtime `GRAVITY_1.0D_1.0L` profile (Live 1.0).
That was an evidence labeling/calculation-view defect, **not** a
confirmed error in the OpenSees gravity solver.

The exported workbook now contains two separate sheets:
- `Surface load formulas`: **FULL GRAVITY 1.0D+1.0L**. All included
  dead and live source patterns, including assigned roof live, use
  gravity factor 1.0. For an area of 2.25 m² with 4 kN/m² live,
  applied load is 9.0 kN, not 2.7 kN.
- `Surface seismic preload`: the model configuration's
  `gravity_factors`, typically 0.3 for Live.
Both retain the independent original `mass_factors` column; seismic
mass is not multiplied by the gravity full-load override. Other
source-detail formulas continue to use unfactored source loads and
their own analysis-context settings.

Workbook sheets are diagnostic arithmetic, not replacement for
independently executed, case-specific solver reactions and
displacements. A previously saved workbook does **not** update itself
from GitHub. Refresh using the existing **Export / open current
load-path formulas** action after updating the application, then
check the full-gravity factor and configured seismic-preload factor.

Regression: `python tests/verify_slab_full_gravity_factors.py`.

## 2026-11-09 project clarification: roof live assignment vs roof live factor

The full-gravity comparison profile `GRAVITY_1.0D_1.0L` uses **1.0** for
every classified, *actually assigned* permanent, floor-live and roof-live
source load. A Roof Live **pattern definition** does not, on its own, mean
an applied roof live force exists. If its source assignment ledger is empty
(or its applied sum is numerically zero after explicitly verified source
extraction), the corresponding full-gravity load contribution is zero even
though the requested factor is 1.0. Do **not** generate a synthetic roof
load, silently discard a nonzero roof load, or infer the absence of load
assignments solely from an ETABS pattern name.

The configured seismic mass source is separate: for this model
`mass_factors['Roof Live'] = 0.0`, while floor live is currently configured
as 0.3 where applicable. A separately defined seismic **preload** likewise
retains its configured factors; it is not the independently requested
`1.0D + 1.0L` full gravity reference. Verify the actual ETABS load
combination components and assigned load patterns before asserting
equivalence.

In the implementation `components/model/assembly.py::apply_gravity_profile`,
the full gravity calculation uses independently stored
`unfactored_patterns`, records
`gravity_by_pattern_kN['Roof Live'] = 0` for an existing but empty Roof
Live pattern, and does not mutate `nodal_mass`. This is an **input and
comparison invariant**, not evidence that the user's entire original ETABS
EDB contains no roof-live assignments. Test:
`tests/verify_gravity_comparison_profile.py` (both empty-pattern and
absent-pattern cases).


## 2026-11-13 — Stage 02 model mesh / area-integration output update

For the full rationale, mesh procedure, distinctions between **source quads** and **assembled meshed ShellMITC4 cells**, evidence requirements and safety warnings, read [the numbered Stage 02 review](../../../../REVIEW_MAIN/00_MODEL/20261113_STAGE02_AREA_INTEGRATION_AND_SLAB_MESH_STUDY.md). Mesh 04/08/16 files are separate case outputs and never a single rebadged baseline. Area inventory is source-only Excel + JSON; it does not instantiate OpenSees elements or validate gravity transfer.


## 2026-11-15 formula workbook and assembled-mesh identity

The 4/8/16 comparative workbook uses the same strict `components.gravity.mesh_cases.validated_mesh_size` as the mesh-run staging helper. Both the `export` preflight and `Mesh identity` sheet refuse fractional or boolean sizes rather than silently truncating them with `int()`. Existing strict config SHA check remains unchanged. Workbook formula values, original ETABS load/mass factors and source geometry are not altered by this validation-only change. Excel generation and native 4/8/16 ShellMITC4 / gravity equivalence remain separate acceptance gates.


## 2026-11-15 — saved force-vector identity validation

The active gravity load-path postprocessor now refuses duplicate/canonical-alias IDs in saved node/element/force tables; a duplicate entry is not silently overwritten by Python dict construction. It checks every complete six-DOF global vector, endpoint membership/order and nonfinite elevation even when no floor cut is selected (the zero-level completeness call used by joint balance). Joint-balance results reject duplicate or nonfinite reaction rows and missing/nonfinite applied loads. This does **not** alter OpenSees forces, ETABS source records or the signed Fz formula. Regression: `tests/test_gravity_loadpath_evidence_integrity.py`; evidence: `REVIEW_MAIN/01_GRAVITY/20261115_LOAD_PATH_EVIDENCE_TAG_COLLISION_AUDIT.md`. Native validation remains NOT_VERIFIED.


## 2026-11-15 — MESH_16 Excel 1,048,576-row failure and recovery

Reported Windows exception `ValueError: Row numbers must be between 1 and 1048576. Row number supplied was 1048577` occurred when MESH_16 node-level slab pressure load vectors exceeded one worksheet's hard Excel row ceiling. The original `add_formula_audit` appended four rows per floor-shell load record to a single `Loaded node path` sheet, even when many subdivisions produced millions of nodal records. **This is an export file format limit, not proof that ShellMITC4 numerical assembly failed**. Previously supplied MESH_04 workbook contains 112,001 node rows and MESH_08 contains 454,401; MESH_16 requires worksheet pagination.

Every new `Loaded node path` sheet is capped at the Excel row limit **including the header**. Additional sheets are named `Loaded node path 02`, `Loaded node path 03`, etc.; `Loaded node path index` records exact data counts, excluding itself. The legacy first sheet remains present, and each nodal formula continues pointing to its original `Surface load formulas!L<row>` row (the source load surface rows do not get repaged). The output remains `FORMULA_AUDIT_ONLY_NOT_SOLVER_VERIFICATION`. No individual node record is silently truncated. `tests/test_slab_mesh_excel_paging.py` forces a 9-row synthetic limit to validate multiple page rollover and XLSX round-trip without building 16x16 native geometry.

The GUI additionally offers **Current root (hash-checked)** (unchanged existing workbook check), separate `4`, `8`, `16` selected new assemblies, **Retry Excel from assembled mesh (no rebuild)** (source manifest + assembled config hash validation), and one-click **ZIP selected mesh** after saving case files. The ZIP includes source run snapshots, workbooks and structured case evidence; SHA256-manifested, no false gravity-solver acceptance. See `docs/source/components/gravity/mesh_cases.py.md`.

**Important:** full MESH_16 workbook with millions of rows may still be computationally expensive in OpenPyXL; this fixes row-limit correctness and avoids unnecessary FE reassembly, but large Windows memory/storage and Excel recalculation behavior require native tests. If no verified saved assembled MESH_16 exists, recovery fails explicitly.

## Single-owner volume policy in the workbook

When the assembled model uses `VERIFIED_SINGLE_OWNER`, the source-detail
worksheet keeps the recorded unfactored floor self-weight from the assembled
ledger. The applied weight uses that recorded value and the source gravity
factor. The surface worksheets and node-path worksheets still reconstruct
gross weights from shell geometry and material density. The vertical-load
path notes identify those rows as diagnostics before volume corrections.
The workbook change does not change assembled loads, seismic mass, or solver
results. `tests.verify_slab_full_gravity_factors` covers both workbook profiles.


## 2026-11-17 — mesh 4/8/16 XLSX evidence publication

The mesh-specific export(folder, output_root=...) writer previously saved XLSX directly to its final timestamped filename and wrote an un-hashed success manifest. An interrupted or corrupt XLSX could be left in the EXCEL directory, and the manifest did not prove the bytes persisted there. The exporter now calls components.gravity.workbook_publishing.publish_workbook and writes an atomic JSON manifest carrying workbook_sha256. Linked EXCEL/JSON output parents are refused.

This is **output integrity only**, not a modification of shell loads, Excel formulas, member weights, 4/8/16 mesh cases, structure stiffness, gravity reaction balance or seismic mass. Separate assembled-model SHA matching remains mandatory. ZIP validation is not formula evaluation or native physical acceptance; compare native ETABS+OpenSees solved reactions, wall-base resultants and beam bending/shear independently.


## 2026-11-17 — constant-time node-path paging

`add_formula_audit` tracks the current node-sheet row locally. Calling
openpyxl `Worksheet.max_row` before every append scanned every accumulated
cell and made node-path generation quadratic. The counter resets to 1 for
each new header, preserving Excel row limits, every node row, formula target
and the page-index counts. No loads or solver inputs change.

A synthetic one-pattern, four-node-per-cell benchmark on this Linux Python
3.12 host measured formula generation only (not XLSX serialization):

| Floor cells | Before (s) | After (s) |
|---|---:|---:|
| 250 | 0.187 | 0.082 |
| 500 | 0.549 | 0.095 |
| 1000 | 2.187 | 0.192 |

These are illustrative host measurements, not a full-building Windows timing
claim. `tests/test_slab_mesh_excel_paging.py` checks bounded dimension scans,
all 28 fixture node rows across four reduced-limit pages, formula references,
index counts and a saved/reopened XLSX. Native gravity and ETABS parity remain
separate checks.


## 2026-11-17 — root workbook GUI freeze and overlapping exports

`current_workbook` formerly invoked the entire `export` operation synchronously
on Tk's main thread. The advanced root-export button was also missing from the
shared disabled-controls list. It could start a second large workbook while an
independent mesh assembly/export was active. Both workbook-only routes now use
`_workbook_job`: a background worker reports progress/result/error through a
queue, polled only by Tk's main loop. No Tk method is called by these workers.
The root button joins the shared controls; busy requests return without starting
another export. Controls restore on success and exception. No model loads or
solver equations change. Synthetic worker scheduling, completion, failure and
busy-click checks are in `tests/test_mesh_workbook_publication.py`. Windows GUI
and peak-memory measurements remain pending.

## Six-DOF interface and source-object recovery (2026-11-27)

Extend the existing solved end-force interface method without replacing the Fz-only API. For each level the lower nodes of crossing elements contribute global F and M, translated to O=(0,0,z_level) using M_O=M_node+(x_node-O) cross F. This is a discrete interface, not stress interpolation inside a crossing element; off-interface lower nodes are explicitly counted. Original undeformed coordinates are used. Independently compare with signed fully factored nodal loads and restrained-node reactions on each side, keeping residuals as diagnostics because MPCs, geometric stiffness and lower-domain element couples can affect them. Complete unique node and element IDs, complete finite six-component end vectors, original connectivity and declared support set are required. Exact source tag/node crosswalk is optional but must be complete if supplied; the GUI uses the verified assembled frame/shell sequence for contribution by source object. No artificial redistribution and no acceptance tolerance. `Gravity_Recovered_Interface_Resultants.json` plus workbook tabs allow matching native ETABS section cuts at the same origin, load combination, sign and axes. See [OpenSees element force command](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) and [CSI Analysis Reference Manual](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf). Native synthetic mixed shell/frame benchmark uses actual end forces, raw reactions and independently applied loads; current ETABS equivalence remains unverified. 

GUI publication additionally requires the model data, configuration and source metadata SHA256 values to equal the fingerprints recorded by the gravity solver. The result JSON SHA256 is stored in the new cut report. Legacy incomplete evidence remains unavailable rather than silently using a different mesh or load ledger. Native mixed frame/shell benchmark results are recorded in [the native test guide](../../tests/native_rigid_arm_patch.py.md).


## 2026-12-01 — prepare exact vertical-interface geometry once

The existing Fz-only recovery repeatedly converted every element endpoint elevation and recomputed its min/max for every requested floor. It now prepares those exact values once per invocation, after the unchanged full connectivity, unique-tag, finite six-component vector, node-elevation and requested-level checks. Empty level requests skip geometry preparation and remain validation-only calls for six-component interface recovery and joint balance. The original element order, crossing tolerance (1e-7 m), per-crossing vector validation, lower-side endpoint selection, signed Python sum and accumulation order are retained. There is no persistent cache, fitted force redistribution, section-cut interpolation or change to actual supports, mesh, loads or solver input. The geometry snapshot assumes ordinary JSON-loaded records unchanged during the call.

Executed local benchmark, Linux CPython 3.13.5, manually transcribed original executable function body and applied the same preparation replacement. Synthetic nodes: 26 elevations k*3.8 m, 427 nodes per elevation, tag=1+k*427+j (k=0..25,j=0..426). For each k=0..24 append 427 vertical two-node links [n,n+427] in j order; then 143 four-node cells [n,n+1,n+428,n+427]; for k<12 append five horizontal links [n,n+1] at k=0 or one at k=1..11. Element tags are consecutive starting at 1. Each force vector has 6*len(nodes) entries sampled from random.Random(7821).uniform(-1e5,1e5) in construction order; retain first 14,262 elements and force vectors. 11,102 nodes, 25 requested elevations k*3.8 for k=0..24. Warmup by exact comparison, five alternating repetitions including all initial evidence checks. Median 157.243379 ms before, 73.962379 ms after (2.126x). Every timed output exactly matched, compact JSON SHA-256 201f16d6a9c812bf87546ef98186a0d97ae94367d998cd18af27e876bea8fa53. An additional 200 small randomized two/four-node fixtures with overlapping tolerances, signed large forces, duplicate/empty requested levels matched exactly; RNG continued from the initial fixture. Raw timings in agent-edit record. Peak memory not measured; new temporary per-element geometry increases memory relative to original traversal. No full workbook, native solver or Windows benchmark. Regression in tests/test_gravity_loadpath_evidence_integrity.py independently compares cut arithmetic on seeded fixtures, tests fresh geometry and retains existing invalid off-cut/empty-level and six-component gates. Three remaining legacy public reference-tag exceptions resolved; no other physical calculations changed. Native ETABS equivalence, 768.045-kN reaction residual and engineering acceptance remain NOT_VERIFIED.


## 2026-12-01 — exact six-component interface candidate filtering

After the complete existing source and force validation, prepare each element's exact minimum and maximum endpoint elevation once for a multi-cut request. An element crosses the original discrete interface if and only if its minimum elevation is at or below level+tol and its maximum is above level+tol (tol=1e-7 m). Filter only wholly upper/lower elements, retaining original element order, endpoint selection and order, moment translation, math.fsum arithmetic, source crosswalk and group sort. Preserve the original lower/upper applied load and reaction calculations and all status/provenance fields. A single requested cut uses the original unfiltered traversal without building the index. No approximation, cached cross-run geometry, stiffness/load change or native section-cut claim.

Actual local benchmark, Linux CPython 3.13.5: manually copied the original crossing-element loop, moment translation and math.fsum functions from the pinned source, and applied the exact candidate-filter change. Benchmark scope includes preparation, crossing detection, off-interface counts, six-component cut resultant and grouped source-object contributions; excludes input validation, applied/reaction free-body terms and full report assembly/I/O. Fixture: 26 horizontal levels k*3.8 m, 427 nodes per level, tag=1+k*427+j with coordinates (j%23*.25,j//23*.25,k*3.8). For each k=0..24 append 427 two-node vertical elements with consecutive tag and nodes (n,n+427), label ('COLUMN',str(j)); then 143 four-node cells (n,n+1,n+428,n+427), label ('WALL',str(j//4)); then one horizontal element (1+k*427,2+k*427), label ('FRAME','H') if k<12. Force vectors generated in element order using random.Random(7821).uniform(-1e5,1e5), six values per endpoint. 11,102 nodes, 14,262 elements, levels k*3.8 for k=0..24, 25 cut result tuples (elevation,crossings,off,actual) and 11,575 source-object contribution rows. Five alternating timed repetitions after warm exact comparison: median 181.894782 ms original, 93.774036 ms optimized (1.940x), identical full benchmark output on every trial; compact JSON SHA-256 5b7efa03cf8a28d5afb478fe274ecb2f7118230b6a32ca14d0883860915bc4c7. 200 further small randomized exact comparisons include near-boundary elevations and signed large forces. Seven separate alternating single-cut timings: 6.547072 vs 6.688872 ms (2.17% slower median; index not constructed; timing variability and small branch overhead not excluded). Separate tracemalloc measurement on the same multi-cut fixture after rerunning the benchmark: peak 5,518,560 vs 6,524,056 Python-tracked bytes (+1,005,496 bytes, 18.22%). Native memory, Windows time and full solver/report performance not measured.

Production regression compares the complete multi-cut result with concatenated single-cut results (including applied/reaction residuals and all metadata) across 80 seeded synthetic payloads, both with and without source labels. Existing malformed force and support evidence checks remain. Two already-tagged public docstrings normalized. No citation exceptions removed. Native EDB/workbook and independent physical acceptance remain unavailable; the 768.045-kN discrepancy is unresolved.


## 2026-12-02 — reuse fixed node-path display metadata

Within `add_formula_audit`, lazily cache coordinate tuples, ordered beam/wall tag strings and the existing beam-before-wall classification using `(type(node), node)` as a key. The same source lookup precedence (integer key before string key), original output node value, row order, paging, per-pattern formula reference and gravity/seismic factors remain unchanged. Source geometry must be stable during one export. No cross-export reuse, no source mutation, no changes to native forces or solver state. Progress callbacks must not modify the source mappings.

Executed local CPython 3.13.5 Linux x86_64 microbenchmark of transcribed row-preparation loops, consuming rows without openpyxl cell construction or XLSX serialization. 11,102 nodes, 14,262 four-node synthetic cells, three patterns (Dead, Live, Self Weight), 171,144 rows: exact row equality in a separate streaming comparison. Five alternating timing pairs, median 215.726841 -> 87.464341 ms (2.466x, 59.46% reduction). Separate tracemalloc peaks 1,848 -> 1,688,133 bytes (+1,686,285 bytes, approximately 1.61 MiB), inputs preallocated; not process RSS. Fixture and raw samples recorded in `engineering/agent_edits/2026-12-02/gravity-node-path-metadata.json`. Actual workbook regression added in `tests/test_slab_mesh_excel_paging.py`; CI pending at creation. No end-to-end workbook speed or native ETABS/gravity equivalence claimed. Existing gravity reaction residual remains unresolved.


## 2026-12-05 — reuse validated vertical interface force vectors

Within one read-only invocation, the complete saved six-component vectors, connectivity, endpoint ordering and finite values have already been validated before preparing cut geometry. Reuse the force vector reference in the prepared records, rather than looking it up and repeating the same full-vector checks per crossing. All initial validation remains, including off-cut elements and empty level requests; signed sums, float conversions of the selected Fz components, element and endpoint order, and 1e-7 m interface comparison remain unchanged. Assumes the caller does not mutate the supplied saved payload during execution. This is not a new section-cut formulation. Baseline `49324f2af841272f706efdd29c51a02ef02409c5`, source blob be71e479d34539ab5a9d94d5d5cec2da51f018d9; local copied complete function RED 1 failed (four conversions rather than one), GREEN 1 passed including nonfinite off-cut/empty-level rejection. 100 randomized complete output comparisons exactly equal. Seven alternating synthetic runs (14,000 elements, 26 cuts): median 84.545900 -> 65.835269 ms, 1.2842x; compilation passed. Not a native solver benchmark. Actual regression added to existing test file; full candidate CI pending.
