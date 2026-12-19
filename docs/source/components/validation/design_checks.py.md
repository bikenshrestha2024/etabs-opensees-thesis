# design_checks.py — source documentation

**Python source:** [components/validation/design_checks.py](../../../../components/validation/design_checks.py)
**Git baseline content SHA:** 4b274bf66f7fa1b04457f1ce61d2f6983a3def22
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

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3, Table 3-1 and the §3.6.1 combination coefficients and S multipliers, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## V28 — completion and drift result evidence gates (2026-11-15)

`saved_drift_solver_status()` no longer trusts an isolated `solver_status` string from arbitrary JSON. It resolves a saved response to the closest canonical run and calls `inspect_case_manifest` for full folder, stage, state, case, run-ID, units, subfolder and source-hash grammar checks. Invalid canonical metadata yields `INVALID_RUN_MANIFEST` and numerical drift-limit PASS remains `NOT EVALUATED`; a valid `COMPLETED_SOLVER_ONLY` is a *software completion assertion*, not ETABS equivalence or seismic compliance. Missing historical manifest remains `NO_RUN_COMPLETION_MANIFEST`.

`scan_drift()` reads each CSV and MRSM JSON as a single all-or-nothing unit before appending saved result rows. A later NaN/Inf, missing state/field, malformed case or corrupted JSON rejects *all rows from that file* and records an issue; symlinked saved CSV/JSON source files are refused. Neither a partially parsed CSV nor an early case of a malformed MRSM result may silently contribute a PASS to the design-check table.

Regressions: `tests/test_v135_drift_source_completion_v13.py` (full canonical vs malformed manifest, mixed valid/invalid CSV/MRSM, and case/stage/run mismatch). CI path filtering now includes this test file for push changes.

## V29 — atomic derived report publishing and source protection (2026-11-15)

The existing `write_rows(path, rows)` preserves its data columns and no-op for genuinely empty rows but now publishes nonempty derived V135 CSV reports via shared `components.inputs.output_contract.write_table()`. Nonfinite source values or IO errors will not truncate the prior completed CSV. This does **not** mean that an empty current table removes/refreshes a historical CSV: stale same-name reports remain an open compatibility migration issue.

`run()` stages the V135 generated XLSX in a uniquely named file in the same report directory, validates the output destination against preexisting symlinks and atomically replaces the prior workbook only after `openpyxl` successfully saves it. Source model `OpenSees_Complete_Model_Data_V118.json` is refused when its direct path is linked. `templates()` also refuses linked destinations, and uses exclusive file creation for otherwise missing criteria templates rather than potentially truncating a concurrently created user-edited input.

The V135 multi-file CSV, XLSX, JSON and text-log set is **not one atomic transaction**. The workbook and derived CSV changes do not edit original Excel Aw/T1, ETABS EDB or historical imported source criteria. Tests: `tests/test_v135_drift_source_completion_v13.py`; verified non-native GitHub quality/compilation is **not** a model qualification or physical drift benchmark.

## V29 update — V135 current-output index and atomic diagnostic log

`run()` now writes `Design_Check_Output_Index_V135.json` with a model SHA, generation timestamp, each table's current row count, and `CURRENT_DERIVED_TABLE` versus `NO_CURRENT_ROWS_PRIOR_CSV_NOT_REPLACED` classifications. The previous legacy empty-row no-write behavior is preserved, but an old report must no longer be interpreted as belonging to the latest refresh when the index says no current rows. The output index is data provenance, **not** a real ETABS/OpenSees simulation result.

`Design_Check_V135.log` now uses a unique same-directory staged text file and atomic final replacement. This prevents a partially written log from truncating the prior completed log. The current workbook, JSON, CSV and log remain separately published rather than an atomic multi-file transaction. Regression: `tests/test_v135_drift_source_completion_v13.py`.

## V30 — finite *calculated* quantities and exact source bytes (2026-11-15)

