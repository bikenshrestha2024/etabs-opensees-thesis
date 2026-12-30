# Beams at the outrigger and cap truss floors

Two trials for layout M5, 30 December 2026. Linear checks only: gravity, equivalent static method and response spectrum.

| | Brace (mm) | Beams above the braces (mm) | Members over | Change of load |
| --- | --- | --- | --- | --- |
| Present building | 406.4 × 20 | 1,168 to 1,250 square | 0 | |
| **Trial 1** | 406.4 × 20 | **950 × 1,150** | 0 | 2,369 kN lighter |
| Trial 2 | 457 × 22.2 | 1,100 × 1,150 | 0 | 926 kN lighter |
| Codex assembly A | 406.4 × 20 | 1,375 to 1,400 wide | 0 | 1,524 kN heavier |
| Codex assembly B | 508 × 18, wall too thin | 1,375 to 1,400 wide | 0 | 1,667 kN heavier |

Trial 1 is the better choice. Its first nonlinear run, M5 with Gorkha XY from 41.785 to 49.285 s, started on 30 December 2026. The result follows here.

Members over is counted with wall bars chosen for the forces of each building. The wall bars that the present building really has were chosen for 36 mm plates at all storeys. With the 55 mm plates at storeys 1 to 5 they are short in 44 of 225 piers, by up to 12 %. In Trial 1 this happens in 38 piers, by up to 6 %. Trial 1 therefore runs with [more bars in 110 piers](Wall_Bar_Changes.csv) and no change of size. All its members then pass. The largest shear of any load case needs 46 % of the present horizontal bars. The rest of that check is the rule to give a pier horizontal bars for its full shear limit.

- [Word report](Outrigger_Beams.docx) with the reasons, clauses and pages
- [Excel workbook](Outrigger_Beams.xlsx) with all values and formulas
- Tables: [result](Result.csv), [56 beams with bars](Beams.csv), [all members](Members.csv), [periods and drifts](Response.csv), [size screen](Size_Screen.csv), [brace sizes](Brace_Sizes.csv), [recorded brace pulls](Recorded_Pulls.csv), [brace ends](Brace_Ends.csv)
- [Method and scripts](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md)

![Beam width needed](01_Beam_Width.png)

![Recorded brace pulls](02_Recorded_Pulls.png)

Research result, not a design approval.
