# Full-record Export 5 ULS Kobe pilot

[Source](../../../../components/nonlinear_time_history/taylor_uls_pilot.py)

```powershell
python -m components.nonlinear_time_history.taylor_uls_pilot "<export>" "<sized.xlsx>" "<working folder>" --workers 4 --publish
```

The four independent analyses use the source-registered Kobe A/B components
in XY and YX at the native 0.01 s sample interval. The recorder includes
0.00 s after freezing gravity and the final 40.94 s sample. The two models
share the 32 physical ground restraints, the connected wall mesh, distributed
seismic mass and NBC Table 5-1 gravity loads. The device variant substitutes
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
leave the other cases running.

From the GUI or either linked Studio edition, **Pause** asks the workers to
flush their output at the next accepted record boundary and retain the live
solver state. **Resume live** removes the request and continues those processes.
For CLI control, create or remove an empty `PAUSE` file in the working folder
or an individual case folder. If a process has exited, run the same command
against the same folder. Verified completed cases are reused. An interrupted
case replays in a fresh domain from gravity, preserving its old attempt.
Exact restoration after process loss would require a verified native checkpoint
for every element, material, integrator and excitation class in this model.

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
