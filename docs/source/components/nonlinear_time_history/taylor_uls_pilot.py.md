# Full-record Export 5 ULS Kobe pilot

[Source](../../../../components/nonlinear_time_history/taylor_uls_pilot.py)

## Source-bound confined-column trial

A coupling research demand JSON can include `frame_detailing_trial`
with a provenance statement, the explicit `LITERATURE_CONSISTENT` column
core law, and trial reinforcement geometry for every RC frame template.
The manifest can use `Concrete04` with the Mander strength and strain
parameters. It retains the assigned unconfined cover law and its initial
tangent. The solver records the layout and derived core inputs in the
attempt's material assignment, and publishes the trial with its own
`CONFINED_COLUMNS` label.

Changing concrete or reinforcement requires a new domain and a new run
from gravity. The accepted-step replay checks the complete demand JSON
and rejects a change to the model or trial detailing.

[Mander, Priestley and Park (1988), pp. 1804–1826](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)) ·
[OpenSees Concrete04](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/uniaxialMaterials/Concrete04.html)

```powershell
python -m components.nonlinear_time_history.taylor_uls_pilot "<export>" "<sized.xlsx>" "<working folder>" --workers 4 --publish
```

The four independent analyses use the source-registered Kobe A/B components
in XY and YX at the native 0.01 s sample interval. The recorder includes
0.00 s after freezing gravity and the final 40.94 s sample. The two models
share the 32 physical ground restraints, the connected wall mesh, distributed
seismic mass and NBC Table 5-1 gravity loads. The OpenSees model generator
determines the mesh from the export geometry and mesh settings. The 44
additional points in the ETABS Excel gravity verification are specific to
that comparison and do not prescribe the pilot mesh count. The device variant substitutes
40 source-bound Maxwell links for the selected brace segments. Both variants
use the elastic research host and zero inherent damping from the preceding
native trial. The existing P-Delta transformations use the gravity equilibrium.
Signed initial earthquake cases and full structural hysteresis are separate
engineering verification items.

Each worker keeps its own OpenSees domain and attempt directory. The scheduler
can run up to four cases concurrently with one numerical-library thread per
process. All accepted substeps are recorded. Difficult intervals try the
existing guarded Newton, Krylov-Newton and line-search recovery and bounded
bisection without changing the ground motion or relaxing displacement tolerance.
Failed runs preserve their last accepted samples, log and traceback, and
leave the other cases running. Completion receipts store Maxwell rollback
element tags in sorted order so the solver result, attempt receipt and
live progress entry can all be written as JSON.

From the GUI or either linked Studio edition, **Pause** asks the workers to
flush their output at the next accepted record boundary and retain the live
solver state. **Play / Recover** removes the request and continues those processes.
For CLI control, create or remove an empty `PAUSE` file in the working folder
or an individual case folder. If a process has exited, run the same command
against the same folder to reuse verified completed cases and restart unfinished
cases. Use **Play / Recover** on a standard failed or gracefully interrupted
coupling case to replay its verified prefix in a fresh domain.
Exact restoration after process loss would require a verified native checkpoint
for every element, material, integrator and excitation class in this model.

## Replay a failed coupling-beam pilot

Use `--rc-replay-prefix "<prior pilot folder>"` with the same coupling demand,
sizing workbook, source export, duration and Kobe pair. Select a fresh output
folder. To recover one worker, add `--recover-case FVD40_XY` or
`--recover-case FVD40_YX` and `--replay-attempt Attempt_<id>`. The runner
hashes the accepted response history and archived solver log. It repeats the recorded algorithms
and accepted intervals in a fresh OpenSees domain after gravity. Each replayed
state is checked against the prior roof translations, maximum centreline drift
ratios and three base force resultants. The diagnostic agreement limits are
0.000001 m, 0.0000001 drift ratio and 0.1 kN, respectively. Divergence or a
rejected replay step stops the case. The restart receipt identifies the
reconstructed interval and corresponding source hashes. Each worker saves a
terminal `Attempt_Status.json` with its configuration, outcome and previous
attempt information, along with its own `Worker.log` when launched by the
controller. Historical attempts without separate logs use the archived
case log. The progress table focuses on the current worker, and the
attempt history opens the linked evidence.

