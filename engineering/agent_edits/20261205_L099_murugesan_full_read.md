# 2026-12-05 L099 Murugesan Reddiar 2009 (Texas A&M MSc thesis): page-by-page read, closed forms, Sec. 2.4 hand tables

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: /mnt/user-data/uploads/ffb3bc05-MURUGESAN-REDDIAR-THESIS.pdf, sha256 f6ee931f874de17b234a386f11d549f1630d81bcca721cdc3f6e80b8c8f98ca7, 112 PDF pages (printed page = PDF page - 10 from p. 11 on). Text-based PDF (no OCR needed).

## Coverage ledger (PDF page numbers)
- Text (pdftotext -layout) read for every page 1-112.
- Viewed as page images (90 dpi) because the text layer mangles or drops the equation glyphs (they are not raster images; pdfimages finds raster images only on PDF 53 and 65):
  16, 17, 18, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34 (Sec. 1 review, Eqs. 1-76), 35 (Table 1), 37, 39, 40 (Eqs. 77-86),
  41, 42 (Eqs. 87-99), 44 (Sec. 2.2), 45, 46, 47 (Eqs. 100-118), 49, 50 (Eqs. 119-131), 51, 52 (Sec. 2.4 example inputs), 54 (Tables 3-4),
  70 (Eqs. 132-135, timber values), 73, 74 (Eqs. 136-153), 75 (alpha 0.80, beta 0.67; Sec. 3.4 inputs).
- Viewed as page images, figures: 19, 20, 21 (Fig. 1a-f), 38 (Fig. 2), 43 (Figs. 3-4), 48 (Fig. 5), 53 (Figs. 6-7), 57 (Figs. 8-9), 65 (Fig. 10),
  71 (Figs. 11-12), 77 (Fig. 13), 80 (Fig. 14), 90, 91, 92 (Appendix I-II, Figs. 15-16).
- Read as text only: 1-15 (front matter, Sec. 1.1-1.3), 36 (Table 2, all numbers in the text layer), 55, 56 (Tables 5-8, all numbers in the text layer),
  58-64, 66-69, 72, 76, 78, 79 (Sec. 3 prose, no equations), 81-84 (Sec. 4), 85-89 (references), 93-111 (Appendix III MATLAB listings, plain text), 112 (vita).
- Every page carrying methods, equations, tables or results was opened (equation pages as images; the table pages 36, 55, 56 have every number in the text layer). Marked READ_IN_FULL.

## Verification of the values registered before this task
- Eqs. 90-96 constants (eps_co 0.0015 + f'c/70000, Ec 5000 sqrt f'c, eps_cc slope 5, fcu 12 + f'c(K-1), eps_sp 0.012 - 0.0001 f'c, x_u = 5): match print (PDF 41-42).
- eps_c1 0.0036: text after Eq. 99 (PDF 42) "(= 0.0036)" - match. ef offset 0.004: listing only (PDF 99 and 102 = printed pp. 89 and 92) - confirmed; Fig. 8 (PDF 57) confined curve ends near 0.038, consistent with eps_cu + 0.004 = 0.03775.
- Timber values (50, 0.005, 30, 0.012, 0.15, 10700; 40, 0.005, 20, 0.0075, 0.01, 9000) and alpha 0.80, beta 0.67: match (PDF 70, 75, 84).
- Sec. 3.4 inputs (b 500, cover 25, fc 30, eps_co 0.002, eps_c1 0.0036, fc1 12, eps_sp 0.007, Ec 27000, steel 430/200000/650/0.12/0.012/8000, db 25, fyh 430, ds 12, s 100): match (PDF 75).
- Locator page numbers in the old keys are printed page numbers (p. 31-32), not PDF pages; left as is.

## Added
- Register: murugesan2009.tension.fraction_of_compression (Sec. 2.2), steel.eq130.r / .q (Eq. 130), example24.* (21 Sec. 2.4 inputs), discrepancy.* (3).
- `concrete_murugesan2009.py`: `stress_block_closed_form` (Eqs. 105-118, same form as Eqs. 140-153), `steel_stress_eq130` (Eqs. 130-131), `section_2_4_inputs`, `section_2_4_hand_row` (Tables 3-8). Existing functions unchanged.
- Tests: tests/test_task5_l099_l100_l045_full_read.py::TestMurugesanFullRead (17 cases incl. parametrised at commit 621107ab; 22 after the fix round). Closed forms = exact integrals to 1e-10 on all four branches (concrete unconfined/confined, timber compression/tension); Tables 4-8 alpha/beta at the exact strains; Tables 3-8 P and M, Tables 4-8 cover and confined forces, and steel stresses of Tables 3-8 (Table 3 and 5-8 added in the fix round) reproduced to the printed digits; steel forces asserted for Table 4.

## Documented discrepancies
1. Appendix stress-block listing (printed pp. 96-99 = PDF 106-109; confined terms on PDF 108-109) omits K in the confined post-peak terms; Table 8 (alpha 0.9475, beta 0.9257) follows the printed Eqs. 107-114.
2. Tables 7-8 cover/core rows print alpha 0.2898, beta 1.3341 and strain -0.0090 (values at eps_sp) while the forces use the actual strain.
3. Eqs. 100/103 normalise by f'c; closed forms, Eq. 128 and the tables normalise confined concrete by f'cc = K f'c. `stress_block` keeps fc_ref = f'c by default (no behaviour change); pass K f'c to compare.
4. Rounding only (not registered as discrepancies): Sec. 2.4 eps_co 0.0019 (Eq. 91: 0.001929) and Ec 27387 (Eq. 92: 27386.1).

Status: comparison-only module; no production model value changed. No NLTHA or native acceptance claimed.

## Fix round (2026-12-05, after review .superpowers/sdd/plan2/task-5-review.md)
- Index row L099: Title, Authors, Journal_or_report and date corrected from the title page (PDF pp. 1-2): 'Stress-Strain Model of Unconfined and Confined Concrete and Stress-Block Parameters', Madhu Karthik Murugesan Reddiar (supervisor John B. Mander), MSc thesis, Texas A&M University, 2009-12; no DOI printed, none added.
- Module docstring: the stale 'not compared' limitation replaced (the printed closed forms are coded and compared).
- Page-number corrections above (listing pages; equation glyphs, not images; test case count).
- Reviewer note: the reviewer viewed Tables 3-8 (PDF 54-56) as images and found the text-layer numbers used in the tests faithful; Tables 2 and 5-8 remain text-layer reads in this ledger.
