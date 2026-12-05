# parameter_studies.py — source documentation

**Python source:** [components/validation/parameter_studies.py](../../../../components/validation/parameter_studies.py)
**Git baseline content SHA:** 66e4fb5ea58d24f291db7715f60bfa7c645489d5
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

## 2026-11-29 — loading protocol validity

Stage 03 material studies now reject empty CSV histories, empty target lists and nonfinite generated or CSV samples before native execution. Valid ordered CSV histories and cyclic ramp generation remain unchanged. No constitutive parameter or solver tolerance changed. Isolated local unittest replay of the exact protocol and ramp functions: 8 invalid cases failed to reject before the correction; 3 test methods passed after, covering 8 invalid inputs and 2 valid-history assertions. Compilation passed on the extracted functions and tests. Full-module and repository CI pending. This does not validate measured CSV coverage, native response finiteness, physical material calibration, or full-building analysis.

## 2026-11-29 — response integrity before publication

The shared material study now rejects empty measured histories before native execution, and rejects empty, incomplete (one response per requested sample for non-FVD studies), or nonfinite native numeric rows before metrics/export. FVD uses its separate built-in displacement-time protocol; its row count is not compared with generic coupon targets. Both optimizer residual evaluation and final response use the same checked native wrapper. Local Python boundary replay used the retrieved run prefix through the publication call, a real temporary measured CSV, and controlled check/protocol/native/write stand-ins: six failures before, three test methods passed after (six invalid subcases and one valid publication assertion). Full production module tests submitted to CI. No native solver results, constitutive values, engineering acceptance, or physical model configuration changed. FVD duration verification and independent native validation remain open.

### CI follow-up

PR #258's first head passed 2,375 pytest tests and 972 subtests but failed the reference-tag ratchet (`tests/verify_ref_tags.py`). The new public `checked_native` helper now cites this document in its docstring, as required by `docs/REF_TAG_CONVENTION.md`. The failed check and baseline remain unchanged; rerun required before integration.

## 2026-11-29 — prescribed FVD time grid

The existing numerical FVD driver prescribes 4 s per amplitude (12 s for the three-amplitude case, 4 s for the analytic reference), but previously rounded duration/dt only after native setup. A non-dividing step could shorten or extend the intended history; an infinite interval could generate no increments. Require a finite positive non-boolean interval, finite ratio, at least one increment, and count*dt matching the existing prescribed endpoint within 1e-9 s. Share the private grid validator with the material-card check, so the existing GUI reports invalid input before child launch. The native model, amplitudes, frequency, integration method, tolerances, and defaults are unchanged. Actual isolated Python replay of the complete retrieved damper_history function with a sentinel at native wipe: eight invalid inputs reached native setup before, all eight rejected before setup after; all three valid benchmark inputs continued to the sentinel. Separate replay of the exact FVD card check branch: five invalid inputs accepted before, all eight invalid rejected after; both valid nonlinear card inputs retained. Existing grid counts 2400 (.005 s), 6000 (.002 s), and 4000 (.001 s analytic) verified. No native response or actual elapsed clock tested; very large finite grids and memory policy remain separate. Production regression pending CI. This is the prescribed numerical component example, not the thesis damper calibration or full-building NLTHA.

## 2026-11-29 — FVD response-grid completion boundary

The prescribed grid input check alone does not verify recorded outputs. The previous checked_native() accepted any nonempty finite FVD response regardless of sample count, clock or step identity. Share a private response-grid validator between damper_history (both nonlinear 12 s and analytic 4 s cases) and the FVD material-study publication boundary (12 s). Require the initial sample plus every prescribed increment, exact integer ordered step IDs, finite numeric clocks matching i*dt within min(1e-9 s, dt/4), preventing neighboring sample ambiguity. The existing generic material finite-response gate remains unchanged. Local Python replay of the exact pinned checked_native and _damper_time_grid excerpts with a controlled native return: 7 malformed cases failed to reject before, 7 rejected after, two valid response assertions retained; both excerpts compiled. Existing FVD positive test now uses the actual prescribed 2401-row grid rather than an incomplete two-row fixture. Full-module tests submitted to CI; direct native driver call site reviewed, no native response, actual solver convergence or rendered GUI claimed. No change to material, duration, solver tolerances or constitutive model. Historical copies remain untouched.


## 2026-12-05 — material setup input, fit and publication integrity

Scope: Module 06 component parameter studies, not the production building material assignment. Validate actual numeric JSON values (not booleans/strings) and positive integral samples per leg. Stream CSV parsing instead of retaining raw row dictionaries; require ordered integer native sample IDs and a consistent finite numeric response schema with step/x/y. Existing FVD grid validation remains mandatory. The uniaxial/idealized BRB optimizer now evaluates only the training prefix, while the final response still evaluates the full ordered history; this follows the causal sequential coupon driver, not a new constitutive law. Unsuccessful optimizer results raise instead of publishing successful study output. The caller's card is copied; fitted fields are explicitly labelled same-specimen training with original values and provenance retained in optimizer metadata. This does not establish independent validation or project transfer. XLSX response writing is streamed with write-only openpyxl and uses the actual y-column for the stress conversion formula; sheet names, ordered values and MPa-to-kN/m² factor remain unchanged. SciPy optimizer is imported only when fitting. JSON rejects nonfinite reports; partial output can remain after disk failures. No numerical source values, native material command defaults or solver tolerances changed. Tests: existing material loading and response integrity suites, synthetic native boundary and XLSX readback; actual solver and performance measurements pending.


### 2026-12-05 — CI follow-up and native prefix check

Candidate `9b9817b85bf3030d303ff75aa711ff530ff4b22c` passed four of five workflows; headless run 47465118066 reported 3295 passed, 10 skipped, 2333 subtests passed and three failing FVD subtests (2, 5, 6). Each malformed grid was rejected by the new common schema/order check, but the error lost the established "Native FVD response" classification. Restore the model-specific diagnostic prefix without weakening the common validation or existing prescribed-grid check. The original failing test remains unchanged. Add native exact training-prefix comparison for the six automatic fitting models (Concrete01/02/CM, Steel02/MPF, idealized BRB) using the existing illustrative cards. Fresh CI is required; native coupon equivalence is not actual project calibration or full-building acceptance.


## 2026-12-05 — shared effective wall material values

Module 07 command export and Module 06 wall coupon execution use the same effective_wall_materials resolver. This preserves the existing top-level strength/modulus overrides and default fallbacks while checking effective nested concrete/steel and finite FSAM inputs. Original card values remain intact. Fitted metadata records the actual fitted value alongside existing original-provenance history. Native command text is computed once per study workbook/trace. No constitutive numerical parameters or equations changed; native project validation remains separate.


## 2026-12-05 — PEER printed SteelMPF curvature conversion

The recognized PEER web specimen card's original 18.5 coefficient is an absolute curvature degradation coefficient, not the current native normalized cR1. Resolve 18.5/20=0.925 in the existing study-card owner, before native execution, fit starting values and command export. Preserve source-native values, effective conversion provenance and caller immutability. Other edited cR1>1 cards require explicit review. Building material assignments and diagnostic modes are unchanged. See [catalog verification](material_catalog.py.md).
