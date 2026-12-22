# Nonlinear time history of V156: time step, tolerance, section mesh and speed

**Status:** numerical study of a 0.5 s window. It shows how the solver settings change the result. It does not validate the material models and is not a design result.
**Model:** V156 source mesh, 32 supports, fibre frames, E-SFI-MVLEM-3D core walls, corotational braces; model SHA-256 `a26b7b5438e1…`.
**Window:** strong part of the matched Kobe pair, both components, 0.5 s, starting from rest under D + 0.3 L. The base shear reaches 25,984 / 33,219 kN, the pier moment 178,429 kN·m and the storey drift 0.15 %. The walls crack; the steel does not yet yield over a wide area.
**Runner:** `components/nonlinear_time_history/runner_and_gui.py`, OpenSeesPy 3.8.0.0, Newton, `NormDispIncr`, UmfPack.

## Answer

| Setting | Keep or change | Why |
|---|---|---|
| Tolerance | 1e-6 m is on the safe side. 1e-5 m gives the same result. | Peaks change by at most 0.1 %, with 23 % fewer iterations. |
| Tolerance 1e-7 m (`--strict-tolerance`) | Do not use for this building. | A step is rejected at 0.34 s of the window; the result gains nothing. |
| Tolerance 1e-8 m | Do not use. | Newton stalls near 3e-8 m. This is the round-off limit of the solution, not an error of the model. |
| Time step | 0.005 s for results, 0.010 s for trials | 0.010 s changes single member peaks by up to 1.8 % and vertical floor forces by 4.9 %; 0.005 s by 0.5 % and 1.1 %. |
| Section mesh `EFFICIENT` | Use it for parameter studies and long runs. | 216 instead of 1,024 concrete fibres change no peak by more than 0.22 %. |
| Modified Newton | Do not use for this model. | It does not converge within 40 iterations in the first steps. |

NBC 105:2025 §9.3.2.4 (p. 47) limits the step to the smallest of the record step, T₁/100, Tₙ and 0.01 s. T₁/100 is 0.028 s here, so the record step or 0.01 s governs. The value 0.005 s fits all eight pairs.

## Runs

| Run | Purpose | Step, s | Tolerance, m | Section mesh | Steps | Newton iterations per step | Iterations in total | Base shear X / Y, kN | Roof X / Y, mm |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| A | reference setting | 0.01 | 1e-06 | EFFICIENT | 50 | 4.34 | 217 | 26,028 / 33,164 | 84.41 / 77.80 |
| B | half step | 0.005 | 1e-06 | EFFICIENT | 100 | 3.52 | 352 | 25,997 / 33,244 | 84.46 / 77.80 |
| F | quarter step | 0.0025 | 1e-06 | EFFICIENT | 200 | 2.88 | 575 | 25,984 / 33,219 | 84.47 / 77.80 |
| G | tolerance × 10 | 0.01 | 1e-05 | EFFICIENT | 50 | 3.36 | 168 | 26,028 / 33,164 | 84.41 / 77.80 |
| C | tolerance × 100 | 0.01 | 1e-04 | EFFICIENT | 50 | 2.54 | 127 | 26,034 / 33,166 | 84.41 / 77.80 |
| R | finer fibre mesh | 0.01 | 1e-06 | REFERENCE | 50 | 4.36 | 218 | 26,033 / 33,176 | 84.39 / 77.81 |

No step failed in these six runs. File: [NLTHA_Window_Runs.csv](NLTHA_Window_Runs.csv). The solution times in the file are not comparable, because several runs shared the processor; compare the iterations.

## Change of the peaks

![Largest change of any peak for each setting](NLTHA_Window_Sensitivity.png)

Largest change of the peak of any member, in per cent of the largest value of that quantity. Time steps against 0.0025 s, tolerances against 1e-6 m, `EFFICIENT` against `REFERENCE`.

| Quantity | Step 0.010 s | Step 0.005 s | Tolerance 1e-4 | Tolerance 1e-5 | Mesh EFFICIENT |
|---|---:|---:|---:|---:|---:|
| Storey shear X, one element family | 1.40 | 0.37 | 0.03 | 0.01 | 0.06 |
| Floor transfer X | 1.04 | 0.32 | 0.03 | < 0.01 | 0.08 |
| Pier axial force | 0.54 | 0.11 | 0.07 | < 0.01 | 0.04 |
| Pier moment about X | 0.43 | 0.12 | 0.07 | < 0.01 | 0.03 |
| Pier shear X | 1.27 | 0.41 | 0.14 | 0.01 | 0.05 |
| Lintel shear | 1.62 | 0.48 | 0.18 | 0.03 | 0.07 |
| Lintel end moment | 1.56 | 0.50 | 0.50 | 0.10 | 0.07 |
| Diagonal axial force | 1.75 | 0.25 | 0.01 | < 0.01 | 0.05 |
| Vertical force into the floors | 4.91 | 1.07 | 0.29 | 0.03 | 0.10 |

File: [NLTHA_Window_Components.csv](NLTHA_Window_Components.csv), with the median change and the number of members.

## Section mesh alone

`tools/verify_rc_fiber_mesh.py` compares moment–curvature curves of the RC sections with a fine mesh ([RC_Section_Fibre_Mesh.csv](RC_Section_Fibre_Mesh.csv)): largest error in the initial stiffness 0.20 % (`REFERENCE`) and 0.48 % (`EFFICIENT`), in the peak moment 0.28 % and 0.34 %, in the energy 0.71 % and 1.30 %. Coarser meshes than `EFFICIENT` are clearly worse and are not offered.

## Where the time goes

One accepted step takes 9 to 24 s on this machine (Linux, one thread, OpenBLAS).

| Part of a Newton iteration | Share |
|---|---:|
| Factorisation and solution (UmfPack) | 38 % |
| RC fibre sections of beams and columns | 27–30 % |
| E-SFI-MVLEM-3D walls | 13 % |
| Rigid-floor constraint transformation | 11 % |
| Floor shells | 9 % |

- The step recorder of all component tables adds 0.4 to 0.5 s per step, 3 to 4 %.
- `EFFICIENT` halves the start-up (gravity 150 s instead of 300 s) and needs 2 GB of memory instead of 5 GB. Two to four records can then run side by side, which saves more time than any solver setting.
- All eight pairs in both orientations have 1,315 s of record. At 0.005 s and 10 s per step this is about 30 days for one process.

## Limits of this study

- 0.5 s of one record. The later part of the records, with yielding of beams and lintels, can need smaller steps.
- At 0.52 s of the window the Newton norm stays at 6.6e-6 m with the tolerance 1e-6 m, so the step is cut or rejected. With 1e-5 m it passes. The runner accepts 1e-5 m only as a diagnostic setting (`diagnostic_norm_disp_incr_tolerance`), and thesis runs keep 1e-6 m until a longer run confirms the result.
- No complete record has been run with the fully nonlinear V156 model. See the [status of the nonlinear runs](../20261218_EXPORT5_KOBE_NLTHA_WORKFLOW.md).
