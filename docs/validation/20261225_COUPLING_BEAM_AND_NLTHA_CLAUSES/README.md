# Coupling beams, wall shear and the clauses for the nonlinear runs, 25 December 2026

**All 700 coupling beams and all wall piers of M0 to M6 pass.** The diagonal bars of the coupling beams now carry the shear, the bending and the axial force together, as NBC 105:2025 Annex A §5.5 asks. The first design left out the axial force, and 596 beams where the rule applies had too few bars. The new bars need about 55% more diagonal steel. No concrete or steel size changed. The nonlinear trials meet most of §9.3, and the open points are listed below. All trials run again with the new bars.

**Since 17:50 all layouts share [one bar design](../20261225_COMMON_BARS/README.md).** The rules below stay the same. The numbers belong to the earlier design of each layout alone. With the common bars the highest use of a coupling beam is 0.99.

Checked on the present sizes, [SHS 350 × 16 with 90 × 14 ribs](../20261225_SHS350x16_R90x14_SIZES/README.md), with the saved ULS and SLS forces of the static and spectrum methods.

## Coupling beams, Annex A §5.5, printed pp. 78–79

| Rule | Result |
|---|---|
| Diagonal bars are required when the earthquake shear stress is above 0.1√fck · Ls/D = 0.894 MPa | Required in 80 to 96 beams of each layout. All beams have them |
| The diagonal bars alone carry the earthquake shear, bending **and axial compression** | Included since the second design of 25 December. All beams pass |
| Asd = Vu / (1.74 fy sin α), Eq. 5.5.2(b) | Used, with a second term for the axial force. The equation itself has none, which is why the force was missed at first |
| At least 4 bars per diagonal, anchored 1.5 times the development length | At least 4 bars. Longest anchorage 1,728 mm, 1,944 mm available after cover and hoop |

Use is steel needed over steel provided. The table counts all 100 beams of a layout, also those below 0.894 MPa. The last column is the weight of all diagonal bars with their anchorage.

| Layout | First bars, shear and bending | First bars, with axial force | Beams with too few first bars | New bars, with axial force | Beams with too few new bars | Diagonal steel |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 1.00 | **1.49** | 100 of 100 | 0.990 | 0 of 100 | 36 → 56 t |
| M1 | 1.00 | **1.49** | 96 of 100 | 0.989 | 0 of 100 | 38 → 58 t |
| M2 | 1.00 | **1.49** | 100 of 100 | 0.986 | 0 of 100 | 36 → 56 t |
| M3 | 0.99 | **1.46** | 96 of 100 | 0.994 | 0 of 100 | 39 → 62 t |
| M4 | 1.00 | **1.48** | 96 of 100 | 0.994 | 0 of 100 | 37 → 57 t |
| M5 | 0.99 | **1.50** | 100 of 100 | 0.984 | 0 of 100 | 43 → 67 t |
| M6 | 0.98 | **1.49** | 100 of 100 | 0.998 | 0 of 100 | 39 → 59 t |

The steel of one diagonal is Asd = [V / sin α + N / cos α] / (1.74 fy), from the equilibrium of the two diagonals. NBC states the rule but not this formula, so it is an engineering reading for the supervisor to confirm. The design takes the largest V and the largest N of all combinations, compression or tension. N includes gravity, up to 700 kN. The [combination check](../../source/components/nbc105/combination_checks.py.md) repeats it with V and N of the same combination.

Example, layout M0, wall Y = 6 m, level 2.3 m: shear 2,719 kN and axial force 2,217 kN need 12 bars of 32 mm in each diagonal. The first design had 12 bars of 25 mm.

