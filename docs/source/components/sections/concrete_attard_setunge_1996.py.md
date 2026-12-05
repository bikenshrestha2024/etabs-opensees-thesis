# concrete_attard_setunge_1996.py

**Python source:** [components/sections/concrete_attard_setunge_1996.py](../../../../components/sections/concrete_attard_setunge_1996.py)
**Tests:** [tests/test_l070_attard_setunge_1996_20261205.py](../../../../tests/test_l070_attard_setunge_1996_20261205.py)

[REF L070] Attard and Setunge, *Stress-Strain Relationship of Confined and Unconfined Concrete*, ACI Materials Journal 93(5) 432-441 (1996), doi:10.14359/9847. Read in full 2026-12-05 (all 10 pages; equation pages 436-439 and Table 3 viewed as images). Ledger: `engineering/agent_edits/20261205_L070_attard_setunge_1996.md`.

## Contents
- `stress(eps, fc, Ec, fr=0, ...)`: full curve, uniaxial (fr = 0) or actively confined, MPa, compression positive.
- Pieces: `elastic_modulus_aci318` (eq. 7), `elastic_modulus_aci363` (eq. 8), `uniaxial_peak_strain` (eqs. 9-10), `initial_tangent_ratio`, `ascending_constants` (eqs. 2-3), `uniaxial_inflection` (eqs. 11-12), `uniaxial_descending_constants` (eqs. 5-6), `split_tensile_strength` / `tensile_strength` (eq. 19), `confined_peak_stress` (eqs. 17-18), `confined_peak_strain` (eq. 20), `confined_descending_points` (eqs. 22-25), `confined_descending_constants` (eqs. 13-16), `extrapolated_inflection` (eqs. 26-27), `sargin_ratio` (eq. 1), `residual_stress` (eq. 4).
- Register keys `attard1996.*` (constants, Table 2, Table 3 as `ATTARD1996_TABLE3`).

## Applicability
REFERENCE_ONLY; no consumer in the building model. Calibrated on 100 x 200 mm cylinders in standard (normal-path) triaxial tests under active fluid pressure 1-20 MPa, f'c 60-130 MPa; stated applicable to 20-130 MPa. Column hoops give passive confinement; the paper argues agreement only for confining/axial stress below about 0.15. The model has no crushing strain: the confined curve tends to fo B/(B + 1), the uniaxial curve to zero. It is therefore not a source for eps_cu of the thesis columns.

## Checks against the paper
- Eqs. 17-19 against the 38 Table 3 tests: fo ratios 0.91-1.11 (mean 1.015); eq. 20 with the printed eps_c: 0.81-1.46 (mean 1.05); eq. 9 against the 11 printed eps_c: 0.84-1.05 (mean 0.94).
- Eqs. 5-6 and 13-16 satisfy their boundary conditions exactly (tested).

## Documented discrepancies (both kept)
1. Eq. 2: the printed B meets boundary condition d (curve through eps = f_pl/Ec) only when alpha = Eti/Ec = 1; it differs from the exact root by (1 - alpha)/(alpha (1 - f_pl/fo)). Default is the printed B; `exact_fpl=True` gives the solved root.
2. Table 3 lists aR at fr = 0.5 and 1.0 MPa and dR, eH at 1 MPa, while the text gives 1-20 MPa and says only Mix aR was also tested at 1 and 20 MPa.
3. The test-cell paragraph converts 200 mm to 7.78 in. (7.87 in. elsewhere).

Model assumption not in source: Eti/Ec held at 1.17 below 20 MPa and 1.0 above 100 MPa. The paper gives two uniaxial inflection rules (eqs. 11-12 from standard cylinders, eqs. 26-27 at fr = 0 extrapolated from triaxial data); `stress` uses eqs. 11-12 as the paper's own model comparisons do (Fig. 9).
