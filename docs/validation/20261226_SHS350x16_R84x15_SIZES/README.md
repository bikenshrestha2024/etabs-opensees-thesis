# Common sizes with 84 × 15 mm ribs, M0 to M6

26 December 2026 · NBC 105:2025 · research output, not a design approval

**One list of sizes for all seven layouts. Gravity, ESM and MRSM pass in all of them. The earthquake runs with this list are in progress and decide whether it is final.**

| Member | Size, the same at every storey | Changed on 26 December |
|---|---|---|
| Beams | 480 × 1,000 mm | Bars above the braces only |
| Columns | 1,100 × 1,100 and 1,250 × 1,250 mm | No |
| Shear walls | 600 mm | One 28 mm steel plate, fy 345, in the middle of every pier |
| Coupling beams | 600 × 1,500 mm, beam elements, no plate | No |
| Slab | 140 mm | No |
| Steel braces of M1, M3, M4, M5 and M6 | SHS 350 × 350 × 16 mm, inverted V, fy 345 | No |
| **Ribs on these braces** | **84 × 15 mm, one on each face** | **Before: 90 × 14 mm, same steel area** |
| Dampers of M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, no ribs | No |
| Concrete and bars | M45, Fe500 | No |

The list is in [common_sections](../../source/components/model/common_sections.py.md). The study folder is `Common480_SHS350x16_R84x15_P28`.

The full list with forces, bars, uses and strengths is in the Excel and Word files of the [size report](../../../REPORTS/ALL_LAYOUTS/LINEAR_REVIEW/20261226_SHS350x16_R84x15). The bars are in `Common_Bars` in the same folder.

## One member, several strengths

M45 concrete has a cube strength of 45 MPa. Each check uses another part of it, so the same member can show 20.1, 36 or 52 MPa and all are right.

| Member | Linear checks (gravity, ESM, MRSM) | Nonlinear, outside the hoops | Nonlinear, inside the hoops | Strain where the core crushes |
|---|---:|---:|---:|---:|
| Beams 480 × 1,000 | 20.1 MPa | 36 MPa | 37.7 to 46.2 MPa | 0.57 to 1.01% |
| Columns 1,100 square | 20.1 MPa | 36 MPa | 52.0 to 58.8 MPa | 0.83 to 1.01% |
| Columns 1,250 square | 20.1 MPa | 36 MPa | 50.7 to 51.0 MPa | 0.81 to 0.82% |
| Walls 600, ends of a pier | 20.1 MPa | 36 MPa | 49.8 to 73.3 MPa | 0.94 to 1.54% |
| Walls 600, web of a pier | 20.1 MPa | 36 MPa | no closed hoops | – |
| Coupling beams 600 × 1,500 | diagonal bars alone | diagonal bars alone | not used by the model | – |

Plain concrete has its peak at a strain of 0.2%. Every layout has the same values, because the bars and hoops are the same.

| Bending strength at the axial force of the governing case | Design | Unconfined | Confined | Curvature ductility, unconfined and confined |
|---|---:|---:|---:|---:|
| Beam 877, tension at the top | 1,101 kNm | 1,521 kNm | 1,697 kNm | 9.8 and 17.4 |
| Column 1,100, largest compression 19,289 kN | 7,789 kNm | 12,833 kNm | 15,499 kNm | 1.8 and 5.7 |
| Column 1,250, largest compression 25,592 kN | 10,394 kNm | 17,792 kNm | 21,734 kNm | 1.9 and 5.4 |

The hoops change the strength of a beam a little and the ductility of a column a lot. The method is in the guide of the [member strengths](../../source/components/nbc105/member_strengths.py.md).

## Why two sets of forces were in use

On 26 December two buildings were checked side by side, and their numbers were compared as if they were one.

| | This list | Trial with round braces (`P28_Move`) |
|---|---|---|
| Braces | SHS 350 × 350 × 16 with 84 × 15 ribs, 26,416 mm² | Round 323.9 × 35 mm, 31,766 mm² |
| Beams above the braces | 480 × 1,000 mm | 480 × 1,200 mm, ten beams |
| Buckling curve, IS 800:2007 | b | c, stricter |
| Brace 1232 of M1, ESM compression | 7,024 of 7,875 kN, use 0.89 | 7,763 of 7,241 kN, use 1.07 |

The heavier tube is stiffer and attracts about 11% more force. A second reader check of **this** list gave the same result as the design: about 24,000 member checks for each earthquake method over M0 to M6, none above its limit. The trial keeps its own name and does not replace this list.

One number was wrong in the first reading of the interrupted runs. The beams above the braces were read with a shear strength of 1,043 kN, because the shear from the pull of the brace was left out when the depth was read back. The right value is 1,751 kN. The check of the runs now uses the same function as the design.

## Wall plate or steel at the corners

