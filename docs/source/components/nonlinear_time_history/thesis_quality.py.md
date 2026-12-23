# thesis_quality.py — source documentation

**Python source:** [components/nonlinear_time_history/thesis_quality.py](../../../../components/nonlinear_time_history/thesis_quality.py)
**Git baseline content SHA:** 4fff03b83f6db8aa4fdfeec8c88fcd54f77c7ada
**Subsystem:** Nonlinear transient model and research constitutive laws
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the nonlinear_time_history implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions

`validate_convergence_settings` supplies the OpenSees `NormDispIncr` policy to the reviewed and exploratory NLTHA runners. The default is `1e-6` with 40 iterations per attempt. Select `1e-7` for a strict run. Research runs may also use `1e-5`, which the nonlinear RC building runs do ([comparison](../../../validation/20261223_NLTHA_SPEED/README.md)). `THESIS_NLTHA` refuses it. Reviewed execution rejects a separate final fallback. A legacy exploratory fallback already covered by the selected tolerance is omitted. The tolerance controls the solution-increment norm. See the [OpenSees convergence-test reference](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html).
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

A completed isolation probe needs the generated manifest, its own accepted case summary and the runner's ordered waveform SHA-256 values in `NLTHA_Input_Quality.json`. Review checks the model digest, XY orientation, state, excitation, damping flags and requested end time before counting the result as a comparable short probe.

## Research and standards
Relevant register IDs: R01 R02 R03 R04 R05 R06. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


Saved wall controls must carry a truncated interval and match the manifest's model SHA, record hashes, state and excitation. Input and dependency failures block the control before a native step.

## 2026-12-03 — canonical file fingerprinting

Paired motion and isolation-probe inputs use the canonical bounded-memory SHA-256 helper at the original guard points. Waveform checks, sample counts, acceleration units, dt comparison, collision handling, duration and convergence policy remain unchanged. Hashing never caches path contents; SHA-256 remains the digest of exact bytes. No new timing measurement is claimed. Fresh CI and native execution remain required. See `engineering/agent_edits/2026-12-03/modal-model-history-provenance.json`.


## 2026-12-05 — Module 26 probe output isolation

Before creating a new probe configuration or manifest, reject any existing ZERO, X, Y or XY result path (including a directory without a manifest), and any existing or dangling symbolic link occupying the planned configuration, manifest or result paths. Use exclusive creation for the four configuration files and evidence manifest. This preserves earlier probe evidence and prevents a new manifest from being associated with stale result directories at generation time. A fresh destination or a pre-created parent without reserved names remains valid. This is not a transactional multi-file publication or protection against changes made later during native execution. Model and waveform hashes, source state, diagnostic duration, damping flags, material settings and evidence classification are unchanged. Tests: `tests/verify_thesis_nltha_quality.py`.

## 2026-12-05 — reconcile reported-duration classifier (PR #408)

`classify_case_result` rejects boolean, nonfinite, negative or oversized clock allowances; it permits 0 to 1e-6 s, strictly below a valid record duration. Boolean or nonpositive elapsed/record times cannot qualify. The absolute time difference is checked directly. This repository clock-roundoff screen is not an NBC acceptance tolerance, a change to integration step, or a native convergence criterion. A reported full duration and exploratory completion status only establish eligibility for further independent review. The Module 26 probe output collision guards are unchanged. Regression: `tests/verify_thesis_nltha_quality.py`. Local transcribed logic replay: four test methods, 11 failing subcases and two error subcases on baseline; four methods passed on candidate. Full repository CI and native verification remain pending at creation.

## 2026-12-05 — short-probe clock evidence integrity

Saved probe review rejects Boolean elapsed, record-end and requested-duration fields, nonpositive or nonfinite requested duration and numeric conversion overflow. Numeric strings remain compatible. The existing 1e-8 s clock comparison, strict truncated-duration test, model/record fingerprints and diagnostic damping requirements are unchanged. Invalid clock evidence remains `INCOMPLETE`, never `PROBE_PASSED`. No solver setting or native acceptance gate changes. Regression: `tests/verify_v169_wall_triage_evidence.py`.
