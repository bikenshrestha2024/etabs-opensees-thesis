# Trial 1 building in all layouts M0 to M6

Gravity, equivalent static method and response spectrum, 30 December 2026. The same sizes and the same bars in every layout, and each layout with its own Rayleigh period and forces.

| Layout | Braces / dampers | First period (s) | Base shear X / Y (kN) | Drift ULS / SLS (%) | Beams | Columns | Joints | Walls | Coupling | Braces | Over |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M0 | 0 / 0 | 2.353 | 30,229 / 28,724 | 1.14 / 0.19 | 0.986 | 0.596 | 0.973 | 0.983 | 0.930 | none | 0 |
| M1 | 20 / 0 | 2.258 | 31,161 / 28,740 | 1.04 / 0.19 | 0.976 | 0.637 | 0.980 | 0.963 | 0.963 | 0.765 | 0 |
| M2 | 0 / 20 | 2.353 | 30,249 / 28,754 | 1.14 / 0.19 | 0.987 | 0.597 | 0.972 | 0.983 | 0.931 | none | 0 |
| M3 | 56 / 0 | 2.232 | 31,657 / 28,769 | 1.02 / 0.19 | 0.973 | 0.609 | 0.976 | 0.963 | 0.980 | 0.681 | 0 |
| M4 | 36 / 20 | 2.308 | 31,015 / 28,783 | 1.08 / 0.19 | 0.961 | 0.587 | 0.865 | 0.971 | 0.957 | 0.703 | 0 |
| M5 | 112 / 0 | 2.216 | 31,887 / 28,815 | 1.00 / 0.19 | 0.986 | 0.611 | 0.963 | 0.963 | 0.988 | 0.666 | 0 |
| M6 | 72 / 40 | 2.307 | 31,096 / 28,842 | 1.08 / 0.19 | 0.997 | 0.586 | 0.859 | 0.963 | 0.960 | 0.686 | 0 |

The columns from Beams to Braces show the largest demand over strength. The limit is 1.000. Drift limits are 2.5 % for ULS and 0.6 % for SLS (NBC 105:2025 main code §5.5.3, p. 37).

**Every member passes in every layout.**

## Building

| Part | Size |
| --- | --- |
| Beams | 650 × 1,050 mm. The 56 beams above the braces at storeys 13 and 25 are 950 × 1,150 mm |
| Columns, walls | 1,300 mm square, 600 mm |
| Steel plate in the walls | **55 mm in storeys 1 to 5, 36 mm from storey 6 up** |
| Coupling beams | 600 × 1,500 mm with diagonal bars, modelled as beams |
| Steel braces | 406.4 × 20 mm, inverted V, hinged |
| Dampers | Cd 5,200 kN(s/m)^0.4, exponent 0.4 |
| Concrete, bars | M45, Fe550 |

## One set of bars

The first set was made for M5. Without braces the wide beams at storey 13 take more frame bending, so M0 was short of bars there, up to 1.55. M3, M4 and M6 asked for more in some wall piers and hoops. The common set takes the most that any layout needs: 24 beams and 44 wall piers have more bars than in the first set. Against the bars once chosen for 36 mm plates, 140 of 225 piers have more. No size changed.

Every layout has the same 1,778 beam zones, and each is checked with the bars that are really there. The first issue of this report, of 11:04 on 30 December 2026, left out the bars in the middle of the wide beams where a layout has no brace: 244 zones in M0 to M4 and M6. They are checked now. Their highest use is 0.62, and no other value changed.

The nonlinear run of M5 that started on 30 December 2026 has the first set. It has to be repeated with the common set.

## The harder upper case

If a buckled brace held nothing, some beams above the braces would be over: M1 14 (up to 1.23), M3 28 (up to 1.22), M4 22 (up to 1.11), M5 56 (up to 1.23), M6 40 (up to 1.10). The result above counts 0.3 of the expected brace strength after buckling, as ANSI/AISC 341-22 §F2.3(b), p. 9.1-69, allows. With the factor 2.75 for steel frames of NBC 105:2025 Annex B §6.2, p. 94, some columns at storey 12 would be over: M1 6 (up to 1.87), M3 10 (up to 1.65), M4 8 (up to 1.13), M5 10 (up to 1.67), M6 8 (up to 1.21). Both are questions for the supervisor.

- [Word report](Trial1_All_Layouts.docx) · [Excel workbook](Trial1_All_Layouts.xlsx)
- Tables: [result](Result.csv), [members](Members.csv), [walls with bars](Walls.csv), [changed beam bars](Beam_Bars.csv), [beams](Beams.csv), [columns](Columns.csv), [coupling beams](Coupling_Beams.csv), [upper case](Upper_Case.csv), [periods and drifts](Response.csv)
- [Method and scripts](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md)

![Largest use of every member kind](01_Largest_Use.png)

![Storey drift](02_Storey_Drift.png)

The nonlinear runs of this building are still open. Research result, not a design approval.
