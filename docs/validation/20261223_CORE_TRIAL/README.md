# Storey 13 and cap 25 · core section sensitivity

**Engineering disposition remains open.** The geometric screen clears the 100 short end strips. The revised core still fails tension-sensitive pier shear checks and the coupling beams require a verified support detail. Keep the original drawings, ETABS model and nonlinear parameters unchanged.

## Seven direct runs

Each row represents one 95 m tower. The four drift columns give maximum Y interstorey drift in percent. Pier flags count failures of the nominal IS shear screen. Width conflicts count cases where the thickness required for shear would violate the rectangular aspect ratio at unchanged shear. No-spread flags use a hypothetical header limited to the narrower adjacent pier width. Brace flags use the saved steel design assumptions.

| Layout | SLS ESM | SLS MRSM | ULS ESM | ULS MRSM | Pier flags /225 | Width conflicts | No-spread flags /100 | Brace flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0.287 | 0.162 | 1.900 | 0.867 | 70 | 50 | 68 | 0 |
| M1 | 0.246 | 0.149 | 1.457 | 0.760 | 64 | 42 | 68 | 6 |
| M2 | 0.287 | 0.162 | 1.901 | 0.867 | 70 | 50 | 68 | 0 |
| M3 | 0.240 | 0.147 | 1.401 | 0.750 | 68 | 44 | 72 | 0 |
| M4 | 0.266 | 0.155 | 1.652 | 0.802 | 76 | 52 | 64 | 0 |
| M5 | 0.234 | 0.146 | 1.386 | 0.758 | 84 | 60 | 80 | 0 |
| M6 | 0.264 | 0.154 | 1.637 | 0.803 | 80 | 52 | 76 | 0 |

[Gravity balance](Gravity.csv) · [Both axes and both states](Direct.csv) · [Initial second-order check](Initial.csv) · [Layout checks](Progress.csv) · [Sensitivity](Sensitivity.csv)

Minimum modal mass participation was 93.46%. All 28 axis and state rows met both drift screens. Among 1,575 pier checks, 512 exceeded the reduced nominal limit. All 512 had a tensile axial envelope. At unchanged shear, 350 require a thickness incompatible with the rectangular length constraint. Additional stirrups alone cannot clear the maximum nominal stress limit.

Direct results use soil C, Z 0.35, I 1.0, Rμ 3.5, Ωu 1.4, Ωs 1.2 and 5% spectrum damping. Each model has 32 physical supports. The gravity balance is a global vertical check. ESM includes second-order drift. MRSM uses modal combination and an envelope over centred and ±5% eccentricities. The NBC §7.5 force scale does not multiply displacement. ULS ESM provides a comparison and base shear reference only. The IS 16700 §7.2(d) initial P–Δ calculation uses NBC earthquake actions for sensitivity. Wind and Indian site-specific actions remain outside this comparison.

Each layout has 49 first-order reaction tables, one strength gravity case, 16 ULS and 8 SLS cases per method. On 23 December 2026 the project owner confirmed no snow, static liquid, earth pressure, or §4.3 vertical trigger. The seven conditional cases per layout retain their exclusion basis. The longest beam object measured 6 m. Geometric checks found no long span, potential transfer node or unsupported end above the screening thresholds. Prestress and isolation status rely on the owner statement. Historic schedules written before the decision are retained. The combined review applies the later decision against both model and configuration hashes.

## What changed

The reference in Sensitivity uses 600 mm walls. Trial A used 500, 900, 850 and 1300 mm for the end pier, centre pier, transverse wall and header. Its M3 transfer stress rose to 4.378 MPa. Trial B used 500, 500, 750 and 1600 mm. Trial C used 500, 750, 700 and 1600 mm and locally increased all three transverse walls to 1000 mm over elevation 45.6–49.4 m. Only trial C was rerun across all seven layouts here. Check actual offsets, bearing, confinement and the stiffness transition before considering any revision.

- **M3.** The transverse transfer strip at Y = 12 m between X = 6 and 12 m changed from 4.304 to 3.544 MPa. Its nominal 4 MPa limit depends on absence of tension. Peak shear increased from 12,394 to 17,012 kN. Other piers with tensile force in the checked envelope still exceed the reduced limit.
- **M5.** The governing header moved to the other opening on the same wall. Peak shear rose from 3,778 to 4,306 kN. The gross-depth lower bound fell from 4.198 to 1.794 MPa. At the full 1600 mm width the required effective depth is at least 1346 mm. The beam projects 550 mm each side at the end pier. Restricting the load path to 500 mm gives 5.742 MPa even at gross depth. Check effective width, bearing, anchorage, diagonal steel, opening bars, face steel and local load spreading. A new joint or core arrangement needs fresh analysis.
- **M1.** Six conventional braces exceed the compression screen. The peak utilization is 1.101 at brace 1236. Verify section grade, effective length and buckling assumptions before redesign.
- **M2, M4, M6.** Changing the model invalidated old device reviews. The initial M2 control retained steel, duplicating M1. The initial M4 run stopped during strength combinations. Both are excluded. The replacement runs use the archived inverted-V study, the same common grid (K 362478.46 kN/m, Cd 5200 kN/(m/s)^0.4, α 0.4), and checked eight pairs of waveforms. The linear runs retain mass, omit 20, 20 and 40 replaced steel braces respectively and assign no supplemental damping. The device grid is a research proposal. These results cannot establish energy dissipation or qualify a device.

## Reproduction and references

Follow the [trial procedure](../../source/components/model/core_trial.py.md) and the [load declarations](../../source/components/nbc105/linear_combination_schedule.py.md). In Run all checks use the pier and coupling review, then save both Studio projects per layout. Use the linked OpenSeesPy calculations for the full model. Native Studio files are inspection copies with different capabilities. The report checks all 225 piers and 100 coupling beams per layout against strength gravity and 16 signed MRSM cases. The peaks of distinct spectrum components may occur at different times.

The [calculation notes](../../source/components/model/core_review.py.md) identify the equations, assumptions and page references. See [NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) §§3.2.1, 3.6, 4.3, 5.5.3, 6–7 and Annex A §§5.1–5.6. See BIS IS 16700:2023 §8.5.8 and Table 7, pp. 13–14, [IS 456:2000 Table 20](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=74), and IS 800:2007 §7.1.2.1. These calculations do not constitute complete code compliance or a construction design.
