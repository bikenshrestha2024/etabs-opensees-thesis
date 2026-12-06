# response_checks.py — source documentation

**Python source:** [components/validation/response_checks.py](../../../../components/validation/response_checks.py)
**Git baseline content SHA:** 3d16a9ea9a8415d28294c513dedf9595d6379fbb
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## ESM drift report export

The static ESM runner supplies response rows already labelled `ETABS_COMPARISON`. The report accepts matching stated bases and limit states and preserves the existing input drift ratio. It refuses conflicting bases or states. The same report continues to label history results `OPENSEES_ACTUAL` and applies the existing NBC 105:2025 §5.5.3 limit. Saved failed batch statuses remain as recorded. Existing self-contained projects need the current report module in their exported runtime before rerunning a case.


## 2026-12-01 — invariant floor-edge history channels and offsets

The floor-edge history check now prepares displacement/rotation channel strings and the fixed perpendicular offsets once per edge, outside the accepted-history traversal. Original sign multiplication order, upper-minus-lower subtraction, absolute value, storey-height division, base zero, missing-rotation default, first-maximum tie order and output schema remain unchanged. Geometry is the stable source JSON mapping; no cross-run caching, tolerance changes, source editing, drift-screen change or native acceptance assertion. Invalid geometry may be detected before scanning the history rather than during its first row.

Executed local Python 3.13.5 comparison of manually transcribed old and new edge-peak kernels: 5,000 accepted rows, 25 storeys, four edges per storey, 500,000 row/edge evaluations per timing run. Five alternating timing pairs: median 476.888 → 193.310 ms (2.467×). Exact serialized critical time/ratio pairs on every run; 200 additional seeded cases preserved the same critical row object and exact float.hex() output, including missing rotation and signed zero. Peak memory not measured. This is isolated synthetic response-reporting timing, not total LTHA/NLTHA speed or native model evidence. Raw timings and fixture specification: `engineering/agent_edits/2026-12-01/floor-edge-drift-keys.json`. Production regression: `tests/test_history_edge_drift_keys.py`; CI pending at creation.


## 2026-12-01 — reuse source lateral-system geometry points across storeys

Prepare the original ordered frame/shell coordinate references lazily at the first storey and reuse them only within one irregularity screen. Preserve the category whitelist, string-first tag lookup, repeated connectivity, strict absolute 1e-6 m elevation predicate, original extrema and width expressions, empty-width behavior, and all mass, capacity, plan and irregularity thresholds. No source geometry changes or native verification claim. Assumes ordinary stable model mappings; malformed connectivity may now be discovered before evaluating the first width, rather than interleaved with elevation comparisons. Empty diaphragm lists still do not access geometry.

Executed CPython 3.13.5 Linux transcribed geometry-width kernels: 11,097 synthetic nodes, 3,500 frames, 10,762 shells, 25 storeys, 26,462 selected point references. Seven alternating pairs, median 212.366 → 44.381 ms (4.785×), identical serialized width arrays in every pair and 200 further random cases including mixed tag types, tolerance boundaries, signed zero, duplicate/empty groups and NaN elevations. Separate tracemalloc peaks 132,168 → 333,796 bytes (+201,628 bytes; about 197 KiB), excluding prepared inputs. No native solver or complete irregularity report timing. Raw measurements and fixture: `engineering/agent_edits/2026-12-01/lfrs-extent-point-reuse.json`. Production regression: `tests/test_lfrs_extent_point_reuse.py`; CI pending at creation.


## 2026-12-01 — prepare coherent-history and displacement-profile channels

Prepare the fixed story-major X/Y master drift channel names once before the coherent snapshot scan, and the ordered displacement channel names once per profile axis. Keep the original nested max/abs operations, story/axis order, source row order, first-tie behavior, independent displacement envelopes, missing-channel errors, and output schema. Do not reuse independent peak rows as a coherent shape or change the separate edge-drift calculation, engineering checks, deformation reconstruction or solver. Assumes stable ordinary source mappings; malformed story descriptors can fail during channel preparation rather than during the first row scan. No persistent cache.

Executed CPython 3.13.5 Linux benchmark of the manually transcribed original two scan kernels versus the proposed helpers: 5,000 rows, 25 storeys, seven alternating timing pairs. Median 119.096 → 49.389 ms (2.411×); exact governing row identity and serialized displacement profiles on all pairs and 200 additional random cases including duplicate story names, ties, signed zeros and NaN/Inf (differential kernel behavior only; no relaxation of upstream accepted-history checks). Peak traced Python allocation 1,304 → 3,742 bytes (+2,438 bytes), excluding prebuilt inputs. This is not full export, plot rendering or native solver timing. Raw timings, fixture and hash: `engineering/agent_edits/2026-12-01/history-profile-channel-keys.json`. Production regression: `tests/test_history_profile_channel_keys.py`; CI pending at creation.


## 2026-12-02 — reuse source mass-node elevations

Prepare the ordered mass-node elevation list lazily during the first storey calculation, then zip it with the original stable nodal mass mapping values for each storey. Keep string-first coordinate lookup, lower-bound selection, strict lower and inclusive upper elevation tests (1e-7 m), float conversion only for included nodes, original sum order, mass-irregularity thresholds and exemption handling. No mass source changes, regrouping, unit conversion, native mass verification or persistent cache. Stable ordinary source mappings are required; malformed later-node geometry can fail earlier. No geometry reads for empty diaphragm lists.

Executed CPython 3.13.5 Linux transcribed mass-screen kernel benchmark on 11,097 synthetic nodes and 25 storeys: seven alternating timing pairs including preparation, median 33.580 → 11.879 ms (2.827×); exact serialized mass lists on each pair and 200 additional seeded fixtures. Traced peak allocations 864 → 96,744 bytes, excluding prepared inputs. A separate measured tuple-cache alternative achieved 10.306 ms against its own 36.247 ms baseline, with 606,816-byte peak; choose the compact elevation list to reduce peak allocation. No full diagnostic or native solver timing claim. Raw samples, source fingerprint, fixture and both alternatives in `engineering/agent_edits/2026-12-02/storey-mass-elevation-reuse.json`. Production regression: `tests/test_storey_mass_elevation_reuse.py`; CI pending at creation.
