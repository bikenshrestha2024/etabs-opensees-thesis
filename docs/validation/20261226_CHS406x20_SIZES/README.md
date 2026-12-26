# Round brace 406.4 × 20 mm: sizes, checks and connections

State on 26 December 2026, evening. Research output, not a design approval.

## Sizes for M0 to M6

| Element | Size | Material |
|---|---|---|
| Beams | 480 × 1,000 mm | M45, Fe500 |
| Columns | 1,100 and 1,250 mm square | M45, Fe500 |
| Shear walls | 600 mm, one 28 mm steel plate in the middle of every pier at every storey | M45, plate fy 345 MPa |
| Coupling beams | 600 × 1,500 mm, only above the doors, modelled as beams | M45, Fe500 |
| Slab | 140 mm | M45 |
| Steel braces | round tube 406.4 × 20 mm, inverted V, no ribs | fy 345 MPa |
| Dampers in M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, α 0.4, inverted V, no ribs | rating to be confirmed by a maker |

All layouts have the same bars. The user chose the round brace and the 20 mm wall on 26 December. The size is called final after M1 passes Northridge, Gorkha and Loma Prieta with it. Each earthquake must pass on its own (ASCE/SEI 7-22 §16.4.1.1, p. 189). The average is only shown beside it.

## Why 20 mm

M1 ran the three strongest short trials with the 19.05 mm wall. The limit is the shortening of the brace after buckling at life safety (ANSI/AISC 342-22 Table C3.4, pp. 38-39).

| Short trial | Largest shortening | Brace | Use of the limit |
|---|---|---|---|
| Northridge, 6.5 s | 43.3 mm at 4.84 s | 1232 | 1.07 |
| Gorkha, 7.5 s | 41.1 mm at 4.01 s | 1232 | 1.01 |
| Loma Prieta, 7.0 s | 40.3 mm at 5.87 s | 1232 | 0.98 |

Two of three go over the limit. The 20 mm wall has 5 % more steel and buckles locally later. From these runs the use is estimated at 0.98, 0.93 and 0.90. The runs with 20 mm have to confirm it.

These are short trials of the strong part of each record in one direction (XY). NBC 105:2025 main code §9.3.2.3(c), p. 47, asks for the second direction. That check stays open.

## Design of M0 to M6 with the 20 mm wall

Gravity, ESM and MRSM with the load combinations of NBC 105:2025 main code §3.6.1, pp. 19-20. The numbers are the highest use in each group, 1.00 is the limit. Every layout uses its own Rayleigh period and forces. The used period is the smaller of the Rayleigh period and 1.25 times the empirical period (main code §5.1, p. 28).

| Layout | Rayleigh period X, Y (s) | Used period X, Y (s) | ESM base shear X, Y (kN) | Beams | Columns | Walls | Coupling beams | Braces | Dampers | Over the limit |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 1.953, 2.437 | 1.953, 1.922 | 25,269, 25,681 | 1.00 | 0.99 | 0.73 | 1.00 | – | – | 0 |
| M1 | 1.853, 2.261 | 1.853, 1.922 | 26,658, 25,698 | 1.00 | 0.99 | 0.73 | 1.00 | 0.93 | – | 0 |
| M2 | 1.954, 2.438 | 1.954, 1.922 | 25,289, 25,712 | 1.00 | 0.99 | 0.73 | 1.00 | – | 0.98 | 0 |
| M3 | 1.811, 2.224 | 1.811, 1.922 | 27,301, 25,728 | 1.00 | 0.99 | 0.73 | 1.00 | 0.80 | – | 0 |
| M4 | 1.875, 2.357 | 1.875, 1.922 | 26,388, 25,742 | 1.00 | 0.99 | 0.73 | 1.00 | 0.82 | 0.90 | 0 |
| M5 | 1.788, 2.191 | 1.788, 1.922 | 27,699, 25,775 | 1.00 | 0.99 | 0.73 | 1.00 | 0.76 | – | 0 |
| M6 | 1.867, 2.347 | 1.867, 1.922 | 26,564, 25,803 | 1.00 | 0.99 | 0.73 | 1.00 | 0.79 | 0.93 | 0 |

The slabs reach 1.00. Beams, coupling beams and slabs are close to 1.00 because their bars are chosen to fit the demand.

Elastic time history of the earthquake pairs with the same bars. The drift limit is 2.5 % (main code §5.5.3, p. 37).

