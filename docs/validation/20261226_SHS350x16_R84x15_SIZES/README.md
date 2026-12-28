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

| | This list | [Trial with round braces](../P28_MOVE.md) |
|---|---|---|
| Braces | SHS 350 × 350 × 16 with 84 × 15 ribs, 26,416 mm² | Round 323.9 × 35 mm, 31,766 mm² |
| Beams above the braces | 480 × 1,000 mm | 480 × 1,200 mm, ten beams |
| Buckling curve, IS 800:2007 | b | c, stricter |
| Brace 1232 of M1, ESM compression | 7,024 of 7,875 kN, use 0.89 | 7,763 of 7,241 kN, use 1.07 |

The heavier tube is stiffer and attracts about 11% more force. A second reader check of **this** list gave the same result as the design: about 24,000 member checks for each earthquake method over M0 to M6, none above its limit. The trial keeps its own name and does not replace this list.

One number was wrong in the first reading of the interrupted runs. The beams above the braces were read with a shear strength of 1,043 kN, because the shear from the pull of the brace was left out when the depth was read back. The right value is 1,751 kN. The check of the runs now uses the same function as the design.

## Wall plate and edge steel

The plate stays, because the piers need shear strength. Angles or channels cannot replace it. They have to be **added** along the plate edges and around the doors, because ANSI/AISC 341-22 §H6.6c, printed p. 9.1-127, joins the plate to steel on all edges, and the tests of such walls had it, sixteen walls in Gan et al. (2008) and six in Jiang et al. (2019). This steel is not in the model yet. See the guide of the [wall plates](../../source/components/nonlinear_time_history/wall_steel_plates.py.md#plate-and-edge-steel).

## How brace, plate and wall join

NBC 105:2025 Annex B decides where it has a rule. ANSI/AISC 341-22 fills the rest.

| Item | Rule | Square 350 × 16 with 84 × 15 ribs | Round 457.2 × 19.05, no ribs |
|---|---|---|---|
| Steel grade | At most 350 MPa, Annex B §2.1, p. 86 | 345 MPa, met | 345 MPa, met |
| Slenderness KL/r | At most 6√(E/fy) = 144, Annex B Eq. 6.1.2, p. 93 | 25, met | 23, met |
| Wall of the tube | AISC 341-22 Table D1.1a, pp. 9.1-16 and 17 | 18.9 without ribs against 14.9, so ribs are needed. 9.5 between the ribs, met. The table does not name ribs on a tube | D/t 24.0 against 27.9, met |
| The same with the NBC factor 1.25 | Annex B §2.2, p. 86 | 9.5 against 14.0, met | 24.0 against 24.6, met with little to spare |
| Tube steel | Ry in Table A3.2, p. 9.1-6 | Plate or rolled steel with Ry 1.1 | A500 Grade C has Ry 1.3 and a limit of 23.6, so **do not use it**. Use A1085 or a tube made from Grade 50 plate |
| Force of the end connection | 1.1 × 1.25 × fy A, Annex B Eq. 3.1, p. 87, or a full-penetration weld | 12,530 kN, open | 12,440 kN, open |
| Slot for the gusset | Net area not below gross area, AISC 341-22 §F2.5b(c), p. 9.1-73 | Extra plates needed, open | Extra plates needed, open |
| Turning of the gusset when the brace buckles | AISC 341-22 §F2.6c.3, pp. 9.1-75 and 76 | Open | Open |
| Width beside a 480 mm beam | Geometry | 518 mm over the ribs, 19 mm past each beam face | 457 mm, inside |

| Wall and plate | Rule | Here |
|---|---|---|
| Plate thickness | At least 10 mm, §H6.4a, p. 9.1-125 | 28 mm, met |
| Concrete on each side | At least 100 mm, §H6.5c, p. 9.1-126 | 286 mm, met |
| Wall bars | At least 0.25%, at most 450 mm apart, §H6.5c | 1.05% at 100 mm, met |
| Steel on all plate edges and around doors | §H6.4e, §H6.5d, §H6.6c | **Open**, not designed |
| Studs | §H6.6d, p. 9.1-127 | 0.80 in the check of this project. The [connection study](../P28_JOINT.md) goes above 1 without edge steel, so open |

**Where they meet.** The brace feet beside the core stand on wall corners with plates in both directions: 10 feet in M1 and M3, 20 in M5. The damper legs of M2, M4 and M6 meet the core the same way at 20, 20 and 40 ends. There the gusset can be welded to the edge steel, and the edge steel to the plate. All other feet stand on concrete columns and all chevron tops on concrete beams, so they need their own steel inside the concrete. Li et al. (2016), [doi:10.1007/s11803-016-0316-2](https://doi.org/10.1007/s11803-016-0316-2), tested steel angles for exactly this joint between an outrigger truss and a wall. One anchor plate for each angle worked better than a common plate (pp. 7 to 9). The tested forces were about 1/27 of ours.

The runs treat every joint as a pin that does not fail.

## What the coupling beams did

Kocaeli on M1, both braces:

| | Square with ribs | Round |
|---|---:|---:|
| Coupling beams that yielded, of 100 | 94 | 100 |
| Shear over strength, highest | 1.00 | 1.00 |
| Hinge rotation after yield, largest | 2.56 mrad | 2.61 mrad |
| Rotation where strength loss starts | 35 mrad | 35 mrad |
| Use | 0.073 | 0.075 |

The two uses are not equal. They look equal with two decimals. They are close for a reason. A coupling beam turns with the drift of its storey, and the two buildings drift nearly the same. The whole rotation of the beam, with its elastic bending, is about 6 mrad and follows the storey drift with a correlation of 0.93 to 0.98.

A small rotation does not mean a small force. The beams carry their full strength and have just started to yield, which is what they are meant to do. Against the life safety value of the same table, 18 mrad, the use is 0.14 (Naish et al. 2013, Table 5, in the [hinge guide](../../source/components/sections/coupling_beam_hinge.py.md)). In gravity, ESM and MRSM the coupling beams pass with 1.00.

The highest shear stress is 5.7 MPa. The upper limit for design is 0.83√f'c = 5.0 MPa. ACI 318-25 §18.10.7.4, commentary p. 365, says that tested beams stayed ductile above it. It limits the design force and is not a limit for this run.

## The round brace trial has its own bars

The trial with the round tube was designed for M1 alone. 66 of its 100 coupling beams have fewer diagonal bars, 13% less on average, and the bars of many beams and columns differ too. Up to the same instant the largest shortening of both braces differs by at most 1.2 mm in the runs so far. The comparison is good enough to choose a brace, but not a final check. A chosen round brace needs the common bars of M0 to M6 first, and then the runs again.

**The round brace of 457.2 × 19.05 mm went over its limit in three of eight records.** Shortening after buckling over its limit: Kocaeli 0.98, Loma Prieta 1.11, Chi-Chi 0.79, Northridge 1.21, Kobe 0.64, Landers 0.49, Hector Mine 0.82, Gorkha 1.15. The highest mean of one brace is 0.66. The square brace has 1.62, 1.73 and 1.25 in the first three records and a mean of 1.14, where the round one has 0.76. NBC 105:2025 main code §9.3.3, printed p. 47, takes the average when there are more than seven records. The user asks for more: each short run should pass by itself. A larger tube or a thicker wall plate [is not needed](../20261226_PAPERS_AGAINST_DESIGN/README.md#larger-tube-or-thicker-plate). The [note on the papers](../20261226_PAPERS_AGAINST_DESIGN/README.md#brace-square-or-round) adds the fracture estimate.

## Dampers

| Layout | Legs | Damper | Design force of 3,000 kN | Design stroke of 125 mm |
|---|---:|---|---:|---:|
| M2 | 20 | Cd 5,200 kN(s/m)^0.4, leg stiffness 362 kN/mm | 2,938 kN | 51 mm |
| M4 | 20 | the same | 2,701 kN | 49 mm |
| M6 | 40 | the same | 2,783 kN | 46 mm |

The design force adds 15% to the damper constant and 30% to the speed. Nine finished nonlinear building runs with the same damper and earlier brace sizes gave at most 1,918 kN and 29 mm, or 2,450 kN and 47 mm with these margins. The rating of 3,000 kN and 125 mm is an assumption that a maker must confirm. Runs of M2, M4 and M6 with this list are still to come.

## Why the ribs changed

The limit of the brace is the shortening after it buckles, ANSI/AISC 342-22 Table C3.4, printed pp. 38–39. It depends on how well the tube wall is held.

| Ribs, all with 26,416 mm² of steel | Wall or rib alone | Whole face | Shortening after buckling |
|---|---:|---:|---:|
| 90 × 14 mm, before | 0.93 | 0.92 | 15.2 mm |
| 70 × 18 mm | 0.60 | 0.92 | 15.6 mm |
| 79 × 16 mm | 0.72 | 0.88 | 16.3 mm |
| **84 × 15 mm** | 0.81 | **0.86** | **16.6 mm** |

A short thick rib looks best in the table of the code, but it bends easily, and the whole face of the tube then buckles in one long wave. The new [whole-face check](../../source/components/sections/strip_buckling.py.md) finds this. 84 × 15 mm is the best rib of this steel area. It allows 9% more than the former rib.

**The user chose a round brace on 26 December.** The size on trial is 406.4 × 19.05 mm, see [the numbers](../20261226_PAPERS_AGAINST_DESIGN/README.md#a-lighter-tube). It enters the size list when all seven layouts pass with it.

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
| M1 | 3 of 8 | Kocaeli, Chi-Chi and Loma Prieta are finished. Brace shortening 1.62, 1.25 and 1.73, one pier of storey 2 at 1.02 in Kocaeli. All other checks pass. The other five wait for the choice of the brace |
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

The [note on the papers](../20261226_PAPERS_AGAINST_DESIGN/README.md) compares these sizes with the tests, also the square with the round brace.

- **Share of force after buckling, 0.60.** It comes from the fibre brace of this project. ANSI/AISC 341-22 §F2.3(b), printed p. 9.1-69, uses 0.3 for slender braces in steel frames. With 0.3 these beams would reach 1.74. The supervisor has to approve 0.60.
- **Ribs on a tube are not named in the AISC table.** The reading of the rib as a support of the wall is a judgement of this project.
- **Edge steel of the wall plates.** It is needed on all plate edges and is not in the model.
- **Connections.** Codex checked rib options, welds, anchorage and plate connectors in the [connection study](../P28_JOINT.md) and found none ready to use. Its study also tests the 84 × 15 mm rib with softer ends. These details do not change the sizes, but they have to be solved before the drawings.
- **One direction of the records.** The runs use the XY orientation only (main code §9.3.2.3(c), printed p. 47).
