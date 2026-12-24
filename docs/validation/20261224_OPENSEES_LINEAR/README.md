# Storey 13 and cap 25 • M0–M6 linear evidence

## How to read the results

Each row covers all seven layouts and both limit states. The 600 mm wall is the project reference. All layouts retain their openings and frame centrelines. The alternatives are research models. Keep their fingerprints and results separate.

| Study | Max ULS MRSM drift | Max SLS ESM drift | Max SLS MRSM drift | NBC pier geometry flags | NBC pier shear flags | NBC coupling sizing flags |
|---|---:|---:|---:|---:|---:|---:|
| [Wall600](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600) | 0.867% | 0.267% | 0.161% | 700 | 1 | 0 |
| [Common600](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Common600) | 0.774% | 0.221% | 0.146% | 700 | 0 | 0 |
| [Gcheck](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Gcheck) | 0.862% | 0.284% | 0.160% | 0 | 0 | 0 |

Counts are layout-member checks. The ULS member screen uses factored gravity and 16 signed MRSM cases for each layout. The separate ULS ESM sizing exercise uses its own reinforcement and serves as a diagnostic. In this method-specific comparison SLS covers response. They do not establish strength. A successful solver run does not establish design compliance.

## One design across the two methods and states

The [sizing workbook](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Common600/Sizing_Schedule.xlsx) uses the combined workflow on [main at 682c01f8](https://github.com/bikenshrestha2024/etabs-opensees-thesis/commit/682c01f8c192b0e6386e1f17862dec8550ecfbcc). It sizes reinforcement per layout using all 49 numerical cases. The resulting design is checked separately against gravity and both signs of each seismic pair. Grouping opposite signs gives 17 ULS and eight SLS checks per layout. This is a separate comparison from the method-specific designs in Recorders.docx.

| Study | Paired force checks clear including gravity | Governing open force checks |
|---|---:|---|
| Wall600 | 147/175 | ULS static pier and brace forces, plus M3 spectrum pier shear |
| Common600 | 163/175 | ULS static pier checks at storey 13 in M3 (8, peak 1.1503) and M5 (4, peak 1.1031) |
| Gcheck | 155/175 | ULS static brace and pier checks, peak 1.1792 on M4 brace 1242 |

The static comparison is diagnostic for the tower. All 56 SLS pairs per study clear the implemented force checks. SLS force screening is supplemental to serviceability checks. Do not sum checks by group as unique pairs. In Common600, gravity and both signs of all MRSM pairs cleared the implemented force checks. Twelve layout-state rows remain under review and two have open demand flags. No layout is certified. The linear member actions are first-order, with P-Delta drift effects assessed separately.

## Storey schedule

Read StoreySizes.csv for the 25 floors of every layout, and the local MemberSizes sheet for all 13,771 source objects in each study. All dimensions below are mm. ULS and SLS use the same physical sizes.

| Item | Wall600 | Common600 | Gcheck |
|---|---|---|---|
| 30 frame beams per floor | 600 × 800 | 480 × 1,000 | 600 × 800 |
| Columns per floor | 12 at 1,100 square and 6 at 1,250 square | Same | Same |
| Slab | 150 | 150 | 150 |
| Wall strips | 600 | 600 | 500 end, 750 centre, 700 transverse, 1,000 transverse at storey 13 |
| Four coupling beams per floor | 600 × 1,500 | 600 × 1,500 | 500 × 1,500 |
| Active conventional steel diagonals | 350 × 350 × 16 SHS except M1 at 400 × 400 × 20 | All 400 × 400 × 20 SHS | As Wall600 |

M0 to M6 have 0, 20, 0, 56, 36, 112 and 72 active steel diagonals. The linear models omit the steel stiffness of the inverted-V host positions in M2, M4 and M6 and give no viscous credit. Host weight remains. There are 20, 20 and 40 proposed legs respectively. Common trial parameters are K = 362,478.461 kN/m, Cd = 5,200 kN/(m/s)^0.4 and exponent 0.4. The pin actions are connection demands. No device qualification, nonlinear performance or rated capacity follows from this study.

## M3 transfer at storey 13

[Matched ULS sensitivity](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600/Transfer.csv) for Y12_Z45.6-49.4_X6-12 uses each trial's gravity and 16 MRSM combinations. At 600 mm, 12,442 kN over 600 × 4,800 mm² gives 4.320 MPa against 0.62√45 = 4.159 MPa. NBC 105:2025 Annex A §5.2, printed p. 77, Eqs. 5.2.1 and 5.2.3.

| Change | Ratio |
|---|---:|
| Clear-beam reference | 1.0387 |
| Equal area 480 × 1,000 beams | 0.8047 |
| 130 slab only | 1.0274 |
| 700 transfer wall only | 0.9406 |
| 500 coupling width only | 1.0382 |
| Larger SHS alone | 1.2079 |
| Common600 beams and SHS | 0.9561 |
| Gross-weight column control → larger columns | 1.0676 → 1.0412 |

The frame beam change has the largest favourable isolated effect tested. A stiffer brace increases this local demand. The larger columns use a different weight control. Comparing them directly to the clear-beam row would mix two changes. No FVD is present in M3.

## Unresolved checks

* Each 2,000 mm end strip at 600 mm has L/t = 3.33 against 4 when treated as an individual rectangular wall under Annex A §5.1(3), p. 76. Keep the project wall separate from the Gcheck alternative. Confirm the effective return, pier classification, seat and reinforcement before design use.
* Gcheck reproduces the [earlier results](../20261224_NBC_TORSION/) with zero numerical change in seven gravity records, 28 state-axis responses and 990 signed action peaks. There are no preliminary ULS MRSM sizing flags in its six member and joint groups. The independent ESM comparison flags one wall and 24 brace rows. The 442 pier and 428 coupling exceedances are supplementary IS 16700 §8.5.8 comparisons. They do not represent NBC failures or nonlinear observations.
* All 296 active steel diagonals per study fall below the strict lower bound in the conditional X-brace check. NBC Annex B §6.1.1, p. 93, Eq. 6.1.1 gives 96.31 < KL/r ≤ 144.46 under E = 200,000 MPa and fy = 345 MPa. K = 1 over the full 7.102 m yields 45.72–52.35. Enlarging the tube decreases KL/r. Verify system classification, crossing restraint, steel properties, local buckling and connection capacity. This criterion is separate from axial use and excludes FVDs.
* BraceNeighbours.csv traces shared-node adjacency. For each signed pair, only the earthquake contribution to axial force and the two bending moments is amplified by 1.1 × 1.25 × 2.0 under Annex B §6.2, p. 94, Eqs. 6.2.1–2. The peaks are independent. Review applicability to the mixed frame, any offset connections and interaction separately.
* Slab capacity, punching, torsion reinforcement, anchorage, final joint detailing, fabrication and device ratings remain open. No NLTHA was run in this work. The separate [previous linear comparison](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/d9b537e6/REPORTS/ALL_LAYOUTS/LINEAR_REVIEW) has different model/configuration fingerprints. It is not an identical-model validation.

## Reproduce and audit

Open a layout from the study in the main GUI or use its linked Studio launcher. In **Direct OpenSeesPy → Run all checks**, select the M0–M6 linear stages, ULS and SLS, review the site inputs and start. Use **Check OpenSees mesh**, **Sizes and load combinations · Excel + Word**, **Storey sizes**, **Section forces**, **M3 transfer study** and **Save all 14 Studio projects**. Launch each project through its companion command file. Native Studio Run does not reproduce this procedure.

For a prepared study, run the following from the repository with the Conda interpreter. Replace the parent path with a separate study folder. The analysis command writes new results.

```powershell
$study = 'D:\Research\Common600'
$cases = 0..6 | ForEach-Object { Join-Path $study "M$_" }
python -m components.model.run_all_checks @cases --stages GRAVITY COMBINATIONS DRIFT MODAL MRSM IS_INITIAL DESIGN CHECK --states ULS SLS --workers 2 --update-case-code
python -m components.model.linear_layout_matrix $study --core --reports
python -m components.nbc105.sizing_schedule $study
```

Gravity uses 1.0D + 1.0L at 32 physical supports. NBC §5.2 and Table 5-1 govern seismic mass independently. Each study has 343 numerical combination records and 49 inapplicable rows under the declared absence of additional loads and vertical triggers. IS 16700:2023 §7.2(d) signed initial P-Delta cases are separate from NBC §3.6. Slab flexural factors follow the project adoption of IS Table 5. NBC §3.4 Table 3-1 stiffness sensitivity uses 0.35/0.70 for the header shell E proxy, with 10% J limited to 42 identified compatibility beams. Check later BIS amendments before relying on the supplementary values.

The [reference register](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261224_Storey13/Wall600/References.csv) distinguishes supplied PDF and printed page numbers. [OpenSeesPy output commands](https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html) query the live domain. All 63 independent rebuilds checked node coordinates, element order, supports and diaphragm constraints for gravity, ULS and SLS across the three studies. This verifies the model transfer under the implemented checks. It does not establish native Studio equivalence, a complete mesh convergence study or ETABS source identity.

On Windows, a completed linear-only batch case compresses newly written eligible text results of at least 64 KiB using NTFS and checks both SHA-256 and length. Compression.csv is in the run directory. Use --no-compression to disable. Failed, active and nonlinear jobs are excluded. The earlier running cases used a completion monitor with separate hash logs.

Local reports include workbook, Word, interactive dashboard and detailed action records. Public copies omit machine paths, raw solver data and detailed model locations. The sizing workbooks, Word reports and selected tables are indexed in [REPORTS](../../../REPORTS/INDEX.csv).
