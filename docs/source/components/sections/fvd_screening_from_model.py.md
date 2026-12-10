# fvd_screening_from_model.py

[REF L116 Tan et al. 2014] [REF L158 series damper-brace rule] [REF L172 Morales-Beltran et al. 2018] [REF NBC 105:2025 5.2 Table 5-1]

Linear (exponent 1) FVD screening of the 20 CO diagonals of the Storey 3 model, read only from `OpenSees_Complete_Model_Data_V118.json` plus the first period of the exploratory V138 modal run. No native run, no new source value, no change to any converter or load case.

| Function | Purpose |
|---|---|
| `table51_seismic_mass(model)` | dead patterns x 1.0 plus the `Live` pattern x 0.3, divided by g (the full 1.0D+1.0L gravity mass is returned only for comparison) |
| `core_plan_properties(model)` | centroid and storey-averaged plan second moments of the SHEAR WALL shells, per displacement direction |
| `co_diagonal_geometry(model)` | per CO diagonal: direction, arm to the core centroid, sin(theta), EA/L, far-end column A and E |
| `screen_linear_fvd(model, period_s)` | Tan optimum Cd per tip, converted to diagonal dashpots (Cv = sum Cd sin^2 theta, two tips per direction), K = rho Cd from L158 |
| `apply_screening_to_lot2(lot2, model, screening)` | puts K, Cd, alpha on every CO assignment of the FVD lot; the lot stays inactive and `weight_reviewed` stays False |

Findings for the Storey 3 model (period 1.821 s, outrigger at 0.10 H): X (8 diagonals) Cd 7.35e5 kN*s/m, K 5.06e5 kN/m (g = 9.81 from the repo constant), best first-mode damping 7.6 %; Y (12 diagonals) Cd 6.59e5, K 4.95e5, 8.8 %. Tan's default search bound c_max = 1 clips this building's optimum (c_opt is 1.08 and 1.23), so `tan2014_tune_cd` now takes `c_max` (default unchanged) and the screening uses 10 and refuses a result at the bound.

Assumptions and limits: ULS 0.5 wall flexural factor of the V138 exploratory model; gross wall second moment without shear lag or openings treatment beyond the mesh; `Live` taken as other live (roof and storage live not separated in the export); the period is the exploratory run's mode 1 (assumed materials, elastic walls) and is applied to both directions; Tan's 2D uniform-core model stands for an asymmetric 3D building. Exponent below 1 needs the device stroke of a native run and is not sized. The numbers are what the literature procedure gives for this geometry, not a calibrated device and not engineering acceptance. Test: `tests/test_fvd_screening_from_model_20261210.py`.

## Periphery (BT) screen for lot 4 (2026-12-10)

`series_optimum_cd(kb, omega)` returns kb/omega, the Cd that maximises energy per cycle for a dashpot in series with spring kb
(identity, no source value). `screen_bt_periphery(model, period_s)` applies it to each BT belt-truss brace with the L158 Eq. 15
series rule for K = rho Cd. No registered paper sizes a belt-truss damper, so supports are taken as rigid and Cd is an upper bound
on the useful value. `apply_screening_to_periphery_lot` copies CO values from the lot 2 screen and BT values from this screen into
the inactive lot 4 (weight_reviewed stays False). Result at T1 1.8214 s: all 36 BT braces share one section, Cd 183,227 kN s/m,
K 316,030 kN/m, alpha 1. [REF L158 Eq. 15; L172]
