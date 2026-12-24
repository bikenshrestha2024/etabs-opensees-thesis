# 600 mm walls and coupling beams, 24 December 2026

Open the [citation register](References.csv) for titles, authors, clauses, printed and file pages, tables, figures and DOI links. The [GUI instructions](../../source/components/ui/opensees_studio_run_all.py.md) cover the shared review. From either Studio companion choose **Linked analysis and results → Code clauses and papers**. Choose **Model hashes and solver files** to trace the calculation. The M3 companion supplied model and configuration hashes only. Its original EDB hash remains unverified.

The converted ETABS wall thickness is **600 mm**. FixedG was a section sensitivity. It used 500 mm at the 2 m end piers because 2,000 / 4 = 500 mm under the individual pier interpretation of [NBC 105:2025 Annex A §5.1(3), printed p. 76](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=98). The matching opening beams were also 500 mm. FixedG used 750 mm central piers, 700 mm Y walls and 1,000 mm at the Y transfer storey. **500 mm was never the source thickness.** The ratio check alone cannot determine an acceptable wall thickness.

Wall600 restores the 600 mm web throughout, including storey 13 and the 1,500 mm deep coupling beams. It keeps the footprint, 2 m clear openings, framing lines and layout definitions. The 2 m piers now have length/thickness 3.33. The individual pier check flags 100 per layout, 700 total. These flags overlap the shear checks. Confirm the wall segment definition at openings and the detailing before design use. Do not discard the flags by assuming the full core length.

## Matched direct OpenSeesPy runs

The reference has M45 concrete, 150 mm slabs, 600 × 800 mm frame beams, 1,100 and 1,250 mm square columns and the same M1 SHS 400 × 400 × 20 trial as FixedG. No supplemental viscous damping credit was taken. See [Progress](Progress.csv) and [Sections](Sections.csv). Changing the full schedule reduced shell weight by 4,986.53 kN per layout. Maximum mass reconciliation discrepancy was 4.62 × 10⁻¹⁴ kN.

- Use the verified clear-length wall-edge export with the [trial builder](../../../components/model/core_trial.py), the project declarations, paired records and sizing archive. Select `--fixed --source-600 --widths .6 .6 .6 .6 --transfer-y .6 --compatibility-torsion` in a fresh folder. Use the [run controls](../../../components/ui/opensees_studio_run_all.py) for both limit states and the [matrix](../../../components/model/linear_layout_matrix.py) with `--core --baseline <FixedG> --reports`. Both Studio companions link to the matching model and checks. Their project views do not demonstrate independent native solver equivalence.
- [NBC §3.4, Table 3-1, p. 19](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39) informs the cracked stiffness sensitivity. The wall shell E factors are 0.50/0.70 and the coupling beam shell factors are 0.35/0.70 for ULS/SLS. Scaling shell E also changes membrane and shear response. The 0.10J trial is limited to 42 compatibility beam candidates per layout. Verify the classification before adopting it.
- [Gravity](Gravity.csv) used 1D + 1L and 32 physical supports. Maximum absolute imbalance was 2.51 × 10⁻⁹ kN or less. Seismic weight separately follows NBC Table 5-1. [Initial P–Δ](Initial.csv) covers eight signed IS 16700:2023 §7.2(d) cases per model with a maximum ratio of 1.02643. [Combinations](Combinations.csv) records 343 solved and 49 inapplicable entries. Snow, static liquid, earth pressure and the listed vertical acceleration triggers were excluded using the supplied project declarations.
- [Direct](Direct.csv) and [Storeys](Storeys.csv) cover both axes and both limit states for seven models, 28 checks and 700 storey rows. Minimum modal participation was 93.51%. All drift screens were within their limits. M2 governed SLS Y with 0.2667% ESM and 0.1610% MRSM against 0.60%. ULS Y maxima were 1.7876% and 0.8665%. ULS ESM is a diagnostic comparison because the eligibility check failed. No Kobe time history is represented here.
- Local reports index 2,415 recorder files. [Peak actions](PeakActions.csv) contains 990 rows. The 296 brace checks, column and joint screens showed no exceedance. Peak brace utilization was 0.86. A simple projection check found no clashes for 584 required diagonal sets. Reinforcement development, connection capacity and construction fit still require detailed verification.

## NBC 105 design screens

After integrating the revised decision rules from f3b4c022, the design stage was repeated on the same saved combinations. [NBCDesign](NBCDesign.csv) shows 100 pier geometry flags per layout plus one separate M3 pier shear exceedance. No coupling beam lacked a calculated diagonal bar selection. The 700 selections still require anchorage, connection and construction checks. Section comparisons below use IS ratios for context only. They do not determine member acceptance or justify resizing.

