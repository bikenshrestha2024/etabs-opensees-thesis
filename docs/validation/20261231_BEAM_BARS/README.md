# Continuous beam bars in every grid line, M0 to M6

User request of 31 December 2026: "just use larger dia bar rather than doing it like that. bar in grid should be continuous also", and later "middle beam bar is without stirrup".

[Table of the lines](Tables/Lines.csv) · [Drawings and report](../20261231_MEMBER_DETAILS/README.md) · [Tests](../../../tests/test_beam_line_bars.py)

## Rule

- One bar size and one number of bars at the top, and one at the bottom, from the first to the last support of a grid line. The places across the beam do not change.
- Every bar has its own stirrup leg: 4 to 6 bars and legs in beams of 650 mm, 6 to 8 in beams of 950 mm. Top and bottom have the same number of bars.
- One layer on each face, bars of 20 to 40 mm. Only the spacing of the stirrups changes along the line.
- Clear gap between bars at least 25 mm and one bar size (IS 456:2000 §26.3.2), at most 150 mm (§26.3.3, Table 15, value for Fe500).
- Beams along Y have their bars 20 to 40 mm further inside, just under the bars along X. In storey 12 the bars along X go under. Four beams along Y there need the full height.
- Bars that pass between the column bars with 5 mm to spare come first.
- Side bars, beam sizes, walls and coupling beams stay. The column bars keep their number and size and stand single or in pairs in the stirrup corners.

The 404 lines are the same in all seven layouts. A line ends where the beam size changes: storey 25 at X = 0 and 24 m, where the middle bay is 650 × 1,050 mm between beams of 950 × 1,150 mm.

## Examples

| Beam | Storey | Earlier bars at the start, top / bottom | New bars, whole line |
| --- | --- | --- | --- |
| 515 | 25 | 17Ø16 / 17Ø16 | 7Ø28 / 7Ø28 |
| 317 | 17 | 12Ø20 / 7Ø25 | 5Ø36 / 5Ø32 |
| 612 | 9 | 4Ø40 / 3Ø40 | 5Ø32 / 5Ø32 |
| 620 | 1 | 2Ø36 / 2Ø36 | 5Ø25 / 5Ø25 |

The main bars weigh 251.5 t, 8 % more than the earlier 231.9 t. The stirrups weigh about 271 t, 18 % more than the earlier 229 t, because they have more legs.

## Checks

**Gravity, ESM and MRSM, M0 to M6.** No member is over its limit.

| Members | Highest use |
| --- | --- |
| Beams | 0.98 |
| Coupling beams | 0.943 |
| Joints | 0.935 |
| Walls | 0.897 |
| Columns | 0.736 |

**Thirteen finished nonlinear runs.** Their recorded beam forces are compared with the new bars in [Runs.csv](Tables/Runs.csv).

| | Earlier bars | New bars |
| --- | --- | --- |
| Highest beam shear against the real stirrup strength | 0.77 | 0.69 |
| Zones at yield, M0 Chi-Chi YX | 859 | 617 |
| Zones at yield, M5 Gorkha XY | 380 | 303 |

These runs had the earlier bars in the model. The comparison shows no sign of a problem, but only new runs with the new bars can prove them. Single zones have a recorded moment of up to 1.54 times the new strength. They would yield earlier than before.

**Room at the columns.** 2,500 layers of beam bars meet a column. In 58 of them one layer has no room for all bars beside the column bars, mostly 6Ø32 and 8Ø28 of storey 13. One bar has to go into a second layer or two bars have to touch there ([table](Tables/Column_Fit.csv)). In most other layers some bars move sideways inside the column.

## Files

| File | Content |
| --- | --- |
| `Tables/Lines.csv` | Bars, level and stirrups of the 404 lines |
| `Tables/Sections.csv`, `Map.csv`, `WallAndHeader.json`, `Digest.json` | Bar tables in the format of the models |
| `Tables/Runs.csv` | Finished runs against the earlier and the new bars |
| `Tables/Column_Fit.csv` | Room for every layer of beam bars at the columns |

```powershell
python -B docs/validation/20261231_BEAM_BARS/line_bars.py <outputs folder> <folder with M0 to M6 of check_trials.py> [<the same folder after a check of these tables>]
python -B docs/validation/20261231_BEAM_BARS/check_runs.py <outputs folder>
python -B docs/validation/20261231_BEAM_BARS/column_fit.py
```

## Open

- Runs that started before 1 January 2027, 00:31, have the [earlier tables](../20261230_FINAL_SIZES/Tables/). Every later run has these bars, see the [page of the runs](../20261231_FINAL_RUNS/README.md).
- Laps, couplers and hooks belong to the detailing.
- This is research output and no design approval.

Newer tables: the [paired bars](../20270102_PAIR_BARS/README.md) of 2 January 2027 add door bars in the X walls and Ø36 bars in four beams of storey 13.
