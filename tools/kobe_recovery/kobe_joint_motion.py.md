# Kobe XY and YX drift tests at openings 462 and 710

This test drives the [M6 storey 13 cut](m6_joint_inertia.py.md) through the paired X and Y deformations of the [M6 layout screen](layout_screen.py.md). The purpose is to test joint equilibrium, sensitivity to integration steps and computational cost under reversing motion. The screen uses an elastic tower with nonlinear dampers. The cut responds nonlinearly to the imposed displacements. Its drift comes from the input, so agreement in drift cannot demonstrate convergence of the shears or predict the response of the full tower.

## Motion and assumptions

The reader verifies the SHA-256 of `Layouts_Study/Runs/M6_Kobe_{XY,YX}/Response.csv` against the local completion receipt, checks the two motion hashes against the [sequence register](sequence_inputs.py.md) and requires all 4,095 stations from 0 to 40.94 s at 10 ms spacing. It checks the requested layout, sensitivity flag and component assignment. The two input columns are `story13_X_deformation_mm` and `story13_Y_deformation_mm`. Convert to metres once. A YX case uses the YX screen directly.

* Start at rest under gravity with the original nodal masses. The lower plane stays fixed. After gravity the upper plane receives uniform UX and UY in the same time step. RZ stays fixed. Vertical translation, RX and RY remain free there. There is no added uniform ground excitation. The screen supplies no torsional motion for this test.
* At source station k, estimate velocity as (u[k+1] − u[k−1]) / (2 Δt) and acceleration as (u[k+1] − 2u[k] + u[k−1]) / Δt². Set both to zero at rest. Read two extra displacement stations beyond the requested prefix for centred differences and interpolation. This limits the prefix to 40.92 s.
* Supply the three channels separately through OpenSeesPy [Path §4.7.7](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html), [Plain ground motion §4.8.3.1](https://openseespydoc.readthedocs.io/en/latest/src/groundMotion.html) and [imposed motion §4.8.3.3](https://openseespydoc.readthedocs.io/en/latest/src/imposedMotion.html) under [multiple support excitation §4.8.3](https://openseespydoc.readthedocs.io/en/latest/src/multiExcitation.html). With the default `smooth=False`, each channel interpolates linearly on the same source grid throughout subdivision. Velocity and acceleration are approximations. They can differ from derivatives of the interpolated displacement and from true absolute floor motions.
* As an interpolation sensitivity, `smooth=True` joins each pair of 10 ms knots by the unique fifth-degree polynomial matching displacement, velocity and acceleration at both ends. In normalized time z = (t − t₀) / Δt, the first three coefficients are u₀, Δt v₀ and Δt² a₀ / 2. Solve the remaining three coefficients by imposing the three right-end values at z = 1. This construction has continuous first and second derivatives. The command samples displacement and its two analytic derivatives at every 10/128 ms tick of the permitted grid and preserves the original three values exactly at each 10 ms knot. OpenSees still linearly interpolates between supplied ticks. Every accepted station coincides with a supplied tick to clock tolerance. Use the same setting for the original solve and replay. The method tests sensitivity to the approximation of boundary motion. It cannot recover unrecorded motion.
* The recorded `drift_pct` is 100 times the magnitude of the horizontal relative displacement divided by 3.8 m. For a signed component use 100 times its displacement in mm divided by 3,800. The cut shears are the negative sums of lower reactions in the corresponding directions.

## Run and replay

For the controlled shear study use [opening_reversal.py](opening_reversal.py), which also records the external shear fraction and integrator and checks the bottom joint at each opening. The example below demonstrates the underlying helper independently. Use a new private process for each solve. Follow the [research solver instructions](wall_runtime.py.md) to set the pinned worker environment, verify the binaries and activate the runtime before importing the test. Use the same worker checkout, material and external shear partition for every refinement and replay of one candidate. Keep their identities with the study receipts. This helper does not select a shear partition.

```python
from pathlib import Path
import os

from tools.kobe_recovery import kobe_joint_motion as k
from tools.kobe_recovery.shear_partition import transfer

one = Path.cwd()  # private One_Metre folder
direct = one / "M6_Edge_Kobe/Load_Path/Step_Trials/Direct"
worker = Path(os.environ["KOBE_WORKER_REPO"])
data = k.i.eq.cube_inputs(k.i.joint.source(direct, worker))
op = k.i.joint.walls.native()
run_dir = one / "KobeCut" / "XY_1"
replay = False  # True in a second, freshly initialized process
with transfer(0.0):  # original shear split
    result = k.run(
        op,
        data,
        one,
        run_dir.with_name("XY_1_replay") if replay else run_dir,
        "XY",
        1,
        through=3.6,
        replay_from=run_dir if replay else None,
    )
```

Use a new directory for each case. Repeat with divisions 2 for a 5 ms start and with YX for the other orientation. The prefix always starts at zero. Longer prefixes such as 5.50 or 7.30 s retain the preceding deformation history. Replay checks the saved history digest, runtime, input identity, solver tolerances, interpolation setting and time grid. The original must have reached the target in balance. Replay assembles the domain afresh and uses only the accepted increments. A single rejected attempt stops replay. Compare the entire `History.csv` digest via `replay_identical`. A repeatable history can still be sensitive to step size.

## Numerical checks and output

The default transient solve uses [Newmark §5.6.2.2](https://openseespydoc.readthedocs.io/en/latest/src/newmark.html) with γ = 0.5 and β = 0.25 and [Krylov–Newton §5.5.5](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) with restart dimension 3. The [dual test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) must pass the 1e−8 increment and 1e−5 mixed residual limits. After a failed −3 attempt, the solver clock must have returned to the previous time before bisection. The iteration budget is 24, rising to 64 at subdivision depth 6. The smallest step is 10/128 ms. More than 600 rejections stops the search. These are diagnostic controls.

At gravity and every accepted state check both imposed components and the clock. The [equilibrium checks](m6_joint_equilibrium.py.md) include all six cut resultants, inertia, member ends and free nodal equations. Force and moment residuals must be below 1e−4 kN and 1e−3 kN m respectively. `Wall_Scan.csv` compares 2,800 wall vectors over 100 panels across the reaction query. `Coupling_Scan.csv` checks 18 elements and 20 nodes at the two openings. Compare signed shears, slip, cut reactions and peak magnitudes at common times across refinements. Inspect reversal timing and local errors even if the cut reactions agree.

`Progress.json` is an optional station update for live monitoring. `Report.json` records completion separately from balance, attempts, rejected increments, elapsed and solve times. Elapsed time includes assembly and per-step scans through domain cleanup. It excludes final history serialization. `Native.log` preserves solver diagnostics. Retain incomplete runs as diagnostics. The local timing does not forecast whole-building runtime. This experiment alone cannot authorize a full M0–M6 batch.

The optional selected directory reads the re-screened Kobe paths for the [damped cut](damped_cut.py.md). The original source remains the default. The event, assignment, sample interval, duration, file hashes and zero initial condition remain mandatory.
