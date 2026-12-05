# kolozvari_validation_specimens.py

[REF L047] Kolozvari et al. 2021 (Table 2) and [REF L007] Kolozvari et al. 2023 (Tables 1 to 3). Validation data, comparison-only.

## Contents
`u_wall` (TUA to TUD), `c_wall_tuc`, `box_wall` (SD-06-00, SD-06-45), `convergence_report`, and (added 2026-12-05, [REF L043] Kolozvari, Orakcal and Wallace 2018, Tables 1 and 2) `kolozvari2018_specimen` (RW2, B8, RW_A20_P10_S63, RW_A15_P10_S78, col1, col2) with `kolozvari2018_axial_ratio_check`.

## Notes
- Not stored: bar yield strengths per specimen and boundary layouts (table layout ambiguous in the PDF), runtimes (machine dependent).
- Convergence rates are the authors' implementation, not this repository's solver.
- Tests: `TestKolozvariSpecimens`.
- L043 (2018) data: `rho_v` is the BOUNDARY ratio for walls and the vertical ratio for columns, `rho_h` the web or transverse ratio, as printed; the B8 web vertical ratio (0.29 percent) and its 305 mm boundary thickness are not registered. All 52 `kolozvari2018.*` values were re-checked on the page image of Tables 1 and 2 (p. 10 of the supplied PDF). The recomputed N/(Ag f'c) agrees with the printed ratio within 0.5 percent for RW2, RW-A20, RW-A15 and col2. DOCUMENTED DISCREPANCY: col1 prints a 635 mm diameter together with 24 in (609.6 mm), and the recomputed ratio is 0.0725 (635 mm; 0.079 for 609.6 mm) against the printed 0.070; the 635 mm value is the one registered. Specimen properties are validation data, not parameters of the thesis building; tests: `tests/test_kolozvari_2018_l043_consumer_20261205.py`.
