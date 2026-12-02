# history_inspection.py — source documentation

**Python source:** [components/ui/history_inspection.py](../../../../components/ui/history_inspection.py)
**Git baseline content SHA:** 101d6fb3b9e05e00fc6d127118ec62b06c56f6ec
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-12-02 · Prepare each plot group in one pass

The draw callback shares the selected rows with the table and prepares one list of indices per group. The viewer retains sorted group labels and original filtered row indices for implicit times. Plots retain the same numeric conversions and display envelope, and exports still select original rows with the active group and text filters. [Timing and parity evidence](../../../review/ledger/20261202_HISTORY_AUDIT_AND_VIEWER_PERFORMANCE.md)

## 2026-12-02 · Parse motion once per referenced floor

`floor_snapshot` reads a used diaphragm's two translations and optional rotation once per saved sample. The same values serve adjacent nodes, and each sample starts with a fresh cache. Upper and lower offsets, weighting, signs, units and node order follow the prior reconstruction. The existing fingerprint gate reads source bytes with the shared streaming helper. [Performance measurements](../../../review/ledger/20261202_EXACT_DATA_PATH_PERFORMANCE.md)

## 2026-11-12 — saved-analysis scope separation

**What:** the Time Histories window has an explicit *Analysis run scope* selector to distinguish `LTH_ULS_Trial...` from `EXPLORATORY_FRAME_NL...` and other unrelated subdirectories. **When:** opening saved histories after a run or reviewing multiple run folders. **Why:** earlier UI recursively mixed 40.94-second full Kobe LTH and 0.1-second assumed-material exploratory-frame NL data in one menu, which could mislead engineering interpretation.

**How:** `history_scope_name(root, path)` categorizes files by the first run-directory component; `choose_default_history_scope` selects an existing LTH scope when available, preserving explicit user selection. Manual Refresh traverses the directory tree once and then filters history CSV, input audit and log/performance output within selected scope. The *All analyses (mixed)* option remains available explicitly and is clearly labelled as mixed. All numeric CSV samples remain unchanged, and no physical analysis commands have been edited.

**Where:** `components/ui/history_inspection.py`, regression `tests/test_history_inspection_scopes.py`. **Which evidence:** selected study's full histories, drift and compatible run logs. **Who:** software maintainer checks Tk responsiveness and provenance; structural researcher confirms source/model/record compatibility before comparisons.

**Limits:** a scope name is folder-based grouping, not validation that every result shares source model SHA. In case a user selects the entire analysis-results tree, initial inventory traversal is still synchronous and may take noticeable time; a future background indexer with stop/cancel should be considered after a Windows benchmark. No native Tk test is claimed by CI.

## 2026-11-12 explicit mixed-study selection persistence

**What:** keep an explicitly chosen `All analyses (mixed)` scope during refresh rather than automatically switching it to the latest LTH scope. **When:** manual Refresh after the user intentionally selected mixed results. **Why:** control behavior and displayed provenance must match the user's selection. **How:** `choose_default_history_scope` recognizes the synthetic All label before testing actual folder names. **Where:** `components/ui/history_inspection.py`; test `tests/test_history_inspection_scopes.py`. **Which:** run-directory selector only, not original history CSV data. **Who:** UI maintainer checks tests; researcher remains responsible for checking whether mixed-case comparisons are physically meaningful.


## 2026-12-01 — exact binary floor lookup for coherent history snapshots

For ordinary finite integer/float source elevations, locate the first sorted diaphragm satisfying the original z − 1e-7 m comparison using bisect_left, clamped to the final level. Duplicate elevations retain first-match behavior; nodes outside the floor range keep their original clamped interpolation. Nonfinite nodes or unusual elevation types use the original linear search. No change to interpolation, rotation signs, source order, solver outputs, source hashes, or accepted-history validation. Geometry is read afresh for every snapshot; no cross-run cache or new dependency.

Executed CPython 3.13.5 local differential benchmark of the complete transcribed original and candidate floor_snapshot functions (not imported production module or full GUI): 11,097 nodes, 25 floors, seven alternating timing pairs per fixture. Repeated-elevation fixture median 33.895 → 23.821 ms (1.423×); all-distinct elevations 34.844 → 24.320 ms (1.433×). Exact serialized displacement maps on all 14 pairs plus 200 additional randomized cases including boundaries, nonfinite node elevations and missing rotations. Separate tracemalloc peaks 2,541,076 → 2,541,388 bytes for the repeated fixture, excluding prebuilt inputs; not RSS. An exact-elevation cache trial was rejected because its distinct-elevation median was 38.925 ms versus 32.147 ms for the original. Outlier timing runs retained. No native solver or GUI rendering speedup claimed. Raw timing arrays, fixture and hashes: `engineering/agent_edits/2026-12-01/history-floor-binary-search.json`. Production regression: `tests/test_history_floor_binary_search.py`; CI pending at creation.


## 2026-12-02 — reuse loaded playback element classification

Prepare category and storey strings once after the source geometry fingerprint and initial floor snapshot checks, before publishing the loaded geometry state. Preserve the original ordered midpoint sum, sorted storeys, 1e-7 m boundary test, fallback, element identity and selection order. Snapshot each synchronous Tk control once per draw. Rebuild metadata on geometry reload. All deformation segments are still computed, preserving full source geometry access, displacement arithmetic, original rendering and highlight behavior. No history, solver, precision or acceptance changes. Malformed geometry can fail at setup instead of the first draw; assumes fixed ordinary source data and no side-effecting Tk variable read traces.

Executed local CPython 3.13.5/Tcl 8.6.16 Linux transcribed visibility-kernel benchmark with actual headless StringVars, 11,097 synthetic nodes, 14,262 elements, 25 storeys and five selections (including one new metadata preparation). Five alternating timing pairs: median 203.461 → 34.677 ms (5.867×). Exact index lists; 100 additional geometries × 25 filters = 2,500 exact comparisons. Separate traced peaks 688,930 → 1,985,373 bytes (+1,296,443 bytes), including output indices but excluding prebuilt inputs. No Tk window/Matplotlib rendering, full playback or native solver timing. Raw timings, source fingerprint and fixture: `engineering/agent_edits/2026-12-02/playback-filter-metadata.json`. Production regression: `tests/test_playback_filter_metadata.py`; CI pending at creation. The playback docstring now has a source REF; remove only its existing citation-baseline exception.
