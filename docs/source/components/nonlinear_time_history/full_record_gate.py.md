# full_record_gate.py — implementation guide

**Source:** [components/nonlinear_time_history/full_record_gate.py](../../../../components/nonlinear_time_history/full_record_gate.py)
**Source blob SHA:** 32594f1c60b01be293008172ab63ad7e2d6800d2
**Workstream:** 05 full record evidence.

## Input contract and failure gate

Use the module's exact function docstrings and the corresponding stage guide under docs/programs. All data are kN-m-s model units unless source quantities explicitly say mm, MPa or g. Nonfinite, missing, mismatched or unapproved inputs must block the relevant analysis rather than be interpreted as zero.

## Provenance and cited method

NBC 105:2025 is governing seismic basis (DUDBC). Wall model formulation: Kolozvari et al. (2023), https://doi.org/10.1016/j.engstruct.2023.116700. Research device context: Korkmaz & Kircil (2026), https://doi.org/10.3390/buildings16040711. Only cite the relevant physical domain: these papers do not validate this specific building.

## Verification

Unit test: tests/verify_full_record_gate.py. This is a solver-free input/response behavior check. A successful test cannot establish true nonlinear wall convergence, experimental calibration, structural performance or device approval. Native OpenSeesPy and source ETABS comparisons must still be run.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## 2026-12-02 · Validate streamed histories

`verify_accepted_history` accepts a one-shot iterable of ordered rows. It validates the channel schema and every value, computes adjacent time increments once in seconds, and retains their exact extrema. Deferred clock diagnostics preserve precedence for invalid row data. The existing sequence callers, reports, time tolerance and acceptance meanings still apply. Historical draft #373 benchmark evidence: `engineering/agent_edits/2026-12-03/streamed-history-isolation.json`. Fresh CI and timing pending.


## Accepted-state falsifiability improvement (2026-11-04)

`verify_numeric_accepted_row` now raises on nonfinite/missing or textual response channels **before** either NLTHA runner writes an accepted row to CSV. `verify_accepted_history` rejects inconsistent channel schemas across time samples. A solver's successful return code does not certify finite responses. `compare_time_step_results` requires genuine 64-character input fingerprints and accepted-step evidence before comparing response metrics; full-duration source hashes and smaller fine time steps are necessary but not experimental validation.

[Error register](../../../review/02_SOFTWARE_ERROR_REMEDIATION.md).


## 2026-11-22: positive solver return is not sufficient for clock acceptance

`verify_committed_transient_increment(start_time_s, end_time_s, requested_dt_s)` is a **pure, solver-free** time-increment contract, called by the existing shared nonlinear transient recovery after `ops.analyze(1, dt)==0` and before any accepted recorder callback. All inputs are seconds, finite and `dt > 0`. It requires strictly increasing native time and a matching increment with tight bounded roundoff tolerance. A false `rc=0`, stagnant clock, overshoot, NaN/Inf or wrong requested substep fails the analysis without fabricating a completed history. Returned `CLOCK_MATCHED_NOT_PHYSICS_VALIDATED` is a bookkeeping observation only, not an RC wall convergence result.

Both production `runner_and_gui.py` and exploratory `building_exploratory.py` invoke this same step contract through the shared `_advance_nonlinear_interval`. First accepted and minimum `dt` diagnostics are updated only after the application callback succeeds. A rejected step that advances the native clock aborts instead of reusing a potentially corrupted trial state; the failure-snapshot path is unchanged. Regression: `tests/test_nltha_step_clock_contract_20261122.py`. Relevant methodological contrast: the external Niraj Yadav RC assessment repository uses a similar Newton fallback workflow but hardcoded retry intervals are not carried into the thesis.

## 2026-11-29 — timestep comparison duration identity

`compare_time_step_results` now requires positive finite numerical source, requested and achieved durations in both coarse and fine reports. The three fields must agree within the existing 1e-7 s history tolerance, and the source duration must agree between reports. Legacy summaries without this evidence must recover the actual completion-gate data before comparison. This does not change transient solver tolerance, physical time-step selection, materials, or NBC interpretation. Source hash claims still require independent native provenance verification.


## 2026-12-01 — exact built-in-float validation shortcut

