# L060 (Chang and Mander 1994, NCEER-94-0006): pass covering the unread sections, with the page coverage ledger

- Date: 2026-12-05. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch, base 17c791f8.
- PDF: three uploads with one sha256, b46a96e143616ba5dae36467fa72007b1ff9f89c64557487c7da2870a5ce4876 (0adaa161, e17b2788 and f8e82fcf copies), 244 scanned pages.
- OCR: tesseract text of every page, made on 2026-12-03 from the same file (`pdftoppm -r 200` then `tesseract --psm 6`). It was reused here; equations were checked on page images rendered in this session.
- Scope: comparison-only literature modules, registry, tests and docs. No production model value, EDB, gravity or seismic-mass case, or NLTHA input was changed (32 supports + 44 shear-wall mesh points, 1.0D+1.0L, NBC 105:2025 Table 5-1, Soil C, 8 records untouched). A passing test is not engineering acceptance.

## Page coverage ledger (PDF page = report page)
Scan order note: PDF pp. 93 to 98 hold report pp. 3-16, 3-15, 3-14, 3-13, 3-12 and 3-11, in reverse order.
Correction (fix round 1): the first version of this ledger said that pp. 2-10 to 2-24, 3-1 to 3-49 and 3-56 to 3-63 had been read closely in the earlier sessions. That was wrong. `20261204_L060_chang_mander_partial_reread.md` line 3 says that only the pages carrying registered or tested equations were viewed. Those ranges were therefore read closely in fix round 1 (same date), and the column "Fix round 1" records it.

| PDF pages | Report pages | Content | First pass 2026-12-05 | Fix round 1 2026-12-05 | Earlier sessions (own records: equation-level only) |
|---|---|---|---|---|---|
| 1-18 | front matter | title, notice, preface, abstract, contents, lists of figures | OCR read pp. 7-13 | pp. 1-6 and 14-18 identified (title, notice, preface, figure lists; no methods) | OCR |
| 19-24 | 1-1 to 1-6 | Ch. 1 introduction, Fig. 1-1 | Fig. 1-1 viewed | **OCR text of every page read** | |
| 25-33 | 2-1 to 2-9 | monotonic steel, Menegotto-Pinto Eqs. 2-1 to 2-44 | pp. 26-33 read closely | p. 25 read | equations |
| 34-49 | 2-10 to 2-25 | cyclic steel rules, Figs. 2-3 to 2-16 | figure pp. 40-46 viewed | **pp. 34-41, 45, 47, 48 OCR read closely; figure pp. 41-44 rendered and read (R and E0 fits)** | equations |
| 50-60 | 2-26 to 2-36 | Sec. 2.4.6, Sec. 2.5, start of Sec. 2.6 | read closely; all pages viewed | | not read |
| 61-82 | 2-37 to 2-58 | Sec. 2.6 to 2.9, Figs. 2-35 to 2-51 | read closely; all figure pages viewed | | equations |
| 83-131 | 3-1 to 3-49 | Sec. 3.1-3.8 | pp. 112, 114 read closely; figure pages viewed | **OCR text of pp. 83-87, 90, 91, 93-101, 105-111, 113, 115-131 read closely; prose lines of figure pp. 88, 89, 92, 102-104 read; pp. 94, 95 and 104 rendered (Eqs. 3-25 to 3-35, Fig. 3-13)** | equations |
| 132-137 | 3-50 to 3-55 | Sec. 3.8.3, 3.9.1, 3.9.2 | read closely | | equations |
| 138-145 | 3-56 to 3-63 | Sec. 3.9.3 to 3.9.5 | figure pages viewed | **OCR text of every page read closely** | equations |
| 146-157 | 3-64 to 3-75 | Sec. 3.9.6, **3.10**, 3.11, 3.12 | read closely; pp. 149, 153-157 viewed | | Sec. 3.10 not read |
| 158 | blank | | checked | | |
| 159-194 | 4-1 to 4-36 | Ch. 4 Secs. 4.1-4.6, Tables 4-1, 4-2 | read closely; equation pages viewed | | partly |
| 195-201 | 4-37 to 4-43 | Figs. 4-11 to 4-17 | viewed; curves not digitized | | not digitized |
| 202 | blank | | | | |
| 203-206 | 5-1 to 5-4 | Ch. 5 summary, conclusions, recommendations | headings | **OCR text of every page read** | |
| 207-228 | 6-1 to 6-22 | references | p. 217 used | searched for Richart (1928, 1929), Yankelevsky and Reinhardt 1987a/b, Panthaki 1991, Collins and Mitchell 1991 | citations |
| 229-244 | | NCEER report list, back matter | not read (no methods or results) | not read | |


