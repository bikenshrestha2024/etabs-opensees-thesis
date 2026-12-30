# Beams at the outrigger and cap truss floors, layout M5

Two linear trials of the beams above the steel braces at storeys 13 and 25. The results are in the [report folder](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/OUTRIGGER_BEAMS_30/README.md).

| Trial | Brace (mm) | Beams above the braces (mm) | What changes from the present building L5R40 |
| --- | --- | --- | --- |
| T1 | 406.4 × 20 | 950 × 1,150 | 56 beams |
| T2 | 457 × 22.2 | 1,100 × 1,150 | 56 beams and 112 braces |

All other beams, columns, walls, coupling beams, slabs, steel plates and supports stay as they are. `build_trials.py` stops if anything else differs.

## Rules for the size

- The user asked for beams near 650 × 1,050 mm: first a little deeper, at most 1,200 mm, then wider.
- NBC 105:2025 Annex A §4.1.1(c), p. 60: the depth is at most a quarter of the clear span. 36 of the 56 beams have a clear span of 4.70 m, so 1,175 mm is the most. The trials use 1,150 mm.
- ANSI/AISC 341-22 §F2.3(b), p. 9.1-69: after one brace buckles, the beam carries the full expected tension of the other brace, less 0.3 of the expected compression strength of the buckled one. Expected strength is 1.25 times the yield strength, NBC 105:2025 Annex B §2.2, p. 86. The pull is 5,752 kN for 406.4 × 20 mm and 7,185 kN for 457 × 22.2 mm.
- The tables also show the upper case in which the buckled brace holds nothing: 8,218 kN and 10,264 kN.

## Result

| | Present | T1 | T2 | Limit |
| --- | --- | --- | --- | --- |
| Members over, ANSI/AISC 341-22 brace pull | 0 | 0 | 0 | 0 |
| Load on the supports (kN) | 359,232 | 356,863 | 358,306 | |
| Drift ULS / SLS (%) | 1.01 / not compared | 1.00 / 0.19 | 0.99 / 0.18 | 2.5 / 0.6 |
| Storey 12 stiffness in X over storey 13 | 0.691 | 0.706 | 0.667 | 0.70 |
| Storey 11 stiffness in X over the mean of three above | 0.766 | 0.778 | 0.745 | 0.80 |
| Beams above braces in the upper case | 1.00 | 1.23 | 1.32 | 1.00 |

Codex solved two more buildings with 1,375 and 1,400 mm wide beams: A with 406.4 × 20 mm and B with 508 × 18 mm braces. Both pass the member checks. Their storey 12 ratios are 0.685 and 0.667. The 508 × 18 mm tube exceeds the diameter over wall limit of ANSI/AISC 341-22 Table D1.1a, p. 9.1-17 (28.2 against 24.6).

T1 is the better choice. The stiffness limits are in NBC 105:2025 main code §5.4.1.2, p. 33. A building with a soft storey is irregular. The static method alone is then not enough (§3.2.1, p. 17), and the response spectrum method is allowed (§3.2.2, p. 17). It was run for all buildings here.

With the full factor 2.75 of Annex B §6.2, p. 94, ten columns at storey 12 are over in every building, the present one included. That clause is written for steel frames. The supervisor has to decide if it applies to this dual system.

## Scripts

Run them from the repository root in this order. `<outputs>` is the folder of the studies and `<results>` a new folder.

1. `screen_sizes.py <outputs> <results>` designs the 56 beams for many sizes with the present forces.
2. `build_trials.py <outputs> <outputs>/OutriggerBeams` builds both models from the frozen parent.
3. `run_trials.py <outputs>/OutriggerBeams/T1 --workers 2` runs gravity, 96 modes, the initial stiffness check, ESM and MRSM. For serviceability add `--states SLS --stages MODAL COMBINATIONS RAYLEIGH DRIFT MRSM`.
4. `check_trials.py <outputs> <results> Present T1 T2 Codex_A Codex_B` designs every member for the own forces of each building, with the frame alone under 25 % of the base shear.
5. `recorded_pulls.py <outputs> <results>` reads the brace pull in all finished nonlinear runs.
6. `hinge_check.py <results>` tests one brace in OpenSeesPy.
7. `report_trials.py <outputs> <results> <report folder>` writes Excel, Word, figures and tables.

[Tests](../../../tests/test_outrigger_beam_trials.py)

## Brace ends

ETABS has moment releases at both ends of all 112 braces. OpenSeesPy keeps them:

- Linear model: `elasticBeamColumn` with `-releasey 3 -releasez 3`. [Code 3 releases both ends](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html).
- Nonlinear model: fibre brace with an initial bow between pins, after Uriz and Mahin 2008 (PEER 2008/08, chapter 4). In the finished M5 Kocaeli XY run the largest moment at the lower end of any brace is 0.02 kN·m.

Real end plates must allow this rotation: ANSI/AISC 341-22 §F2.6c, pp. 9.1-74 to 76, and [Lehman et al. 2008](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)). A hinge counts the whole 4.84 m as buckling length, which is the careful choice.

## Limits

Linear results only. No nonlinear run has the new sizes. M1, M3, M4, M6 and the damper floors still need the same check. Not approved for design.
