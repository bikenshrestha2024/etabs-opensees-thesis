# Common sizes with ribbed SHS 350 × 350 × 16 braces, M0 to M6

25 December 2026 · NBC 105:2025 · research output, not a design approval

**Replaced on 26 December 2026** by [ribs of 84 × 15 mm](../20261226_SHS350x16_R84x15_SIZES/README.md) with the same steel area. This page stays as the record of the former ribs.

**Only the steel braces of M1, M3, M4, M5 and M6 changed since the [plain 20 mm tube](../20261225_SHS350x20_SIZES/README.md).** They are now SHS 350 × 350 × 16 with one flat rib of 90 × 14 mm along the middle of each face, in inverted V, fy 345. Dampers have no ribs. M0 has no braces and M2 has only dampers, so both stay as they are.

**Same bars since 17:50.** All layouts now share one bar design as well as one size set. The bars and uses below belong to the earlier design of each layout alone. See [same sizes and same bars in M0 to M6](../20261225_COMMON_BARS/README.md).

## Why

**Newer limit since 26 December.** The numbers below use FEMA 356. The project now uses ANSI/AISC 342-22 Table C3.4, printed pp. 38–39. With it the brace is at its limit and not yet shown to pass. See the [finished runs of M1](../../source/components/nonlinear_time_history/buckling_braces.py.md#finished-runs-of-m1-against-this-limit).

In the Gorkha record brace 1232 of M1 shortened by 39.3 mm. The plain tube may shorten by 30.4 mm (7.6 mm until it buckles and 22.8 mm after that; FEMA 356 Table 5-7, p. 5-44). The mean of three records was 1.10 times the limit.

A rib halves the free width of the tube wall. The wall then counts as stocky and the brace may shorten by 38.3 mm. **FEMA 356 does not name ribs. Counting the free width between corner and rib is a judgement of this project and needs the approval of the supervisor.**

The outside size is unchanged and the steel area is the same, 26,416 against 26,400 mm². Weight, stiffness and strength of the building stay as they were.

| Brace | Area | Why not |
|---|---:|---|
| SHS 350 × 350 × 20, ribs 100 × 12 | 31,200 mm² | 19% stronger. Ten columns of M3 beside the braces were too small, up to 1.25, and one wall pier reached 1.05 |
| SHS 350 × 350 × 16, ribs 100 × 14 | 26,976 mm² | Storey 12 of M3 fell from 0.6996 to 0.6955 of the stiffness of storey 13, limit 0.70, and M5 also fell below the limit (§5.4.1.2, printed p. 33) |
| SHS 350 × 350 × 16, ribs 88 × 14 | 26,304 mm² | The braces of M1 reach 1.00 of their buckling strength |
| **SHS 350 × 350 × 16, ribs 90 × 14** | **26,416 mm²** | **Adopted** |

The buckling strength uses column curve b of a welded box section (IS 800:2007 Table 10, printed p. 44) instead of curve a of a hot rolled tube. The table does not show a tube with ribs, so the supervisor has to agree to this choice too. The rib itself is stocky: 90/14 = 6.4 is below 7.15 (IS 800:2007 Table 2, printed p. 18).

## Static and spectrum results

Use is demand over limit, so 1.00 is the limit. Bars are chosen for each member, so a use near 1.00 means that the steel was fitted to the force. The wall column is the shear stress over 0.62√fck.

**Coupling beams.** Since the second design of 25 December the diagonal bars carry the shear, the bending and the axial force together (Annex A §5.5, printed p. 79). This needs about 55% more diagonal steel, 56 to 67 t instead of 36 to 43 t in the whole building, in the same beam size. Horizontal wall bars are 20 mm at most, so that the diagonals pass between the wall bars. See the [clause check](../20261225_COUPLING_BEAM_AND_NLTHA_CLAUSES/README.md).

| Layout | Beams | Columns | Wall shear stress | Coupling beams | Braces | Dampers | Members that fail | ULS combinations | SLS combinations |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| M0 | 1.00 | 1.00 | 0.74 | 1.00 | – | – | 0 | 17 of 17 | 8 of 8 |
| M1 | 1.00 | 0.97 | 0.80 | 1.00 | 1.00 | – | 0 | 17 of 17 | 8 of 8 |
| M2 | 1.00 | 1.00 | 0.74 | 0.99 | – | 0.94 | 0 | 17 of 17 | 8 of 8 |
| M3 | 1.00 | 0.99 | 0.97 | 1.00 | 0.85 | – | 0 | 17 of 17 | 8 of 8 |
| M4 | 1.00 | 1.00 | 0.78 | 1.00 | 0.86 | 0.91 | 0 | 17 of 17 | 8 of 8 |
| M5 | 1.00 | 0.99 | 0.92 | 1.00 | 0.82 | – | 0 | 17 of 17 | 8 of 8 |
| M6 | 1.00 | 0.98 | 0.79 | 1.00 | 0.83 | 0.90 | 0 | 17 of 17 | 8 of 8 |

| Layout | Static drift ULS X / Y (%) | Spectrum drift ULS X / Y (%) | Static drift SLS X / Y (%) | Frame alone X / Y (kN) | Largest column steel (%) |
|---|---|---|---|---|---:|
| M0 | 0.746 / 1.420 | 0.564 / 0.771 | 0.134 / 0.219 | 6,220 / 6,312 | 1.56 |
| M1 | 0.667 / 1.175 | 0.521 / 0.702 | 0.125 / 0.196 | 6,679 / 6,317 | 3.13 |
| M2 | 0.746 / 1.422 | 0.564 / 0.771 | 0.134 / 0.219 | 6,225 / 6,320 | 1.56 |
| M3 | 0.658 / 1.148 | 0.519 / 0.698 | 0.123 / 0.192 | 6,856 / 6,325 | 3.72 |
| M4 | 0.698 / 1.287 | 0.538 / 0.733 | 0.129 / 0.206 | 6,542 / 6,328 | 3.72 |
| M5 | 0.659 / 1.144 | 0.526 / 0.707 | 0.123 / 0.190 | 6,989 / 6,338 | 3.91 |
| M6 | 0.695 / 1.286 | 0.540 / 0.736 | 0.129 / 0.206 | 6,607 / 6,344 | 3.99 |

Drift limits are 2.5% at ULS and 0.6% at SLS (§5.5.3, printed p. 37). Column steel may be at most 4% (Annex A §4.2.2(c), printed p. 65).

**Storey stiffness.** The ratio of storey 12 to storey 13 in X with the design loads is 0.876 in M1, **0.6995 in M3** and 0.7008 in M5. The limit is 0.70 (§5.4.1.2, printed p. 33). By the letter of the rule storey 12 of M3 is a soft storey, as it was with the plain tube (0.6996). The design uses the response spectrum method, which is allowed for all types of structures (§3.2.2, printed p. 17).

## Building test

M1 with the Northridge pair, 6.5 s around the largest ground acceleration, the same settings as the run with the plain tube. Use is demand over limit.

| Check | Plain 20 mm tube | 16 mm tube with ribs |
|---|---:|---:|
| Shortening of the braces after buckling | 1.26 | 0.92 |
| Shear of the beams beside the braces | 0.94 | 0.92 |
| Shear of the columns beside the braces | 0.55 | 0.55 |
| Shear of all columns | 0.80 | 0.80 |
| Horizontal steel of the piers | 0.99 | 0.98 |
| Strain of the horizontal wall bars | 0.99 | 1.00 |
| Strain of the diagonal wall concrete | 0.80 | 0.80 |
| Storey drift | 0.41 | 0.41 |
| Shear stress of the whole wall, extra screen | 1.63 | 1.64 |

The ribs do what they are for: the worst brace stays below its limit. The beams and columns beside the braces do not take more force. Base shear is 51.6 MN in X and 40.1 MN in Y, against 51.3 and 40.0 MN. The energy balance closes within 0.012%.

## Earthquake trials before the change

Ten trials were finished with the plain tube. Use is demand over limit. "Mean" is the worst mean of one member, "largest" is the worst single record.

| Check | M1, mean of 3 | M1, largest | M3, mean of 4 | M3, largest | M4, mean of 3 | M4, largest |
|---|---:|---:|---:|---:|---:|---:|
| Storey drift, §5.5.3, p. 37 | 0.35 | 0.41 | 0.34 | 0.43 | 0.34 | 0.38 |
| Shear in columns | 0.79 | 0.84 | 0.76 | 0.89 | 0.73 | 0.80 |
| Shear in beams | 0.85 | 0.94 | 0.75 | 0.93 | 0.83 | **1.08** |
| Hinges of the coupling beams | 0.07 | 0.12 | 0.08 | 0.13 | 0.07 | 0.12 |
| Horizontal steel of the piers | 0.95 | 0.99 | 0.89 | 1.00 | 0.93 | 0.98 |
| Strain of the horizontal wall bars | 0.78 | 0.99 | 0.77 | **1.02** | 0.81 | **1.02** |
| Strain of the diagonal wall concrete | 0.82 | **1.08** | 0.77 | **1.02** | 0.80 | **1.09** |
| Shortening of the braces after buckling | **1.10** | **1.39** | 0.62 | 0.91 | 0.41 | 0.68 |
| Damper force | – | – | – | – | 0.77 | 0.79 |
| Damper stroke | – | – | – | – | 0.32 | 0.33 |
| Shear stress of the whole wall, extra screen | **1.52** | **1.73** | **1.95** | **2.17** | **1.57** | **2.03** |

All other sizes hold on the mean. The whole-wall shear stress is above 0.62√fck (Annex A §5.2, printed p. 77), as in every earlier study. NBC 105:2025 §9.3.3.2, printed p. 48, judges a nonlinear run by deformation, and the strains of the bars and of the concrete stay below their limits on the mean. The supervisor has to confirm this reading. The [note on wall shear](../20261225_WALL_SHEAR_NLTHA/README.md) has the sources and the options. The mean decides only with more than seven records (§9.3.3, printed p. 47).

These ten trials show the effect of the plain tube only. The trials of all seven layouts run again, see the next section.

## Trials with all eight earthquakes

All 56 trials run again since 25 December 2026, 16:21, because the diagonal bars of the coupling beams changed in every layout. The mean of the eight pairs decides (NBC 105:2025 §9.3.3, printed p. 47).

Two pairs of M1 were finished with the ribbed brace and the first diagonal bars. They show the effect of the ribs and are not part of the final result:

| Check | Northridge | Gorkha | Gorkha, plain 20 mm tube |
|---|---:|---:|---:|
| Shortening of the worst brace after buckling | 0.92 | **1.01** | **1.39** |
| Shear of the beams beside the braces | 0.92 | 0.89 | 0.90 |
| Shear of the columns beside the braces | 0.55 | 0.55 | 0.55 |
| Shear of all columns | 0.80 | 0.77 | 0.77 |
| Horizontal steel of the piers | 0.98 | 0.98 | 0.97 |
| Strain of the horizontal wall bars | 1.00 | 0.85 | 0.84 |
| Storey drift | 0.41 | 0.35 | 0.35 |
| Shear stress of the whole wall, extra screen | **1.64** | **1.46** | **1.46** |

One brace goes 1% over its shortening limit in the Gorkha pair. Its mean over the two pairs is 0.95. Two pairs cannot decide a size, so this stays open until the eight new trials are finished.

## Dampers

M2, M4 and M6 keep Cd 5,200 kN(s/m)^0.4. Codex repeated the damper check on these models with eight earthquake pairs in both directions and elastic members. The design force is 2,829, 2,716 and 2,696 kN against the assumed 3,000 kN, and the travel is 49, 43 and 42 mm against the assumed 125 mm. A manufacturer has to confirm the ratings. [Report of the damper check](../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/FVD_R90.docx).

## Files

| File | Content |
|---|---|
| [Linear_Results_M0-M6.csv](Linear_Results_M0-M6.csv) | Use, drift, base shear and beam steel |
| [Sizing_Schedule.xlsx](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261225_SHS350x16_R90x14/Sizing_Schedule.xlsx) and [Word report](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261225_SHS350x16_R90x14/Sizing_Schedule.docx) | Sizes, bars, forces, combinations and drift of every layout |

Reference: Federal Emergency Management Agency (2000), *Prestandard and Commentary for the Seismic Rehabilitation of Buildings*, FEMA 356, Table 5-7, p. 5-44, <https://www.nehrp.gov/pdf/fema356.pdf>.

Code: [brace limits and ribs](../../source/components/nonlinear_time_history/buckling_braces.py.md) · [bar design](../../source/components/nbc105/reinforcement_design.py.md) · [common sections](../../source/components/model/common_sections.py.md) · [check over all records](../../source/components/nonlinear_time_history/record_demands.py.md)
