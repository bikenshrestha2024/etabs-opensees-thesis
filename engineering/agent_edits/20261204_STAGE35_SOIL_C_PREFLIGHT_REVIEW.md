# Stage 35 scoped source review — 2026-12-04

Editor OpenAI ChatGPT (GPT-6.2). Baseline `45c6b82a29e857a4993b7602a190848c44dc9133`. Read-first triad inspected. 32 physical foundations + 44 wall mesh points, full 1D+1L (including assigned roof LL) and NBC Table 5-1 mass remain distinct and untouched. No private sources uploaded. See existing [source guide](../../docs/source/components/nonlinear_time_history/soil_c_nltha_suite.py.md) for details and [Stage 35 runbook](../../docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md).

| Inspected source | Scope |
|---|---|
| 35_SOIL_C_NLTHA_PREFLIGHT.py | complete baseline, 36 lines |
| components/nonlinear_time_history/soil_c_nltha_suite.py | complete baseline, 310 lines |
| tools/verify_matched_waveforms.py | complete baseline, 295 lines; parser and standalone CLI reviewed; standalone output safety remains separate follow-up |
| tests/verify_soil_c_nltha_suite.py | complete baseline, 143 lines |
| matched_component_register.csv | all 16 records and header, unchanged |
| shared/file_hashing.py | complete helper |
| inputs/output_contract.py | atomic_json and previously inspected source overwrite guard |
| nbc105_2025_audit.py | scaling period, timestep and aggregation helpers |
| soil_c_run_matrix and direct_existing_model | previous scoped review; current caller search, no physics changes |

Corrections: register validation; explicit processing/modal exit review; smaller component dt for screen; named reviewer validation; shared hashing and atomic report. Generated literature map metadata reconciled with scanner convention. New tests written; exact-head CI required. No new measured runtime or actual native waveform/model verification. Original source scaling logs, Gorkha/Loma review, modal evidence, vertical hazard applicability and native 224 histories remain open. Full downstream semantic review and standalone waveform CLI output safety not complete. Software correction only; not structural acceptance.

## Standalone matched-verifier output protection follow-up (2026-12-04)

Base `248ee0ca45f6c4ba7c185f224be8eb0c9b6c635d`. Full tools/verify_matched_waveforms.py (311 lines) and existing tests (123 lines) inspected; relevant shared output guard/atomic writer, Stage 35 strict register function and runbook inspected. Prior standalone CLI could overwrite a waveform or source register through --output/--markdown; legacy generic reader also accepted duplicate headers and incomplete pair sets. Validate generic eight A/B register once, retain generic fixture support, refuse input/output aliases before evaluating and again before publishing, refuse linked targets, use shared atomic JSON and atomic Markdown publication. Source path escape reported as parse failure. Tests cover direct and hard-link collisions, no source change, ordinary report generation and ambiguous/incomplete register rejection. No numerical waveform calculation or native runner modification; no new performance claim or project source acceptance. Private waveforms unavailable. Existing read-first contract blobs unchanged; all physical/load/support/matched policies preserved. Fresh CI pending.

## Stage 35 register and waveform follow-up (2026-12-04)

OpenAI Codex reviewed base `6391a924dab21f5e4017289cfe7835062d21acb2` on `fix/stages30-38-verification`. The read-first contract and Stage 35 launcher, suite, register, standalone verifier, tests, and relevant shared guards and runner calls were inspected. The suite now rejects malformed CSV quoting and records a source failure if a waveform resolves outside the selected directory. An internal link still requires the exact registered digest and metadata. Derived JSON publication protects both canonical and custom registers and every registered waveform. The Gorkha pair helper requires explicit Boolean `True` plus the existing named reviewer.

Four new synthetic regression methods reproduced six failures before the patch, including three Gorkha approval values. The Stage 35 and waveform-focused run passed 44 tests and 20 subtests. The Stage 36 matrix, case completion and Stage 38 existing-model regression run passed 40 tests and 11 subtests. Private waveform bytes, SeismoMatch sessions, the native model and workbook, and Windows full-record results were unavailable. Source engineering acceptance and native verification remain pending. The source data, parameters, 32 physical supports, 44 wall mesh points, full 1.0D + 1.0L gravity benchmark and separate NBC Table 5-1 seismic weight were preserved.
