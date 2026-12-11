# Edit evidence: NLTHA minimum-data survey (2026-12-09)

- Model: UNKNOWN (not observed in this session).
- Preflight acknowledged before editing: 32 supports plus 44 shear-wall mesh points; full gravity 1.0D+1.0L is separate from the NBC 105:2025 Table 5-1 seismic weight; source EDB untouched.
- Environment: SOFTWARE_ONLY (Linux). No ETABS or OpenSees run. Status: SOURCE_CHECKED only.

## Changes
- `components/sections/verified_source_values.py`: Task 15 block (damping, anchor modes, record count, Newmark pair, slab inertia fractions, Psi range, gauge length) and two DOCUMENTED_DISCREPANCY entries (damping stiffness basis, gravity factor). No existing key or default changed.
- `components/sections/modelling_validation_literature.py`: `damping_survey`, `damping_basis_conflict`, `zapata2025_slab_inertia_fractions`.
- `tests/test_nltha_priority_data_20261209.py` (new, written first; 11 tests; ties the literature to `DEFAULT_INHERENT_DAMPING_RATIO`).
- `LITERATURE/MASTER_LITERATURE_INDEX.csv`: second-pass depth notes on L139, L150, L152, L153, L154, L155; L153 and L155 now PARTLY READ.
- `docs/review/20261209_NLTHA_MINIMUM_DATA_PRIORITY.md`.

## Limits
No paper read in full. The repo default damping was only compared with the papers; nothing was run natively.

## Addendum: user recommendations (same day)
- Gravity stays 1.0 D + 1.0 L with no seismic factor; seismic weight follows NBC 105:2025 clause 5.2. Added a test that no code reads the L153 gravity key.
- `components/sections/verified_source_values.py`: Task 16 (Altieri 2018 alpha ends, force reduction, target probability; Tan 2014 alpha 0.51).
- `components/sections/modelling_validation_literature.py`: `fvd_alpha_bracket`, `alpha_in_fvd_bracket`, `rayleigh_modal_difference`, `record_plan_status`.
- `tests/test_user_recommendations_20261209.py` (written first, 6 failed then pass).
- Unverified items kept out of the values: Saxena 2023, Baker 2007, NBC 2020 section 9.3.2 via a secondary copy, the Springer-wide novelty claim.

## Addendum 2: Tan optimum, DOIs, edition
- Correction: `tan2014.alpha.example` was wrong (0.51 is the outrigger position in Tan 2014). Replaced by `tan2014.position.example`; Table 2 values added (10 keys).
- `damped_outrigger_analysis.py`: `tan2014_f/mode/optimum/p/cd_from_c/c_from_cd/tune_cd`, `equivalent_linear_cd`. Eq. 29 transcribed from the rendered PDF page and validated against Table 2.
- Tests: `tests/test_tan2014_cd_tuning_20261209.py` (written first, 9 failed then pass); `NbcEditionInCode` guard in `tests/test_user_recommendations_20261209.py`.
- DOIs (Crossref): Saxena = L058, 10.1007/s42107-022-00507-y, print 2023; Baker 2007 = 10.1785/0120060255.
- Not done: thesis Cd value (needs native model inputs).

## Addendum 3: Baker 2007 (L164)
- Uploaded PDF read in full (16 pages); Crossref confirmed (10.1785/0120060255, 1159 citations on 2026-12-09). Index row L164 added.
- `verified_source_values.py`: Task 17, 20 `baker2007.*` keys (Eq. 3 and Eq. 5 coefficients, thresholds, counts). A test caught my first PGV-floor entry (30 mm/s instead of 300 mm/s) before commit.
- `modelling_validation_literature.py`: `baker2007_pulse_indicator`, `_pulse_class`, `_directivity_pulse`, `_expected_pulse_period_s`.
- `tests/test_baker2007_pulse_20261209.py` (written first; 9 failed, then pass).
- Not done: wavelet extraction (no pywt, no records to validate). Table 1 (91 records) not transcribed.
