# W22 header 586 under prescribed vertical reversal

[`m6_header_control.py`](m6_header_control.py) asks whether a Newton rejection can occur
without slab panels, dampers or wall materials. It isolates one storey 12 header from the
optimized M6 Direct assembly. Run this optional diagnostic in a **separate native process**.
The program wipes only that process's small domain. It has no production solver switch.

## Reproduce

From the repository root, supply the private Direct XY or YX input folder and a new output
directory outside both orientations. Use one thread. The two runs below use the same
geometry and different imposed displacement paths.

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
python -B -m tools.kobe_recovery.m6_header_control $directXY $triangleOutput
python -B -m tools.kobe_recovery.m6_header_control $directXY $smoothOutput --smooth
$env:M6_HEADER_586_RESULTS = $triangleOutput
python -B -m pytest -q tests/test_m6_header_control.py
```

Repeat the receipt test with `$smoothOutput`. Without the environment variable the
native receipt test skips. The remaining tests need no private data or solver.
The program checks the assembly profile, registered model and demand hashes, shared
stations, panel count and section type. `Results.json` contains source and history
fingerprints, accepted counts, maxima and any rejected correction. `History.csv`
contains signed accepted states only. A zero RY field in a slab-free run means that
node 23446 is absent. A successful command can include intentionally rejected trials.

## Local model

The [shared header builder](../../components/model/lintel_beam_hinge.py) creates two
Timoshenko beam halves, a zero-length spring and six connection arms. The original
first shear point is 725.616 kN at 0.00517950 mm. The constant control replaces only
the spring's hysteretic shear law with an uncapped elastic tangent of
140,093,984 kN/m. Its forces can greatly exceed the model's nominal shear. **This
control is unsuitable as a structural replacement.**

Following the [header 829 test](m6_beam829.py.md), the left jamb is fixed and all three
right jamb nodes receive equal vertical displacements. Their other freedoms are fixed.
The optional eight ShellDKGQ panels span a 2 m square at elevation 45.6 m. Their
in-plane translations and drilling rotations are restrained, with out-of-plane motion
free except at the jambs. Interior translations use the staged nodal masses. The isolated
model excludes gravity preload, regional damping, surrounding walls, FVDs and ground
excitation. It starts from rest. The applied motion is synthetic. No measured jamb
displacement or internal constitutive state has been reconstructed.

Four 0.4 s legs follow 0, +A, −A, +A, 0. The default interpolates linearly.
`--smooth` applies a half cosine on each leg. Fixed increments of 10 and 5 ms use
Newmark (0.5, 0.25), UmfPack and Newton with NormDispIncr 10⁻⁷ and 24 iterations.
Each default case stops at its first rejection. The full driver's retry and subdivision
sequence is intentionally omitted. The reported equilibrium check subtracts free
vertical inertia from the signed sum of left and right reactions.

## Local Windows OpenSees 3.8.0 results

| Imposed amplitude | Shear law | Completed across both paths, both step sizes and both slab settings | Peak absolute shear |
| --- | --- | ---: | ---: |
| 0.05 mm | Hysteretic | 8 of 8 | 34.78–95.73 kN |
| 0.05 mm | Constant | 8 of 8 | 34.78–95.73 kN |
| 5 mm | Hysteretic | 0 of 8 | 725.62 kN through last accepted step |
| 5 mm | Constant | 8 of 8 | 3,478–9,573 kN |

At 0.05 mm, paired shear histories agreed within 5.3 × 10⁻¹³ kN. At 5 mm, every
triangular nonlinear case committed through 0.400 s and rejected the next increment.
The smooth nonlinear cases with slab did the same. Without slab the smooth cases
rejected toward 0.390 s at 10 ms and 0.375 s at 5 ms. Maximum vertical balance
discrepancy across all accepted states was below 7.6 × 10⁻¹² kN.

For the triangular 5 mm, 10 ms nonlinear trial with slab, the final failed Newton
correction at the two spring ends was −0.17528 and +0.18264 mm. Seat 8806 moved
by −0.17523 mm in that correction and node 23446 had RY −0.19028 mrad.
These are rejected solver increments and cannot establish an actual slip, rotation
limit, damage state or the cause of a building rejection. The isolated comparisons
show that the nonlinear header alone can exhibit a similar convergence difficulty.

## Optional same-step solver comparison

Use two more fresh output folders. The `--solvers` option runs only the 5 mm nonlinear
cases. It preserves their physical properties, forcing, step sizes, convergence test,
tolerance and iteration cap. Neither option changes the Direct jobs.

```powershell
python -B -m tools.kobe_recovery.m6_header_control $directXY $solverTriangle --solvers
python -B -m tools.kobe_recovery.m6_header_control $directXY $solverSmooth --solvers --smooth
$env:M6_HEADER_586_RESULTS = $triangleOutput
$env:M6_HEADER_586_SOLVERS = $solverTriangle
python -B -m pytest -q tests/test_m6_header_control.py
```

Repeat the tests with the corresponding smooth folders. The solver receipt test
independently integrates signed shear over spring slip and checks the accepted clocks,
forcing, retry counts, balance and test settings. Use folders produced by the same
version of the script to satisfy the source hash check.

Every step starts with ordinary Newton. After a −3 return, the two retry policies
check that the clock and nodal displacement, velocity and acceleration returned to
the previous committed values. These checks cannot inspect every internal material
variable. A policy gets one more attempt at the same time step. Each attempt has its
own 24-iteration cap. A second rejection ends that trial. The
[Newton flag check](m6_newton_probe.py) verifies the native initial-then-current
tangent sequence on a separate small yielded spring before these trials.

| Policy on rejection | Completed cases out of 8 | What changes on the retry |
| --- | ---: | --- |
| Stop | 0 | No retry |
| NewtonLineSearch | 1 | Search along the Newton correction |
| Newton with `-initialThenCurrent` | 8 | Use initial stiffness for the first iteration, then current stiffness |

The initial-then-current policy recovered 78 rejected increments across 1,920 accepted
steps on the tested Windows OpenSees 3.8.0 backend. Every case reached a peak absolute
shear of 725.616 kN. Peak absolute vertical balance error stayed below 7.6 × 10⁻¹² kN.
The table shows final signed spring work from the full 1.6 s path using trapezoidal
integration. The last column uses the 10 ms work as the denominator.

| Motion | Slab | Work at 10 ms (kJ) | Work at 5 ms (kJ) | Change |
| --- | --- | ---: | ---: | ---: |
| Triangular | Present | 12.40389 | 11.74342 | −5.32% |
| Triangular | Absent | 10.56239 | 10.13467 | −4.05% |
| Smooth | Present | 12.44106 | 12.40678 | −0.28% |
| Smooth | Absent | 10.66789 | 10.64999 | −0.17% |

The triangular trials show appreciable time-step sensitivity even though both sizes
converged. The line-search policy completed only the smooth 10 ms case with slab.
The result supports testing a different first tangent at a rejected local reversal.
It does not justify a new full-building algorithm, an accuracy tolerance or a shorter
earthquake record.

## Why the 10 ms triangular trial stalled

The rejected-step entries in `Results.json` retain `norm_disp_incr` from
`ops.testNorm()` separately from the native test counter. The tested build returned
25 for the counter after exhausting 24 iterations. Only 24 norm samples were recorded.
For the first 5 mm triangular reversal, from 0.400 to 0.410 s, both Newton runs stalled
well above the 10⁻⁷ tolerance.

| Slab | Iteration 1 norm | Norm at iterations 2–24 | Signed spring j−i correction at iterations 22, 23, 24 (mm) |
| --- | ---: | ---: | --- |
| Present | 8.44007 × 10⁻⁴ | 7.19288 × 10⁻⁴ | +0.357917, −0.357917, +0.357917 |
| Absent | 3.37637 × 10⁻⁴ | 1.46334 × 10⁻³ | +0.818978, −0.818978, +0.818978 |

The norms combine translations and rotations and lose their signs. To check for an
alternating correction, the triangular `--solvers` study repeats each 10 ms Newton
case in two fresh domains. It stops just the failed increment early at 22 or 23
iterations. The program checks that all 40 preceding accepted records, the equation
numbering and the corresponding norm sequences agree exactly with the 24-iteration
case. These two diagnostic stops per slab setting do not enter the completion counts.

The 57-component correction with slab and 24-component correction without slab both
showed the same pattern. The norms of the sums of adjacent corrections and the difference
between iterations 22 and 24 were all below 4.8 × 10⁻¹⁸. With slab, RY at 23446 alternated
between −0.190282 and +0.190282 mrad. The last three signed vectors support a two-cycle
in these local solves. The available full-building rejection records retain only selected
components of the last correction and cannot confirm the same cycle in the building.
