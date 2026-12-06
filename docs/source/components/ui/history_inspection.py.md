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

## 2026-12-03 — reuse motion components within one playback sample

Each referenced floor's translations and optional rotation are parsed once per fixed sample and reused for nodes above and below that floor. The cache is local to the call; no motion survives the next sample or geometry load. Unused floor channels remain lazy. The existing signs, weights, 1e-7 m lookup boundary, node order and six-component output remain unchanged for recorded CSV dictionaries. The regression compares 240 deterministic randomized snapshots to the pre-change function and checks missing-channel behavior. The historical synthetic Windows draft benchmark for 11,097 nodes measured 36.828 to 10.194 ms with identical serialized outputs; exact isolated source and live Tk rendering require fresh verification. Evidence: `engineering/agent_edits/2026-12-03/floor-playback-isolation.json`. This display approximation is not native solver displacement validation.

## 2026-12-03 — one-pass history plot grouping

The draw callback filters the selected study rows once and shares that selection with the paginated table. For grouped plots, a single pass builds original filtered row indices by label, retaining sorted group labels and the existing implicit-time fallback. Numeric conversion, envelope selection, plotting, export, scope selection and underlying CSV data are unchanged. The no-filter path reuses the original list only for read-only consumers. No cross-study or cross-refresh cache is introduced. Tests compare ordered row identities and group indices to the old nested scan across deterministic inputs including empty groups, missing values, mixed-case labels and filters. Historical Windows/Tcl draft benchmark: 30,000 rows across 25 groups, median 111.919 to 29.223 ms, identical serialized output, peak Python allocations 2,421,855 to 3,206,975 bytes. The isolated exact source requires fresh timing; native GUI rendering not verified. Evidence: `engineering/agent_edits/2026-12-03/grouped-history-isolation.json`.

## 2026-12-03 — canonical file fingerprinting

History playback geometry validation uses the canonical bounded-memory SHA-256 helper only when an expected model fingerprint exists. The original mismatch error, metadata load, run status and model-specific playback classification remain unchanged. Hashing never caches path contents; SHA-256 remains the digest of exact bytes. No new timing measurement is claimed. Fresh CI and native execution remain required. See `engineering/agent_edits/2026-12-03/modal-model-history-provenance.json`.

## 2026-12-03 — bounded-memory display envelope

For equal-length one-dimensional float arrays with an ordinary integer display budget, use contiguous bin slices instead of a full-length index vector and indexed copies. Bin widths exactly follow NumPy array_split: the first remainder bins receive one additional point. Retain NumPy argmin/argmax behavior for ties and nonfinite samples, sorted selected indices and both endpoints. Other shapes and budget types retain the original path. This affects only display sampling, not stored histories, integration resolution or engineering acceptance.

Local CPython 3.13.5 / NumPy 2.3.5 Linux isolated transcribed-kernel check: the allocation guard fails before and passes after the change; 300 seeded byte-identical comparisons; one million synthetic points, seven alternating timing pairs, median 14.301 to 6.441 ms; traced allocation peaks 8,504,211 to 307,744 bytes (prebuilt inputs excluded). No native Tk rendering, solver benchmark or Windows validation. Fresh repository CI required. Evidence: `engineering/agent_edits/2026-12-03/history-envelope-slices.json`. Remove only this public function's legacy untagged exception.

## 2026-12-06 — historical PR #373 cache regression reconciliation

The current per-sample cache already implements the historical optimization. Recover its explicit channel-conversion regression in the existing cache test module, rather than replacing the active playback implementation. A local CPython 3.13.5 replay of the retrieved `floor_snapshot` executable body (not a full production import) produces the exact hand-calculated three-node response, five recorded conversions and fresh-sample output; removing only the cache decorator produces thirteen conversions and fails the count assertion. No new performance measurement or native displacement verification. Production regression: `tests/test_floor_playback_sample_cache.py`.
