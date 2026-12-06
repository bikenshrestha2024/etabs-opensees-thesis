# project_workbooks.py — source documentation

The Rayleigh reader accepts V126 with the tied-floor displacement evidence for both axes. It checks state, assembled-model and story-weight fingerprints and directional Aw. Where the source-linked first-storey sections verify the reviewed 12 m X wall geometry, the shared importer uses the grouped Aw before comparing the cached Rayleigh result. V123 is retained for historical review. See [Rayleigh and grouped-wall verification](../../../validation/20261118_RAYLEIGH_RETAINED_DOF_CORRECTION.md).

2026-11-10 extension: `registered_project_source(export_dir, role)` reads
`project_sources.private.json` in the selected export or code root, or the
`OPENSEES_PROJECT_SOURCES` location. It checks the current EDB and registered
source SHA256 before returning a path; changed sources raise ValueError.
Roles: etabs_assignment, etabs_full_table, nbc_calculator, nbc_engine and optional
etabs_linked_audit. No source file is changed. Unscoped drive-specific workbook
discovery was removed. `_calculator_sync_summary` reads original-engine
labelled adopted T1 (seconds) and Aw (m²), separately from modal/Rayleigh data.

**Python source:** [components/inputs/project_workbooks.py](../../../../components/inputs/project_workbooks.py)
**Git baseline content SHA:** 7fa25b152078d65fe65c964dcd48e18587a0872a
**Subsystem:** ETABS/source inputs and earthquake motions
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the inputs implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## Source-verified engineering behavior (2026-11-05)

- `source_workbooks(root,export_dir,limit_state)`: read-only spreadsheet discovery. The EDB identity in `SCALING SUMMARY!B4` is matched using portable Windows-path semantics, not the host OS `Path(...).stem` assumption. Reject a source with a different EDB/floor or state; do not bypass this via a hard-coded filename fallback. If source is ambiguous, return no scaling workbook rather than a guessed Aw.
- `import_project_inputs(...)`: `NBC Calculator!B9/B10/B11/B15/E10` imports site type, Z, I, factor and named system references. `SCALING SUMMARY!B14/B15` imports workbook Aw-X/Y; `C14/C15` contains adopted reference T, NOT a freshly computed Rayleigh period. Each value retains spreadsheet source/sheet/cell in the audit. Workbook formulas are not recalculated by openpyxl.
- `_wall_aw_from_lines(H, lines)`: computes directional NBC §5.1.2 effective first-storey wall index from axis, plane, thickness and contiguous *net* lengths. Must not bridge disconnected pier gaps. `_wall_aw_from_patches(H,base,first,patches)`: checks the wall footprint across each vertical mesh slice and rejects changing footprints/openings rather than unioning separate heights into one fictitious effective section.
- Wall construction includes normal/axis mapping only for axis-aligned shells; rotated, discontinuous, unusual openings or source thickness gaps require independent geometry interpretation. The tool does not replace ETABS plan/detail/rebar reconciliation. The general H from nodes may be unsuitable if basements are included under NBC §5.1.2; independent check of the seismic-base convention is required.
- Rayleigh imports are matched to state, model hash, seismic weight hash and Aw. No change to the source ETABS data or original workbook is allowed.

**New checks:** `tests/verify_esm_aw_period_provenance.py` and `tests/verify_nbc105_periods.py`; synthetic regression proof only. See [full professional parameter manual](../../../review/20261105_PROFESSIONAL_STRUCTURAL_ENGINEERING_PROVENANCE_MANUAL.md). Old baseline SHA is historical, not the current source blob.

Publication extension: the resolver also reads excel/SOURCE_REGISTRY.json with
paths relative to the registry. Git LFS pointers are reported with a pull
instruction. copy_project_workbooks copies the three established small inputs
to export/excel/source and retains verified references to larger source files.


## 2026-11-15 verified context contract source review

Authoritative project workbook source registry fallback previously used Path(__file__).parents[2], incorrect under root exec facade OpenSees_Project_Inputs_V123 and could miss project_sources.private.json / excel/SOURCE_REGISTRY.json. Source-aware _runtime_repo_root now uses _component_source (when root facade) or real component __file__ (when direct import). Preserve labeled Aw/T1 workbook values and EDB matching; no source EDB/XLSX change.

Scope of tests: synthetic direct-module import, exec-root facade, exported-runtime facade path consistency in `tests/test_facade_runtime_context.py`. No native ETABS/OpenSees, source workbook or full engineering model was executed in these path-only regressions.