The shared accepted-row validator is invoked before recorder publication by LTHA, NLTHA and exploratory nonlinear runners, and again by history verification and saved nonlinear performance processing. Built-in float values now pass directly to the original `math.isfinite` check instead of repeating `float(value)` and the boolean/None check. Only `type(value) is float` takes that path. All other types use the unchanged original coercion, boolean/None exclusion, exception chain and error reporting. Every channel is checked in the original order, all accepted rows remain present, and the original row object and values (including signed zero) are retained. No clock, convergence, time-step, schema, output or physical acceptance gate has been removed or weakened. String CSV inputs retain the original path. No native source model or waveform data changed.

Actual local Linux CPython 3.13.5 benchmark of the manually copied original executable validator and the same exact-type shortcut: 10,000 synthetic rows, each with time_s=(i+1)*.005 and 150 channels c0..c149 with value=(i-j)*.000123456789, i=0..9999. All 1,510,000 values are built-in floats. Fixture creation outside timing; warmup by exact identity comparison; nine alternating repetitions including a list of returned rows; every returned row identity checked against the input on each trial. Median original 111.947884 ms; new 77.443080 ms (1.44555x). Compact JSON input SHA-256 f52cee6552cb118c556d28fcbb8db35ecb8e281ed6d3fa1cac49302d267d315d. 25 additional fixtures yielded identical acceptance/exception type, message and chained cause, including nonfinite values, booleans, None, strings, very large integers, float subclass, custom coercion and malformed row containers. Raw timing samples in agent-edit record. Peak memory and native solver time not measured; Python 3.12 Windows performance is pending. This is row validation only, not the entire LTHA/NLTHA runtime.

Two other candidates were deliberately not adopted: skipping marker-removal regex scans on fresh saved HTML improved a 13 MB synthetic scan from 16.86 to 13.77 ms but worsened already-refreshed views from 21.58 to 34.28 ms; replacing per-row channel sets with dict key views gave only a 1.1% full-gate median improvement (142.33 to 140.76 ms). Neither is claimed as an implemented improvement.

Regression in tests/verify_full_record_gate.py compares the new production function directly to its former implementation on all 25 fixtures; existing history duration, channel, clock and comparison regressions remain. Normalize all four remaining legacy public reference-tag exceptions for this module. The historical source review rows are archived verbatim in the new review note; current exact-blob attestations retain their limited scope and require CI confirmation. Native engineering acceptance is NOT_VERIFIED.

## 2026-12-03 — streamed history empty-input compatibility

The one-pass accepted-history verifier retains its bounded state (first/last time, step extrema, monotonic flag, channel schema) and restores the original falsey-input rejection before constructing an iterator. Empty sequences, mappings and falsey scalar inputs raise `ValueError("No accepted response samples")`, as in the pre-streaming implementation; empty iterators continue to receive that same rejection. No accepted response, duration, finite-channel, monotonic-clock, tolerance or engineering status calculation changes. Differential regressions compare 100 deterministic histories through list and iterator paths, including exact interval extrema and acceptance flags, and check empty-input error precedence. No new speedup or native solver acceptance is claimed. The normal recorder input is a list or ordinary iterator; side-effecting truth-value/iteration protocols are not an engineering data contract. Evidence: `engineering/agent_edits/2026-12-03/streamed-history-empty-input-contract.json`.

## 2026-12-06 — consistent time-step comparison evidence

When a coarse or fine report explicitly supplies `full_record_completed`, `time_monotonic`, or `accepted_channels_finite`, each must be Boolean true. Contradictory or malformed flags cannot be hidden by the status string. Legacy reports without these optional fields remain readable under the existing duration and identity checks; this does not independently verify raw histories. Reject a nonfinite derived relative difference even when both input demands are finite. Keep the exact existing equation `abs(b-a)/max(abs(b),1e-12)`, units, tolerances, zero-response policy and physical acceptance separation. Regression: `tests/verify_full_record_gate.py`. Actual local CPython 3.13.5 replay of the manually transcribed complete executable comparison body: four test methods, 46 expected subtest failures before correction (42 flag cases, four overflow metrics), all methods and subtests pass afterward; 500 seeded valid report pairs produce byte-identical JSON serialization. This is not a production import, a native solver test or a speed benchmark. Fresh CI required.
