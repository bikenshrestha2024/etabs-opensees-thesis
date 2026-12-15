# energy_balance.py — implementation guide

**Source:** [components/nonlinear_time_history/energy_balance.py](../../../../components/nonlinear_time_history/energy_balance.py)
**Workstream:** 06 Recorders. Added on branch `improve/damping-energy-viz` (2026-11-07).

## What it does

`EnergyBalanceRecorder` integrates the relative-motion energy equation over each accepted step (trapezoidal rule): input energy `-Σ m v a_g`, kinetic energy, Rayleigh energy (`aM Σ m v²` plus element `rayleighForces · v`), structural strain + hysteretic energy (`eleForce · Δu`, structural elements), device energy (excluded elements) and the work of constant gravity `P_g · (u − u0)`. `P_g` is recovered from element resisting forces at the converged gravity state. Outputs `Energy_Balance.csv` and `Energy_Balance.json` with PASS/FAIL against `energy_balance_tolerance` (default 0.05 of the peak input energy).

Enabled in `building_exploratory.py` by `energy_balance: true`. It is opt-in because it loops over every element in Python at every accepted substep. Recoverable strain energy is not separated from dissipated hysteretic energy.

## References

Uang & Bertero (1990) Earthquake Eng. Struct. Dyn. 19(1):77-90; Christopoulos & Filiatrault (2006), IUSS Press. Tag convention: [REF_TAG_CONVENTION.md](../../../../docs/REF_TAG_CONVENTION.md).

## Verification

Test: `tests/verify_damping_regions.py`. Passing tests establish solver behaviour on small test models or synthetic data. They do **not** establish convergence, calibration or NBC acceptance of the thesis building.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../../docs/00_THESIS_ACCEPTANCE_GATES.md)

## Accepted-history running peak (2026-12-01)

The production building recorder owns its append-only history. It now selects the explicit `append_only_history=True` mode; historical maximum input-energy magnitude is retained as a single scalar rather than rescanning prior rows on each committed step. Peak calculation changes from O(N²) total to O(N) total; signed work, integration order, normalization, final independent full-history check, output schema and tolerances are unchanged. Default construction retains the original scan for callers that edit rows. Do not mutate the history while append-only recording is active. No solver or recording-frequency changes.

Executed benchmark of manually transcribed original and revised _append bodies with a constant gravity-work stub, 10,000 synthetic input samples, CPython 3.13.5, three alternating repetitions: medians 4.041566 s and 0.014900 s, identical complete row dictionaries each time. This isolates history processing, not native solver runtime; the first revised repetition was an outlier and all timings are retained. NaN/Inf normalization was separately compared. No peak-memory measurement. See agent-edit JSON and headless regression. Native full-model timing remains required.

At each accepted state the recorder reads the applied ground acceleration
once per active axis and the displacement vector once per participating
node. Repeated element ends reuse that state's vector. Energy and gravity
work use the same committed nodal and element states.
