# Stage 38 existing-model NLTHA review

Review date 2026-12-04. Editor OpenAI Codex. The review began at `01b3cec5e09c47c50e6259888932e7c31a711b9b`. The working branch `fix/stage38-input-evidence` was rebased onto `c9adc174aae6a4f83534778bebf25ce49ee67024` to include concurrent citation, Maxwell integrator and Windows run-sheet changes. The software commits are `82823d83596822379c8a551729d3a16dc539f257` and `a547d05844f3f9696d9410e7d91569da0645ea01`. See the pull request for the integration head and exact CI checks.

## A. Entry point and workflow

`38_DIRECT_EXISTING_NLTHA.py` is the numbered CLI alias. It and `tools/run_existing_nltha.py` call `direct_existing_model.main`. The orchestrator validates six required and any selected optional V118 model files, checks the registered SeismoMatch A/B record and selects a fresh NLTHA run directory. The shared exploratory engine stages the model, verifies and reads the records, rebuilds the domain for each orientation, freezes preload, extracts modes, runs the paired transient and writes accepted response histories. Stage 38 independently checks those histories against the case summaries, completion gates, input command manifests and source fingerprints.

The canonical main GUI opens the research and reviewed nonlinear routes separately. The research GUI invokes the shared exploratory engine via a child process with GUI-specific settings. The reviewed route uses its own readiness gates. Stage 38 is the registered-pair CLI orchestration for the exploratory engine. The existing run status, material qualification and evidence consumers retain their contracts. See the [Stage 38 guide](../../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) and the [source handoff guide](../../docs/source/components/nonlinear_time_history/source_model_handoff.py.md).

## B. Source review inventory

Line spans refer to reads during the review. The first baseline and rebase differ in the cited source comments, which were checked in the intervening diff. The called assembly, source exporters, validation pipeline and GUI extend beyond the audited spans.

| File | Role | Inspected lines or functions | Finding or change | Verification |
| --- | --- | --- | --- | --- |
| `38_DIRECT_EXISTING_NLTHA.py` | Numbered CLI alias | 1–11 | Single shared entry | CLI help and early rejected input |
| `tools/run_existing_nltha.py` | Compatibility CLI alias | 1–19 | Same entry and option definitions | CLI help |
| `components/nonlinear_time_history/direct_existing_model.py` | Preflight, paired result acceptance, CLI | 1–618 of initial baseline and all diff hunks | Bound full-record outcome to requested mode and registered pair. Early duration guard and positional CSV reader | Red/green fixture tests, archived pair refusal |
| `components/nonlinear_time_history/building_exploratory.py` | Shared research engine, recorder and failure reports | 1–1292 of initial baseline and all changed hunks | Use registered bytes and exact staging identity. Remove redundant optional-file copies and original model re-hash | Handoff test and native transient benchmark through shared stepping |
| `components/nonlinear_time_history/seismomatch_audit.py` | Matched source status and fingerprint | 1–79 of initial baseline and new function | Share original sorted JSON digest format | Golden fingerprint, match-source tests |
| `components/inputs/records.py` | Shared motion reader | Initial catalogue and full `_read_peer_text_record`, lines 1–155, plus new branch | Hash immutable bytes passed to the parser when a digest is supplied | BOM/CRLF, altered bytes, AT2 and strict-column regression |
| `components/nonlinear_time_history/source_model_handoff.py` | Required/optional source freezing | 1–189 | Existing verified copy owner handles all selected model files | Real byte fixtures and isolation at the assembly boundary |
| `components/nonlinear_time_history/soil_c_nltha_suite.py`, `tools/verify_matched_waveforms.py` | Registry, duration and Loma endpoint policy | Suite 195–306 and checker 1–170 at initial baseline, plus updated binding calls | A/B order, sample endpoint, hashes, Gorkha and Loma review policies traced | Canonical suite tests and archived motion refusal |
| `components/nonlinear_time_history/nbc105_horizontal_input.py`, `full_record_gate.py` | Applied directions, units, committed clock and full duration | Complete files | Reused existing command and time-step contracts | Direction, units, time-step and adaptive-state regressions |
| `components/nonlinear_time_history/runner_and_gui.py` | Shared solver setup and recovery | Lines around 162–224 and the Stage 38 recovery call | Newmark and clock guards traced | Native oscillator and step-clock tests |
| `components/model/assembly.py` | Source-derived native model | Build entry and locations for `PDelta`, E-SFI element assignment and masses traced | Project-wide conversion, connectivity and material data require additional review | G00–G06 open |
| `01_MAIN_GUI.py`, `components/ui/application.py`, `components/ui/building_exploratory_gui.py` | UI integration and child status | Launch mappings and selected excerpts at application 2527–2547, 2860–2878 and research GUI 326–436 | Research GUI dispatches to the shared engine | Headless source and regression checks. Windows GUI interaction pending |

