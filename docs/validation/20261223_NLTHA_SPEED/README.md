# Speed and accuracy of the nonlinear building runs

23 December 2026. Research evidence for the numerical settings of the `NONLINEAR_RC` runs. It is not design approval, and no full nonlinear record had finished when this page was written.

## Settings chosen

| Setting | Before | Now | Why |
|---|---|---|---|
| Equation solver | UmfPack | PARDISO, 2 threads | Same equations and same convergence test, less time |
| Cover layers in designed beams and columns | 8 | 2 | Same member and building response, less time and memory |
| Core fibres | 16 × 16 | 16 × 16 | Fewer fibres change the column after its peak |
| Integration points | 5 | 5 | Three or four points miss or delay the column's softening |
| Beam element length | 0.5–1.5 m | Unchanged | 0.75 m elements change the beam shear by about 2% |
| Wall mesh | 1.5, 2.3 and 3.8 m high, 5 strips per panel | Unchanged | Finer meshes change the shear by about 2% |
| Hinge start stiffness | 200 × beam | 20 × beam | Removes the coupling-beam rejections ([trial](../20261223_WALL_TANGENT/README.md)) |
| Tolerance, largest norm of the last displacement change | 1e-7 | 1e-6 | Same response, and the step at 2.67 s no longer stalls |
| Time step | 0.01 s | Unchanged | This is the record step. A run with 0.005 s is in progress, see below |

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

**Time step.** The comparison run with 0.005 s has not reached the strong shaking yet. Its result will be added here.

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

**Cover and core fibres.** Column energy with 16 × 16 core fibres is 706.3 kNm with either eight or two cover layers, and the shear agrees within 0.1%. With 10 × 10 core fibres the energy is 760 kNm. For a designed 600 × 800 mm beam both cover choices give 212.6 kN at 2% drift.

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

Mesh names are `coarse`, `building`, `half_height`, `quarter_height`, `half_width` and `half_both`. The number after the mesh is the strips per panel. For members the numbers are integration points, elements, core fibres per side and cover layers.

## Limits

- One layout, one record and the first seconds only. Settings that agree there can still differ later, when more members soften.
- The wall pier uses the PEER 2015/12 test materials, not the designed bars.
- The scripts leave the building model unchanged. They do not check it against a test.
