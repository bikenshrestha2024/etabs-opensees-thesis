# Current building M0 to M6: sizes, checks and connections

The [27 December update](../20261227_NORTHRIDGE_550/README.md) records the seven linear jobs, connection checks and M6 Northridge XY startup. No full record or final design approval is claimed.

## Sizes for M0 to M6

| Element | Size | Material |
|---|---|---|
| Beams | 550 × 1,000 mm | M45, Fe500 |
| Columns | 1,100 and 1,250 mm square | M45, Fe500 |
| Shear walls | 600 mm, one 36 mm steel plate in the middle of every pier at every storey | M45, plate fy 345 MPa |
| Coupling beams | 600 × 1,500 mm, only above the doors, modelled as beams | M45, Fe500 |
| Slab | 140 mm | M45 |
| Steel braces | round tube 406.4 × 20 mm, inverted V, no ribs | fy 345 MPa |
| Dampers in M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, α 0.4, inverted V, no ribs | rating to be confirmed by a maker |

All layouts have the same sizes and the same bars at every storey.

## What changed on 26 December

| Change | Reason |
|---|---|
| Floors use `ShellDKGQ` | `ShellMITC4` on the 1.5 m mesh took 37% of the load that belongs to a cracked beam ([floor element](../../source/components/shared/shell_actions.py.md#floor-element)) |
| Beams 480 → 550 mm wide | With the right floor element 26 beam zones were up to 4% over in shear |
| Wall plate 28 → 36 mm | One pier reached 1.14 of its limit in the Gorkha trial with 28 mm. The 36 mm plate still has to show it in the new trials |
| Concrete beside the plate only, 564 of 600 mm | The space of the plate counted twice ([rule](../../source/components/nonlinear_time_history/wall_steel_plates.py.md#concrete-beside-the-plate)) |
| Braces listed on their own in the load path | They were counted as slab ([load path](../../source/components/gravity/load_path.py.md)) |
| Beam bars for 0.5% more moment, hoops for 2% more shear | The 1.5 m floor mesh gives 96% of the gravity moment at the column face, and the load beside a column goes straight into its node |
| Hoops checked with tension at the top and at the bottom | A top face with two layers of bars has less depth. Eight zones of beams 380, 388, 396, 404 and 508 to 511 needed up to 0.9% more hoops ([review](../20261226_FLOOR550/Hoop_review.md)). Only their hoops changed |

Codex found the double count of the plate, the label of the braces and the hoop check.

## Gravity load path

Each load is applied alone at its full value. All of it reaches the 32 supports in every layout. The table shows M1. Only the self weight differs a little between the layouts.

| Load on 25 floors | Applied and at the supports |
|---|---:|
| Self weight | 209,828 kN |
| Floor finish 1.5 kN/m² | 18,000 kN |
| Partition 1.5 kN/m² | 18,000 kN |
| Walls on beams | 26,100 kN |
| Live 4.0 kN/m² | 48,000 kN |

Who brings the floor loads (finish, partition and live) to the columns and walls:

| Layout | Beams | Slab beside the core walls | Braces |
|---|---:|---:|---:|
| M0 | 86% | 14% | none |
| M1 | 85% | 14% | 1.4% |
| M2 | 86% | 14% | 0%, dampers carry no gravity load |
| M3 | 83% | 14% | 3.2% |
| M4 | 84% | 14% | 1.7% |
| M5 | 81% | 14% | 5.0% |
| M6 | 84% | 14% | 2.6% |

## Design of M0 to M6

Gravity, ESM and MRSM with the load combinations of NBC 105:2025 main code §3.6.1, pp. 19-20. The numbers are the highest use in each group, 1.00 is the limit. Every layout uses its own Rayleigh period and forces. The used period is the smaller of the Rayleigh period and 1.25 times the empirical period (main code §5.1, p. 28).

| Layout | Rayleigh period X, Y (s) | Used period X, Y (s) | ESM base shear X, Y (kN) | Beams | Columns | Walls | Coupling beams | Braces | Dampers | Over the limit |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 1.918, 2.388 | 1.918, 1.922 | 26,470, 26,418 | 1.00 | 0.99 | 0.70 | 1.00 | – | – | 0 |
| M1 | 1.829, 2.232 | 1.829, 1.922 | 27,776, 26,435 | 1.00 | 0.99 | 0.70 | 1.00 | 0.89 | – | 0 |
| M2 | 1.919, 2.388 | 1.919, 1.922 | 26,490, 26,449 | 1.00 | 0.99 | 0.70 | 1.00 | – | 0.98 | 0 |
| M3 | 1.791, 2.198 | 1.791, 1.922 | 28,406, 26,466 | 1.00 | 0.99 | 0.70 | 1.00 | 0.76 | – | 0 |
| M4 | 1.848, 2.317 | 1.848, 1.922 | 27,546, 26,480 | 1.00 | 0.99 | 0.70 | 1.00 | 0.79 | 0.90 | 0 |
| M5 | 1.772, 2.168 | 1.771, 1.922 | 28,765, 26,513 | 1.00 | 0.99 | 0.70 | 1.00 | 0.74 | – | 0 |
| M6 | 1.841, 2.310 | 1.842, 1.922 | 27,700, 26,541 | 1.00 | 0.99 | 0.70 | 1.00 | 0.76 | 0.93 | 0 |

Beams, coupling beams and slabs are close to 1.00 because their bars are chosen to fit the demand.

Elastic time history of the earthquake pairs with the same bars. The drift limit is 2.5% (main code §5.5.3, p. 37).

| Layout | Beams | Columns | Walls | Coupling beams | Braces | Drift X, Y | Over the limit |
|---|---|---|---|---|---|---|---|
| M0 | 0.77 | 0.51 | 0.58 | 0.80 | – | 0.55 %, 0.72 % | 0 |
| M1 | 0.72 | 0.50 | 0.61 | 0.85 | 0.63 | 0.53 %, 0.69 % | 0 |
| M2 | 0.77 | 0.51 | 0.58 | 0.80 | – | 0.55 %, 0.72 % | 0 |
| M3 | 0.71 | 0.48 | 0.63 | 0.88 | 0.55 | 0.54 %, 0.68 % | 0 |
| M4 | 0.76 | 0.48 | 0.61 | 0.84 | 0.48 | 0.54 %, 0.71 % | 0 |
| M5 | 0.70 | 0.49 | 0.64 | 0.90 | 0.53 | 0.54 %, 0.67 % | 0 |
| M6 | 0.73 | 0.49 | 0.61 | 0.85 | 0.46 | 0.55 %, 0.70 % | 0 |

## Members beside braces

NBC 105:2025 Annex B §6.2, p. 94, raises the earthquake force of beams and columns beside braces by 1.1 × 1.25 × 2.0 = 2.75. The bar design stops this factor where the brace yields, because §6.1, p. 93, asks that the brace yields first. A beam at right angles to a brace keeps the factor 1.0. The table repeats the check with other code than the design uses, `components/model/core_review.py`, for the ULS cases of ESM and MRSM.

| Layout | Members | Factor of the design | Over the limit | Highest use | Over the limit if 2.75 had no stop |
|---|---:|---|---:|---:|---:|
| M1 | 58 | 1.85, across 1.0 | 0 | 0.97 | 42 |
| M3 | 94 | 2.14 | 0 | 0.99 | 48 |
| M4 | 84 | 2.24, across 1.0 | 0 | 0.99 | 70 |
| M5 | 188 | 2.23 and 2.75 | 0 | 0.99 | 52 |
| M6 | 168 | 2.31 and 2.75, across 1.0 | 0 | 0.99 | 80 |

The review page of all layouts shows the last column for each method, 398 flags in all. The clause itself names no stop at brace yield, so the supervisor should confirm it.

## Nonlinear model under gravity

M1 and M6 were built as for the earthquake trials, with the bars above, and loaded with gravity only (seismic weight of NBC 105:2025 main code §5.2, Table 5-1, p. 30). No earthquake was applied.

| Layout | Applied | At the supports | Wall elements | Shells of the 36 mm plate | Dampers | First three periods |
|---|---:|---:|---:|---:|---:|---|
| M1 | 286,328 kN | 286,328 kN | 3,200 | 3,200 | none | 2.05, 1.77, 1.74 s |
| M6 | 287,463 kN | 287,463 kN | 3,200 | 3,200 | 40 | 2.11, 1.76, 1.67 s |

The periods are shorter than in the design because this model starts uncracked.

## Short earthquake trials

They start only when the model setup is complete. M1 with Northridge, Gorkha and Loma Prieta comes first. Each earthquake must pass on its own (ASCE/SEI 7-22 §16.4.1.1, p. 189). The trials with 28 mm plates and 480 mm beams are kept as records and prove nothing for this building.

The trials use one direction (XY). NBC 105:2025 main code §9.3.2.3(c), p. 47, asks for the second direction. That check stays open.

## Brace ends, plate welds and studs

First sizes from [`brace_end`](../../source/components/nbc105/brace_end.py.md). A use of 1.00 is the limit.

| Part | Size | Highest use |
|---|---|---|
| Gusset plate | 40 mm, fy 345 MPa, at least 80 mm free between tube and beam | 0.78 |
| Tube to gusset | four full-penetration groove welds, each 750 mm | 0.95 |
| Side plates over the slots | two 130 × 16 mm, 10 mm fillet welds, 260 mm on both sides of the slot end | 0.93 |
| Plate inside the beam | the gusset continues as 40 × 800 × 4,000 mm with 310 studs 19 × 160 mm at 125 mm, both faces together | 0.96 |
| Wall plate studs | 19 × 160 mm on both faces at 150 mm, at 125 mm below the base | 0.92 |
| Wall plate joints | full-penetration butt welds between plates, two 25 mm fillet welds along the edges | 0.96 |

The connection force is 11,517 kN (NBC 105:2025 Annex B §3.1(c), Eq. 3.1, p. 87).

![Brace ends and plate inside the beam, to scale](brace_end.svg)

Still open:

- share of force that a brace keeps after buckling: the beams above use 0.54 from our trials, ANSI/AISC 341-22 §F2.3 gives 0.30. The supervisor has to accept it
- slab weight inside the beams, about 206 kN per floor counted twice, on the safe side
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
