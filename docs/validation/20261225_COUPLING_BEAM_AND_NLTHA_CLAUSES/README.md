# Coupling beams, wall shear and the clauses for the nonlinear runs, 25 December 2026

The wall piers pass NBC 105:2025 Annex A §5.2. The coupling beams pass for shear and bending. They do not pass when the earthquake compression is added to the diagonal bars, as Annex A §5.5 asks: all 596 beams where the rule applies have too few bars. About 55% more diagonal steel solves it with the same beam size. The nonlinear trials meet most of §9.3, and the open points are listed below.

Checked on the present sizes, [SHS 350 × 16 with 90 × 14 ribs](../20261225_SHS350x16_R90x14_SIZES/README.md), with the saved ULS and SLS forces of the static and spectrum methods.

## Coupling beams, Annex A §5.5, printed pp. 78–79

| Rule | Result |
|---|---|
| Diagonal bars are required when the earthquake shear stress is above 0.1√fck · Ls/D = 0.894 MPa | Required in 80 to 96 beams of each layout. All beams have them |
| The diagonal bars alone carry the earthquake shear, bending **and axial compression** | Shear and bending pass. With the compression, the bars are too few |
| Asd = Vu / (1.74 fy sin α), Eq. 5.5.2(b) | Used by the design. This equation has no axial term, which is why the compression was missed |
| At least 4 bars per diagonal, anchored 1.5 times the development length | At least 4 bars. Longest anchorage 1,944 mm, available 2,000 mm |

Use is steel needed over steel provided. The table counts all 100 beams of a layout, also those below 0.894 MPa.

| Layout | Use, shear and bending | Use with compression | Beams with too few bars | Use with more bars | Extra diagonal steel |
|---|---:|---:|---:|---:|---:|
| M0 | 1.00 | **1.49** | 100 of 100 | 1.00 | +53% |
| M1 | 1.00 | **1.49** | 96 of 100 | 1.00 | +55% |
| M2 | 1.00 | **1.49** | 100 of 100 | 1.00 | +54% |
| M3 | 0.99 | **1.46** | 96 of 100 | 0.99 | +57% |
| M4 | 1.00 | **1.48** | 96 of 100 | 1.00 | +57% |
| M5 | 0.99 | **1.50** | 100 of 100 | 1.00 | +57% |
| M6 | 0.98 | **1.49** | 100 of 100 | 1.00 | +54% |

Compression was added as Asd = [V / sin α + N / cos α] / (1.74 fy), from the equilibrium of the two diagonals. NBC states the rule but not this formula, so it is an engineering reading for the supervisor to confirm. V, the moment and N come from the same load combination with the signs that give the most steel. N includes gravity, up to 700 kN. With the earthquake part of N alone, 672 of the 700 beams still have too few bars and the highest use is 1.36.

Example, layout M0, wall Y = 6 m, level 2.3 m: shear 2,719 kN and compression 2,217 kN need 12 bars of 32 mm in each diagonal. The present design has 12 bars of 25 mm.

The bars needed and their angle come from the same cage rule as [Codex's detail study](../../../REPORTS/STUDIES/Anchored480/README.md). Crossing with the pier bars has not been checked. All 700 beams are in [Coupling_Beams.csv](Coupling_Beams.csv).

The highest design shear stress of a coupling beam is 4.19 MPa (M5). §5.5 gives no upper limit for it.

## Wall piers, Annex A §5.2 and §5.6, printed pp. 76–79

Recalculated from the printed equations with dw = 0.8 lw, τc from Eq. 5.2.2 and the limit 0.62√fck = 4.159 MPa.

| Layout | Highest pier stress (MPa) | Whole wall across the doors, stress / limit | Horizontal bars needed / provided | Piers that fail |
|---|---:|---:|---:|---:|
| M0 | 3.08 | 0.73 | 0.70 | 0 of 225 |
| M1 | 3.33 | 0.73 | 0.72 | 0 of 225 |
| M2 | 3.08 | 0.73 | 0.69 | 0 of 225 |
| M3 | 4.01 | 0.97 | 0.86 | 0 of 225 |
| M4 | 3.26 | 0.73 | 0.70 | 0 of 225 |
| M5 | 3.84 | 0.92 | 0.83 | 0 of 225 |
| M6 | 3.29 | 0.73 | 0.71 | 0 of 225 |

## Nonlinear trials, §9.3, printed pp. 45–48

| Clause | Rule | Trials | Status |
|---|---|---|---|
| §9.3.1.1 | 3D model with nonlinear hysteresis, strength loss and pinching | Beams, columns, walls, coupling beams, braces and dampers are nonlinear. The coupling beam hinge has strength loss but no pinching | Review |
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
| §9.3.3.1 | Storey drift | Highest 0.41 of the limit in the two finished M1 trials | Met so far |
| §9.3.3.2 | Inelastic deformation within the material standard | Coupling beam rotation at most 0.12 of the value where strength loss starts. Shortening of one M1 brace 1.01 with Gorkha, mean 0.95 | Provisional |

The trials cover a few seconds around the strongest shaking. They are for choosing sizes. §9.3 needs the full records.

## Coupling beams in the trials

In M1, 99 of 100 coupling beams yield with Northridge and 94 with Gorkha. That is the intended behaviour. The largest rotation is 0.0044 rad. The axial force is much higher than in the static and spectrum methods: up to 7,990 kN in the lowest storeys of M1, against at most 2,705 kN. The hinge does not reduce its strength for this force, so the supervisor should see this point.

With more diagonal bars the coupling beams get stronger and push harder on the walls. The trials have to run again if the bars change.
