# kolozvari_validation_specimens.py

[REF L047] Kolozvari et al. 2021 (Table 2) and [REF L007] Kolozvari et al. 2023 (Tables 1 to 3). Validation data, comparison-only.

## Contents
`u_wall` (TUA to TUD), `c_wall_tuc`, `box_wall` (SD-06-00, SD-06-45), `convergence_report`.

## Notes
- Not stored: bar yield strengths per specimen and boundary layouts (table layout ambiguous in the PDF), runtimes (machine dependent).
- Convergence rates are the authors' implementation, not this repository's solver.
- Tests: `TestKolozvariSpecimens`.
