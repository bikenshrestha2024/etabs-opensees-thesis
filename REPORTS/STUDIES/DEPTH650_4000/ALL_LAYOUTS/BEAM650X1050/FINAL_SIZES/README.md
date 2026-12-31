# Final member sizes for M0 to M6

One list of sizes and one set of bars for all seven layouts (Trial 3, 30 December 2026). [Word report](Final_Sizes_M0-M6.docx) · [Excel tables](Final_Sizes_M0-M6.xlsx) · [How it was made](../../../../../../docs/validation/20261230_FINAL_SIZES/README.md) · [Bar tables](../../../../../../docs/validation/20261230_FINAL_SIZES/Tables/Map.csv)

| Member | Storeys | Size (mm) |
| --- | --- | --- |
| Beams | 1 to 11, and the ordinary beams of 12 and 25 | 650 × 1,050 |
| Beams | 14 to 24 | 650 × 950 |
| Beams, outrigger, belt and cap truss floors | 12, 13 and 25 | 950 × 1,150 |
| Columns | all | 1,300 × 1,300 |
| Shear walls, M45, mesh in two curtains | all | 600 |
| Steel plate in the walls | 1 to 5 / 6 to 25 | 55 / 36 |
| Coupling beams | all | 600 × 1,500, span 2.0 m |
| Braces, inverted V, hinged | 13 and 25 | round tube 406.4 × 20, 345 MPa |
| Dampers | 13 and 25 | 5,200 kN·(s/m)^0.4, rated 3,000 kN and ±125 mm |
| Slab | all | 140 |

| Wall bars | Vertical, each face | Horizontal, each face | Wall ends, each 400 mm |
| --- | --- | --- | --- |
| Storeys 1 to 5 | Ø25 at 150 mm | Ø20 at 100 mm | 6 Ø36 |
| Storeys 6 to 25 | Ø20 at 150 mm | Ø20 at 125 mm | 6 Ø25 |

Coupling beams, each diagonal: 14 Ø32 in storeys 1 to 10, 10 Ø32 in 11 to 17, 6 Ø36 in 18 to 24 and 12 Ø32 in 25.

![Beams of every storey](01_Beams_By_Storey.png)

- Gravity, ESM and MRSM pass for every member in M0 to M6. The highest wall use is 0.90, the highest coupling beam use 0.94.
- Columns in the nonlinear runs are compared with the confined strength of the model, 56 to 63 MPa. The highest use is 0.73, in a roof column of M1. M45 is enough, and M50 is the highest grade allowed.
- The nonlinear values come from seven finished runs of these sizes, one for each layout, with confined concrete and real yield strengths. All members are inside their limits, see [Nonlinear strength](../NONLINEAR_STRENGTH/README.md). They replace the earlier beam estimate of 0.85, which was too low.
- The 28 beams of storey 13 above the braces have hoops of Ø16 at 100 mm with six legs instead of four since 31 December 2026, see [Six hoop legs](../../../../../../docs/validation/20261231_SIX_LEGS/README.md). The finished runs had four.
- Every beam has side face bars to IS 456:2000 §26.5.1.3. The beams above the braces have 6 Ø28 per face for the brace force along the beam.

Tables: [Final_Sizes](Final_Sizes.csv) · [Beams_By_Storey](Beams_By_Storey.csv) · [Wide_Beams](Wide_Beams.csv) · [Side_Face_Bars](Side_Face_Bars.csv) · [Force_Along_Beams](Force_Along_Beams.csv) · [Recorded_Brace_Forces](Recorded_Brace_Forces.csv) · [Columns_By_Storey](Columns_By_Storey.csv) · [Walls_By_Storey](Walls_By_Storey.csv) · [Concrete_Strength](Concrete_Strength.csv) · [Column_Strength](Column_Strength.csv) · [Column_Ends](Column_Ends.csv) · [Grades](Grades.csv) · [Wall_Steel](Wall_Steel.csv) · [Layouts](Layouts.csv) · [Change](Change.csv) · [Nonlinear_Runs](Nonlinear_Runs.csv) · [Options](Options.csv)

Research result. A finished solution is not a design approval.