## C. Corrections and evidence

| Issue | Root cause | Correction | Regression |
| --- | --- | --- | --- |
| A coherent XY/YX result could report an unrelated motion digest | Compared both summaries with each other, with no reference fingerprint | Compute the expected digest from registered A/B source hashes, digitization, `g` and unit-only processing. Reject the mismatch before scanning the large CSVs | Baseline accepted the unrelated digest. Patch rejects it and accepts the exact preexisting format |
| An applied manifest could contradict the matched-motion contract | Boolean processing field was reported without gating | Require the registered manifest to assert matched processing and use scale 1.0 | Baseline accepted `false`. Patch rejects it |
| Full requests could exit with truncated or mixed orientation results | Any mix of two success labels passed initial validation | Require both labels to match the requested run mode and save incomplete status on failure | Three red subcases turn green. A valid explicitly short pair still returns trial status |
| Trial could request the full registered endpoint | Endpoint equality passed preflight and the engine solved the entire record | Reject within the existing 1e-7 s full-record completion tolerance or beyond the endpoint before assembly. Use zero for a full request | Source-sampling fixture confirms early rejection for exact and rounded endpoints and absence of output |
| Verified files and applied acceleration arrays could differ | Parser and registry hashed different path reads | The registered digest is checked on the exact byte buffer the parser decodes. The later input audit also checks the path digests | Equal-length changed samples are rejected by the pinned parser and by the engine before assembly |
| Optional model files could change after staging | Additional copies bypassed the verified staging owner. Report re-hashed the original model independently | Keep the verified copies and serialize the staged model SHA | A staged-source mutation fixture reproduces both defects and confirms exact staged bytes and hash after the fix |
| Wide history scan performed repeated allocations | Each row allocated a dictionary and computed header sets | Check one header, validate row widths and scan finite positional data | Quoted/reordered fields, blank lines, malformed widths, adaptive steps, finite values, and exact benchmark output |

## D. Engineering and primary references

