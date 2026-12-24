# Speed and accuracy of the nonlinear building runs

23 December 2026, extended on 24 December. Research evidence for the numerical settings of the `NONLINEAR_RC` runs. It is not design approval. Seven full records have finished since the first part was written. [What they showed](#what-the-seven-full-records-showed) led to the last three rows of the table.

## Settings chosen

| Setting | Before | Now | Why |
|---|---|---|---|
| Equation solver | UmfPack | PARDISO, 2 threads | Same equations and same convergence test, less time |
| Cover layers in designed beams and columns | 8 | 2 | Same member and building response, less time and memory |
| Core fibres, columns | 16 × 16 | Unchanged | Fewer fibres change the column after its peak |
| Core fibres, beams | 16 × 16 | 2 across, 24 over the depth | Same beam response, about a quarter of the fibres |
| Integration points | 5 | 5 | Three or four points miss or delay the column's softening |
| Beam element length | 0.5–1.5 m | Unchanged | 0.75 m elements change the beam shear by less than 1% |
| Wall mesh | 1.5, 2.3 and 3.8 m high, 5 strips per panel | Unchanged | Finer meshes change the shear by about 2% |
| Hinge start stiffness | 200 × beam | 20 × beam | Removes the coupling-beam rejections ([trial](../20261223_WALL_TANGENT/README.md)) |
| Tolerance, largest norm of the last displacement change | 1e-7 | 1e-5 | Same response, and the steps between 2.5 and 3.4 s no longer stall |
| Time step | 0.01 s | 0.005 s | Drift and base shear hardly change, but the largest floor acceleration was 9% too low |
| Iterations before a step is halved | 100, then 300 | 45 | Accepted steps needed at most 32. The smallest step keeps the long limits and tries the other methods |
| Response recording | 0.5 s per step | 0.3 s per step | Reactions were computed twice and the energy sum ran in a Python loop |
| Memory per run | 6.1 GB | 2.1 GB | Six runs fit side by side instead of three |
| Storage of the damping matrix | Committed stiffness of every element, mass on elements and nodes | Initial stiffness for the elastic slabs, mass on the nodes only | Same damping forces, 16–20% less time per step |
| Windows speed setting | Left to Windows | Full speed asked for each solver process | About 5% more speed on the fast cores |
| Runs from a terminal or the main GUI | Any core | Fast cores, like the queue | The slow cores and the power saving cost about 20% |

## Building runs

M1, Kobe, YX, ULS, every beam, column, wall, coupling beam and steel brace nonlinear, hinge factor 20, on an Intel i9-14900HX. Recording adds about 0.4 s per step and is not in the table.

| Solver, cover layers | Seconds per step to 0.4 s | From 2.0 to 2.4 s | Peak memory |
|---|---|---|---|
| UmfPack, 8 layers | 4.3 (2 iterations) | 7.3 (4 iterations) | 6.1 GB |
| PARDISO, 8 layers | 2.9 (2 iterations) | 5.9 (5 iterations) | 6.1 GB |
| **PARDISO, 2 layers** | 2.0 (2 iterations) | 3.9 (5 iterations) | 3.5 GB |

One, four and eight PARDISO threads were about equally fast. Other programs were running on the computer, so read the times as approximate. Late steps need more iterations. From 2.4 to 2.7 s the chosen settings took 5.5 s per step.

**Response.** Largest difference from the strict run (UmfPack, 8 layers, tolerance 1e-7) over 267 common times to 2.66 s, as a share of its peak. First yield of the coupling beams at 2.43 s is included.

| Response | Tolerance 1e-6 only | All three changes |
|---|---|---|
| Storey drift | 0.002% | 0.002% |
| Base shear | 0.003% | 0.003% |
| Floor acceleration | 0.050% | 0.049% |
| Storey twist | 0.030% | 0.033% |
| Strain in the tracked wall panel | 0.002% | 0.002% |
| Force in the tracked column | 0.004% | 0.004% |

**The step at 2.67 s.** With 1e-7 the first attempt was rejected at a last change of 6.9e-7 and the run was stopped while it retried. The same step took 37 minutes in an earlier run with the stiffer hinge. With 1e-6 it passed in 8 iterations. No step was rejected up to 3.20 s, where this trial ended. Its energy balance closed within 0.083%.

The tolerance is the norm over all joints, so no joint moved by more than 0.001 mm in the last iteration. Every attempt in a run uses the same tolerance.

**From 1e-6 to 1e-5.** The next series used 1e-6 and 0.005 s. From 2.5 s on, more and more steps in M0 to M3 and M6 stopped between 1e-6 and 1e-5, at coupling-beam ends and at wall edges. At 3.44 s single steps took minutes. M0 and M1, XY, were therefore repeated with 1e-5, all other model settings equal, up to 3.20 s. This includes cracking and the first yield of the coupling beams.

| Response | M0, change of the largest value | M0, largest gap at any time | M1, change | M1, largest gap |
|---|---|---|---|---|
| Storey drift | 0.003% | 0.02% | 0.001% | 0.02% |
| Base shear | 0.04% | 0.12% | 0.01% | 0.06% |
| Floor acceleration | 0.2% | 0.9% | 0.02% | 0.9% |
| Storey twist | 0.05% | 0.15% | 0.13% | 0.14% |

With 1e-5 no step was rejected. With 1e-6, M0 had 16 rejected attempts and M1 had 3 in the same time. The energy balance closed within 0.02%. The time step matters far more than the tolerance: 0.005 s leaves about 3% in the largest acceleration (see below). With 1e-5 no joint moves by more than 0.01 mm in the last iteration.

Only research runs may use 1e-5. Runs marked `THESIS_NLTHA` still accept 1e-6 or 1e-7 only.

**Hinge start stiffness.** Factor 20 with the settings above against factor 200 with the strict ones, up to 3.09 s:

| Largest value over all storeys | Factor 200 | Factor 20 | Change |
|---|---|---|---|
| Drift X | 0.1661% | 0.1648% | −0.8% |
| Drift Y | 0.1656% | 0.1656% | 0.0% |
| Base shear X | 31,741 kN | 32,119 kN | +1.2% |
| Base shear Y | 19,811 kN | 19,846 kN | +0.2% |
| Floor acceleration X | 3.69 m/s² | 3.72 m/s² | +0.9% |
| Floor acceleration Y | 5.41 m/s² | 5.39 m/s² | −0.3% |
| Roof twist | 5.85e-5 rad | 5.80e-5 rad | −0.7% |

These largest values agree within about 1%. Single storeys differ more: peak drift by up to 4% (storey 23, X; median 0.2%) and peak acceleration by up to 10% (storey 7, X; median 0.5%). Compare layouts only with the same factor.

**Time step.** M1 YX with 0.01 s against 0.005 s, all other settings equal, up to 2.70 s:

| Largest value over all storeys | 0.005 s | 0.01 s | Change |
|---|---|---|---|
| Drift X | 0.1386% | 0.1387% | 0.0% |
| Drift Y | 0.1653% | 0.1656% | +0.2% |
| Base shear X | 19,759 kN | 19,952 kN | +1.0% |
| Base shear Y | 19,806 kN | 19,846 kN | +0.2% |
| Floor acceleration X | 4.09 m/s² | 3.72 m/s² | −9.0% |
| Floor acceleration Y | 5.40 m/s² | 5.39 m/s² | −0.2% |
| Roof twist | 5.58e-5 rad | 5.68e-5 rad | +1.8% |

Single storeys differ by up to 1.2% in drift and 12% in acceleration. The gap lies at 10–20 Hz, where a step of 0.01 s covers a fifth to a tenth of the period. The method (average acceleration) has an error that falls with the square of the step. By that rule about 3% error should remain in the largest acceleration with 0.005 s.

**Check with 0.0025 s.** M1 YX up to 2.675 s, where the finer run was stopped. It also used the leaner beams below, which change these values by at most 0.2%.

| Largest value over all storeys | 0.005 s | 0.0025 s | Change |
|---|---|---|---|
| Drift X | 0.1386% | 0.1387% | 0.0% |
| Drift Y | 0.1653% | 0.1653% | 0.0% |
| Base shear X | 19,759 kN | 19,769 kN | 0.0% |
| Base shear Y | 19,806 kN | 19,753 kN | −0.3% |
| Floor acceleration X | 4.09 m/s² | 4.19 m/s² | +2.5% |
| Floor acceleration Y | 5.40 m/s² | 5.43 m/s² | +0.6% |
| Roof twist | 5.58e-5 rad | 5.56e-5 rad | −0.4% |

The estimate holds. Single storeys differ by up to 0.3% in drift and 2.6% in acceleration. With 0.005 s, read floor accelerations as up to about 3% low. The runs keep 0.005 s, because half the step doubles the time.

**Leaner beams.** M1 YX with 2 × 24 against 16 × 16 core fibres, both with 0.01 s, up to 3.20 s, the end of the trial. This includes the first yield of the coupling beams. Largest gap at any time as a share of the peak:

| Response | Largest gap | Change of the largest value |
|---|---|---|
| Storey drift | 0.08% | 0.06% |
| Base shear | 0.08% | 0.02% |
| Floor acceleration | 0.20% | 0.01% |
| Storey twist | 0.12% | 0.06% |

**Where a step spends its time.** M1 YX in the first 0.4 s, two iterations per step, seconds:

| Part | 16 × 16 beam fibres | 2 × 24 beam fibres and faster recording |
|---|---|---|
| Whole step | 2.3–2.5 | 1.4–1.5 |
| One iteration | 0.50 | 0.27 |
| Commit after the last iteration | 1.1–1.2 | 0.60 |
| Recording | 0.5–0.6 | 0.3 |
| Factoring and solving the equations | 0.1 | 0.1 |

The equations are a small part, so a faster solver would not help further. Most of the time goes into the fibre sections and wall panels.

**Hard steps.** The first series with 0.01 s met a hard step at 3.41–3.43 s in M0, M2 and M6. Both attempts ran to their limits of 100 and 300 iterations, which took several minutes. In M0 and M6 the halved step then converged at once. The limits were lowered to 45 and 60.

In the next series, with 0.005 s, the second attempt (initial stiffness) solved 7 of 19 rejected full steps and 2 of 12 smaller ones in the first 3.4 s of six runs. It cost 60 iterations each time it failed. It is now tried only at the smallest step. The tolerance is unchanged, and a halved step only makes the time grid finer.

## What the seven full records showed

M0 to M6, Kobe, XY, ULS, 40.94 s, seven runs side by side. Each took 8,188 steps of 0.005 s.

| Layout | M0 | M1 | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| Solving, hours | 8.60 | 8.50 | 8.52 | 8.59 | 8.49 | 8.25 | 8.41 |
| Recording, hours | 0.81 | 0.82 | 0.82 | 0.82 | 0.82 | 0.80 | 0.83 |
| Seconds per step | 4.14 | 4.10 | 4.10 | 4.14 | 4.10 | 3.98 | 4.07 |

Solving takes 91% of the time. The recording is 9%, so all recorders stay on. In M6 a step took 2.0 s at the start and 4.7 s after 30 s.

**Damping.** On each evaluation OpenSees multiplies the damping matrix of every element by its velocities. For the 7,000 elastic slab shells it also forms the committed stiffness again after every step, although it never changes. For the walls it multiplies a mass matrix of zeros. The [new storage](../../source/components/nonlinear_time_history/damping_regions.py.md#the-same-damping-forces-in-less-time) leaves out this work and keeps the damping matrix. The damping itself stays the usual kind, with the committed stiffness for all members that yield (Charney 2008, L045, [doi:10.1061/(ASCE)0733-9445(2008)134:4(581)](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:4(581))).

Both forms were timed in turn, ten steps each, inside one M6 run, so other programs slowed them alike. Medians of the steps with two iterations, solving and recording together:

| Trial | Usual form | New form | Less time |
|---|---|---|---|
| To 0.6 s, five other solver runs beside it | 2.02 s (54 steps) | 1.69 s (54 steps) | 16% |
| Earlier trial | 1.83 s (45 steps) | 1.46 s (44 steps) | 20% |

**Solver size.** The [Krylov-Newton method](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) keeps one factored stiffness matrix for up to `maxDim` iterations. A smaller size renews it earlier. Three M6 runs side by side used parts of the Kobe record joined together (2.4 to 3.2 s, 5.0 to 5.8 s and 26 s on), 371 steps each:

| Size | Iterations per step | Most | Solving, per step |
|---|---|---|---|
| 3 | 4.15 | 12 | 2.00 s |
| 6 | 4.33 | 14 | 1.96 s |
| 20, used now | 4.38 | 18 | 1.92 s |

Fewer iterations did not save time, because each new matrix costs more than the iterations it saves. Between sizes 3 and 20 the floor displacements and drifts differ by less than 0.02% of their peak and the base shear by 0.05%, but one floor acceleration differs by 2.6%. The size stays at 20.

**Same results.** The new code repeated the saved M6 run without any difference in all 325 columns over the first 3.0 s (600 steps), which includes the first yielding.

**Preparation.** One elastic solve for each mode now serves both directions when the coupling beams are sized, and the recorders share one reading of the member forces. See the [timing check](../20261224_DAMPED_COST.md).

**Windows.** A solver has no window, so Windows may slow it to save power. Each solver process now asks for full speed with [`SetProcessInformation`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setprocessinformation). Three pairs of a fixed calculation on the fast cores ran 4 to 6% faster with it. Without it and without the fast cores, the same calculation was about 20% slower. Only the queue used the fast cores before.

**Tried and not used.** Newmark steps with acceleration as the unknown needed as many or more iterations. The secant Newton, line search and initial-stiffness methods were slower on every step tested. A looser tolerance, fewer recorders and larger time steps were left out, because they change the results or remove data.

## Member and wall checks

`Component_Checks.csv` holds all cases. Each member is cycled with a fixed axial load.

**Wall pier, 2 m wide, three storeys, 4 MPa axial stress.** Shear at 1% drift and energy to the end of the cycles:

| Mesh | Shear at 0.25% | 0.5% | 1% | Energy, kNm | Time, s |
|---|---|---|---|---|---|
| One element per storey (3.8 m) | 2722 | 3407 | 4073 | 535 | 2.9 |
| **As in the building (1.5 + 2.3 m)** | 2749 | 3400 | 3944 | 570 | 6.0 |
| Half height | 2742 | 3395 | 3938 | 567 | 13.5 |
| Quarter height | 2690 | 3360 | 3935 | 545 | 31.0 |
| Half height and half width | 2741 | 3393 | 3945 | 560 | 24.7 |

The half-width mesh alone stopped in the 0.5% cycle because it did not converge. Two to eight strips per panel change it by about 2% at most.

**Column, 1250 mm, half of its design axial load.**

| Points | Shear at 0.25% | 0.5% | 1% | 2% | Energy, kNm |
|---|---|---|---|---|---|
| 3 | 4467 | 4587 | 4659 | 4787 | 585 |
| 4 | 4813 | 4740 | 4950 | 1206 | 890 |
| **5** | 4862 | 4815 | 2824 | 1940 | 706 |
| 7 | 4964 | 5020 | 2292 | 2914 | 721 |

Up to 0.5% drift the choices agree within 5% from five points on. After the peak, the shear depends on the element and fibre choice by 20–50%. This comes from softening concrete, which has no mesh-independent answer in this element. Do not use column shear beyond its peak as a design value.

**Cover and core fibres of the column.** The energy with 16 × 16 core fibres is 706.3 kNm with either eight or two cover layers, and the shear agrees within 0.1%. With 10 × 10 core fibres the energy is 760 kNm.

**Beam, 600 × 800 mm, 6 m, vertical bending.** Shear in kN and energy to the end of the cycles, four elements with five points:

| Core fibres (width × depth), cover layers (side, top and bottom) | 0.25% | 0.5% | 1% | 2% | Energy, kNm | Time, s |
|---|---|---|---|---|---|---|
| 16 × 16, 2 and 8 | 183.0 | 265.4 | 291.7 | 318.7 | 75.7 | 2.2 |
| 16 × 16, 2 and 2 | 183.0 | 265.4 | 291.7 | 318.7 | 75.7 | 1.7 |
| 2 × 12, 1 and 2 | 183.1 | 264.8 | 291.0 | 318.0 | 75.6 | 0.6 |
| **2 × 24, 1 and 2** | 183.0 | 265.6 | 292.2 | 319.3 | 75.7 | 0.7 |
| 2 × 48, 1 and 2 | 183.0 | 265.8 | 292.4 | 319.6 | 75.8 | 1.0 |

The fibres across the width do not matter, because both ends of all 3,300 beams belong to the same rigid floor and cannot bend sideways. Three to seven points and element lengths of 0.75 to 3 m change the shear by up to 3%.

**Correction.** The beam rows published on 23 December bent the beam sideways, about its weak axis. They are replaced. The choice of points, element length and cover layers stays the same.

## Repeat the checks

From the repository root, in the environment that holds OpenSeesPy:

```powershell
python docs/validation/20261223_NLTHA_SPEED/wall_mesh.py building 5
```

```powershell
python docs/validation/20261223_NLTHA_SPEED/members.py COLUMN 5 1 "D:\Thesis\M1\...\Reinforcement_Design.json" 16 2
```

```powershell
python docs/validation/20261223_NLTHA_SPEED/compare_runs.py RUN_A\Building_Nonlinear_history.csv RUN_B\Building_Nonlinear_history.csv
```

```powershell
python docs/validation/20261223_NLTHA_SPEED/damping_form.py "D:\Thesis\M6\...\SAVED_RUN" NEW_FOLDER --seconds 0.6
```

The last command times both damping forms in turn on a saved nonlinear run. Mesh names are `coarse`, `building`, `half_height`, `quarter_height`, `half_width` and `half_both`. The number after the mesh is the strips per panel. For members the numbers are integration points and elements. A column then takes core fibres per side and cover layers. A beam takes core fibres across the width x over the depth x side-cover layers, for example `2x24x1`, and the top and bottom cover layers.

## Limits

- One layout, one record and the first seconds only. Settings that agree there can still differ later, when more members soften.
- The wall pier uses the PEER 2015/12 test materials, not the designed bars.
- The scripts leave the building model unchanged. They do not check it against a test.
