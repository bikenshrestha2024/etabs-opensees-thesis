# L072 (Niroomandi, Pampanin, Dhakal, Soleymani Ashtiani, 2016 NZSEE Conference O-48): full read, version comparison, registry, module and tests

- Date: 2026-12-05. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch, base ebf745ef.
- PDFs: final NZSEE16 version aa7b925f / 0c9b8cb8 (one sha256 14b4807bf3f9cb8797083dd82116b23083d3894f23328d6baf419f15f6152044, created 2016-04-03) and draft 3a110453-O-48 (sha256 e278fbf7cff2103533b958260d43039006b4ea9fa410fea49d4f6e1e7b2a034f, created 2016-03-25); both 12 pages, born-digital.
- Method: `pdftotext -layout` of the final version read; word-level diff of the two text layers; both rendered at 60 dpi and pixel-compared page by page; p. 3 viewed side by side (both versions), p. 5 viewed at 90 dpi.

## Version comparison (draft O-48 vs final NZSEE16)
Same text, equations (1-3), Tables 1-3, figures and numbers. Differences: Fig. 1 caption Elwood et al. 2011 (draft) vs 2012 (final); reference list Elwood 2014 vs 2012; Mander 1988b vs 1988; section-number punctuation and eq. 3 layout. Pixel differences on every page come from rendering/layout, not content (p. 3 checked side by side).

## Page coverage ledger (final version; every page opened)
| Page | Content | How opened |
|---|---|---|
| 1 | abstract, introduction (aspect ratio 4) | text read |
| 2 | introduction (Tatsuya, Kabeyasawa 1.2-1.33), Sec. 2 start | text read |
| 3 | Sec. 2.1 materials: eqs. 1-3, 1.5 factor, Menegotto-Pinto | text read; viewed as image (both versions) |
| 4 | Sec. 2.2 curved shell Q20SH, 5 DOF, Figs. 2-3 | text read |
| 5 | Sec. 3 validation: Tables 1-3, Fig. 4, eps_su 0.06, drift protocol | text read; viewed as image |
| 6 | loading set-up, Figs. 5-6 | text read |
| 7 | FE models, Figs. 9 (first) and 8 | text read (figure captions and labels) |
| 8 | Fig. 9 (second), Sec. 3.1 results (3.6/2.1, 47.2/32.0 percent), Fig. 10 | text read; plot axes from text |
| 9 | Fig. 11, Sec. 3.2 crack patterns, Figs. 12-13 | text read |
| 10 | Figs. 14-15, conclusions, acknowledgements, references start | text read |
| 11-12 | references | text read |

Status: **READ_IN_FULL**. Limits: force-displacement curves and crack-pattern figures not digitized (only the numbers printed in Sec. 3.1 are registered).

Correction (fix round 1, 2026-12-05): the docs/validation/LITERATURE_CODE_MAP committed in bc3e85e2 listed only verified_source_values.py for this paper. The cause was the order of steps, not the auditor: tools/audit_literature_code_map.py scans only git-tracked files (`git ls-files`), and it was run before the new module and test were added to git. The map was regenerated after staging in the fix-round commit.

## Registered (prefix `niroomandi2016.`; 72 keys incl. 5 discrepancies)
Eq. 1 (5000), eq. 2 (0.004, 1.4), flexure factor 1.5, eps_su 0.06, eq. 3 (0.065, 10 MPa), Tables 1-3, drift protocols (8 + 8), loading ratios, Sec. 3.1 results, scope statements.

## Code and tests
- `components/sections/niroomandi2016_wall_fe.py` (new; eq. 2 delegated to `mander_confinement.ultimate_strain_energy_balance`).
- `tests/test_l072_niroomandi_2016_nzsee_20261205.py` (7 tests).
- Register consumer checks (MATCH): eps_su 0.06 = `column_confinement_option.ASSUMPTIONS['hoop_ultimate_strain']`; Ec 5000 = `mander1988.Ec_coeff` (register cross-check only, no code consumer; production concrete_grade uses IS 456 5000 sqrt(fck) on cube strength); 1.4 and 0.004 as for L071.

## Discrepancies (documented)
1. '1.5 times of that resulting from Eq. (1)': Eq. (1) is Ec; Eq. (2) meant.
2. Two 'Figure 9' captions, no Figure 7 caption.
3. Table 1 row label 'Wall height / In-plane shear span ratio, M/V (mm)' carries a length (1925 mm).
4. Kabeyasawa sentence garbled about direction (read as uni/bi = 1.2-1.33).
5. Draft vs final reference years (no value change). Also: Gf unit not printed; 'Rodrigues' vs 'Rodriguez' spelling; 'rigid liver arm' (lever).
6. Index metadata corrected: full title and four authors (index had a truncated title and 'Niroomandi et al.').

## Applicability
eps_su 0.06 is already the repository default (confined core strain capacity, C08); unchanged. The 1.5 factor is not used by the repository. The DIANA shell model is not the thesis OpenSees wall model; REFERENCE_ONLY.