`combine_actions()` now checks all **derived** signed action components after superposition, in addition to the existing finite-basis checks. A finite extreme source value multiplied by a finite combination factor can overflow to `inf`; such an action is omitted from `Combined actions` and recorded as `NOT EVALUATED` in the missing-basis/issues table, without inventing a finite force. `evaluate_checks()` now checks the calculated demand/limit ratio itself, clearing an overflowed utilization to `null` before JSON/CSV publication and marking the criterion `NOT EVALUATED`. Both saved CSV and MRSM JSON branches of `scan_drift()` similarly reject the **whole affected source file** when a derived drift utilization is nonfinite, even when raw ratio input fields are individually finite.

`run()` now hashes and parses the exact same bytes from `OpenSees_Complete_Model_Data_V118.json`, instead of separately reading it twice; top-level serialized model must be a JSON object. Its editable input criteria reader refuses a symbolic-linked canonical or legacy criteria CSV before treating it as the user's numerical design evidence.

Regressions: `tests/test_v135_drift_source_completion_v13.py`; evidence covers synthetic large finite values causing float overflow and linked original criteria preservation. These tests do not change accepted NBC 105:2025 factors or physical model parameters. Numerical overflow is not structural failure evidence, and a matching hash is not an ETABS/OpenSees native model acceptance result.


The archived `Worked_Example_V135` report preserves an incomplete design screen. Its index and managed copy keep the empty input templates and evaluated drift rows visible, along with the combinations and inventory marked `NOT EVALUATED`. [V135 historical archive audit](../../tools/audit_v135_worked_example_archive.py.md)

## 2026-11-15 — immutable current-run V135 CSV bundle

The derived V135 report writes all nine current tables into a uniquely named `09_SOFTWARE_DIAGNOSTICS/DESIGN_CHECKS_V135/RUNS/<run-id>/TABLES/` folder. **Zero-row results now have a header-only current CSV**, so an old same-name flat file cannot be mistaken for data from this run if the consumer follows the stable `Design_Check_Output_Index_V135.json` fields `current_run_manifest` and `tables[...].current_csv`. Legacy flat CSVs are still preserved for older readers and prior evidence, and the original V135 JSON/Excel/index paths and report status are not changed. Each new run owns its manifest and exact model SHA; a run whose outputs have not been fully written is not pointed to by the stable index. The regression test is `tests/test_v135_drift_source_completion_v13.py`. Do not call a combination `PASS` on the basis of a current CSV or a saved gravity response: approved signed elastic component actions and actual design criteria are needed.


## 2026-12-01 — indexed section inventory

The V135 derived report previously scanned its accumulated inventory for each element and rescanned all criterion rows per unique member. A private run-local helper now uses a set of seen member strings and an ordered criterion index keyed by the existing member string. Frame and area namespaces remain distinct, first source occurrence wins, duplicate criteria count individually, status checks preserve original short-circuit order, and unassigned/non-string criterion IDs never match source member strings. All outputs, required checks and conservative FAIL/NOT EVALUATED rules are retained. No capacity calculation, numerical tolerance, signed combination, saved source/completion gate, or physical load policy changes. No persistent cache.

Actual local benchmark: CPython 3.13.5 Linux, copied original inventory loop and proposed helper with identical output construction. Synthetic 1,200 frames with IDs 1–1200, category BEAM, section R1; 13,062 shell records with object ID 1+i%892 for i=0..13061, category AREA, property S1; six criteria per unique member with status random.Random(7821).choice(['PASS','FAIL','NOT EVALUATED']) in frame then area order; append CAPACITY REQUIRED without a member and unmatched FRAME:99999 FAIL; shuffle with same RNG. Total 14,262 element records, 12,554 criterion rows, 2,092 unique output members. Warm both once, three alternating repetitions, fixture outside timing. Median legacy 1.987763572 s, indexed 0.009226981 s (215.429x). Every measured result exactly equaled original output, SHA-256 of json.dumps(expected,separators=(',',':')).encode() = d22e00c81c54948bf07dfd67016b6aeebf9d8c0a9d2ad151ff539077e099c3d7. Raw timing samples in agent-edit record. Peak memory not measured. This is isolated Python report processing, not full V135 generation, structural checking or native solver speed.

