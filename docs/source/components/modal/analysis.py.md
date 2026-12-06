# analysis.py — source documentation

**Python source:** [components/modal/analysis.py](../../../../components/modal/analysis.py)
**Git baseline content SHA:** 364f8060812a9dd156cf423fa3369e22d137a0d3
**Subsystem:** Modal analysis and numerical damping
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the modal implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-15 exact mode-count gate

The shared eigensolver and modal audit reject fractional, boolean and nonfinite requested mode counts rather than silently truncating them with `int()`. The MRSM caller validates the count before model assembly; the modal audit validates manually selected X/Y fundamental modes and a positive finite frequency threshold. The already-working integer-count eigen solver and source model parameters are unchanged. Regression: `tests/test_modal_mode_count_contract.py`; engineering review: `REVIEW_MAIN/04_MODAL/20261115_MODAL_MODE_COUNT_NUMERIC_IDENTITY_GATE.md`. Native modal mass, ETABS equivalence, mode-shape physics and NBC 105:2025 acceptance remain NOT_VERIFIED.

## 2026-11-22 — modal-mass coverage is not physical structural acceptance

The new modal_model_basis_report(model_data, config, limit_state, period_inputs) is a READ-ONLY source-basis report. It does not modify solver fixities, shell connectivity, MPCs, masses, stiffness or eigenvalues. This thesis has 32 user-confirmed physical foundation joints; 44 additional points in the 76-ID source export belong to the shear-wall mesh and must NOT be called 44 more physical foundations. Any difference between exported restraint IDs and physical foundations is an engineering edge/MPC conversion REVIEW gate.

The solver response now includes mass_coverage_only_status and native_etabs_opensees_equivalence=NOT_VERIFIED. The console message uses MASS_COVERAGE_PASS_NATIVE_MODEL_UNVERIFIED when X and Y exceed 90%, rather than claiming structural equivalence. NBC 105:2025 §7.3 coverage is not §7.4 modal combination, §7.5 force scaling, or actual ETABS/OpenSees physical acceptance.

The modal GUI and generated runner attach modal_model_basis_audit to JSON and Excel and mark Rayleigh input origin as EXTERNAL_GUI_INPUT_NOT_COMPUTED_BY_MODAL_SOLVER. Historical source outputs are not rewritten. Synthetic regression: tests/test_modal_model_basis_reporting.py. The native thesis EDB and solver were not run by this change.


### Reference mode-shape comparison

`compare_reference_mode_shapes` calculates mass-weighted horizontal diaphragm MAC using verified ETABS translational floor masses and polar inertias as the reference metric. Coordinates, exact modal case, complete floor sets, unique master IDs and positive finite periods are required. It preserves missing and zero-horizontal-norm shapes, records the best and competing candidate and signed period difference, and flags shared best candidates. Ritz vectors need not be independent eigenvectors. High MAC alone cannot establish mode equivalence; no native mass matrix, stiffness or code acceptance inferred.


## 2026-12-01 — modal response-node coordinate reuse

The read-only `modal_response_nodes` catalog now resolves each slave coordinate mapping once instead of repeating the same dictionary lookup for the filter and selected value. Preserve string-key precedence, missing-coordinate exclusion, source order, original four min/max scans, first candidate on ties, sorted diaphragm order, master fallback, global tag deduplication and float conversion. No eigensolver or modal mass/period equation changed. `export_story_mode_shapes` gains documentation only.

Controlled local benchmark (Linux Python 3.13.5): copied original and optimized selection function bodies with identical logic except the coordinate lookup. Seed 7821; 25 groups, 440 distinct nodes each; shuffle each group's tags, assign each coordinate x and y independently using randrange(61)*.1, z=3.8*storey. Odd tags stored as strings, even as integers; one missing tag 999999 per group, absent master coordinates with group master_xyz=[3.,3.,3.8*storey], master_tag=20000+storey; reversed group order. Eleven alternating repetitions; selection only, no native solver. Median old 4.404999 ms, new 3.235662 ms (1.3614x). All 124 returned records exactly matched; additionally 200 randomized small mixed-key/tied/missing-tag fixtures matched. Input fixture allocated outside timing; peak memory not measured. Raw timings in the agent-edit record.

Regression in tests/verify_response_recorders.py retains mixed int/string key precedence, missing coordinates, first tie selection, group sort, cross-group deduplication and master fallback. Two resolved legacy public reference-tag exceptions removed; automated checker unchanged. Native model identity, modal solver timing, source mass matrix and ETABS equivalence remain NOT_VERIFIED.


## 2026-12-02 — bounded-memory modal mode-shape CSV publication

Retain original per-mode six-DOF native query order, field order, raw values, translational normalization, zero-normalization behavior and UTF-8 BOM CSV dialect. Buffer one mode and stream to a same-directory temporary file; atomically replace the derived destination only after all modes complete. Existing output remains untouched on a native query failure; empty inputs do not publish a report. Use the shared linked-destination guard; atomic replacement is not fsync/power-loss durability. No eigen solver, matrix, mass, damping or mode-selection changes.

Executed local CPython 3.13.5 Linux x86_64 benchmark of transcribed original and proposed streaming loops (linked-path guard and nested cleanup hardening excluded), mocked native responses, 160 modes x 125 response nodes, 20,000 CSV rows. Five alternating pairs including CSV writing and replacement: median 394.233517 -> 363.997666 ms (1.083x). Separate tracemalloc peak 13,556,814 -> 245,569 bytes (98.19% reduction). Byte-identical 4,369,170-byte CSV, SHA256 73bce12d03af9fde524f1a949d52f84936b26e92b7d1ae31298abe6cf75b615a. See agent-edit record for raw measurements. Production regression authored in tests/test_modal_canonical_output_v2.py; CI pending. No native eigensolve speed or project modal acceptance claim.


## 2026-12-05 — mode-shape CSV completeness and finite evidence

Use strict pairing of eigenvalues and periods (Python 3.10+). Convert and validate positive finite mode scalars once per mode instead of per node; reject any nonfinite raw six-DOF eigenvector ordinate. Existing temporary-file cleanup and atomic publication ensure unequal sequence lengths or invalid later modes cannot overwrite an earlier complete report. Retain solver query order, translation normalization, zero-mode-ordinate behavior, field order and CSV dialect. This is evidence validation, not a change to eigenanalysis or mode-shape normalization. No claim of a full modal solver speedup. Local standalone copy of the exact export body (ordinary-path guard substituted, no native solver) RED six failed subtests, GREEN all six passed; 100 randomized valid-input CSV byte comparisons matched exactly. Python compilation passed for copied function. Full repository tests and source-matched ULS/SLS native acceptance remain separate. Baseline 66753c2d1ec7586a15401d193e851cd8f934c99f; source blob 185dd452c0939faeae9817617494c90c69d2483a.