## 2026-11-17 — explicit NBC Excel reader memory and provenance review

The source-inspected read_explicit_excel_calculation(workbook_path, export_dir, limit_state) uses openpyxl in read-only/data-only mode to extract labelled Aw-X/Y and optional adopted T1X/Y. The method separately classifies same-source EDB path, byte-identical EDB copy and DIFFERENT_EDB_RESEARCH_REFERENCE_ONLY; **code_accepted remains false**. This is source evidence, not NBC design acceptance.

A confirmed memory issue existed in the final provenance check: hashlib.sha256(path.read_bytes()) duplicated the entire Excel source ZIP in Python memory after it had been parsed. On a large user-selected workbook, this creates an avoidable full-file allocation and may induce swapping or failure. The correction uses hashlib.file_digest(open_binary_stream, 'sha256') on Python 3.12, preserving the exact digest, Aw/T extraction, source identity and research-only restrictions. A deterministic test forbids whole-file XLSX Path.read_bytes() and checks the output SHA against an independently computed expected digest.

This correction does NOT change NBC 105:2025 Aw calculations, source piers/opening grouping, ULS/SLS source state, effective period, ESM/MRSM factors, root EDB selection or native OpenSees model assembly. Large workbook parsing may still take time and must be profiled separately. Native ETC/ETABS numerical and 32/76/97 reaction comparisons remain unverified.


## 2026-11-22 — current ETABS Excel source priority

For a model export containing `01_ETABS_EXPORT/00_MANIFEST/PROJECT_SOURCES.private.json`, that exact EDB SHA-256-linked manifest is the **only** source of current NBC calculator and scaling references. The active source roles are `nbc_calculator`, `nbc_scaling_uls`, and `nbc_scaling_sls`. A role not registered is **missing**, not permission to search the repository's `excel/source`, sibling model folders or historical workbooks. Any registered file whose bytes have changed fails closed, and a registered scaling sheet must identify the exact EDB bytes via `SCALING SUMMARY`.

For rebuilt models with `require_model_aligned_workbooks=true`, the stronger `MODEL_ALIGNED_12M_WORKBOOK.json` manifest and native source geometry gate remain authoritative; they take precedence over global repository defaults. This preserves separate ULS/SLS selection and prevents an older 4 × 6 m wall assumption being reintroduced as a current 2 × 12 m X-wall input. An unverified Excel workbook is never silently substituted.

Registration is a prerequisite, not a claim of physical or NBC acceptance. Workbook formula caches are *read* but are not recalculated by openpyxl. A missing or stale result must be re-exported and re-registered against the source EDB and wall geometry; engineering checks remain open.

Regression: `tests/test_current_excel_manifest_all_modules.py`.

## 2026-11-22 direct Excel path identity correction

`read_explicit_excel_calculation()` is a **user-selected research-reference reader**, not equivalent to the stronger current registered workbook manifest. A same-string source EDB pathname no longer earns `SAME_EDB_PATH_REFERENCE` if the actual EDB file is absent. Real byte-identical renamed copies can be labelled `BYTE_IDENTICAL_EDB_REFERENCE`; different or inaccessible files stay `DIFFERENT_EDB_RESEARCH_REFERENCE_ONLY`. No workbook is modified; `code_accepted` remains false. Importantly, a currently accessible same-path EDB alone still does not prove that an older XLSX was calculated from the identical **historical revision**—that requires independent recorded source hashing and model-aligned geometry evidence before production adoption. Regression: `tests/verify_esm_explicit_excel_method.py`.

## 2026-12-03 — canonical bounded-memory file fingerprints

The changed file digest call sites delegate to `components.shared.file_hashing.sha256_file`. Exact SHA-256 of raw file bytes, path guards, comparison order, checks before and after execution and existing failure handling are retained. In-memory encoded-input hashing and reads needed for JSON parsing remain distinct. No cross-case fingerprint cache, stale-source reuse, solver or engineering calculation change. The canonical helper's transcribed body was timed locally on a deterministic 44,724,480-byte synthetic file (not a project model): median 39.857 to 29.891 ms, peak Python allocations 44,729,018 to 275,872 bytes, exact digest equality on every trial. This measures standalone hashing, not full-module or native analysis execution. Evidence: `engineering/agent_edits/2026-12-03/mrsm-gravity-input-fingerprints.json`. Existing provenance and regression tests must pass fresh CI before integration.


