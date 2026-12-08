# visual_materials.py — source documentation

**Python source:** [components/validation/visual_materials.py](../../../../components/validation/visual_materials.py)
**Git baseline content SHA:** 11b53e3654c7a62c9f333b4532a4d9b15dc30dbb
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

## Current diagnostic output contract

`create_validation_run` allocates a `SOURCE_ONLY` software diagnostics case and records the script SHA-256. `run_validation_case` reserves the empty `02_RESULTS` directory before updating the case status. The final V149 report is published atomically after its legacy JSON log companion. The per-case results and wall worker outcomes drive the numerical status. `run(out, wall=False)` remains the direct entry point for an explicit fresh output folder. [Module 10 guide](../../../programs/06_MATERIAL_DEVICE_VALIDATION.md)

## 2026-11-29 — prescribed FVD time grid

The existing numerical FVD driver prescribes 4 s per amplitude (12 s for the three-amplitude case, 4 s for the analytic reference), but previously rounded duration/dt only after native setup. A non-dividing step could shorten or extend the intended history; an infinite interval could generate no increments. Require a finite positive non-boolean interval, finite ratio, at least one increment, and count*dt matching the existing prescribed endpoint within 1e-9 s. Share the private grid validator with the material-card check, so the existing GUI reports invalid input before child launch. The native model, amplitudes, frequency, integration method, tolerances, and defaults are unchanged. Actual isolated Python replay of the complete retrieved damper_history function with a sentinel at native wipe: eight invalid inputs reached native setup before, all eight rejected before setup after; all three valid benchmark inputs continued to the sentinel. Separate replay of the exact FVD card check branch: five invalid inputs accepted before, all eight invalid rejected after; both valid nonlinear card inputs retained. Existing grid counts 2400 (.005 s), 6000 (.002 s), and 4000 (.001 s analytic) verified. No native response or actual elapsed clock tested; very large finite grids and memory policy remain separate. Production regression pending CI. This is the prescribed numerical component example, not the thesis damper calibration or full-building NLTHA.

## 2026-11-29 — FVD response-grid completion boundary

The prescribed grid input check alone does not verify recorded outputs. The previous checked_native() accepted any nonempty finite FVD response regardless of sample count, clock or step identity. Share a private response-grid validator between damper_history (both nonlinear 12 s and analytic 4 s cases) and the FVD material-study publication boundary (12 s). Require the initial sample plus every prescribed increment, exact integer ordered step IDs, finite numeric clocks matching i*dt within min(1e-9 s, dt/4), preventing neighboring sample ambiguity. The existing generic material finite-response gate remains unchanged. Local Python replay of the exact pinned checked_native and _damper_time_grid excerpts with a controlled native return: 7 malformed cases failed to reject before, 7 rejected after, two valid response assertions retained; both excerpts compiled. Existing FVD positive test now uses the actual prescribed 2401-row grid rather than an incomplete two-row fixture. Full-module tests submitted to CI; direct native driver call site reviewed, no native response, actual solver convergence or rendered GUI claimed. No change to material, duration, solver tolerances or constitutive model. Historical copies remain untouched.

## 2026-11-29 — coupon and FVD native-driver response/cleanup boundary

The standalone Concrete01/Steel02/BRB coupon examples and grade-card path bypass the material-study publication guard; the shared uniaxial function previously accepted empty/nonfinite protocols and returned nonfinite stress/tangent values. Both uniaxial and damper_history also skipped their final domain wipe when native setup or response acquisition raised. Normalize finite strain samples before native setup, fail immediately on nonfinite coupon or FVD samples, and ensure a final wipe after the initial wipe succeeds via try/finally. Existing solver commands, parameters, protocol order and FVD grid remain unchanged. These functions own isolated diagnostic domains, not the caller's building model. Actual local Python execution of exact retrieved driver functions with controlled native API objects: coupon 7 failing subcases before, FVD 6 failing subcases before, both valid examples passed. After correction all seven test methods passed (0.009 s), both baseline and corrected functions/tests compiled. Production full-module regression submitted to CI. No actual native solver or physical response was evaluated (openseespy absent locally). Initial wipe failures, cleanup wipe failures, BRB corotTruss and wall native-domain ownership remain separate; exceptions during cleanup can replace the earlier exception. No rendered GUI or independent review performed.

## 2026-11-29 — BRB truss native-driver boundary

The illustrative BRB branch of steel() used an isolated corotTruss domain but did not clean it on setup, analysis or response exceptions. A NaN displacement could bypass the displacement increment and an infinite force could reach the published CSV. Require finite displacement before and after an increment and finite recovered force before collecting the sample, and wipe the isolated domain in finally after successful initial wipe. No change to the native model, material parameters, loading protocol, algorithm, tolerances or output schema. Local isolated Python replay of the copied pinned steel() function with controlled API substitutes: four test methods, six failing subcases before, zero after (0.007 s); compilation passed. Full-module regression, independent review, native BRB and full-building verification are not established by this replay. Initial/final wipe exceptions remain separate.
