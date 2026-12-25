# Same sizes and same bars in M0 to M6, 25 December 2026

**M0 to M6 now have the same size and the same bars in every beam, column, wall, coupling beam and slab. All members of all layouts pass gravity, ESM, MRSM and the elastic time histories.** The layouts differ only by their outrigger braces and dampers, so their results can be compared directly. No size changed. The nonlinear trials started again with these bars.

Sizes: [ribbed SHS 350 × 16 braces, 25 December 2026](../20261225_SHS350x16_R90x14_SIZES/README.md). Full bar schedule: [Excel](../../../REPORTS/ALL_LAYOUTS/COMMON_BARS/20261225_SHS350x16_R90x14/Common_Bars.xlsx) and [Word](../../../REPORTS/ALL_LAYOUTS/COMMON_BARS/20261225_SHS350x16_R90x14/Common_Bars.docx).

## Why

Until now the bars were chosen for each layout alone. Compared with M0, up to 450 of 450 column storeys and 221 of 225 wall piers had other bars. A difference between two layouts could then come from the bars as well as from the outrigger.

## Method

1. The nodes, beams, columns, walls and coupling beams of the seven models were compared. They are identical. The braces are additional members.
2. The load combinations of all layouts (NBC 105:2025 §3.6.1, printed pp. 19–20) form one list, together with the frame-alone case (§1.3, printed p. 3). The raised force beside a brace (Annex B §6.2, printed p. 94) stays in the combinations of its own layout.
3. The bar rules of Annex A §§4–5, printed pp. 60–80, run once on this list ([program](../../source/components/nbc105/common_design.py.md)).
4. The wall piers also follow the elastic time histories of every layout (§8.1.3, printed pp. 42–43).
5. Each layout is checked again with its own forces.

## Result

Use is demand over strength. 1.00 is the limit. The table shows the highest use of all checks: gravity, ESM and MRSM at ULS, SLS, and the mean of eight elastic time histories.

![Highest use of every kind of member in each layout](Highest_Use.png)

| Layout | Beams | Columns | Wall piers | Coupling beams | Steel braces | ULS combinations | SLS combinations | Elastic drift X / Y |
|---|---:|---:|---:|---:|---:|---|---|---|
| M0 | 1.00 | 0.64 | 0.99 | 0.97 | – | 17 of 17 | 8 of 8 | 0.57% / 0.77% |
| M1 | 1.00 | 0.62 | 0.95 | 0.97 | 1.00 | 17 of 17 | 8 of 8 | 0.52% / 0.69% |
| M2 | 1.00 | 0.64 | 0.99 | 0.97 | – | 17 of 17 | 8 of 8 | 0.57% / 0.77% |
| M3 | 0.98 | 0.58 | 0.99 | 0.97 | 0.85 | 17 of 17 | 8 of 8 | 0.52% / 0.68% |
| M4 | 1.00 | 0.58 | 0.97 | 0.94 | 0.86 | 17 of 17 | 8 of 8 | 0.54% / 0.72% |
| M5 | 0.98 | 0.57 | 0.98 | 0.99 | 0.82 | 17 of 17 | 8 of 8 | 0.53% / 0.69% |
| M6 | 1.00 | 0.55 | 1.00 | 0.99 | 0.83 | 17 of 17 | 8 of 8 | 0.54% / 0.73% |

The drift limit is 2.5% (§5.5.3, printed p. 37). A use of 1.00 is a rounded number below the limit. The dampers of M2, M4 and M6 keep their size, with a use of 0.94, 0.91 and 0.90. The table does not repeat the raised force beside braces. The bar design covers it, with a column use of up to 0.99.

## Elastic time history of every member

This check is new. Eight matched pairs act in X and Y together, with P-Delta and 5% damping. The earthquake forces are divided by Rμ = 3.5, and the mean of the eight records counts (§§8.1.1–8.1.3, printed pp. 42–43).

It found one weakness that the spectrum method does not show. The corner piers of storey 2 get their uplift from X and Y at the same instant. With the earlier bars one pier of M3 (1.12) and two piers of M5 (1.03 and 1.43) failed. More vertical bars solved it. The highest use of a wall pier is now 0.97 (M5).

## Steel

Longitudinal steel in tonnes, without laps, hoops and horizontal wall bars.

| Bars | Beams | Columns | Walls | Coupling beams | Total |
|---|---:|---:|---:|---:|---:|
| M0 alone | 164 | 188 | 73 | 27 | 452 |
| M1 alone | 155 | 280 | 70 | 29 | 533 |
| M2 alone | 164 | 188 | 73 | 27 | 453 |
| M3 alone | 154 | 380 | 84 | 30 | 648 |
| M4 alone | 162 | 326 | 77 | 27 | 593 |
| M5 alone | 152 | 399 | 103 | 32 | 686 |
| M6 alone | 162 | 351 | 89 | 29 | 631 |
| **Common bars, every layout** | **174** | **406** | **106** | **33** | **720** |

The columns need the most extra steel, because the columns below the outriggers of M5 and M6 now set the bars of all layouts. M0 and M2 are therefore stronger than they would need to be. The steel weight says nothing about the benefit of an outrigger.

## Limits

- The nonlinear trials decide about the inelastic deformations (§9.3, printed pp. 45–48). None is finished with these bars yet. The six started trials of M1 with its own bars were stopped and do not count.
- Dampers are left out of the elastic models, because their force depends on speed.
- The records act in one orientation. §9.3.2.3(c), printed p. 47, asks for both in the nonlinear runs.
- Laps, anchorage and crossing bars need drawings.