**The bars fit.** One diagonal of each direction lies on each side of the middle of the wall. Both pass between the vertical wall bars, with 40 mm cover, 16 mm hoops every 42 to 50 mm and a clear gap of at least 25 mm or one bar. The angle is 24.5° to 33°, because a deep group of bars has to lie flatter to stay inside the beam. To leave this space, horizontal wall bars of 25 mm at 200 mm became 20 mm at 125 mm, which adds up to 1.6% to the horizontal wall steel. [Codex's detail schedule](../../../REPORTS/STUDIES/Anchored480/README.md) uses the same cage rule and keeps the same bars. All 700 beams are in [Coupling_Beams.csv](Coupling_Beams.csv).

**Still open on the drawings.** The beams of the top storey have no wall above them, so the upper end of their diagonal bars needs a roof detail. Crossing with the end-zone hoops of the piers has to be drawn.

The highest design shear stress of a coupling beam is 4.19 MPa (M5). §5.5 gives no upper limit for it.

## Wall piers, Annex A §5.2 and §5.6, printed pp. 76–79

Recalculated from the printed equations with dw = 0.8 lw, τc from Eq. 5.2.2 and the limit 0.62√fck = 4.159 MPa.

| Layout | Highest pier stress (MPa) | Whole wall across the doors, stress / limit | Horizontal bars needed / provided | Piers that fail |
|---|---:|---:|---:|---:|
| M0 | 3.08 | 0.73 | 0.69 | 0 of 225 |
| M1 | 3.33 | 0.73 | 0.71 | 0 of 225 |
| M2 | 3.08 | 0.73 | 0.67 | 0 of 225 |
| M3 | 4.01 | 0.97 | 0.84 | 0 of 225 |
| M4 | 3.26 | 0.73 | 0.68 | 0 of 225 |
| M5 | 3.84 | 0.92 | 0.81 | 0 of 225 |
| M6 | 3.29 | 0.73 | 0.69 | 0 of 225 |

## Nonlinear trials, §9.3, printed pp. 45–48

| Clause | Rule | Trials | Status |
|---|---|---|---|
| §9.3.1.1 | 3D model with nonlinear hysteresis, strength loss and pinching | Beams, columns, walls, coupling beams, braces and dampers are nonlinear. Since 25 December, 17:00, the coupling beam hinge also has pinching, see below | Met for the coupling beams. The trials are being repeated |
| §9.3.1.2 | Gravity load of §5.2 | 1.0 dead + 0.3 live, applied first | Met |
| §9.3.1.3 | P-Delta | Included | Met |
| §9.3.1.5 | Inherent damping | 2.5% | Met |
| §9.3.2.1 | At least three pairs for a 3D model | Eight pairs | Met when all eight finish |
| §9.3.2.2 | Target C(T)/Ωu | Z 0.35, I 1.0, Ωu 1.4 give a plateau of 0.625 g, the value used for matching. Mean difference of the 16 records 3.06%, but up to 57% at one period of Gorkha | Met on the mean |
| §9.3.2.2(b) | Match from Tn to √Rμ · T1 | Needed 0.25 to 4.85 s, matched 0.05 to 6 s | Met |
| §9.3.2.2(c, d) | Scale factor 0.33 to 3, the lower one for both directions | Scaled in SeismoMatch. The factors are not in the project files | Needs the SeismoMatch log |
| §9.3.2.3(c) | Two runs per pair with the directions exchanged | XY only | Review. One direction is the project's choice to save time |
| §9.3.2.4 | Time step at most the record step, T1/100, Tn and 0.01 s | 0.005 s. The strictest limit is 0.005 s | Met |
| §9.3.3 | Mean with more than seven records, otherwise the maximum | Mean of eight | Met when all eight finish |
| §9.3.3.1 | Storey drift | Highest 0.41 of the limit in two M1 trials with the first bars | Met so far |
| §9.3.3.2 | Inelastic deformation within the material standard | Coupling beam rotation at most 0.12 of the value where strength loss starts. Shortening of one M1 brace 1.01 with Gorkha, mean 0.95. Both with the first bars | Provisional |

The trials cover a few seconds around the strongest shaking. They are for choosing sizes. §9.3 needs the full records.

### Pinching of the coupling beams

No size, bar or strength changed. Only the way the hinge reloads is new.

| Item | Value | Source |
|---|---|---|
| Material | OpenSees `Pinching4`, same strength and rotation points as before | Naish et al. 2013, Table 5, p. 1074, [10.14359/51686161](https://doi.org/10.14359/51686161) |
| Force where reloading leaves the stiff branch | 0.15 of the strength, on the other side of zero | Koh, Han, Heo and Lee 2017, Table 2, p. 308, specimen P07, [10.5000/EESK.2017.21.6.303](https://doi.org/10.5000/EESK.2017.21.6.303) |
| Reloading target | The last peak | Same paper, §4.1.2, p. 306 |
| Energy of one full cycle | About 13% less than without pinching | Checked on one beam of 600 × 1,500 mm |
| Energy with the slips of a real trial | 7% less with Gorkha, 8% less with Northridge | All 100 hinges of M1, driven with the slips recorded in the first 4.8 s and 4.4 s of the trials without pinching. No invalid number, and no force above the strength |

P07 is the closest test: clear span to depth 1.5 and bars at 33°, against 1.33 and 24.5° to 33° here. It is one small specimen, so the supervisor should confirm the choice. The other five tests in the table range from 0.25 of the strength on the other side of zero to 0.30 on the same side.

## Coupling beams in the trials

With the first bars 99 of 100 coupling beams of M1 yielded with Northridge and 94 with Gorkha. That is the intended behaviour. The largest rotation was 0.0044 rad. The axial force was much higher than in the static and spectrum methods: up to 7,990 kN in the lowest storeys, against at most 2,705 kN. The hinge does not reduce its strength for this force, so the supervisor should see this point.

The new bars make the shear strength of the coupling beams 1.32 to 1.37 times higher on average, so they push harder on the walls. All 56 trials, M0 to M6 with eight earthquakes each, therefore run again from the start. The three finished and eight stopped trials with the first bars are kept apart and are not used in any result.
