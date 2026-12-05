# L071 (Bosco, Ghersi and Leanza 2008, 14WCEE paper 14_08-02-0067): full read, page ledger, registry, module and tests

- Date: 2026-12-05. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch, base ebf745ef.
- PDF: three uploads with one sha256 881313ff4d8a7655c8ca7fc9d449be58dd2a2398eec46bc0120c22d028a24661 (e6f6ea9c, c3ad545b, 9ce59ec8), 8 pages, born-digital.
- Method: `pdftotext -layout` read; all 8 pages rendered at 100 dpi; pp. 3 and 6 viewed (eq. 3.1, Fig. 2, eq. 5.1, Fig. 5).
- Scope: registry, reference-only module, tests, docs, register consumer checks. No production value changed.

## Page coverage ledger (every page opened)
| Page | Content | How opened |
|---|---|---|
| 1 | abstract, Sec. 1 (EC8 one-half, FEMA 356 0.5/0.7 quotations) | text read closely |
| 2 | Sec. 1 end, Sec. 2 approach (n = 15), Fig. 1 | text read closely |
| 3 | Sec. 3 stress-strain: eps_su 0.04, eps_cu 0.0035, eq. 3.1, eps_shu 0.10, Fig. 2 | text read; viewed as image |
| 4 | Sec. 3 end, Sec. 4 fibre model eqs. 4.1-4.2, 30 x 60 example, Fig. 3 | text read closely |
| 5 | Fig. 4, Sec. 5 cantilever model, tension shift, L_SP | text read closely |
| 6 | eq. 5.1, Fig. 5, Sec. 6 eq. 6.1, beam example, Kg = 6 EcIg/L, K/Kg 0.20 | text read; viewed as image |
| 7 | Fig. 6, Sec. 7 eq. 7.1, column example, Kg = 12 EcIg/h^3, F/FRd 0.4, Fig. 7 | text read closely |
| 8 | Sec. 7 end, conclusions, references | text read |

Status: **READ_IN_FULL**. Limits: curves of Figs. 2, 4, 6, 7 not digitized.

Correction (fix round 1, 2026-12-05): the docs/validation/LITERATURE_CODE_MAP committed in bc3e85e2 listed only verified_source_values.py for this paper. The cause was the order of steps, not the auditor: tools/audit_literature_code_map.py scans only git-tracked files (`git ls-files`), and it was run before the new module and test were added to git. The map was regenerated after staging in the fix-round commit.

## Registered (prefix `bosco2008.`; 39 keys incl. 1 discrepancy)
Eq. 3.1 base and coefficient, hoop eps_shu 0.10, longitudinal limit 0.04, unconfined 0.0035, L_SP 0.022, L_P 0.05, tension shift 0.5, Kg 6 and 12, n 15, EC8/FEMA 356 quotations, three examples (new units cm2, mm2).

## Code and tests
- `components/sections/bosco2008_rc_member_stiffness.py` (new). Eq. 3.1 delegates to `mander_confinement.ultimate_strain_energy_balance` (not duplicated).
- `tests/test_l071_bosco_ghersi_leanza_2008_20261205.py` (9 tests).
- Register consumer checks (MATCH): 0.10 = `column_confinement_option` high hoop-strain sensitivity; 1.4 = its k option; 0.004 = the delegated base term; L_SP 0.022 = `shegay2019.nz.Lp.sp_coeff`.

## Discrepancy
Text cites 'Barnard and Johnson, 1965'; reference list prints 'Bernard, P.R.'. Fig. 6 discussion says "moment curvature" where the plot is moment-rotation (wording only, not registered).

## Applicability
Eq. 3.1 applies to confined core strain capacity (the repository's k = 1.4 option; 0.10 is its high hoop-strain sensitivity, existing). Member stiffness examples are Italian C20/25 / B450C members; not applied.