| Layout | Beams | Columns | Walls | Coupling beams | Braces | Drift X, Y | Over the limit |
|---|---|---|---|---|---|---|---|
| M0 | 0.74 | 0.54 | 0.61 | 0.79 | – | 0.56 %, 0.74 % | 0 |
| M1 | 0.74 | 0.53 | 0.63 | 0.84 | 0.63 | 0.54 %, 0.69 % | 0 |
| M2 | 0.74 | 0.54 | 0.61 | 0.79 | – | 0.56 %, 0.74 % | 0 |
| M3 | 0.68 | 0.49 | 0.65 | 0.87 | 0.56 | 0.54 %, 0.69 % | 0 |
| M4 | 0.74 | 0.50 | 0.63 | 0.82 | 0.49 | 0.55 %, 0.72 % | 0 |
| M5 | 0.69 | 0.49 | 0.67 | 0.90 | 0.54 | 0.55 %, 0.67 % | 0 |
| M6 | 0.73 | 0.48 | 0.64 | 0.83 | 0.47 | 0.55 %, 0.71 % | 0 |

## Beams above the braces

In the same three runs the beams at storey 13 reach at most 0.81 in shear with torsion (IS 456:2000 §40 and §41.3.1). The roof beam with the highest use reached 1.03 with the bars of M1 alone and stays below 1.00 with the common bars of M0 to M6.

## Steel plate in the walls

One 28 mm plate stays in every pier. With the 19.05 mm brace the highest wall use in the design checks is 0.73. The storey 13 wall of M3 reaches 1.003 of its shear limit on concrete alone and 0.66 with the plate. M60 concrete is not needed.

## Brace ends, plate welds and studs

First sizes from [`brace_end`](../../source/components/nbc105/brace_end.py.md). A use of 1.00 is the limit.

| Part | Size | Highest use |
|---|---|---|
| Gusset plate | 40 mm, fy 345 MPa, at least 80 mm free between tube and beam | 0.78 |
| Tube to gusset | four full-penetration groove welds, each 750 mm | 0.95 |
| Side plates over the slots | two 130 × 16 mm, 10 mm fillet welds, 260 mm on both sides of the slot end | 0.93 |
| Plate inside the beam | the gusset continues as 40 × 800 × 4,000 mm with 310 studs 19 × 160 mm at 125 mm, both faces together | 0.96 |
| Wall plate studs | 19 × 160 mm on both faces at 150 mm | 0.72 |
| Wall plate joints | full-penetration butt welds between plates, two 19 mm fillet welds along the edges | 0.98 |

![Brace ends and plate inside the beam, to scale](brace_end.svg)

The connection force is 11,517 kN (NBC 105:2025 Annex B §3.1(c), Eq. 3.1, p. 87).

Still open:

- concrete strength around the studs and the stirrups that act as anchor bars
- beam bars and stirrups that cross the plate inside the beam
- lower brace ends at the columns, where the plate has to pass the column bars
- base of the wall plate and the foundation, which need the raft depth
- edge members of ANSI/AISC 341-22 §H6.5d, p. 9.1-126, at the full strength of the plate
- weld and tube fracture under repeated loading
- damper ends

The welded ends make the free tube shorter than in the model. The model keeps the longer length.

## 3D page

The button **3D sizes and progress** shows this study with the size, bars and use of every member, the state of all checks and runs, and who does what ([guide](../../source/components/ui/progress_board.py.md)).

![3D page with M5 coloured by the highest use](progress_3d.jpg)

## Older studies removed

On 26 December the user approved the removal of old trials to free disk space. Removed were linear trials (Core23, Core23B, Core23C, FixedD, FixedE, FixedF, V450, V450_12, V450_J15, IV400_12, IV420, IV450_12, IV520, Chevron, Wall600, Gcheck, ETref, FrameControl, FrameE, A480 and similar), old plate-trial subfolders of the 90 × 14 mm study, Common600, and Common480_SHS350x20.

Common480_SHS350x20 also held 11 finished short nonlinear runs: M0 Loma Prieta and Northridge, M1 Gorkha, Loma Prieta and Northridge, M2 Loma Prieta and Northridge, M3 Gorkha, Kobe, Loma Prieta and Northridge. Their reports remain, their histories do not. Since then no study with a nonlinear run may be removed.
