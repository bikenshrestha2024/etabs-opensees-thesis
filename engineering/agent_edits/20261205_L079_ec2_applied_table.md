# 2026-12-06 L079 'EN 1992-1-1 Table 3.1' as supplied = eurocodeapplied.com concrete design properties printout (SECONDARY): page ledger, register entries, tests

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (as in the L069 record). 32 physical supports + 44 mesh points; gravity 1.0D+1.0L; NBC Table 5-1 seismic weight. No default changed; EDB untouched.

Source: /mnt/user-data/uploads/6fc84bf5-L079_Eurocode_table.pdf, sha256 0aa876e5f1ebfcd88b33e23b3e111532d34c758b268a0a22791ee5a98be72703, 5 pages, producer 'Microsoft: Print To PDF', title 'Table of concrete design properties (fcd, fctm, Ecm, fctd) - Eurocode 2', date field 'Sat Dec 05 2026', no text layer. It is a browser printout of https://eurocodeapplied.com/design/en1992/concrete-design-properties, which states 'According to EN 1992-1-1:2004+AC:2010 Sections 3.1.2, 3.1.3, 9.2.1.1(1)'.
Also read: the same page live via WebFetch (2026-12-06, two fetches: full table; verbatim C55-C90 and rho rows). WebFetch returns a model summary of the page text, not raw HTML; every number taken from it is checked by hand against the page's own printed formulas in the tests.

## IDENTITY / PRIMARY-SOURCE STATUS
- The index row L079 describes 'EN 1992-1-1 Table 3.1 ... eps_c1 = 0.7 fcm^0.31'. The supplied PDF is NOT the primary standard table; it is the same secondary web page. The primary EN 1992-1-1:2004 Table 3.1 was searched for in /mnt/user-data/uploads by file name and PDF title (only the 2023 edition, L068, and this printout exist): primary table NEEDS_CONTEXT. The 2023 edition (L068, already registered as en2023.*) agrees on fcm = fck + 8 and fctm = 0.3 fck^(2/3) up to C50 (register builder MATCH) but uses different Ecm and above-C50 fctm forms (newer edition, not a contradiction).
- Neither the printout nor the page prints eps_c1 or eps_cu: concrete_grade.EN1992_EPS_C1_COEFFICIENTS (0.7, 0.31, 2.8) remains unverified by this source.

## Coverage ledger (supplied 5-page printout opened in full; index marker PARTIAL because the primary EN 1992-1-1 Table 3.1 the row names was not supplied)
- All 5 pages opened as images at 110 dpi (no text layer). p. 1: header, input fyk 500, gamma_c 1.5, table rows fck, fck,cube, fcm, fctm, Ecm for C12/15-C50/60; p. 2: fcd (alpha_cc 1.00 and 0.85), fctd rows, general properties table, Notes 1-4; p. 3: Notes 5-6, Details (fck, fck,cube, fcm, fcd, fctm formulas); p. 4: fctk, fctd, Ecm formula and aggregate factors, Poisson, thermal, rho_min, rho_w,min formulas; p. 5: Expression (9.4) and footer.
- The printout's scroll box hides classes C55/67-C90/105 and the rho_min/rho_w,min rows: those come from the live page only (locator says so).

## Registered (prefix ec2_applied., 158 keys, class SECONDARY_REFERENCE_ONLY)
14 classes x (fck, fck_cube, fcm, fctm, Ecm, fcd_acc100, fcd_acc085, fctd, rho_min %, rho_w_min %); page formulas (fcm offset 8, 0.30 fck^(2/3), 2.12 ln(1 + fcm/10), 0.7/1.3 fractiles, 22000 (fcm/10)^0.3, aggregate factors 0.9/0.7/1.2, nu 0.2/0.0, gamma_c 1.5, fyk 500, 0.26/0.0013, 0.08); identity key.

## Repo cross-checks (no production change)
- concrete_grade.EN1992_CLASSES (typed earlier from secondary tables): all 21 cells (C20/25-C50/60 fck, cube, fctm) MATCH (register builder).
- concrete_grade.CYLINDER_FACTOR 0.8 (ASSUMED) lies inside the class ratios 0.778-0.833 for C20/25-C50/60: consistent, still an assumption (EN cube vs IS 150 mm cube, characteristic values, not a project test).
- fctm above C50: page (2004) 2.12 ln(...) = fib2010.fctm.coeff_gt_C50 MATCH; en2023 uses 1.1 fck^(1/3) (edition difference, both already registered).

## Tests (class TestEC2AppliedTable)
Every cell of every class recomputed from the page's printed formulas (rejects the 2023 Ecm form and gamma_c 1.15); EN1992_CLASSES agreement and cylinder-factor range; no eps key under L079.

Status: secondary reference values only; no production change; primary Table 3.1 NEEDS_CONTEXT.

## Cleanup round (2026-12-06, task 10 review Important 2)
- Every WebFetch-only cell (C55/67-C90/105, all rho rows: 68 keys) now carries in its REGISTER locator: 'WebFetch 2026-12-06 MODEL SUMMARY of the page, not verbatim page text; formula-consistent only'. The formula tests show internal consistency only; they cannot tell a transcribed value from one recomputed by the summarising model.
- The five C55-C90 cube strengths (67/75/85/95/105) are not formula-derivable. They equal fib MC2010 Table 5.1-3 (L066, fib2010.t513.*; same class names, a different code), and the meaning says they are NOT verified against EN 1992-1-1:2004 (primary not supplied). New tests assert both the fib equality and the flag (a C70 85 -> 88 mutation now fails).
- A printout with the page's scroll box expanded, or the primary Table 3.1, would remove this caveat (NEEDS_CONTEXT).