## 2026-12-04 — role isolation and Rayleigh input completeness

The ESM GUI uses `read_verified_rayleigh()` with the selected story ledger, empirical settings, support case and mass policy. This read updates the directional evidence after the existing model, configuration, wall area and force-work checks. Excel inputs remain governed by the explicit workbook import action. [ESM workflow](../equivalent_static/calculation_and_gui.py.md)

The selected calculator role alone supplies soil, Z, I, period factor and named system parameters. A separate scaling workbook may supply its own Aw/adopted T fields but cannot silently override calculator inputs. When both roles refer to the same path the importer opens the workbook once; duplicate audit rows from repeated reads are removed. Boolean cells are not positive numeric engineering inputs. The cached Rayleigh validation now requires current Aw for both directions in addition to its existing version/state/model/config/weight and force-work checks. Missing current Aw is not a match; leave both periods unfilled and retain the stale/incomplete note. No empirical or Rayleigh equation, tolerance, mass participation, or project-adopted code factor changed. Regression: `tests/verify_esm_aw_period_provenance.py`, `tests/verify_nbc105_periods.py`. Legacy path/stem-based workbook discovery remains a compatibility path, not byte-verified native evidence; current model-aligned registration remains the stronger authority.


### Reproducible combined-workbook performance benchmark

The opt-in benchmark compares the exact preceding importer at `ab1503960231f232465db389072288b570b621f9` with the current implementation, using one synthetic workbook registered in both roles. Role selection is mocked, actual XLSX reads and importer code are executed. Seven alternating paired repetitions and separate tracemalloc peaks are recorded. Values and notes must match, and the audit must match after removing only duplicate identical prior rows. No timing threshold or native-project claim. CI executes the benchmark separately with `RUN_NBC_SYNC_BENCHMARK=1`. Native source discovery, actual full workbooks and total process RSS are outside this measured scope.


### Registration-only geometry import

The optional keyword `geometry_only=True` is used by model-aligned workbook registration to independently reconstruct wall geometry without consulting old workbook manifests or saved Rayleigh evidence. Default importer behavior is unchanged. The saved-gravity-convention regression fixture now supplies independent synthetic current Aw from a workbook rather than relying on the cached report itself. This preserves the new current-Aw gate and the existing g=9.81 check.


## 2026-12-05 — directional scaling target provenance

The current integrated scaling workbook has a directional table header at row 7, with target base shears in E8 (X) and E9 (Y); the earlier layout placed them in E7/E8. Fixed E7/E8 imports rejected the heading and could mislabel the X target as Y. The existing bounded scaling-summary reader now extracts target base shear only from an unambiguous Direction/Target Base Shear header and the two following directional records; X/Y order is not assumed. Missing, invalid, duplicate-axis or unlabelled targets are not guessed. Actual selected cell coordinates are retained in the audit. Aw diagnostics display their extracted cell coordinates rather than a hard-coded legacy label. No base-shear equation, load factor, source selection, native model, or solver change. Tests use synthetic workbooks, not the private original. A read-only audit of the actual V10.7 file established content and arithmetic consistency but found missing formula caches; stored values remain references pending recalculation and original EDB identity. Native post-scaling ETABS results were not established.

## 2026-12-05 — single bounded scaling-summary worksheet scan

The existing `_scaling_summary` reader now consumes rows 1–48, columns A–J once and reuses that snapshot for source EDB, directional target, and area/adopted-period extraction. Retain the original header scope (1–12), axis scan scope (10–48, A–I), fallback cells B4/B5 and B14:C15, label precedence, positivity rules and recorded cell coordinates. No worksheet file, formula cache, input role, hash check, source selection, period equation or base-shear calculation changes. Local isolated replay of transcribed original/new function bodies (CPython 3.13.5, openpyxl 3.1.5) on 40 deterministic synthetic XLSX files, read-only and normal mode: 80/80 equal returned tuples. Seven alternating batches of 50 calls on one warmed labelled read-only sheet, excluding workbook opening: median 1.617693 → 0.334067 ms (4.84×); peak traced Python allocations in separate single-call trials 209645 → 80934 bytes. This is reader-only timing, not end-to-end import or native project timing. Production regression checks actual extracted values/coordinates, one bounded iteration, legacy and empty files; CI pending. Native EDB/workbook verification remains open.