| Equation or parameter | Implementation and result | Reference and scope |
| --- | --- | --- |
| `W_i = D_i + Σ λ_j L_ij` between adjacent story mid-heights | Existing project interpretation keeps storage 0.60, other 0.30, roof nil for seismic weight. Full-gravity comparison keeps assigned DL, LL and roof LL at 1.0. The 32 physical foundations and 44 wall mesh points remain distinct | DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, 2nd rev., §5.2 and Table 5-1, printed p. 30. Code text inspected. Model-bound loads, support transfers and mass still require ETABS checks. [Official standard](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) |
| 3D nonlinear gravity, P-Delta, torsion, hysteresis | The source-derived, gravity-preloaded research assembly uses 3D domains and engineering-intent gates. Source-required initialization and actual component calibration remain open | DUDBC 2025, §§9.3.1.1–9.3.1.5, printed p. 45. See the [governing code matrix](../../KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md) |
| `P(t) = -M r a_g(t)` for uniform support input, `a_abs = a_rel + a_g` | The runner applies two simultaneous patterns and swaps the A/B directions in a fresh domain. Recorded `g` input converts once at 9.81 m/s² per g. Relative and absolute horizontal acceleration fields have different physical meanings | OpenSees Documentation, UniformExcitation §3.1.7.2, and NBC §§9.3.2.2–9.3.2.3, printed pp. 46–47. Command and units regressions passed. Original SeismoMatch factors and model alignment still require evidence. [OpenSees manual](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html) |
| `Δt ≤ min(Δt_record, T1/100, Tn90, 0.01 s)` and Newmark `γ = 1/2`, `β = 1/4` | Existing integration, modal and accepted-clock checks. The element-level benchmark retained identical committed states. Same-building modal coverage and a smaller-step comparison are open | DUDBC 2025, §9.3.2.4, printed p. 47. Newmark (1959) scheme as implemented and documented by OpenSees. [Newmark manual](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html) |
| FSAM web/boundary and 3D element basis | The source is a specimen transfer. Applicable drawings, RC material tests, local axes, boundary confinement and connection properties remain project inputs | Kolozvari, Orakcal and Wallace (2015), PEER Report 2015/12, Appendix B.3, specimen RW-A15-P10-S78, printed pp. 89–92, local appendix inspected. Kolozvari, López and Massone (2023), Engineering Structures 294, 116700, DOI metadata checked. [PEER report](https://peer.berkeley.edu/publications/2015-12) · [3D formulation](https://doi.org/10.1016/j.engstruct.2023.116700) |
| Response aggregation and drift | §9.3.3 uses maximum below seven and mean above seven. The printed drift cross-reference and exactly-seven interpretation still require documented review | DUDBC 2025, printed pp. 47–48, §§9.3.3 and 9.3.3.1. [Project NBC guide](../../docs/00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md) |

## E. Performance and numerical comparison

| Operation | Baseline runtime | Updated runtime | Speedup | Accuracy difference | Scope |
| --- | --- | --- | --- | --- | --- |
| Stage 38 saved XY/YX history scan | 3.0011 s median | 2.5999 s median | 1.154× | All verification fields and hashes exactly equal. Peak process RSS 12,800 KiB each | Seven alternating runs after warmup, CPython 3.12.14, same Linux Cloud environment. Each CSV had 10,001 rows, 250 response channels plus time, and 54,417,722 bytes. Timed materialized file verification with stable metadata and the optional source-pair input omitted. |
| Full building assembly, transient solve and recorder workload | Unmeasured in this review | Unmeasured | Unmeasured | Comparison pending | Needs matched native model and record |

Native undamped oscillator witness used OpenSees 3.8.0 with `m = 2 kN·s²/m`, `k = 200 kN/m`, release from `u0 = 0.05 m`, and 500 updates at `Δt = 0.002 s`. The independent discrete reference is `u_n = u0 cos(2n atan(Δt sqrt(k/m)/2))`. Use an absolute tolerance of `1e-10 m` for roundoff in this linear benchmark and `2e-5 m` for the expected phase approximation against continuous free vibration over 1 s. Both versions returned terminal displacement `-0.04196264059771266 m`, relative to the discrete reference `-0.041962640597712764 m`. Terminal absolute error is about `1.04e-16 m` and relative error about `2.5e-15`. Maximum discrete error was `1.18e-16 m`, maximum continuous error `1.32e-5 m`. The 501 states include the baseline, and all 500 increments were accepted. No comparative building-response tolerance or result is inferred from this witness.

## F. Executed verification and CI

| Check | Expected | Observed | Status |
| --- | --- | --- | --- |
| Claimed source, case modes, file handoff and parser regressions | Reject inconsistent evidence and preserve valid data | Reproduced failures before the changes and passed all focused regressions | PASS |
| Stage 38 focused and native package regressions on `a547d058` | Source, support, recorder, native oscillator/damping and accepted-step checks | 169 passed and 337 subtests passed. CPython 3.12.14, pytest 9.1.1, OpenSeesPy 3.8.0.0, NumPy 2.1.3, SciPy 1.18.1, openpyxl 3.1.5 | PASS |
| Packaged Kobe alias preflight | Refuse an unregistered A/B pair | Stage 38 `--check-only` returned nonzero at the registry and created no output | PASS |
| Source citation and generated maps | Current source and guide references | Reference tag ratchet and both literature map checks passed | PASS |
| Optional DUDBC PDF cross-reference audit | Classify all printed cross-references | Both previous baseline and candidate flagged the §9.2.5 reference to §4.1.2 | EXISTING FAILURE, pending separate audit |
| Headless suite on `a547d058` | Run all tests discovered by pytest | 3,147 passed, 7 skipped and 1,889 subtests. `c9adc174` baseline 3,139 passed, 7 skipped and 1,883 subtests | PASS |
| Exact-head repository checks | GitHub reports actual outcomes | See the pull request and its checks | Recorded with PR |
| Windows ETABS v23 and registered full-building NLTHA | Complete paired histories, same-source model/mass/load/equivalence evidence | Current EDB, workbook, export identity, registered private A/B waveforms and session unavailable | BLOCKED |

The Linux suite initially hit two archived-workbook tests because the Cloud sandbox adds a read-only `/tmp/.git` placeholder. Running the test fixtures in per-invocation shared memory restored the intended no-Git fixtures. The separately executed official-PDF cross-reference audit remained a failure on both versions. The official PDF was used locally for the cited sections and was excluded from commits.

## G. Documentation, integration and pending work

The canonical program guide and existing source guides now describe the registered snapshot, paired completion and preflight boundaries. The program guide's R03 entry is aligned with the central DOI register. The cumulative review ledger links this record. The active launcher, native solver settings, support topology, load purposes and historical evidence are preserved. The initial implementation received an independent read-only code review. Follow-up checks addressed the reported trial-endpoint, applied-byte and early fingerprint-validation findings.

The archived V156 packaged Kobe waveforms failed the current registered A/B SHA gate. Existing December 2 container diagnostics used a reconstructed source and short trials, including two accepted X-only nonlinear-wall increments. They leave the historical 0.005 s X-only wall failure unresolved. The latest EDB, workbook and exact M0–M6 variant identities were unavailable. [Existing native run evidence](../../docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md)

## H. GitHub integration

The GitHub candidate targets `main`. Integration remains pending source-matched native evidence and engineering acceptance. See the [authoritative acceptance gates](../../docs/00_THESIS_ACCEPTANCE_GATES.md).

## I. Exact continuation

1. In Windows `D:\condaenvs\etabs_env312`, capture exact Git, model export, EDB/workbook SHA, case, source reinforcement and original SeismoMatch session identity. Use the registered A/B waveforms. Keep source files local. [Windows native run sheet](../../docs/validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md)
2. Run Stage 38 with `--check-only`, then a fresh `--trial-duration-s 1` output directory. If the wall fails, use fresh ZERO/X/Y/XY/YX probes and retain first rejected interval, accepted clock and exact native element mapping. Use `--first-step-focus-tags` with the live mapping. [Stage 38 guide](../../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md)
3. Run the full case with `--trial-duration-s 0` in another fresh output folder. Require both saved history gates and exact A/B/model SHA. Retain original and refined-step response outputs and the damping, modal, support, material, gravity and energy ledgers. Review native convergence and same-source ETABS comparison before extending to the 224 planned orientations. [V&V register](../../docs/validation/20261202_NLTHA_VV_REGISTER.md)
4. Reconcile the independent §9.2.5 to §4.1.2 cross-reference finding against the official text and the separate NBC review register. Resolve any reported CI failure on the exact PR head before production integration.

## J. Final acceptance assessment

| Dimension | Assessment |
| --- | --- |
| Stage 38 code | CORRECTED. Targeted software behavior and the native oscillator were verified. |
| Numerical accuracy | SOFTWARE VERIFIED for the saved-output checks and the linear component benchmark. Full-building numerical convergence remains open. |
| Engineering and literature | Applicable NBC/OpenSees clauses and selected PEER appendix checked. Material calibration, modal matching, gravity/P-Delta initialization, six-DOF force transfer, device behavior and code acceptance remain open. |
| Performance | SOFTWARE VERIFIED for the saved-history scan. Native building performance unmeasured. |
| Documentation | Program and source guides updated. Downstream file-by-file review remains partial. |
| Production readiness | BLOCKED for source-matched native and engineering acceptance. |

## Subsequent 2026-12-04 integration and matrix handoff review

Editor OpenAI ChatGPT (GPT-6.2). Reconciled Stage 38's previous exact head `52539139540bbae16a62e6580184e991a20ead46` (9/9 CI, 3157 passed, 7 skipped, 1899 subtests, [log](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47269709750)) with new main `d62ad136316520b61f306420337d3ac9b6a66e4a` (PR #416, combined Stage 34/35 headless 3156 passed, 7 skipped, 1909 subtests, [log](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47276357669)). The sole shared file is the generated NLTHA literature-use map; preserve Stage 35's new row and existing Stage 36 entry while retaining Stage 38 rows.

Reviewed complete current Stage 36 run-matrix owner and its tests, Stage 38 `make_research_nltha_config`, `preflight_existing_model`, `run_existing_model_nltha` and `main` functions and existing CLI regression patterns. The generated Stage 36 plan did not contain direct runner-required support/material fields. The new single-plan adapter delegates to the canonical direct research config, rejects schema and fixed-setting conflicts, retains unapproved source evidence and named endpoint policies, and fingerprints the bytes consumed. Tests generate the actual 112 configs from temporary synthetic source fixtures, verify the selected plan maps correctly, and exercise the real CLI dispatch with a mocked runner (not native execution). No change in numerical method, solver tolerance, source-motion scale, physical support, gravity or mass assumptions. No full native case or site approval. New exact-head CI and private native acceptance still required; this branch remains unmerged.

### Final handoff review follow-up

Expanded the synthetic mapping test from the selected Kobe plan to every one of the 112 actual generated configurations, including 112 distinct output directories, invariant defaults and exact configuration SHA. Added checks for explicit reviewed Gorkha/Loma metadata without implying approval. Corrected the Windows run sheet's obsolete positional direct-run commands and Stage 35 report destination; check-only does not build a native solver domain. Linked the Stage 36 guide to the single-case adapter on this branch. Fresh exact-head CI is required again. This is a software handoff check only, not 224 executed native histories.

### Compatibility with the Stage 36 publication and Stages 30–38 follow-up

The Stage 36 exact-writer handoff accepted all 112 generated synthetic plans with the existing Stage 38 matrix adapter. A duplicate-key test now strips trailing whitespace before inserting the repeated declaration, so it exercises duplicate-key rejection with the shared writer. Reconcile the generated literature map and retain both the exact source snapshot check and the shared PEER reader's explicit acceleration units check. On source-integrated `7a866084d763526e97833dcb2e22831916222593`, 109 focused tests and 390 subtests passed across the adapter, duration, source binding, navigation, waveform reader, matrix, preflight and plotting. OpenSees 3.8.0 again completed the 500 accepted oscillator increments, with a maximum displacement error of (1.18\times10^{-16}) m against the discrete Newmark reference. The current model, workbook, registered sources and paired full-building result are still required.
