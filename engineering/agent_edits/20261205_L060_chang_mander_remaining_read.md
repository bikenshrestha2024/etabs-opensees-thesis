# L060 (Chang and Mander 1994, NCEER-94-0006): pass covering the unread sections, with the page coverage ledger

- Date: 2026-12-05. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch, base 17c791f8.
- PDF: three uploads with one sha256, b46a96e143616ba5dae36467fa72007b1ff9f89c64557487c7da2870a5ce4876 (0adaa161, e17b2788 and f8e82fcf copies), 244 scanned pages.
- OCR: tesseract text of every page, made on 2026-12-03 from the same file (`pdftoppm -r 200` then `tesseract --psm 6`). It was reused here; equations were checked on page images rendered in this session.
- Scope: comparison-only literature modules, registry, tests and docs. No production model value, EDB, gravity or seismic-mass case, or NLTHA input was changed (32 supports + 44 shear-wall mesh points, 1.0D+1.0L, NBC 105:2025 Table 5-1, Soil C, 8 records untouched). A passing test is not engineering acceptance.

## Page coverage ledger (PDF page = report page)
Scan order note: PDF pp. 93 to 98 hold report pp. 3-16, 3-15, 3-14, 3-13, 3-12 and 3-11, in reverse order.

| PDF pages | Report pages | Content | This session (2026-12-05) | Earlier sessions (records 2026-12-03/04) |
|---|---|---|---|---|
| 1-18 | front matter | title, abstract, contents, lists | OCR read pp. 7-13 (abstract, contents) | OCR |
| 19-24 | 1-1 to 1-6 | Ch. 1 introduction, Fig. 1-1 | headings skimmed; Fig. 1-1 viewed | read (OCR) |
| 25-33 | 2-1 to 2-9 | monotonic steel, Menegotto-Pinto Eqs. 2-1 to 2-44 | OCR read closely pp. 26-33 (Sec. 2.3.1-2.3.2) | equations on rendered pages, implemented |
| 34-49 | 2-10 to 2-25 | cyclic steel rules, Figs. 2-3 to 2-16 | equation list skimmed; figure pp. 40-46 viewed | read, implemented (Eqs. 2-45 to 2-80) |
| 50-60 | 2-26 to 2-36 | Sec. 2.4.6, **Sec. 2.5** verification Figs. 2-17 to 2-34, start of Sec. 2.6 | **OCR read closely; all pages viewed as images** | Sec. 2.5 not read |
| 61-64 | 2-37 to 2-40 | Sec. 2.6 damage Eqs. 2-86 to 2-105, Fig. 2-35 | OCR read | rendered pages checked, implemented |
| 65-81 | 2-41 to 2-57 | **Sec. 2.7** Eqs. 2-106 to 2-110, Figs. 2-36 to 2-51, start of Sec. 2.8 | **OCR read closely; all pages viewed (Figs. 2-44 and 2-48 at full size)** | equations only; figures not read |
| 82 | 2-58 | Eq. 2-112, Sec. 2.9 conclusions | OCR read | read |
| 83-131 | 3-1 to 3-49 | Sec. 3.1-3.8 review, Tsai, confinement, tension, softening, dynamic, partial loops, transition curve | equation list skimmed for all pages; pp. 112, 114, 132, 133 read closely; figure pp. 84, 88, 89, 92, 98, 102-104, 110, 115, 121, 123, 125, 128 viewed | equations on rendered pages, implemented and registered |
| 132-148 | 3-50 to 3-66 | Sec. 3.8.3 transition curve, Sec. 3.9 Rules 1 to 15 | pp. 132-137 and 146-148 OCR read closely; pp. 138-145 equation list skimmed; figure pp. 135, 139-141, 143, 145, 147, 148 viewed | read, implemented (Eqs. 3-124 to 3-201) |
| 149-157 | 3-67 to 3-75 | **Sec. 3.10** verification Figs. 3-34 to 3-42, Sec. 3.11-3.12 | **OCR read closely; pp. 149 and 153-157 viewed at full size** | Sec. 3.10 not read; Sec. 3.11 equations read |
| 158 | blank | | checked (empty OCR) | |
| 159-176 | 4-1 to 4-18 | Sec. 4.2-4.3 Eqs. 4-1 to 4-102, Sec. 4.4.1-4.4.3 | OCR read closely; pp. 165, 166, 167, 173 viewed (Eq. 4-38 zoomed) | partly verified |
| 177-189 | **4-19 to 4-31** | Park-Paulay shear Eqs. 4-117 to 4-125, CIST Eqs. 4-126 to 4-158, solver strategy | **OCR read closely; pp. 177 and 186 viewed** | spot checks only |
| 190-194 | 4-32 to 4-36 | Eqs. 4-159 to 4-166, Sec. 4.5 text, Tables 4-1 and 4-2, Sec. 4.6 | OCR read; p. 191 (tables, Fig. 4-10) viewed | tables registered |
| 195-201 | 4-37 to 4-43 | Figs. 4-11 to 4-17 (column comparisons) | viewed (montage); curves not digitized | not digitized |
| 202 | blank | | | |
| 203-206 | 5-1 to 5-4 | Ch. 5 summary, conclusions | headings skimmed | read |
| 207-228 | 6-1 to 6-22 | references | p. 217 used (Karsan and Jirsa year) | used for citations |
| 229-244 | | NCEER report list, back matter | not read (no methods or results) | not read |

