# Modal, ESM and MRSM saved-run review

Use the Modal evidence ZIP, **Export combined Excel + ZIP** in ESM, and **Export organized run ZIP** in MRSM. The ESM package includes `ESM_Combined_Inspection.json` with the same case and storey rows as the workbook. The input factors are visible beside the base shear and eligibility. The organized MRSM archive includes the saved case manifest and spectrum settings under `MRSM/00_INPUT_SOURCE`, when those records exist. The **full evidence ZIP** also carries the independent ETABS comparison template and any available mapped comparison evidence.

The combined ESM source manifest preserves each input row and points byte-identical artifacts to one stored member. The organized MRSM manifest lists equivalent names in `duplicate_paths` and identifies the single stored member through `same_content_as`.

Keep each case's model and configuration fingerprints, limit state, support and mass policies, periods, hazard inputs, system factors and response basis with the exported results. Inspect ULS and SLS separately. For a saved ESM calculation, compare applied floor forces with its load formula and compare recovered responses only with a matched solved case. For MRSM, use the saved reference internally calculated with that run's inputs for §7.5. Recalculate the ESM reference when its factors, mass, site inputs or periods differ from the comparison workbook. The ESM eligibility field describes use of ESM as the design method. Computing a reference solely for force scaling is a separate use.

The thesis selects the RC shear-wall dual system in both directions. NBC 105:2025 Table 5-2, row 19, printed p. 32 supplies **Rμ = 3.5, Ωu = 1.4 and Ωs = 1.2**. Clause 5.3.2.2 sets **Rs = 1.0**. ESM, its signed P–Δ earthquake load reference, MRSM, and the site-spectrum and history input routes share that basis. Modal eigenvalues are independent of the force factors. NLTHA matching uses C(T)/Ωu, with Rμ used for the upper matching-period bound per §9.3.2.2. When the input workbook selects a different row, imports retain its raw numbers and cell citations in the audit. The ETABS-linked route verifies row 19 in the working copy and confirms the engine used it.

Regenerate archived ESM and Rayleigh evidence that used the wall-only factors. The revised ESM calculation writes a new P–Δ earthquake load reference and the next signed solve uses that reference's fingerprint. The structural classification still calls for verification of the independent moment-frame capacity for at least 25% of the design base shear under NBC §1.3, printed p. 3.

| Location | Source | Interpretation |
|---|---|---|
| ESM eligibility | NBC 105:2025 §3.2.1, printed p. 17 | ULS alternatives are height ≤15 m, natural period <0.5 s, or regular structure below 40 m. ESM may be used for SLS. |
| Period and effective modal mass | NBC §§5.1 and 7.2–7.3, pp. 28–30 and 40–41 | The adopted ESM period and eigenperiod serve different calculations. Verify the horizontal resisting-system modes and directional mass. |
| Seismic weights and torsion | NBC §5.2, Table 5-1, p. 30 and §5.6, p. 37 | Use verified occupancy and source mass. Track centered and signed perpendicular 5% eccentricity cases. |
| ESM base shear and floor forces | NBC §§6.1–6.5, pp. 38–39 | Record design coefficient, seismic weight, height exponent and the site/system factors that produced them. |
| MRSM spectrum and scaling | NBC §§4.1–4.2 and 7.1–7.5, pp. 21–27 and 40–41 | §7.3 combines frequencies below 33 Hz and requires missing-mass follow-up above 33 Hz. The implementation conservatively includes the boundary in the missing-mass gate. §7.5 compares base shears for force and reaction scaling. |
| Drift | NBC §5.5.1 and §5.5.3, pp. 36–37 | ULS displacements are amplified by Rμ. SLS uses the elastic value. The §7.5 force multiplier is kept out of displacements and drift. |
| CQC | Wilson, E. L., Der Kiureghian, A., and Bayo, E. P. (1981), *A replacement for the SRSS method in seismic analysis*, pp. 187–192, DOI 10.1002/eqe.4290090207 | Equal-damping correlation combines signed modal response ordinates into component envelopes. The 15% grouping rule in §7.4 is part of the SRSS allowance. |

[Nepal DUDBC, NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) · [Wilson, Der Kiureghian and Bayo, 1981](https://doi.org/10.1002/eqe.4290090207)

The MRSM engine records the internal ESM reference period, weight, coefficient, soil, damping, and system factors in `spectrum_basis` for new cases. Earlier exports can be traced through the original run's `MRSM_Config_V132.json`. In both versions, a validated checksum ties the review to specific bytes. Source geometry, effective wall stiffness, site classification, horizontal mode participation and native ETABS equivalence each require separate evidence.
