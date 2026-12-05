# 2026-12-05 L045 Charney 2008, J. Struct. Eng. 134(4) 581-592: full read, Fig. 1 example reproduced, applicability to thesis damping (REFERENCE)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. Model damping NOT changed.

Source: /mnt/user-data/uploads/094b444c-charney2008_3_-_L045.pdf, sha256 608e22225f2a14d01e82c449b3978b5be969f9803f2f420049802c57b18b4e07, 12 pages (journal pp. 581-592).

## Coverage ledger (PDF page numbers)
- Text (pdftotext -layout) read for pages 1-12.
- Viewed as page images (110 dpi): 1, 2, 3 (Fig. 1 matrices, Table 1, Eqs. 2-7), 4 (Fig. 2, Eqs. 8-10), 5, 6 (Figs. 3-6, Table 2, Eq. 11), 7, 8 (Fig. 7, Eq. 12, Fig. 8, Table 3), 9, 10 (Fig. 9, Eqs. 13-14, Fig. 10), 11 (Table 4, conclusions).
- Read as text only: 12 (recommendations 2-7 of the second list, references).
- Marked READ_IN_FULL.

## Verification of the values registered before this task
- a0 0.183, a1 0.00128 (2 percent in modes 1 and 3), mass 228, stiffness 86,980 (Fig. 1 prints 8.70e4), dashpots 41.7 and 111 kN s/m: match (PDF 3). Recomputed from the Fig. 1 matrices: a0 0.1827, a1 0.001284.

## Added
- Register: charney2008.table1.* (15 frequencies), case1.stiffness_factor, case2.storey_factor.1-5, case1/case2 approach coefficients and ratios, eq12/eq13 curve coefficients, hinge_yield_moment, discrepancy.* (4).
- `rayleigh_damping_charney2008.py`: storey_stiffness_matrix, fig1_system, caughey_damping_ratio (Eq. 3), caughey_coefficients. Existing functions unchanged.
- Tests: TestCharney2008FullRead (4): Table 1 frequencies (all three columns), C matrix of Fig. 1, approach A ratio 1.414 (Case 1), C ratio 1.0, approach C coefficients, Case 2 A lower-mode factor 2.5 and B first-mode doubling, Eq. 12/13 coefficients.

## Documented discrepancies
1. Eq. 12 curve prints 0.00913 w; the computed coefficient is 0.000913 (with 0.00913 mode 3 would have about 12 percent damping; Fig. 7 stays at 0.02). Factor-10 misprint.
2. Local-stiffness section (p. 588) quotes the stiffness-proportional constant as 0.00183; the same section states the curve with 0.00128.
3. Fig. 1 dashpot labels 41.7 and 111.4 "kN-sec2/m" (text: kN s/m, 111).
4. Table 1 Case 1 mode 1 3.95 (0.707 x exact 5.56 = 3.93; follows from the rounded 5.6). Printed approach-C coefficients (0.129/0.00181, 0.084/0.00213) also follow from rounded inputs (exact 0.1292/0.001816, 0.0834/0.002128).

## Applicability to the thesis damping choice (REFERENCE statements only; no change to model damping)
Thesis implementation observed in code (runner_and_gui.py, damping_regions.py): C = alphaM M + betaKcomm K_committed, coefficients fitted once at two initial-stiffness frequencies, applied to the structural region only (discrete devices excluded).
- R1. This is Charney's approach B (damping matrix on the current stiffness, a0 and a1 from the initial stiffness). Charney shows B keeps the damping on the original Rayleigh curve; in his Case 2 (Fig. 6) the first-mode ratio effectively doubles while the other modes stay close to the original values, and his general statement (p. 586) is that a frequency shift to the left raises damping in the mass-proportional-dominated lower modes and lowers it in the stiffness-proportional-dominated higher modes. Expect this kind of shift in the thesis runs; it is not quantified for the thesis building here.
- R2. Charney's approach A (initial-stiffness C) gives the largest artificial damping (x1.414 uniform, about x2.5 lower modes in Case 2) and fictitious viscous moments in stiff plastic hinges; the thesis does not use initial-stiffness Rayleigh (betaK = 0, betaKinit = 0 in the calls reviewed), so his local-hinge problem is not expected from the K_init term.
- R3. Excluding dampers/links from the Rayleigh region matches his recommendation not to give stiffness-proportional damping to elements with artificially high initial stiffness (local-stiffness section, recommendation 2).
- R4. Charney recommendation 6: do not include geometric stiffness in the tangent-stiffness part of the damping; with P-Delta, negative tangent stiffness can give negative damping (p. 586). Whether OpenSees' committed stiffness in the thesis runs includes P-Delta geometric terms was NOT verified in this task; flagged for review.
- R5. Charney recommendation 4 (equilibrium with tangent-stiffness damping; reduce the time step at abrupt stiffness changes) and recommendations 4-5 of the second list (plot viscous damping forces and effective damping ratios over time) are diagnostics the thesis could add; energy_balance.py already reports damping energy.
- R6. Approach C (coefficients refitted at tangent frequencies) is what Charney finds closest to the target ratios but needs an eigen-analysis at each stiffness change; not adopted, mentioned as a possible sensitivity run only.

Status: diagnostic algebra and register entries only; model damping unchanged. No NLTHA or native acceptance claimed.

## Fix round (2026-12-05, after review .superpowers/sdd/plan2/task-5-review.md)
- R1 reworded (Case 2 result vs Charney's general p. 586 statement separated).
- Register units made uniform with the existing charney2008.example.* convention: a1-type keys now unit '1' with 's' stated in the meaning (no value changed); convention comment added to the register block.