## Supplemental IS shear comparisons

[Core](Core.csv), [changes](ShearChanges.csv) and [summary](ShearSummary.csv) compare 225 piers and 100 coupling beams per layout. The table counts members above the supplemental IS reference in the ULS gravity and MRSM envelope. Ratios are demand divided by the applicable reference ceiling. Old columns refer to FixedG.

| Layout | Old piers | Piers | Peak pier ratio | Old beams | Beams | Peak beam ratio |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 60 | 60 | 1.493 | 60 | 48 | 1.779 |
| M1 | 54 | 60 | 1.601 | 56 | 48 | 1.908 |
| M2 | 60 | 60 | 1.494 | 60 | 48 | 1.781 |
| M3 | 60 | 67 | 1.788 | 64 | 52 | 1.928 |
| M4 | 64 | 60 | 1.505 | 56 | 44 | 1.796 |
| M5 | 72 | 75 | 1.678 | 72 | 64 | 1.999 |
| M6 | 72 | 68 | 1.535 | 60 | 48 | 1.832 |
| Total | 442 | 450 | 1.788 | 428 | 352 | 1.999 |

Of the 450 pier flags, 448 have tension in the envelope and two do not. There are 390 persistent flags, 52 cleared and 60 new. All 76 removed beam flags stayed below the reference in Wall600. [By method](ShearByMethod.csv) shows zero pier or beam exceedances for gravity alone. Against the same reference, ULS ESM has 581/444, SLS ESM 480/420 and SLS MRSM 346/336. These are overlapping diagnostics, not additional design failures. The linear checks do not establish nonlinear performance.

IS 16700:2023 §8.5.8 (printed p. 13, supplied PDF p. 15) and IS 456 Table 20 supply the supplemental screen of 4 MPa, halved to 2 MPa for the tension pier and coupling beam checks. Extreme shear and minimum axial force can come from different response spectrum cases. The envelope is conservative and does not prove simultaneous tension and shear. The beam check uses the full depth as an optimistic bound.

- M3 pier `X6_Z45.6-47.9_X10-14` reached 6,866.94 kN against 3,840 kN. M5 coupling beam `X12_Z6.1_gap14-16` reached 3,598.20 kN against 1,800 kN.
- The separate [NBC Annex A §5.2, p. 77](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) wall stress check has one exceedance, M3 at `Y12_Z45.6-49.4_X6-12`, 12,442 kN or 4.320 MPa versus 0.62√45 = 4.159 MPa. See also [§§5.5–5.6, p. 78](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=100) for the opening and coupling checks.

## Separate M5 section trials

Dimensions in mm. Wall widths are end / centre / Y / coupling. [Sizing](Sizing.csv) includes transfer thickness and model and configuration hashes. Short refers to individual pier geometry.

| Study | Frame b / h | Slab | Wall widths | Short | Piers over | Peak ratio | Beams over | Peak ratio |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| FixedG | 600 / 800 | 150 | 500 / 750 / 700 / 500 | 0 | 72 | 1.729 | 72 | 2.324 |
| Wall600 | 600 / 800 | 150 | 600 / 600 / 600 / 600 | 100 | 75 | 1.678 | 64 | 1.999 |
| PilotH | 480 / 1000 | 130 | 500 / 750 / 800 / 500 | 0 | 60 | 1.766 | 64 | 2.354 |
| PilotI | 600 / 800 | 130 | 500 / 750 / 800 / 500 | 0 | 72 | 1.762 | 72 | 2.361 |
| PilotJ | 480 / 1000 | 130 | 500 / 500 / 800 / 500 | 0 | 72 | 1.921 | 64 | 2.337 |
| Pilot600 | 480 / 1000 | 130 | 600 / 600 / 600 / 600 | 100 | 56 | 1.667 | 52 | 1.987 |

[Transfer](Transfer.csv) adds the follow-up M3 trial to the M5 comparison. With 480 × 1,000 mm equal-area frame beams and 130 mm slabs, the Y transfer stress fell from 4.320 to 3.305 MPa in M3 and from 4.081 to 3.187 MPa in M5. The changes were tested together. M3 fell from 67/52 to 52/48 pier/beam flags, but the peak beam ratio rose from 1.928 to 1.941. These are ULS trials only. Neither clears the shear or geometry checks. Keep Wall600 as the source-width comparison. No trial qualifies as a compliant redesign.