Equation coverage check: every numbered equation that the OCR finds on pp. 2-1 to 4-43 was compared with the `[REF L060 Eq. ...]` tags of the L060 modules, the registry and the tests. Equations without a tag were read on 2026-12-05 and are listed below: derivation steps 2-8 to 2-13 and 2-25 to 2-41, Eqs. 3-63, 3-64, 3-71 and 3-72 (confinement, delegated to `mander_confinement`), 3-109 to 3-123, 4-94 to 4-106, 4-126 to 4-129 and 4-134 to 4-136.
Status: **READ_IN_FULL**. On 2026-12-05 (first pass plus fix round 1), every page that carries methods, equations, tables or results was opened, as OCR text or as a rendered image, and read. The ledger rests on this session, not on the earlier records. Exceptions: result curves were viewed but not digitized (apart from the end values of Fig. 3-13 used in one test), and only parts of the reference list and the front matter were read; neither holds methods.

## Clause index, Eqs. 4-1 to 4-166 -> code (components/sections/)
- 4-1 to 4-21: `column_rc_cola...section_response` (plane-section strain and section integrals). Tangent terms 4-6 to 4-20 are checked by finite differences.
- 4-22 to 4-35: `strip_integral_parabolic`. The printed general sum Eq. 4-32 with Eq. 4-31 was verified in this session.
- 4-36 to 4-41: `strip_integrals_linear_width`. Eq. 4-38 as printed lacks b0 (registered discrepancy); the code uses b0.
- 4-42 to 4-51: `section_response`, which now calls `strip_integrals_linear_width` instead of a second copy of the formulas. No Eq. 4-52 is printed.
- 4-53 to 4-63: `biaxial_section_response`; 4-57: `newton_biaxial`.
- 4-64 to 4-84: `interp_coefficients`, `element_integrals`.
- 4-85 to 4-93: `element_explicit_sums`. 4-94 to 4-102: section totals in `biaxial_section_response` (REF added).
- 4-103 to 4-107: `deflection_from_moment_curvature` (REF extended to 4-104 to 4-106). 4-108 to 4-116: plastic hinge and elastic shear functions (both `column_rc_cola` and `shear_cist` modules).
- 4-117 to 4-121: `shear_cist...elastic_shear_deflection_cracked_in_hinge`, `..._beyond_hinge`, `cracked_shear_stiffness_park_paulay`, `cracked_shear_stiffness_90`, `hoop_volumetric_ratio`.
- 4-122 to 4-125: `shear_zone_lengths`, `elastic_shear_deflection_zones`, `inelastic_shear_deflection`. Tested in this session: these agree with 4-117 and 4-121.
- 4-126 to 4-136: `cist_forces` (forces), `strut_tie_strains` (4-132, 4-133), `strut_tie_shear_correction` (4-130, 4-131).
- 4-137 to 4-139: `shear_force`. 4-140 to 4-145: `average_longitudinal_strain` (Eq. 4-142 used as printed) and the new `average_strain_location` (step c.1(i)).
- 4-146 to 4-153: `cist_forces`, `solve_transverse_strain`, `solve_shear_distortion`. 4-154: `total_deflection`, `solve_p_delta`. p. 4-29 solver: `solve_secant_regula_falsi`.
- 4-155 to 4-166: `crack_angle_modes`, `crack_angle`, `minimum_crack_angle`, `long_ratio`, `transverse_ratio`.

## Edits
- `verified_source_values.py`: 16 DIRECT_PUBLISHED `chang_mander1994.verification.*` keys and 8 DOCUMENTED_DISCREPANCY `chang_mander1994.discrepancy.label.*` LOCATOR keys in the first pass (listed in the task report). Count on 2026-12-06 after fix round 1: 18 `verification.*` (DIRECT_PUBLISHED) and 17 `discrepancy.label.*` (DOCUMENTED_DISCREPANCY) keys.
- `concrete_cyclic_rules_chang_mander_1994.py`: new `critical_strain_roots_from_spalling`, which inverts Eq. 3-129 and returns all roots.
- `concrete_chang_mander_1994.py`: new `concrete07_inputs_from_equations` and `concrete07_inputs_aycardi`. Inputs the report does not print are returned as None.
- `column_rc_cola_chang_mander_1994.py`: new `average_strain_location`. `section_response` now delegates to `strip_integrals_linear_width` (duplicate removed). REF tags extended.
- `steel_cyclic_chang_mander_1994.py`: `limiting_case_stress` delegates to `transition_curve_stress`, since Eq. 2-42 is the same curve as Eq. 3-120 (duplicate removed).
- The over-claiming record `20261203_chang_mander_L060_complete.md` was renamed to `20261203_chang_mander_L060_partial_pass.md`, with a corrected title and a correction note. A correction line was also added under the "full read" heading of `20261203_brb_peer_papers_L013_L055_L043.md`.
- Docs guides of the four modules, the regenerated register, the code map and the remaining list, and the L060 index row (READ_IN_FULL) were updated.
- Tests: `tests/test_l060_remaining_read_20261205.py` (15 tests in the first pass; 19 after fix round 1).

