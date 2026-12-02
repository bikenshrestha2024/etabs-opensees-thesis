# Literature device register (FVD and BRB), 2026-12-02

**Status:** `LITERATURE_PARAMETERS_TRANSCRIBED_NOT_CALIBRATED_NOT_VALIDATED`. Gate reached: SOURCE_CHECKED only. Values were transcribed by hand from the PDFs the user supplied and are not wired into any model. Machine-readable copy: `20261202_LITERATURE_DEVICE_REGISTER.json`.

## FVD: Korkmaz & Kirçil (2026), Buildings 16(4), 711, DOI 10.3390/buildings16040711

Eq. (5): F = C|v|^α sgn(v), α = 1 (linear) or 0.3 (nonlinear). Table 4 (units: C in kN·(s/m)^α, stiffness in kN/m):

| Rated force (kN) | C | Stroke limit (cm) | Brace | k_db,NL (kN/m) |
|---|---|---|---|---|
| 100 (catalogue-derived) | 150 | 7.6 | RHS 120×120×5 | 33 095 |
| 250 | 369 | 7.6 | RHS 150×150×6.3 | 58 300 |
| 500 | 738 | 10.2 | RHS 200×200×6.3 | 83 320 |
| 750 | 981 | 10.2 | RHS 200×200×10 | 126 455 |

- k_db,NL is the damper-with-brace stiffness, not a bare Maxwell spring. Mapping it to the OpenSees `ViscousDamper` K is a modelling decision the paper does not make for you.
- The paper models the damper as `ViscousDamper` in a `twoNodeLink` (Section 3.1), the same construction as `components/sections/devices.py`.
- The repo's C = 700 kN·(s/mm)^0.3 device equals 5560 kN·(s/m)^0.3, about 5.7 times the 750 kN device above (981). They are different devices; the repo value is not supported by this table.
- The paper's frames are planar RC frames, not outriggers.

## BRB, Steel02: Guerrero Bobadilla et al. (2025), Soil Dyn. Earthq. Eng. 199, 109700, DOI 10.1016/j.soildyn.2025.109700, Table 5

| fye | Es | Ep | R0 | cR1 | cR2 | a1 | a2 | a3 | a4 |
|---|---|---|---|---|---|---|---|---|---|
| 300 MPa | 200 GPa | 2.0 % of Es (b = 0.02) | 25 | 0.925 | 0.15 | 0.05 | 1.0 | 0.05 | 1.0 |

Same paper, tested specimens (6 identical BRBs, core 12.7×50 mm, Ac 635 mm², Lc 1550 mm, A-36): mean fy 316 MPa, fu 420 MPa; theoretical Py 200 kN, uy 2.9 mm, k 69 kN/mm (measured 66 tension, 67 compression); post-yield stiffness 5 % (tension) and 6 % (compression) of elastic; strain-hardening factor ω up to 1.6; compression overstrength β ≈ 1.2.

- Table 5 is the parameter set the authors used in a 15-storey steel braced-frame study. It is not a fit to the six specimens.
- b = 0.02 is therefore a modelling choice; the measured post-yield ratio is 5–6 %.
- The specimens are small (200 kN). The repo card (Fy 355 MPa, b 0.01, a1 = a3 = 0, 0.002 m², 3 m) is a different, hypothetical brace.

## BRB, ETABS link: İnam & Dindar (2025), Buildings 15(19), 3563, DOI 10.3390/buildings15193563

ETABS "BRB hardening hysteresis" (not OpenSees): core fy 235 MPa, hardening factor 1.3 (1.31 and 1.38 from the two calibration specimens), max and accumulated plastic deformation 7× yield, segment lengths 0.24 / 0.06 / 0.70 of brace length. These belong to the ETABS link model and must not be copied into Steel02.

## Open

- Choosing which literature set the thesis adopts, and mapping k_db,NL to K, is a project decision.
- Applicability to an outrigger installation of the thesis building is not shown by any of these papers.
