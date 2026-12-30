# Trial 1, M5, Gorkha XY: first nonlinear run

**Every check that decides is inside its limit.** The highest use is **0.75**: beams, shear with the torsion of the same moment, storey 7, 678. The limit is 1.00.

Calculated: 41.785 to 49.285 s of the Gorkha record in both directions together, 30 December 2026. This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, pp. 45-48. It is a research result and no design approval.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial1_first_bars_M5_Gorkha_XY_Results_6ffecc.xlsx), 7.6 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial1_first_bars_M5_Gorkha_XY_Results_27893b.docx), 3.4 MB

[Page of the run with all figures](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/FirstRun/M5_Gorkha_XY/README.md) · [Comparison table](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/FirstRun/M5_Gorkha_XY/Comparison.csv)

## What changed against the earlier run

The earlier run of 27 December has the same braces (406.4 × 20 mm), columns, walls, record and interval. It has 36 mm plates in every storey and 650 × 1,050 mm beams above the braces. This run has 55 mm plates in storeys 1 to 5, 950 × 1,150 mm beams above the braces, and other bars.

| Response | Now | Before |
| --- | --- | --- |
| Top storey movement X (mm) | 326 | 318 |
| Top storey movement Y (mm) | 618 | 643 |
| Largest storey drift X (%), limit 2.5, NBC 105:2025 main code §5.5.3, p. 37 | 0.53 | 0.46 |
| Largest storey drift Y (%), limit 2.5 | 0.88 | 0.89 |
| Largest base shear X (kN) | 56,165 | 55,832 |
| Largest base shear Y (kN) | 84,644 | 84,035 |

| Member | Check | Use now | Use before | Where now | Where before |
| --- | --- | --- | --- | --- | --- |
| Beams | Shear with the torsion of the same moment | **0.75** | 0.79 | Storey 7, 678 | Storey 6, 798 |
| Walls | Shear of a single pier | **0.73** | 1.05 | Storey 6, Y12_Z20-24_X6-12, plate alone | Storey 2, Y12_Z4-8_X6-12, plate alone |
| Beams | Shear | **0.69** | 0.70 | Storey 7, 678 | Storey 6, 679 |
| Walls | Shear of all walls of one direction | **0.61** | 0.82 | Storey 6, All Y walls, plate alone | Storey 2, All Y walls, plate alone |
| Walls | Shear of the whole wall against its expected strength | **0.50** | 0.73 | Storey 6, Y12_Z20-24_X6-12 | Storey 2, Y12_Z4-8_X6-12 |
| Columns | Shear | **0.49** | 0.51 | Storey 14, 8 | Storey 12, 10 |
| Walls | Strain of the diagonal concrete | **0.47** | 0.56 | Storey 1, 6426 | Storey 1, 6426 |
| Storeys | Drift | **0.35** | 0.35 | Storey 18, Y | Storey 18, Y |
| Walls | Vertical concrete strain at the wall ends | **0.33** | 0.40 | Storey 1, 6426 | Storey 1, 6426 |
| Steel plates | Shear in the plate itself | **0.31** | 0.42 | Storey 2, Y12_Z4-8_X6-12 | Storey 2, Y12_Z4-8_X6-12 |
| Walls | Horizontal steel, minimum only for plated piers | **0.30** | 2.69 | Storey 1, X6_Z0-2.5_X6-8 | Storey 2, Y12_Z4-8_X6-12 |
| Walls | Strain of the confined ends | **0.25** | 0.30 | Storey 1, 6424 | Storey 1, 6424 |
| Braces | Shortening after buckling | **0.25** | 0.46 | Storey 13, 1232 | Storey 13, 1232 |
| Coupling beams | Hinge rotation after yield | **0.19** | 0.13 | Storey 5, 718 | Storey 5, 718 |
| Beams | Strain of the confined core | **0.19** | 0.20 | Storey 11, 373 | Storey 11, 373 |
| Walls | Vertical bar strain at the wall ends | **0.18** | 0.25 | Storey 1, 8927 | Storey 1, 8927 |
| Columns | Strain of the confined core | **0.15** | 0.18 | Storey 1, 1010 | Storey 1, 1150 |
| Walls | Shear angle of the piers | **0.10** | 0.13 | Storey 2, Y12_Z4-8_X6-12 | Storey 2, Y12_Z4-8_X6-12 |
| Walls | Strain of the horizontal bars | **0.03** | 0.06 | Storey 2, 10391 | Storey 2, 10391 |
| Braces | Extension after yield | **0.00** | 0.12 | Storey 25, 1308 | Storey 13, 1233 |

The wording of these rules changed between the two runs: walls, horizontal steel, minimum only for plated piers.

The horizontal steel falls from 2.69 to 0.30 because the plate alone now carries every pier that has one. Before, the plate of one pier was over (1.05), so the rule asked for the full shear steel there. Both versions of the rule ask for the least steel where the plate is enough.

The basis of every check, with clause and page, is in the page of the run. Codex checked the same run separately and found the same highest use, 0.7545 on beam 678 at storey 7: [B21 report](../B21_GORKHA_XY/README.md).

## What to know

- **These are the first M5 bars, not the common set.** The queue repeats M5 Gorkha XY with the common bars of M0 to M6. That run counts for the design.
- **X movement:** the largest value comes at 7.19 s of 7.50 s, in the last swing of the interval. Only the full record can show whether a later swing is larger.
- **Side values above 1.00** inform only, and another check decides. They are columns, axial compression with gravity 1.59; walls, shear of all walls of one direction, as if they had no plate 2.31; walls, shear of a single pier, as if it had no plate 2.30; walls, total demand on gross RC reference screen 2.68; steel plates, axial force, bending and shear of the plate at the same time 1.36; coupling beams, shear 1.00; braces, tension 1.02; braces, compression 1.09.
- **Steel plates:** at the wall foot the plate reaches its yield strength under axial force, bending and shear together. The wall strains decide there, and they are at 0.33 of their limits at most.
- **No brace fracture** is in the model.
