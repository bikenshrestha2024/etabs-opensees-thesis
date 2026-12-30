# Trial 1 damper sizing and wall interaction

[Excel calculations](FVD_T1.xlsx) · [Word review](FVD_T1.docx) · [Reproduction](../../../../../../docs/validation/20261230_FVD_T1/README.md) · [M2 interval and archive](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/QuickResults/Runs/003_M2_Loma_Prieta_XY/README.md)

**Keep Cd 5,200 kN(s/m)^0.4, α 0.4 and K 362,478.46 kN/m per leg for numerical evaluation.** Both M6 levels have the same properties. This choice has a completed damped Trial 1 interval and preserves force reserve. The revised building still has unresolved member comparisons. Keep the building queue held.

## Full motion tests with nonlinear dampers and elastic members

The [96-mode bases](Modes.csv) use the exact Trial 1 assignments. The [432 responses](Motions.csv) cover three layouts, eight pairs, two orientations, three coefficients and three device property factors. Each M6 response gives two rows. The [19 half-step checks](Refined.csv) changed peak force by at most 0.0063%. The [four level envelopes](Sizing.csv) below include the study margins. Piston stroke excludes the spring.

| Location | FVD / CHS | Event at highest force | Peak kN | Check kN | Check mm |
|---|---:|---|---:|---:|---:|
| M2 S13 | 20 / 0 | Kocaeli YX | 2,305.75 | 2,643.65 | 38.86 |
| M4 S13 | 20 / 36 | Kocaeli YX | 2,196.66 | 2,494.22 | 37.96 |
| M6 S13 | 20 / 36 | Kocaeli YX | 2,185.79 | 2,487.17 | 37.71 |
| M6 S25 | 20 / 36 | Kobe XY | 1,978.66 | 2,248.70 | 24.74 |

Kocaeli YX governs speed and force at storey 13. Northridge XY governs piston travel at all four locations and speed at the cap truss. Gorkha XY governs individual damper work. Cd 4,800 reduces the largest force check to 2,452.34 kN but increases worst nominal drift from 0.92918% to 0.93367%. Cd 5,800 gives 0.92281% and 2,922.94 kN, leaving 77.06 kN to the project limit.

## Completed building interval

[M2 Loma Prieta XY](Matched.csv) covers 4.355–9.855 s. Peak terminal force fell 3.50% to 1,818.55 kN and end travel fell 9.84% to 24.56 mm relative to P36. Frame and modal basis changed. The [two checks](Actual.csv) gave 2,322.73 kN and 41.93 mm against 3,000 kN and ±125 mm. [All 20 legs](Legs.csv) use 2,249 states. The work sign is unverified. [Earlier P36 evidence](../FVD_M246/README.md) includes 520 histories over 20 windows. Its partial Trial 1 comparison is superseded here. No common M4 or M6 building interval had finished at publication.

All 23 M2 numerical screen entries were within limits. [Eleven comparisons](MemberChecks.csv) were above their references, including both sample resolutions of the plate interaction. Four gaps cover paired beam histories, column interaction at unsampled times, joint checks and work sign. Steel braces are absent from M2. For the complete common frame see [elastic member checks](../TRIAL1_M0_M6/Result.csv) and the [separate upper cases](../TRIAL1_M0_M6/Upper_Case.csv).

- [Plate results](PlateSummary.csv) put the M2 sampled reference at 1.34241 and the full peak at **1.34342** at 8.445 s. Plate shear accounted for 96.45% only at that cut and time. Axial force and bending govern. See [all flagged cuts](PlateFlags.csv), [floor envelopes](PlateFloors.csv) and [source hashes](PlateSource.csv).
- [Column 193, end J](ColumnFlags.csv) at storey 25 reached **1.02997** at 9.835 s. [All 900 ends](ColumnPMM.csv) cover 276 times each. At fixed actions, [24Ø36](ColumnSensitivity.csv) gives 0.88109 versus the installed 20Ø36. Coupling beam 833 reached a diagonal reference of 1.14945. Beam 462 crossed the steel yield reference. These comparisons need cyclic response review.
- A 70 mm plate at S1 and 60 mm at S2 reduces the peak M2 reference to 0.93315 under the saved actions. Across M0–M3 the governing projection is 0.98037 at 345 MPa and 1.02429 at 335 MPa. No alternate plate or column cage was installed. Changes require new matched demand because net concrete area, stiffness and force redistribution can change.
- The [linear source check](LinearAudit.csv) corrected an inherited M5 comparison file for M2. All 29,340 nonlinear rows were unchanged. Earlier release files are preserved. The [188 installed legs](../FVD_M246/Assignments.csv) were rechecked against both Studio formats and the IFC files.

The project assumes full bond, shared in-plane movement, rigid transfer at assigned nodes and idealized devices. Results are for thesis screening only.
