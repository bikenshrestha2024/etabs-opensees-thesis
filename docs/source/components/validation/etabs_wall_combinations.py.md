# ETABS wall combination check

**Python source:** [components/validation/etabs_wall_combinations.py](../../../../components/validation/etabs_wall_combinations.py)
**Current Git blob SHA:** 13f870a39171ed55bd7a079b04aa1ebafc6e29a1
**Review status:** Checked on both project force exports and synthetic cases. ETABS combination definitions remain unverified.

[The validator](../../../../components/validation/etabs_wall_combinations.py) checks the numbered 24-combination project family as exported by ETABS. Inputs are the force table header and units followed by result rows. The program's display units can differ. The table must declare P/V2/V3 in kN and T/M2/M3 in kN-m. The factors describe the project labels. They carry no design approval.

Both the [pier](../../tools/pier_demand_from_etabs.py.md) and [spandrel](../../tools/lintel_shear_demand_from_etabs.py.md) extractors run the check before publishing. Call `check_combinations(rows)` directly for the diagnostic. It reconstructs each expected component end by end from Dead, Live and the three signed steps of the named static excitation. It takes maxima and minima **after** applying signs. The spectrum cases use plus and minus modal magnitudes. Maxima of different components never form a simultaneous action vector. The 0.0003 tolerance in each exported unit allows for rounding in 4-decimal source and result rows. The check records the largest absolute numeric difference across all six columns, without treating forces and moments as one physical quantity.

The supporting Storey 13 tables reproduce the archived demand envelopes within their published rounding. Combination 6 has the same complete vectors as 8 in both tables. Its label calls for subtracting EQX. Its values follow subtraction of EQY. The historical reference stays available for comparison, with hinge sizing suspended. Check the combination and constituent cases in ETABS, correct the source where needed, rerun, then extract fresh signed tables. Independently verify 10, 12, 18 and 20, which subtract cases whose exported step forces already reverse direction. The checker tests each factor across the complete set of stations and bounds. Subtraction of a negative-direction case holds extraction for review. Adding an already signed case once is arithmetically consistent. Confirm the intended combinations against the ETABS definitions and project design basis independently. Other label families are outside this check. An arithmetic match cannot prove combination completeness, axis definitions, load selection, gross properties or model identity.

## Storey 13 ETABS correction schedule

Use **Define → Load Combinations → Linear Add**. First verify the earthquake patterns, signs and stiffness sources in **Define → Load Cases**. The following table assumes parallel systems, other occupancy (λ = 0.3) and signed dependent earthquake cases that exclude the initial loads. Keep the numeric prefix and period in each combination name. The importer accepts both the original labels and the explicit direction labels below. Keep the component load case names as shown.

| Combination name | Dead | Live | Component case | Factor |
|---|---:|---:|---|---:|
| 6. DL + 0.3 LL - EQX | 1.0 | 0.3 | EQX | −1.0 |
| 9. DL + 0.3LL + EQX_PD_POS | 1.0 | 0.3 | EQX+ P-Delta | +1.0 |
| 10. DL + 0.3LL + EQX_PD_NEG | 1.0 | 0.3 | EQX- P Delta | +1.0 |
| 11. DL + 0.3LL + EQY_PD_POS | 1.0 | 0.3 | EQY+ P-Delta | +1.0 |
| 12. DL + 0.3LL + EQY_PD_NEG | 1.0 | 0.3 | EQY- P Delta | +1.0 |
| 17. 0.9DL + EQX_PD_POS | 0.9 | omit | EQX+ P-Delta | +1.0 |
| 18. 0.9DL + EQX_PD_NEG | 0.9 | omit | EQX- P Delta | +1.0 |
| 19. 0.9DL + EQY_PD_POS | 0.9 | omit | EQY+ P-Delta | +1.0 |
| 20. 0.9DL + EQY_PD_NEG | 0.9 | omit | EQY- P Delta | +1.0 |

Combination 6 reverses the ordinary positive EQX response. In 10, 12, 18 and 20, the [dependent linear case](eq_pdelta_case_contract.py.md#signed-static-cases) already applies the negative earthquake pattern. A second negative multiplier reverses the response again. Case names alone cannot establish direction. All 2,800 Max/Min rows for these four combinations across both original tables reproduce subtraction of the signed cases within rounding. Keep those tables on hold. Reanalyse and export the load case and combination definitions plus both force tables from the same model revision before sizing. Reconstructed forces are diagnostic only.

**Design basis.** Government of Nepal, DUDBC, [*NBC 105:2025, Seismic Design of Buildings in Nepal*](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=40), second revision, §3.6.1, Eq. 3.6(1), printed pp. 19–20. The case numbers and names are project conventions. Storage requires λ = 0.6. Nonparallel systems require the directional combinations in §3.6.2, Eq. 3.6(2). Check §§3.6.3 and 4.3 for vertical action. These other families require separate checks. No table, figure or DOI applies to the cited equation.

Use the [ETABS correction script](../../tools/correct_etabs_pdelta.py.md) to audit this schedule, repair a private copy and optionally rerun verified cases.
