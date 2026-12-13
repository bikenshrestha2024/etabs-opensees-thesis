# outrigger_rom.py — Reduced-order model for damper sweeps

**Python source:** [components/nonlinear_time_history/outrigger_rom.py](../../../../components/nonlinear_time_history/outrigger_rom.py)
**Current Git blob SHA:** 4888b2d62bed114fec5c0bb5282f99d4524192fe
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed against the full OpenSees model.

## What this file currently implements

The screening model converts input acceleration in g to m/s² using the shared `GRAVITY_M_S2` constant, 9.81. Earlier sweeps used 9.80665. Regenerate them for comparisons that depend on the acceleration scale.
One lateral direction of the outrigger building as a uniform Euler-Bernoulli cantilever with 25 lumped storey masses, massless rotation DOFs and Rayleigh damping at the model's first two periods. EI is scaled so T1 equals the period given for that direction. Each outrigger diagonal is a Maxwell link (spring K in series with a dashpot Cd|v|^alpha) on stroke u = c*theta at the outrigger node; the moment back is n_links*F*c. Newmark average acceleration with Newton iteration. Returns peak roof displacement, peak link force, peak stroke, dashpot energy and ground input work. About 1 s for the 16,000-step Kobe record.

## Explicit assumptions and known deficiencies
- Screening aid only. It is not the building model, not a calibration and not NBC 105 acceptance.
- One period is matched. Higher modes, wall nonlinearity, outrigger flexibility, floor in-plane behaviour and torsion are absent.
- **Not calibrated against the full OpenSees replay.** The replay roof histories were not available in this session, so there is no agreement figure yet. Calibrate on 3-5 full runs before any number from a sweep is used.
- The mass basis in the check run was dead load only (sum 27,545 kN s2/m). That is not the NBC 105:2025 Table 5-1 seismic weight; the caller must supply the documented mass.
- Rayleigh damping is 2.5 percent at modes 1 and 2 of the cantilever, not the building's assigned damping.

## Check results (Kobe Y record, T1 = 1.4289 s, 8 x 12 = 96 links, outrigger node 13, c = 6.42 m)
Bare roof 0.438 m. With the 12-per-diagonal candidates: alpha 0.5 (Cd 4382, K 29,795) roof 0.378 m, peak 858 kN per link, stroke 29.6 mm; alpha 1.0 roof 0.349 m; alpha 0.3 roof 0.396 m. Peak per-link force is below the 2,000 kN rating in all three. These are ROM numbers, not building results.