Deterministic regressions in tests/test_design_checks_canonical_v135.py cover source namespaces, first-occurrence ordering, duplicate criteria, missing/unmatched IDs, exact full records, empty inventory and failure short-circuit. All ten legacy public reference-tag exceptions in this module now have uniform source-grounded docstrings; the checker remains unchanged. Native source EDB/workbook, structural acceptance and total Windows runtime remain NOT_VERIFIED.


## 2026-12-01 — reuse validated action vectors

The existing signed first-order action combination engine resolves each required basis vector once per member/combination after the same missing-basis gate. It retains Python sum, component order, factor insertion order, multiplication order, original model/state/station/local-axis identity, duplicate and finite-input gates, derived-overflow rejection, and output ordering. No change to combination definitions, loads, numerical precision or capacity acceptance. CQC/nonlinear/total responses remain excluded.

Actual local CPython 3.13.5 Linux benchmark of copied original function body versus the same body with the two-line replacement: 750 members, two stations, two states, four basis actions DL/LL/EX/EY (omit EY for member numbers divisible by 97), six values per basis drawn from random.Random(7821).uniform(-1e6,1e6). Eight signed combinations per state, factors in insertion order DL=1.2, LL=.3, EX=(-1)**i, EY=(-1)**(i//2)*.3. 11,972 input rows, 16 cases, 23,776 combined rows, 224 missing-basis issues. Fixture allocated before timing; five alternating repetitions including validation and output creation, warm by exact pre-comparison. Median original 174.593079 ms, new 141.372401 ms (1.235x). All timed outputs exactly equal, combined result/issue JSON SHA-256 22de17e00dd348ac15a44f991bc17a6982f7917387868b0fc226ec8eb0c8da90 (compact separators, default encoding). Peak memory not measured. Regression adds cancellation-scale numbers, signed factors, state/order and missing/duplicate basis; existing overflow test remains. No native ETABS or full report timing.


## 2026-12-01 — count combination coverage once

The V135 report formerly scanned every successfully combined action for each case. The run-local private helper now counts each exact generated case string once using `collections.Counter`, then emits the same ordered case definitions, expression, count and conservative status. The producer supplies string case IDs and a list of combined action records. Every duplicate action row counts; unknown cases are not emitted as extra coverage rows. Empty cases still report NOT EVALUATED, and nonempty cases remain PARTIAL FIRST ORDER ACTIONS. No change to the signed numerical action combination, source validation, physical model or acceptance gates.

Local benchmark executed with CPython 3.13.5 Linux: 56 synthetic cases C0 through C55, first 28 ULS and remainder SLS, factors DL=1.0 and LL=.3, clause and note 'fixture'. Seed 7821; 117,152 action rows with case C plus rng.randrange(52) and member FRAME: plus i%2092, i from 0. Four cases have no rows. Copied exact original coverage loop and proposed count-based equivalent, warm-up by exact output comparison, five alternating repetitions with input creation outside timing. Median original 316.651429 ms; optimized 7.674199 ms (41.2618x). All measured results exactly equal; compact JSON output SHA-256 09edd25d267abddf22fde12db9b0020c0aed3d71d311cecb598fb7ba0d4a87f8. No peak-memory, full-report, or native solver timing. Raw timings are preserved in the agent-edit record. Regression in tests/test_design_checks_canonical_v135.py covers row multiplicity, empty/unlisted cases, original case order and conservative status. Current native EDB/workbook and independent engineering acceptance remain NOT_VERIFIED.

## 2026-12-01 — docstring and citation pass

Added docstrings to 4 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Nested helpers only; rows remain screening evidence and not design approval.
