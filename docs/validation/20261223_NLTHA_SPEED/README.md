# Speed and accuracy of the nonlinear building runs

23 December 2026, extended on 24 December. Research evidence for the numerical settings of the `NONLINEAR_RC` runs. It is not design approval, and no full nonlinear record had finished when this page was written.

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

Mesh names are `coarse`, `building`, `half_height`, `quarter_height`, `half_width` and `half_both`. The number after the mesh is the strips per panel. For members the numbers are integration points and elements. A column then takes core fibres per side and cover layers. A beam takes core fibres across the width x over the depth x side-cover layers, for example `2x24x1`, and the top and bottom cover layers.

## Limits

- One layout, one record and the first seconds only. Settings that agree there can still differ later, when more members soften.
- The wall pier uses the PEER 2015/12 test materials, not the designed bars.
- The scripts leave the building model unchanged. They do not check it against a test.
