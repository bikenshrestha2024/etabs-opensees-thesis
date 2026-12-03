# L060 column gaps: shear zones, crack angle, outer loops, biaxial bending (2026-12-03)

- Model label: UNKNOWN (not observed in this session).
- Source pages read as rendered images of the L060 PDF (OCR of the whole 244-page report made for page lookup): pp. 4-9 to 4-14 (biaxial), 4-20/4-21 (zones), 4-28/4-29 (steps c.7-c.9, Eq. 4-154), 4-30 to 4-32 (Eqs. 4-155 to 4-166); steel pp. 2-12, 2-15, 2-24.
- Changed: components/sections/column_rc_cola_chang_mander_1994.py (new functions, docstring), steel driver docstring (two interpretations now page-confirmed, one condition restated), docs page, new test file tests/test_column_rc_cola_gaps_chang_mander_1994_20261203.py (23 tests, written first, 23 failed before implementation).
- Finding: Eq. 4-61 to 4-63 tangent is not the exact Jacobian of the interpolated forces (curvature block differs about 2e-3, step independent); kept as printed, tested with a documented tolerance.
- Not done: Ji TSW2 neutral axis (compressive strain and bar layout not printed), L004 trained GPR (authors' Appendix unreachable), Eq. 2-111 fy unit (not printed), comparison with the report's figures, UB-COLA as a whole.
- Added LITERATURE/UPLOADED_PDF_INVENTORY_20261203.csv (102 files, 61 distinct by hash); unmatched files carry UNVERIFIED title-token candidates only.
