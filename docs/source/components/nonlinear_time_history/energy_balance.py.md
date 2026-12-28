# energy_balance.py — implementation guide

**Source:** [components/nonlinear_time_history/energy_balance.py](../../../../components/nonlinear_time_history/energy_balance.py)
**Workstream:** 06 Recorders. Added on branch `improve/damping-energy-viz` (2026-11-07).

## What it does

At each committed state a single velocity vector serves all energy terms. A
node-to-DOF index preserves the mass order even with different node widths.
Massless nodes remain in Rayleigh power. Each new step reads fresh data.
See the [M6 timing and output comparison](../../../validation/20261224_DAMPED_COST.md).

`device_kJ` is the work of every element without Rayleigh damping: dampers, buckling braces, coupling-beam springs and rigid links. The [result book](result_book.py.md) separates them.

`EnergyBalanceRecorder` integrates input energy `-Σ m v a_g`, kinetic energy, Rayleigh work, structural force work, device work and constant gravity work at each accepted step. It integrates Rayleigh force times nodal velocity from `reactions('-rayleigh')`, which includes both mass and stiffness damping. OpenSeesPy 3.8.0 supplies that assembled force for ShellMITC4 and ASDShellQ4 even though their element `rayleighForces` query returns an empty list. Gravity work uses the resisting forces at the converged gravity state and displacement changes from that reference. `Energy_Balance.csv` records each component. `Energy_Balance.json` records the closure outcome against the selected tolerance (default 0.05 of peak absolute input energy) and names the solver output used for Rayleigh work. [OpenSeesPy reactions command](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html) · [OpenSees Rayleigh command](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/damping/rayleigh.html)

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

## Kobe study

The recorder reads each node once per step, holds displacements and element forces in two numpy vectors and adds the work of all elements as one dot product. The result agrees with the earlier element loop to 1e-13 of its value. A change in the number of force values stops the run. Preserve element ordering and double precision when summing work. The memory figures in the study describe only the recorder. See the [study workflow](../../../../tools/kobe_recovery/README.md).

## Work of each member kind, 25 December 2026

With `kinds` the recorder also keeps the work of beams, columns, walls, coupling beams, slabs, braces, dampers and links apart, and the work of each member. It uses the same products as the balance, so closure and totals stay the same. [Member energy](member_energy.py.md) writes the files.

## Damped tower checks

The input audit saves both trapezoidal power and the work obtained by multiplying endpoint-mean acceleration and momentum by the accepted interval. The second quantity is a quadrature sensitivity. It does not change the original energy criterion. Work assigned to devices uses the active tag list and includes recoverable energy. Stiffness-damping exclusions alone do not identify a damper. A change of partition must preserve the total. See Uang and Bertero (1990), https://doi.org/10.1002/eqe.4290190108.

## Support versus section cut

Full nonlinear damped runs write Base_Motion_Audit.csv at the accepted times. The recorder identifies the physical reaction tags separately from all other nodes at base elevation. The latter remain mesh nodes. It captures ordinary reactions before the damping query and the Rayleigh component afterwards. Inertia uses nodal lumped mass times the sum of relative and ground acceleration under [uniform excitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html). Columns are separate observations. Do not add them to the reported base shear. A free-body check must account for the local force convention, ground loads, constraints and gravity baseline. Compare at one time, never by subtracting independent peaks.

Call `base_motion_check(folder)` to compare ordinary reactions and first-storey actions for uniform excitation after constant gravity. The [M6 calculation](../../../validation/20261227_NORTHRIDGE_550/Pilot_QA/Base/FreeBody.csv) demonstrates the sign convention at every accepted time.
