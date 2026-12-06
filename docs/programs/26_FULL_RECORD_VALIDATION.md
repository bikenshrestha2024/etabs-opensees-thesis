# Stage 05 — full earthquake history evidence gate

Every exploratory case now writes Accepted_History_Completion_Gate.json after the transient. It checks all accepted time samples and numeric response channels for finite values, strictly increasing time, zero start and exact requested finish. The case remains EXPLORATORY even after a complete earthquake. Failure to reach the requested time raises a ValueError and cannot be presented as a completed run.

For Kobe and each other PEER pair, run full XY and YX with source units and scaling audited; repeat with a halved integration step using identical model/motion input hashes. The compare_time_step_results helper provides relative differences but does not assume an acceptance tolerance. Keep every failed/cancelled run and its source hash. The native wall X-only first-step failure remains unresolved.

NBC105:2025 clause 9.3.2.1 requires at least three orthogonal motion pairs for torsionally sensitive 3D assessment. No code pass is inferred from a full-duration integration alone.

## 2026-12-06 — consistent time-step comparison evidence

When a coarse or fine report explicitly supplies `full_record_completed`, `time_monotonic`, or `accepted_channels_finite`, each must be Boolean true. Contradictory or malformed flags cannot be hidden by the status string. Legacy reports without these optional fields remain readable under the existing duration and identity checks; this does not independently verify raw histories. Reject a nonfinite derived relative difference even when both input demands are finite. Keep the exact existing equation `abs(b-a)/max(abs(b),1e-12)`, units, tolerances, zero-response policy and physical acceptance separation. Regression: `tests/verify_full_record_gate.py`. Actual local CPython 3.13.5 replay of the manually transcribed complete executable comparison body: four test methods, 46 expected subtest failures before correction (42 flag cases, four overflow metrics), all methods and subtests pass afterward; 500 seeded valid report pairs produce byte-identical JSON serialization. This is not a production import, a native solver test or a speed benchmark. Fresh CI required.