The plate stays. The piers and whole walls need shear strength, and steel at the corners gives bending strength only. ANSI/AISC 341-22 §H4.5a(a), printed p. 9.1-117, gives the shear to the wall itself. The reasons are in the guide of the [wall plates](../../source/components/nonlinear_time_history/wall_steel_plates.py.md#steel-at-the-pier-corners-instead-of-a-plate).

## Dampers

| Layout | Legs | Damper | Design force of 3,000 kN | Design stroke of 125 mm |
|---|---:|---|---:|---:|
| M2 | 20 | Cd 5,200 kN(s/m)^0.4, leg stiffness 362 kN/mm | 2,938 kN | 51 mm |
| M4 | 20 | the same | 2,701 kN | 49 mm |
| M6 | 40 | the same | 2,783 kN | 46 mm |

The design force adds 15% to the damper constant and 30% to the speed. Nine finished nonlinear building runs with the same damper and earlier brace sizes gave at most 1,918 kN and 29 mm. The rating of 3,000 kN and 125 mm is an assumption that a maker must confirm. Runs of M2, M4 and M6 with this list are still to come.

## Why the ribs changed

The limit of the brace is the shortening after it buckles, ANSI/AISC 342-22 Table C3.4, printed pp. 38–39. It depends on how well the tube wall is held.

| Ribs, all with 26,416 mm² of steel | Wall or rib alone | Whole face | Shortening after buckling |
|---|---:|---:|---:|
| 90 × 14 mm, before | 0.93 | 0.92 | 15.2 mm |
| 70 × 18 mm | 0.60 | 0.92 | 15.6 mm |
| 79 × 16 mm | 0.72 | 0.88 | 16.3 mm |
| **84 × 15 mm** | 0.81 | **0.86** | **16.6 mm** |

A short thick rib looks best in the table of the code, but it bends easily, and the whole face of the tube then buckles in one long wave. The new [whole-face check](../../source/components/sections/strip_buckling.py.md) finds this. 84 × 15 mm is the best rib of this steel area. It allows 9% more than the former rib.

**Round tube, a proposal.** A round tube of 457.2 × 19.05 mm has 26,222 mm², 0.7% less steel than the ribbed tube, and needs no ribs. It keeps the same share of its force after buckling, so it does not pull the beams harder, and it may shorten 33.5 mm instead of 23.1 mm. It is 457 mm wide. The ribbed tube is 518 mm wide over its ribs, more than the 480 mm beam. A smaller, thicker tube such as 355.6 × 25 mm may shorten more, but loses more force when it buckles and pulls the beam down 68% harder. A trial of M1 is being prepared. The size list does not contain this tube.

## How the members work together

The shortening of the worst braces comes from three movements, read from the finished runs of M1:

| Part | Share |
|---|---:|
| Storey drift | 61% |
| Sag of the beam above the braces | 30% |
| Tilt of the storey | 9% |

1. One brace of the inverted V buckles and pushes less. The other still pulls, and the rest pulls the beam down.
2. The beam sags. This shortens the buckled brace again.
3. The wall plate raises the stiffness of the walls. In Kocaeli the base shear rose from 57.7 to 64.4 MN in X and from 37.6 to 54.0 MN in Y, the yielded columns fell from 15 to 2, and the braces shortened by 5% more on average.

So the beam is the member that can help the brace. [The design now sizes the beams above the braces for this pull](../../source/components/nbc105/reinforcement_design.py.md#beams-above-the-braces), as NBC 105:2025 Annex B §6.1, printed p. 93, asks. The size stays. The bars beside the braces and the hoops grow at storeys 13 and 25, the same in M0 to M6.

### Test with stronger beams

M1 with the former ribs and 12 bars of 32 mm at the bottom of the beams beside the braces, against the same record without them:

| Kocaeli, brace | Shortening before | Shortening with stronger beams | Beam sag before | Beam sag after |
|---|---:|---:|---:|---:|
| 1239 | 35.0 mm | 28.2 mm | 17.4 mm | 9.7 mm |
| 1229 | 33.3 mm | 26.0 mm | 17.1 mm | 8.8 mm |
| 1232 | 25.9 mm | 21.6 mm | 13.1 mm | 7.9 mm |
| 929 | 25.7 mm | 21.5 mm | 11.9 mm | 5.9 mm |

The sag falls by 40 to 50% and the shortening by 16 to 22%. **But strong bottom bars raise the shear of the beam.** It reached 2,028 kN in Northridge and 1.05 of the limit in the mean of the two records. The limit is 1,779 kN, the largest shear stress for this section (IS 456:2000 Table 20), so more hoops cannot raise it. The final design therefore uses fewer bars than the test, only what the pull needs.

## Gravity, ESM and MRSM

Use is demand over limit. Bars are chosen for each zone, so a use near 1.00 means that the steel was fitted to the force.

<!--TABLE-->
| Layout | Beams | Columns | Walls | Coupling beams | Slabs | Braces | Dampers | Members that fail | ULS combinations | SLS combinations | ESM drift ULS X / Y (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| M0 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | – | – | 0 | 17 of 17 | 8 of 8 | 0.738 / 1.348 |
| M1 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | 0.89 | – | 0 | 17 of 17 | 8 of 8 | 0.687 / 1.126 |
| M2 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | – | 0.98 | 0 | 17 of 17 | 8 of 8 | 0.738 / 1.349 |
| M3 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | 0.76 | – | 0 | 17 of 17 | 8 of 8 | 0.685 / 1.086 |
| M4 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | 0.80 | 0.90 | 0 | 17 of 17 | 8 of 8 | 0.703 / 1.215 |
| M5 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | 0.73 | – | 0 | 17 of 17 | 8 of 8 | 0.684 / 1.058 |
| M6 | 1.00 | 0.99 | 0.73 | 1.00 | 1.00 | 0.76 | 0.93 | 0 | 17 of 17 | 8 of 8 | 0.703 / 1.205 |
<!--/TABLE-->

**Storey stiffness.** The steel area did not change, so the storeys are as stiff as before. M3 and M5 have soft storeys 10 and 11 in X, 0.786 and 0.785 of the mean of the three storeys above against the limit of 0.80 (main code §5.4.1.2, printed p. 33). A soft storey is an irregularity, not a failed member. The response spectrum design covers it (main code §3.2.2, printed p. 17).

## Earthquake runs

<!--NLTHA-->
Eight records, short windows around the strongest part, 2.5% damping, confined sections and yielding members, the same settings in all layouts. M1 comes first because its braces are used most. The mean of the eight records decides (main code §9.3.3, printed p. 47).

| Layout | Records finished | Result |
|---|---:|---|
| M1 | 0 of 8 | first five interrupted, all are repeated |
| M0, M2 to M6 | 0 of 8 | start after M1 |

**First five runs of M1, interrupted when the computer program was closed.** They do not count for the mean, but the strongest part of Kocaeli was complete.

| Record | Reached | Largest brace shortening | Limit | Use after buckling |
|---|---:|---:|---:|---:|
| Kocaeli | 3.40 of 3.50 s | 33.4 mm | 23.1 mm | 1.62 |
| Chi-Chi | 3.10 of 5.50 s | 26.5 mm | 23.1 mm | 1.21 |
| Loma Prieta | 3.60 of 7.00 s | 27.2 mm | 23.1 mm | 1.25 |
| Northridge | 3.19 of 6.50 s | 19.6 mm | 23.1 mm | 0.79 |
| Kobe | 4.00 of 6.10 s | 16.2 mm | 23.1 mm | 0.58 |

**The beams above the braces hold so far.** Largest use of the beams in shear, with torsion, in the part that was calculated:

| Record | Largest shear with torsion | Strength | Use |
|---|---:|---:|---:|
| Kocaeli | 1,639 kN | 1,751 kN | 0.94 |
| Chi-Chi | 1,601 kN | 1,751 kN | 0.91 |
| Loma Prieta | 1,469 kN | 1,778 kN | 0.83 |
| Northridge | 1,295 kN | 1,778 kN | 0.73 |
| Kobe | 738 kN | 1,363 kN | 0.54 |

These beams have hoops for a brace pull shear of 1,650 kN. The braces are therefore the only check above its limit in these pieces of runs that was looked at here. Walls, columns and coupling beams follow when the records are complete.

**What the earlier runs say about this list.** The study with the former ribs, without wall plates and without the stronger beams has seven finished records of M1. Hector Mine stopped at 4.09 of 4.50 s and is not counted. Against the limit of the new ribs, the brace with the largest mean uses 0.92. In single records the worst brace uses 0.87 to 1.86. The average may decide only when more than seven records are complete (main code §9.3.3, printed p. 47), so all eight have to finish.

Two test runs with wall plates and stronger beams, Kocaeli and Northridge, are both strong records. Drift, columns, wall strains, coupling beams and the shear of whole walls stayed below their limits. Three results were over: the brace shortening, 1.26 in the mean of the two against the limit of the new ribs, the beam shear, 1.05, and one pier of storey 2, 1.02 in Kocaeli and 0.96 in the mean.

The model does not contain the fracture of a brace. A record far beyond the limit therefore needs the judgement of the supervisor.
<!--/NLTHA-->

## Still open

- **Share of force after buckling, 0.60.** It comes from the fibre brace of this project. ANSI/AISC 341-22 §F2.3(b), printed p. 9.1-69, uses 0.3 for slender braces in steel frames. With 0.3 these beams would reach 1.74. The supervisor has to approve 0.60.
- **Ribs on a tube are not named in the AISC table.** The reading of the rib as a support of the wall is a judgement of this project.
- **Connections.** Codex checked rib options, welds, anchorage and plate connectors in the [connection study](../P28_JOINT.md) and found none ready to use. Its study also tests the 84 × 15 mm rib with softer ends. These details do not change the sizes, but they have to be solved before the drawings.
- **One direction of the records.** The runs use the XY orientation only (main code §9.3.2.3(c), printed p. 47).
