# Supplemental Kobe SLS history

## Matched 9.00 s trial

The two 900-step prefixes started at zero with the same 48 supplemental devices, 10 ms steps and convergence controls. Newton and Krylov–Newton transient solver seconds were 11504.83 and 2676.29 in XY (4.30×), 11721.72 and 2681.97 in YX (4.37×). Maximum absolute pointwise differences across the pair were below 0.0041 kN for device force, 0.0045 kN for base shear and 8 nm for stroke. Timings exclude setup and reflect different concurrent laptop workloads. Neither speed nor accuracy transfers automatically to the nonlinear RC tower or the production FVD layouts. Full-record drift acceptance is separate.

[Source](../../../../components/ui/studio_kobe_replay.py) · [Operator guide](../../../programs/OPENSEES_STUDIO.md)

## Solver comparison on the first 0.10 s

The optional [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html)
benchmark reforms the tangent after up to five iterations. Both algorithms used
NormDispIncr 1e-7 with 24 iterations, the same frozen preload, 10 ms integration,
48 links and identical inputs. Times include only the ten transient analyze calls.
Differences below are maxima of absolute pointwise differences across all
recorded steps and the relevant channels, relative to the Newton run.

| Pair | Newton s | Krylov s | Newton / Krylov iterations | Drift ratio difference | FVD difference kN | Y base shear difference kN |
|---|---:|---:|---:|---:|---:|---:|
| XY | 54.222 | 19.932 | 44 / 37 | 1.39e-11 or less | 0.003711 or less | 0.000436 or less |
| YX | 54.797 | 19.765 | 45 / 42 | 3.15e-11 or less | 0.002735 or less | 0.001423 or less |

These single observations on a shared machine exclude roughly one minute of
gravity and setup per case. Peak forces were under 13 kN. There is no
high-drift equivalence evidence from these ten steps. Only Newton is enabled for the full replay.

## Nine-second research comparison

Replay the first 900 samples after the zero-time sample with either solver.
The registered 48-link tower, preload, integration, tolerance and original
paired accelerograms stay fixed. The comparison uses the latest matching
study, device and orientation receipts. A dedicated Newton run takes
priority. Otherwise the longer Newton record supplies the reference
responses. Speed requires a matched Newton solver timer at exactly step 900.
An optional local `Newton_XY_900.json` or `Newton_YX_900.json` beside the
study link captures that live progress receipt and the study and input digests.
Longer run times are never prorated. Solver time excludes setup, gravity
and recording and depends on concurrent CPU and memory load.

Use **Compare up to 9.00 s** for pointwise maximum absolute differences
in signed response across shared steps. The comparison checks both edges
and both axes on all 25 floors, relative accelerations, displacements,
roof, base shear, device forces and piston travel. Peak drift is separately
recomputed from the recorders. The resulting Comparison.json in the
Krylov folder is diagnostic. It cannot establish stability, constitutive
validity or full nonlinear readiness. A partial history can already show
a threshold crossing but can never establish a pass.

The module consumes paired input receipts and modal periods for a 25-storey elastic SLS tower with 48 supplemental nonlinear devices. The archived input cards supply device data and wall-edge identities. The worker checks registered samples against the local histories, applies the seismic preload at 32 physical supports, then advances 10 ms at a time with PDelta, UmfPack, Newton and average acceleration Newmark. The 5% Rayleigh model uses the supplied periods. No change to the time step or Newton convergence tolerance is used for the short check.

The reported maximum uses absolute signed interstorey drift at two matching plan coordinates per floor, including the in-plane rotation contribution. The 0.10 s prefix is a reproducibility check. The full 40.94 s recorder must contain 4,094 consecutive steps, all 50 finite Y channels and the reported peak. The comparison uses the user's strict less-than target against NBC 105:2025 §5.5.3, printed p. 37. This single pair cannot demonstrate suite compliance, component capacity or M0–M6 readiness.

Each replay writes its own folder under `07_NONLINEAR_TIME_HISTORY/KOBE_SLS_FVD_REPLAY`. The folder records device forces and piston stroke, floor displacements and accelerations, edge drifts and base resultants. Original study progress is separate from the replay log. Never treat these as fully nonlinear wall histories.
