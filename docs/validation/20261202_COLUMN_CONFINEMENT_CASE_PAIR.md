# Column core confinement: case pair (inputs), 2026-12-02

**Status:** `CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED` for the confined case. Inputs only; the thesis results for the two cases come from the Windows OpenSeesPy run. Nothing here is a calibration, a validation or a code-acceptance result.

**Cases.** `UNCONFINED` is the default and the lower-bound sensitivity. `LITERATURE_CODE_MINIMUM` is the confined case, justified by NBC 105:2025 Cl. 9.3.1.1 and Annex A Cl. 4.3 only if the real columns meet Cl. 4.3. The f'cc, eps_cc and eps_cu relations are Mander et al. (1988), not NBC 105.

**Run both.**

- Unconfined: leave `OPENSEES_COLUMN_CORE_CONFINEMENT` unset, or set it to `UNCONFINED`.
- Confined: set `OPENSEES_COLUMN_CORE_CONFINEMENT=LITERATURE_CODE_MINIMUM` (environment) or `column_core_confinement` in the exploratory config; set `OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT` (or `column_confinement_ecu_coefficient`) to `0.6` (default, conservative) or `1.4`.
- Report both sets of results side by side, and state the detailing assumptions below.

## Concrete basis `PUBLISHED_REFERENCE`

| Section | f'co (MPa) | Case | f'cc (MPa) | f'cc/f'co | eps_c0 | f'pcu (MPa) | eps_U |
|---|---|---|---|---|---|---|---|
| RC_COLUMN_1100x1100_FIBER | 34.47 | UNCONFINED | 34.47 | 1.000 | -0.00200 | 0.00 | -0.00600 |
| RC_COLUMN_1100x1100_FIBER | 34.47 | CONFINED, eps_cu coef 0.6 | 48.09 | 1.395 | -0.00595 | 9.62 | -0.00820 |
| RC_COLUMN_1100x1100_FIBER | 34.47 | CONFINED, eps_cu coef 1.4 | 48.09 | 1.395 | -0.00595 | 9.62 | -0.01380 |
| RC_COLUMN_1250x1250_FIBER | 34.47 | UNCONFINED | 34.47 | 1.000 | -0.00200 | 0.00 | -0.00600 |
| RC_COLUMN_1250x1250_FIBER | 34.47 | CONFINED, eps_cu coef 0.6 | 46.56 | 1.351 | -0.00551 | 9.31 | -0.00778 |
| RC_COLUMN_1250x1250_FIBER | 34.47 | CONFINED, eps_cu coef 1.4 | 46.56 | 1.351 | -0.00551 | 9.31 | -0.01281 |

## Concrete basis `M30_FE500_SENSITIVITY`

| Section | f'co (MPa) | Case | f'cc (MPa) | f'cc/f'co | eps_c0 | f'pcu (MPa) | eps_U |
|---|---|---|---|---|---|---|---|
| RC_COLUMN_1100x1100_FIBER | 24.00 | UNCONFINED | 24.00 | 1.000 | -0.00200 | 0.00 | -0.00600 |
| RC_COLUMN_1100x1100_FIBER | 24.00 | CONFINED, eps_cu coef 0.6 | 36.92 | 1.538 | -0.00738 | 7.38 | -0.00947 |
| RC_COLUMN_1100x1100_FIBER | 24.00 | CONFINED, eps_cu coef 1.4 | 36.92 | 1.538 | -0.00738 | 7.38 | -0.01676 |
| RC_COLUMN_1250x1250_FIBER | 24.00 | UNCONFINED | 24.00 | 1.000 | -0.00200 | 0.00 | -0.00600 |
| RC_COLUMN_1250x1250_FIBER | 24.00 | CONFINED, eps_cu coef 0.6 | 35.53 | 1.480 | -0.00680 | 7.11 | -0.00895 |
| RC_COLUMN_1250x1250_FIBER | 24.00 | CONFINED, eps_cu coef 1.4 | 35.53 | 1.480 | -0.00680 | 7.11 | -0.01555 |

## Assumptions behind the confined case

- **fck_cube_mpa:** 30.0
- **fco_cylinder_mpa:** 24.0
- **fco_basis:** repo research baseline: M30 cube label x 0.8 (ASSUMED conversion, Material_Catalog/M30_Fe500_Concrete01.json)
- **fyh_mpa:** 500.0
- **fyh_basis:** Fe500 nominal (repo research baseline)
- **eps_co:** 0.002
- **hoop_ultimate_strain:** 0.06
- **hoop_ultimate_strain_basis:** 0.06 is the ultimate-limit-state design value used by Niroomandi et al. 2016 (L072) citing Kowalsky 2000 and NZSEE 2006; IS 1786:2008 introduced a minimum 'total elongation at maximum force' (uniform elongation, the quantity eps_su stands for) of roughly 5 percent for the ductile Fe grades (L077, secondary and not resolved per grade). A WCEE-14 paper uses 0.10 (L071); that is the high sensitivity case. Not a coupon value for the project steel; eps_cu is linear in it
- **hoop_ultimate_strain_sensitivity:** [0.05, 0.06, 0.1]
- **expected_strength_factor_peer_tbi:** 1.3
- **expected_strength_basis:** PEER TBI 2017 Table 4-2 expected concrete strength 1.3 f'c (L046); NOT applied to the nominal baseline, which is the project's design-level choice. tools/compute_concrete_parameter_sensitivities.py quantifies its effect
- **ecu_coefficients:** [1.4, 0.6]
- **ecu_coefficient_basis:** 1.4 is the coefficient printed in the Priestley et al. 1996/2007 form of the Mander energy-balance estimate (read in the CUMBIA guide, Niroomandi et al. 2016 L072 and a WCEE-14 paper); 0.6 is the NZ Assessment Guideline (NZSEE 2017) strain-limit coefficient with a 0.05 cap, tabulated in Shegay et al. 2019 (L073), a conservative assessment value rather than the energy-balance ultimate estimate; the adopted one is a project decision; label results with k
- **storey_height_m:** 3.8
- **clear_length_mm:** 3000.0
- **clear_length_basis:** 95 m / 25 storeys = 3.8 m less an assumed 0.8 m beam depth; lo = max(Dc, lcl/6, 450) is insensitive to this here
- **cover_basis:** template cover_mm taken as CLEAR cover to the outer face of the hoop (ASSUMED)
- **bar_engagement:** every longitudinal bar assumed engaged by a hoop leg or cross-tie
- **hoop_spacing:** NBC Annex A 4.3(b) special-confinement limit min(Bc/4, 8 db, 100 mm)
- **legs:** smallest leg count per direction with leg spacing <= 300 mm (Annex A 4.2.3(d))

## Limits

- The real column reinforcement is not in the repository. Both templates fail the Annex A Cl. 4.2.2 longitudinal-ratio minimum (see `20261201_LITERATURE_CONFINEMENT_REGISTER.md`).
- Cover, beams, beam-column joints and walls are unchanged; wall web stays unconfined.
- If the approved reinforcement register (`APPROVED_FROM_ETABS_DRAWINGS`) is supplied later, rebuild the confined case from it instead of the code-minimum assumption.
