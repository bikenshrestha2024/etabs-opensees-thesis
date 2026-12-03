# 2026-12-03 L060 RC-COLA section and column procedure

Model: UNKNOWN (not observed).

Changed
- New `column_rc_cola_chang_mander_1994.py` (Eqs. 4-1 to 4-51 section fiber analysis, p. 4-29 secant/regula-falsi solver, steps a.1-a.4, Eqs. 4-107 to 4-116, 4-137/4-138, CIST Eqs. 4-130 to 4-153), docs page, README entry, tests.

Findings (root causes)
- First implementation dropped the factor 2/3 on the local first moment (OCR had lost it); the closed-form EI/M tests failed, the page render confirmed Eqs. 4-43/4-45.
- Two test expectations were wrong (origin-shift sign; Eq. 4-138 form).

Not done
- Biaxial bending, Eq. 4-123 crack length, Eqs. 4-155 to 4-165 crack angle, gamma outer loop, comparison against report figures.