## Discrepancies recorded, not resolved
Eq. 4-38 has no b0 on its first term. Eq. 4-142 has L_cr in the denominator (with L it would equal M_cr). No Eq. 4-52 is printed, and the heading reads "4-3". Karsan and Jirsa is dated 1960 on p. 3-67 and 1969 elsewhere. The captions of Figs. 2-44 and 2-48 do not match their panels. p. 2-9 cites a non-existent Sec. 3.6.3. The column program is called RC-COLA on p. 4-1 and UB-COLA elsewhere.

## Fix round 1 (2026-12-05, after review)
- Pages read closely: PDF pp. 19-24 (Ch. 1), 25, 34-48 (Sec. 2.4 cyclic steel rules), 83-131 (Secs. 3.1-3.8), 138-145 (Secs. 3.9.3-3.9.5) and 203-206 (Ch. 5). Rendered and viewed: pp. 41-44 (Figs. 2-7 to 2-10), 94, 95 (Eqs. 3-25 to 3-35) and 104 (Fig. 3-13).
- Checked as read and found consistent (no new key needed):
  - The psi and MPa pairs of Eqs. 3-19 to 3-35, 3-42 and 3-43 (a test checks them).
  - The Collins-Mitchell ft equals two thirds of Carreira-Chu, as the report states on p. 3-36 (tested).
  - Kabaila peak at x = 1.1333 and minimum near x = 3 (already tested).
  - Eq. 3-80 = Eq. 3-79 at 30 MPa (3.76 rounds to 3.8).
  - Eq. 2-63 and 2-64 agree with Figs. 2-7a to 2-10a.
  - Partial-loop Eqs. 3-91 to 3-108 and Rules 3, 4, 7 to 10 and 13 (Eqs. 3-170 to 3-190) agree with the existing modules.
- Registered:
  - DIRECT_PUBLISHED: `verification.sec2_4.fy_reinforcing` (53 ksi), `verification.sec2_4.fy_threadbar` (123 ksi), `steel.applicability.fy_min` (50 ksi), `steel.applicability.fy_max` (120 ksi), `unconfined.initial_over_secant_min` (1.10, p. 3-18; Mander et al. 1984 use 1.1) and `unconfined.initial_over_secant_max` (1.18).
  - DOCUMENTED_DISCREPANCY LOCATORs:
    - `eq_3_13_cited_for_sargin` (p. 3-27).
    - `eq_3_11_cited_for_popovics` (p. 3-27).
    - `section_2_cited_for_concrete` (p. 1-5).
    - `fig_2_7_R_floor`: the fitted R lines of Figs. 2-7b, 2-8b and 2-9b stop at 1, while Eqs. 2-65 and 2-66 print no floor; the code follows the equations.
    - `fy_range_p2_1`: p. 2-1 states 50 to 120 ksi, but the figures print 123 ksi.
- Not registered (descriptive, no function uses them):
  - Kent-Park sustained 0.2 f'c (p. 3-25).
  - g1 = 0.45 to 0.55 of Carreira and Chu (p. 3-36); its midpoint reproduces the registered 6 sqrt(f'c) psi.
  - Threadbar ultimate strength 160 ksi (p. 1-3).
  - Spooner and Dougill (1975), named only as a regression source (p. 3-56).
  - The title page dates the report March 14, 1994, whereas the index row's publication field is 1994-06 (probably the issue date). The field was left as it is.
- Applicability noted: Tsai r of Eq. 3-45 drops below 1 for f'c < 15.08 MPa. Fig. 3-13 starts at 2000 psi (13.8 MPa), where r = 0.77.
- Code: `concrete07_inputs_aycardi` local names corrected (no behaviour change). The `transition_curve_stress` REF now cites both Eqs. 3-120 to 3-123 and 3-145 to 3-149 (the same curve, general and concrete notation).
- Registry attributions corrected: Panthaki (1991) is cited from the Sec. 2.7 text (p. 2-41), not from the figure. For Yankelevsky and Reinhardt, the caption prints 1987 and the text and references give 1987b.
- Tests:
  - The tautological limiting-case equality test was replaced by a hand value of Eq. 2-42 (73.20564).
  - The amplitude retyping test was removed.
  - The Sec. 3.10 test now calls `strain_at_peak`.
  - Two tests now name what they catch.
  - Five new tests: psi/MPa pairs (mutation-checked: Hungarian 5540 fails), Fig. 3-13 end values, the ft two-thirds ratio, the initial/secant band, and Eq. 2-66 without the figure floor.

## Cleanup round (2026-12-06, task 1 re-review minors)
- The Yankelevsky and Reinhardt (1987a/b) reference-list entries are on p. 6-19 (PDF p. 225), not p. 6-21; corrected in the chang_mander1994.verification.sec3_10.yankelevsky1987.ft meaning and in the regenerated register CSV/MD.
- Index L060 wording changed from 'every page opened in that session' to 'every page carrying methods, equations, tables or results opened in that session' (pp. 229-244 not read; front matter and references partial, as listed above).
- Edits counts above updated.
