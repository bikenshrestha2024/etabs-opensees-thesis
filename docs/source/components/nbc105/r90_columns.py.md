# M5 transfer columns · R90 linear replay

Open **M5 → R90 · M5 columns 90 / 110** in the direct GUI or the linked dock of either Studio. The page is a published snapshot. Use **M0–M6 recorder dashboard** for a fresh replay, or run the following from the repository in the project environment.

```powershell
python -m components.model.linear_layout_matrix "$study" --reports
```

Set `$study` to the retained parent containing M0 through M6. Review the **R90Columns**, **R90Joints**, **MemberChecks** and **TrialBars** sheets. Generate both Studio formats from **Save all 14 Studio projects** after refreshing the results. No history worker is required.

## What changed

The unchanged elastic sections are 1,250 mm square M45. For both lines terminating at transfer columns 90 and 110 (base elevation 41.8 m), propose the same Fe500 cage over storeys 1–12. The calculation uses the project’s separated-bar option from `size480_cages.transfer_options`. It replaces the idealized grouped MRSM bars in this linear design review. The two methods use the same proposed coordinates.

* [64 bar centres](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/R90Bars.csv) are in mm relative to the column centroid. The outer row contains 40 Ø36, the inner row 20 Ø36, plus four Ø20. Total area is 62,329.2 mm² or 3.9891% of gross. Minimum longitudinal clear gap is 40 mm. Cover to links is 40 mm.
* Use Ø16 closed links and cross-ties at 100 mm throughout, including joints. Restrain each outer bar position with positive engagement. The limiting outer link cell is 232 + 36 + 32 = 300 mm. Calculated link area is 201.1 mm² against 135 mm² required. For shear the screen counts only six effective legs and ignores concrete contribution. The joint check retains the prior transverse steel credit and recalculates the adjacent column moments.
* The model, loads and proposed leg locations are fixed. No stiffness, mass, P-Delta, 90 × 14 ribs or Cd 5200 change. This is a force replay with proposed bars. It leaves the original worker design JSON, nonlinear sections and running jobs alone. The elastic demand files use recorded combinations. The change has no retroactive effect on NLTHA.

## How to read the result

[Column checks](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/R90Columns.csv) · [Joint checks](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/R90Joints.csv)

For each method, read ULS gravity and 16 signed seismic combinations. Check both ends with the original action sign rules. Use the axial force at each candidate set of moments. Compression is positive in the reported interaction checks. Component sign envelopes represent conservative combinations of modal peaks.

| Both transfer columns | Ordinary before | Ordinary revised | Original capped rule before | Capped revised | Full Annex B revised |
|---|---:|---:|---:|---:|---:|
| MRSM | 0.3189 | 0.3163 | 1.0175 | 0.9874 | 0.9874 |
| ESM | 0.3539 | 0.3509 | 0.9113 | 0.8791 | 1.8020 |

MRSM governs the ordinary linear design. The original reported failure came from the extra earthquake multiplier for members beside a brace. The project caps that multiplier at 2.29282 in ESM and 2.75 in MRSM here. Full Annex B uses 2.75 for both. ESM remains over unity in this separate sensitivity. The 0.9874 MRSM result has little reserve. Verify fabrication tolerances, engagement, beam anchorage, splices and the transition above storey 12 before relying on the bars for construction. Confirm material properties and ductility with mill certificates. Independent frame checks and nonlinear performance require their own evidence.

## References and scope

* Government of Nepal, Department of Urban Development and Building Construction, *NBC 105:2025, Seismic Design of Buildings in Nepal*. Supplied edition, printed p. 58, Annex A §§2.1–2.2 for materials. §§4.2.2–4.3, pp. 65–70 for longitudinal ratio, ties, column shear and confinement, Figs. 4-6 and 4-7. §4.4, pp. 70–74 for joints and capacity hierarchy. Annex B §6.2, p. 94 is a separate steel-system sensitivity.
* Bureau of Indian Standards, *IS 456:2000, Plain and Reinforced Concrete — Code of Practice*, supplementary §§25.4, 38, 39.6, 40.4 and Table 20 for the project interaction and shear model. IS 16700:2023 §8.5.8 wall shear is reported separately.
