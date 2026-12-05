# 2026-12-05 L051 Hope, Bhandari and Lallotra 2025, Asian J. Civ. Eng.: page-ledger read, register entries, tests (COMPARISON/CONTEXT)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model value, card or default changed.

Source: /mnt/user-data/uploads/553a9fe6-Nonlinear_seismic_response_of_damped-outrigger_hig2_2.pdf (byte-identical duplicate 6792b045-...), sha256 0c637c51fbd3e74bd7eb155046cf445aacb662418d31096c13481a6445f1a711, 27 PDF pages (pp. 1-26 article and references, p. 27 Springer terms). Text layer present.

## Coverage ledger (PDF page numbers)
- Text (pdftotext -layout) opened for all pages 1-27.
- Page images: pages 9, 14, 15 at 100 dpi (Tables 1-3, Fig. 7, Table 5 with Fig. 13, Eq. 11 and Table 6); every other page (1-8, 10-13, 16-27) at 60 dpi in 2x2 montages, which shows the equations, tables and figures but is too coarse to read small figure numbers.
- Eqs. (1)-(10) read from the 60 dpi images of pp. 5-7 and the text layer; Eq. (11) at 100 dpi. Tables 4, 7, 8, 9 read from the text layer and checked for structure against the 60 dpi images.
- Figure values (Figs. 12-27: capacity curves, bars, storey profiles, hinge maps) were NOT digitized. The Fig. 13 bar heights were compared by eye at 100 dpi only to locate the Table 5 column swap (no number registered from the figure).
- Every page carrying methods, equations, tables or results was opened as text and as an image. Marked READ_IN_FULL in the index.

## Registered (prefix `hope2025.`, source L051, 332 keys)
- Table 1 (f'c 30 MPa, Ec 27,386 MPa, Fe 415, Poisson ratios, member sizes, loads), text Es 200 GPa, model data (5 x 5 bays of 5 m, 3 m storeys, modifiers 0.7 / 0.35, Z 0.36, I 1, R 5, damping 5 percent, masonry 230 mm and 20 kN/m3, concrete 25 kN/m3, hinges at 5 percent of length, target 1200 mm), zeta0 0.05 of Eq. (8), Table 2 section.
- Table 3 FVD link: effective stiffness 2204 kN/m, initial stiffness 98831 kN/m, alpha 0.3, force 500 kN, effective damping 5 percent, mass 98 kg; the coefficient 9841.48 'Ns/m' stored unconverted (unit "1").
- Capacity-curve numbers quoted in the text (p. 13; fix round: stored in kN and mm, keys `capacity.*.V` / `.disp`, no longer unit "1"); damper mass stored in kg (`t3.damper_mass`, new unit kg), Tables 5, 6, 7, 8 (magnitudes and printed percentages), Table 9 hinge counts ('-' cells not registered).
- DERIVED_FROM_PUBLISHED (1): Table 7 20-storey percentages imply a 435 mm bare-frame displacement (printed 432 mm).
- DOCUMENTED_DISCREPANCY (16), see below.

## Tests (class TestHope2025, 12 collected items after the fix round; 11 at c6b685ee) and the wrong implementation each rejects
- Table 6 performance-point decreases reproduce (0.15): rejects (BF-x)/x.
- Table 7 10- and 15-storey performance decreases reproduce: rejects using Table 8 displacements; 20-storey reproduce only with the implied 435 mm base.
- Table 8 decreases reproduce except the documented 20-storey 2-DO cell.
- Table 5: the 10-storey percentages follow from the 20-storey shears and vice versa; trusting the printed column labels fails by more than 20 points.
- Capacity-curve text percentages (29, 44, 32, 35) reproduce.
- Table 3: initial > effective stiffness, D03 quotes 98831 (otherwise a transcription lock); Table 9 and model inputs are a transcription lock only.
- Fix round: collapse-cell completeness recomputed (Table 6: 12 of 12 collapse cells off by > 0.15; Table 7: 11 of 12; Table 5: 12 of 12 off by > 0.2); the three discrepancy keys now list every cell.

## Documented discrepancies (not resolved)
1. Table 5 performance-point base shears of the 10- and 20-storey columns are swapped relative to their percentages and to Fig. 13.
2. Table 5 collapse-point percentages do not follow from the printed shears (20-storey BF+CW is a decrease printed as +3).
3. Table 6: none of the 12 collapse-point percentages reproduces to 0.15 (complete computed/printed list in the key); the 10-storey 2-DO/3-DO values equal Table 7's (72.1, 66.3); largest gaps 15-storey BF+CORE 56.4 vs 44.0 and 20-storey 66.6 vs 50.0. (The first version listed only four cells.)
4. Table 7: 11 of 12 collapse-point percentages do not reproduce (15-storey 3-DO does, to 0.13); five increases are printed as decreases. Table 5: none of 12 collapse percentages reproduces to 0.2.
5. Table 7 20-storey performance percentages use 435 mm, not the printed 432 mm (derived key).
6. Table 8 20-storey 2-DO 41.05 computed vs 41.4 printed; text quotes 49.9 for a 49.5 table value.
7. Text quotes 553.9 percent for the 53.9 table value.
8. Abstract 91 percent displacement reduction is not in Tables 7/8 (maxima 51.2 / 72.1).
9. Beam 600 x 600 (Table 1) vs 600 x 400 (text); Ec 27,386 vs 28,386 MPa; Es '200 MPa' vs 200 GPa and N/mm3 strength units.
10. Bracing named ISWB 450 while Table 2 gives a 250 mm deep, 125 mm flange section.
11. Damping coefficient 9841.48 'Ns/m' with alpha 0.3 (unit of a linear damper); reaction printed in kN/m2.
12. Outrigger heights stated as H, 2H/3, H/3 on p. 8 but H/2, H/3+2H/3, H/2+H/3+2H/3 in the placement section.
13. Fig. 10 caption says 15-storey for the 20-storey elevations.

## Applicability to the thesis (stated honestly)
- Nonlinear static pushover only: a viscous damper produces no force in a static analysis, so the results say nothing about damper performance, and nothing here validates a damper, its Cd, the FVD law in `devices.py`, or the thesis damper parameters. Comparison/context only.
- The Table 3 alpha 0.3 and the 98831 kN/m initial stiffness are already cited by the component register (D01, D03) as comparators; this read confirms the printed numbers. The printed damping coefficient cannot be used (unit inconsistent with alpha 0.3).
- Different structure (10-20 storeys, IS 1893 Zone V, 3 m storeys, M30/Fe 415): no transfer to the 25-storey NBC 105:2025 model. Given the number of internal inconsistencies, its percentages should not be quoted in the thesis without the caveats above.

Status: register entries and tests only; no production behaviour change; no NLTHA or native acceptance claimed.