For the remainder of the first interrupted nominal interval, the runner
starts at half the previous failed increment. It then uses the ordinary
coupling pilot recovery. The research comparison keeps the original physical
model, integration method, gravity and convergence tolerance. Replaying
response histories does not deserialize the native constitutive state.
The epoch starts at gravity and the replay gate compares selected global
responses. The linked Results aliases include `ACCEPTED_REPLAY`.

A synthetic one-link test reproduces a separate native damper rollback
problem. OpenSees v3.8.0 sets the domain increment to zero and calls
`update()` after a rejected step. A nonzero committed damper velocity
then enters the `ViscousDamper` acceleration calculation with a zero time
denominator. The immediately queried link force can be nonfinite while
the nodal clock, displacement, velocity and acceleration return to their
committed values. The next finite positive-step retry in the synthetic
test reproduced the reference nodal state and damper force. The building
runner still stops if it detects nonfinite trial responses. The coupon
isolates the origin of that rollback symptom. It does not localize the
residual that originally caused a building step to be rejected.

[OpenSees v3.8.0 Domain rollback, lines 2055–2130](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/domain/domain/Domain.cpp#L2055-L2130) ·
[OpenSees v3.8.0 ViscousDamper trial update, lines 142–202](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/uniaxial/ViscousDamper.cpp#L142-L202) ·
[OpenSees Transformation rollback fix #1740](https://github.com/OpenSees/OpenSees/pull/1740)

## Five-second Kobe solver comparison

Add `--five-second` to run the full-domain 40-device XY model with the
registered Kobe record from 0–5 seconds. The comparison includes Newton at
0.01 s and Modified Newton at 0.01, 0.005 and 0.0025 s. All cases use the
same gravity stage, Newmark coefficients, support inventory and displacement
tolerance. Failed Modified Newton increments try Newton at the same step
before the regular fallback and subdivision sequence.

The 0.01 s Modified Newton case also runs to 5.50 s. After the unmodified
5.00 s sample, it ramps both components to zero at 5.01 s and keeps them
zero through the tail. The tail is a numerical free-response check.
Five-second metrics exclude the tail. Inspect the tail histories before
interpreting endpoint displacement as residual drift.

Each completed case can be published immediately with `--publish`, under
`TAYLOR_FIVE_SECOND_DIAGNOSTIC`. The shared Results views open
`Five_Second_Metrics.csv`. The complete matrix also writes
`Five_Second_Comparison.csv` in the working folder.

The published comparison includes peak roof motion, maximum interstorey
drift ratios and the peak simultaneous sum of support reactions. The linked
native run files also contain six reactions per physical support and the
40 FVD force and piston-demand histories. A separate 48-mode screen can
provide full-record drift and device-demand estimates while native workers
continue. Modal screening results have their own result identifiers.

[NBC 105:2025 §9.3](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=67) · [OpenSees convergence algorithms](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm.html) · [Project database restart test](../../../validation/20261211_OPENSEES_DATABASE_RESTART_FEASIBILITY.md)

The [accepted-state recorder guide](pilot_recording.py.md) describes the
ground motion, floor acceleration and twist, base moments, Maxwell work,
link end actions and neighboring member response files published with new
attempts. Select `--energy-balance` to add the full-domain energy check. The
expanded recorder version and energy option are part of attempt identity.
Choose a new working folder for expanded coverage on a previously completed
pilot. Historical Results snapshots remain selectable.

See the [verified Export 5 Kobe results](../../../validation/Export5_Kobe_FVD/README.md) for the full-duration force, travel, energy and building comparisons and the measured solver timing and accuracy.

## Five-second coupling-beam research pilot

`--rc-coupling-demand research.json` runs the registered Kobe XY and YX prefixes on the full-domain research assembly. The input must be a local demand JSON containing the exact model, configuration and EDB hashes, complete native spandrel demand evidence for the registered lintels, and `engineering_acceptance=RESEARCH_ONLY`. Optional `wall_research_overrides` are limited to validated wall parameters. The worker snapshots the checked demand and confirms the resulting shear hinges. Other ordinary frame and brace roles use the existing nonlinear exploratory material cards. The mode retains the physical support audit, nominal 40-FVD mapping, shared recorder outputs, worker locks and live pause/reuse behavior.

This mode stops at 5 s by default. Add `--rc-full-record` with a separate working folder for the full registered record after checking the two prefixes. Each duration and distributed-edge option has its own Results identifier. An optional `top_edge_transfer` entry in the demand file enables the [distributed slab-to-lintel interface](../model/lintel_beam_hinge.py.md#native-end-cuts-and-top-edge-load-transfer). Its provenance and native transfer station map are included in the saved run.

Before writing a new completed coupling receipt, the worker verifies the
finite building, foundation and FVD histories on the same accepted clock.
The hashed `Kobe_History_Synchronization.json` summary opens through shared
Run outputs in the converter and both Studio editions. See the
[recorder guide](pilot_recording.py.md) and
[Export 5 worked example](../../../validation/20261218_EXPORT5_KOBE_NLTHA_WORKFLOW.md).

The coupling model uses a demand-derived shear hinge. Experimental truss calibration, reinforcement and connection qualification, and signed P-Delta initialization are separate engineering checks.

The shared coupling worker used by the converter and both Studio editions rebuilds the Transformation handler and analysis objects after a rejected step with a verified committed clock. The model domain, load patterns, nodal state and committed material history stay in memory. A reduced interval uses a line-search retry at the same convergence tolerance, with up to five subdivisions. The progress record and completed receipt report `retry_analysis_rebuilds`. This applies to fresh coupling-beam workers for both durations. It is the same recovery operation used by the isolated explicit-beam wall-core runner. The March 2026 release predates the April fix. A patched executable can still report 3.8.0, so the worker adds the loaded binary SHA-256 and available backend package version to its run identity. The same build is required when reusing a completed coupling run. [OpenSees #1723](https://github.com/OpenSees/OpenSees/issues/1723) · [OpenSees fix #1740](https://github.com/OpenSees/OpenSees/pull/1740)

A failed coupling attempt can supply its verified accepted prefix. Use a new working folder and `--rc-replay-prefix PRIOR_FOLDER --rc-replay-line-search` to test Newton line search with up to 48 iterations after that prefix. Replay uses each increment's recorded algorithm and its 16- or 48-iteration limit. Both use the same displacement-increment tolerance of `1e-8`. If rollback produces a non-finite trial response, the existing guard preserves evidence and ends that attempt. Progress reports the last time whose response samples were written, including accepted substeps inside a failed interval. The proposed recovery needs both five-second orientations before a full-record run. If the accepted replay ends at a nominal step boundary, the continuation cap applies to the next nonzero interval. [OpenSees Newton Line Search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) · [Trace of domain rollback in OpenSees](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/domain/domain/Domain.cpp#L2055-L2130)

The [D80-1.5 truss specimen replay](../../../validation/20261216_COUPLING_TRUSS_RECORDER_REPLAY.md) documents the independent fiber-recorder and axial-force check used before considering project truss calibration.

The pilot accepts the optional beam core in the same source-bound
coupling research demand file used by the converter and both Studio
editions. Its saved result label identifies confined beams and columns
when that option is present. Changing the beam layout or core changes
the model's physical inputs and requires fresh gravity and transient
analysis. A numerical result from one material layout cannot be resumed
with another layout.