Equation coverage check: every numbered equation that the OCR finds on pp. 2-1 to 4-43 was compared with the `[REF L060 Eq. ...]` tags of the L060 modules, the registry and the tests. Equations without a tag were read in this session and are listed below: derivation steps 2-8 to 2-13 and 2-25 to 2-41, Eqs. 3-63, 3-64, 3-71 and 3-72 (confinement, delegated to `mander_confinement`), 3-109 to 3-123, 4-94 to 4-106, 4-126 to 4-129 and 4-134 to 4-136.
Status: **READ_IN_FULL** across the three sessions. Every page that carries methods, equations, tables or results has been read. Result figures were viewed but not digitized. Pages 3-1 to 3-49, 3-56 to 3-63 and 2-10 to 2-24 were read closely in the earlier sessions; this session only skimmed them (equation lists, figure pages).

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
- `verified_source_values.py`: 16 DIRECT_PUBLISHED `chang_mander1994.verification.*` keys and 8 DOCUMENTED_DISCREPANCY `chang_mander1994.discrepancy.label.*` LOCATOR keys (listed in the task report).
- `concrete_cyclic_rules_chang_mander_1994.py`: new `critical_strain_roots_from_spalling`, which inverts Eq. 3-129 and returns all roots.
- `concrete_chang_mander_1994.py`: new `concrete07_inputs_from_equations` and `concrete07_inputs_aycardi`. Inputs the report does not print are returned as None.
- `column_rc_cola_chang_mander_1994.py`: new `average_strain_location`. `section_response` now delegates to `strip_integrals_linear_width` (duplicate removed). REF tags extended.
- `steel_cyclic_chang_mander_1994.py`: `limiting_case_stress` delegates to `transition_curve_stress`, since Eq. 2-42 is the same curve as Eq. 3-120 (duplicate removed).
- The over-claiming record `20261203_chang_mander_L060_complete.md` was renamed to `20261203_chang_mander_L060_partial_pass.md`, with a corrected title and a correction note. A correction line was also added under the "full read" heading of `20261203_brb_peer_papers_L013_L055_L043.md`.
- Docs guides of the four modules, the regenerated register, the code map and the remaining list, and the L060 index row (READ_IN_FULL) were updated.
- Tests: `tests/test_l060_remaining_read_20261205.py` (15 tests).

## Discrepancies recorded, not resolved
Eq. 4-38 has no b0 on its first term. Eq. 4-142 has L_cr in the denominator (with L it would equal M_cr). No Eq. 4-52 is printed, and the heading reads "4-3". Karsan and Jirsa is dated 1960 on p. 3-67 and 1969 elsewhere. The captions of Figs. 2-44 and 2-48 do not match their panels. p. 2-9 cites a non-existent Sec. 3.6.3. The column program is called RC-COLA on p. 4-1 and UB-COLA elsewhere.
