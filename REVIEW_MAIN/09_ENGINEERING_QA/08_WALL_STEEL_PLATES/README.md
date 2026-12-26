# 08 — Steel plates inside the shear walls

**Date** 26 December 2026 · **Layouts** M0 to M6 with the [common sections](../../../docs/validation/20261225_SHS350x20_SIZES/README.md) · **Status** research output, not a design approval

[Rules and model of the plate](../../../docs/source/components/nonlinear_time_history/wall_steel_plates.py.md) · [Wall shear without plates](../../../docs/validation/20261225_WALL_SHEAR_NLTHA/README.md) · [Independent comparison](../../../docs/validation/R90_PLATE_REVIEW.md)

## Q. Why do the walls need a steel plate, and which one?

**One plate of 28 mm, fy 345 MPa, stands in the middle of every 600 mm wall pier at every storey, the same in M0 to M6.** The walls stay 600 mm and the concrete stays M45. The coupling beams have no plate.

Without plates the walls pass every design combination. In the nonlinear earthquake runs they carry more shear than ACI 318-25 Appendix A allows. More horizontal bars do not help, because the concrete limit governs. A thicker wall or a higher grade was ruled out by the project owner.

## Two clauses with the same number

NBC 105:2025 has two clauses numbered 5.2. This page always says which one is meant.

| Clause | Subject | Used here for |
|---|---|---|
| Main code §5.2, Table 5-1, printed p. 30 | Seismic weight | Weight and base shear of the static method |
| Annex A §5.2, printed pp. 76–77 | Shear stress of a wall, at most 0.62√fck = 4.16 MPa for M45 | Factored shear of the design combinations |

Annex A §5.2(4) says that a wall above the limit is redesigned. The plate is that redesign. NBC 105:2025 lists the system "Steel + RC Composite Shear Wall" in main code Table 5-2, row 20, printed p. 32, with the same factors as an RC wall. It has no design rules for the plate, so AISC 341 is used.

## What the plate changes in the elastic model

Static method, main code §5.2 and §6. The upper limit of the period decides in Y in every layout.

| Layout | ULS period X, without | ULS period X, with | Base shear X, without | Base shear X, with | Base shear Y, without | Base shear Y, with |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 1.981 s | 1.953 s | 24,494 kN | 25,269 kN | 25,249 kN | 25,681 kN |
| M1 | 1.932 s | 1.848 s | 25,139 kN | 26,735 kN | 25,268 kN | 25,699 kN |
| M2 | 1.981 s | 1.954 s | 24,523 kN | 25,289 kN | 25,280 kN | 25,712 kN |
| M3 | 1.892 s | 1.806 s | 25,701 kN | 27,388 kN | 25,300 kN | 25,732 kN |
| M4 | 1.965 s | 1.871 s | 24,759 kN | 26,442 kN | 25,313 kN | 25,745 kN |
| M5 | 1.871 s | 1.783 s | 26,038 kN | 27,795 kN | 25,352 kN | 25,783 kN |
| M6 | 1.958 s | 1.863 s | 24,907 kN | 26,624 kN | 25,377 kN | 25,808 kN |

The plates weigh 710 t in each building. They replace concrete, so dead and live load together rise by 4,705 kN, or 1.5%. Base shear in X rises by 3 to 7%, because the walls are stiffer, and in Y by 1.7%.

## Design with the plates

One bar design serves M0 to M6. No member size changed. Every beam, column, joint, wall, coupling beam, brace, slab and damper is satisfied in gravity, the static method and the spectrum method.

| Rule | Source, printed page | Role | Highest use, without | Highest use, with | Over the limit, with |
|---|---|---|---:|---:|---:|
| Wall shear stress, concrete part | NBC 105:2025 Annex A §5.2, pp. 76–77 | Decides | 0.98 | 0.72 | 0 of 225 |
| Steel plate, its own part | ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 | Decides | – | 0.49 | 0 of 225 |
| Whole wall shear on the plate alone | ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 | Side value | – | 0.42 | 0 of 225 |
| Coupling beam, diagonal steel | NBC 105:2025 Annex A §5.5, pp. 78–79 | Decides | 1.00 | 1.00 | 0 of 100 |
| Coupling beam shear, diagonal bars | ACI 318-25 §18.10.7.4 commentary, p. 365, φ 0.85 of §21.2.4.4, p. 435 | Side value | 0.88 | 0.97 | 0 of 100 |
| Wall shear stress, concrete part | IS 16700:2023 §8.5.8, p. 13 | Side value | 1.51 | 1.50 | 32 of 225 |
| Coupling beam shear stress | IS 16700:2023 §8.5.8, p. 13 | Side value | 1.87 | 2.04 | 72 of 100 |

IS 16700 halves its limit for a wall in tension and for a coupling beam and counts neither the plate nor the diagonal bars. The 32 wall piers above it can carry their whole shear on the plate alone. The coupling beams stay above it. They follow NBC 105:2025 Annex A §5.5, which asks for diagonal bars and sets no stress limit, and they stay inside the ACI limit for beams with diagonal bars.

## A second check with other scripts

The [P25 study](../../../VIVA/PLATED_RESULTS.md) adds a 25 mm plate to the saved model without plates and solves it with its own scripts. This page uses a model that has the plate from the start. The two were compared with 25 mm in both, and they agree.

| M1 with 25 mm | Model of this page | P25 study |
|---|---:|---:|
| Dead and live load | 311,485 kN | 311,485 kN |
| Base shear X at ULS | 26,581 kN | 26,489 kN |

The P25 study stays at 25 mm and also proposes other bars, with 28 mm bars at the wall ends. The earthquake runs of this page use the [common design](../../../docs/source/components/nbc105/common_design.py.md), the same bars in M0 to M6. A model that already has the plate cannot get a second one, because `require_no_plate` stops the P25 scripts.

## Why 28 mm

The thickness comes from the short nonlinear earthquake runs of M1. The limit is ACI 318-25 §A.11.3.2.1, p. 630, with 1.3 times the mean of the records (ASCE/SEI 7-22 Eq. 16.4-1, p. 190) and the plate strength of ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126. With 28 mm the mean stress of a wall may reach 6.7 MPa.

| Plate | Runs of M1 | Whole walls, highest use | Single piers, highest use |
|---|---|---:|---:|
| 30 mm to storey 5, 20 mm to storey 15, none above | Kocaeli, Chi-Chi, Loma Prieta, mean | 0.95 | 1.39 in storey 16, above the end of the plate |
| 25 mm at every storey | Kobe, one record | 0.98 | 1.14, 8 of 225 piers above 1 |
| 25 mm at every storey | Mean of seven records, estimated | 0.89 | 1.06, 1 of 225 piers above 1 |
| **28 mm at every storey** | Mean of seven records, estimated | 0.80 | 0.95 |
| 30 mm at every storey | Mean of seven records, estimated | 0.74 | 0.88 |

The estimate uses the plated runs where they exist, and else the runs without plates times the rise that the plate caused in the four records with both runs (1.05 for piers, 1.14 for whole walls). 28 mm is the thinnest plate of the three that brings every pier below 1.

**Still open.** The eight short earthquake runs of M1 with 28 mm, and then those of the other layouts, replace this estimate. Until then the wall shear in the nonlinear runs is not shown to pass. First runs with 28 mm and stronger beams above the braces, Kocaeli and Northridge: whole walls 0.84 at most and 0.78 in the mean, single piers 1.02 at most and 0.96 in the mean. The runs continue with the [common sizes](../../../docs/validation/20261226_SHS350x16_R84x15_SIZES/README.md).

## Buckling of the plate and studs

ANSI/AISC 341-22 §H6.5c, printed p. 9.1-126, asks for an elastic buckling analysis. The plate between its studs has to resist the shear Vn of Eq. H6-1 before it buckles. §H6.6d, p. 9.1-127, asks for studs that carry the expected plate shear, 0.6 Ry Fy Asp with Ry 1.1, or the strength of the concrete panel if that is smaller. The larger plate value is used here.

Assumed studs: 19 × 180 mm, Fu 450 MPa, every 250 mm across and 237.5 mm up, on both faces. The [method and its limits](../../../docs/validation/P25_H6.md) are those of the 25 mm study.

| Panel width | Buckling shear over Vn, no studs | with 1% of the stud stiffness | with 10% | with full stiffness | Shear in each stud | Use of the stud |
|---|---:|---:|---:|---:|---:|---:|
| 2 m | 1.13 | 2.42 | 5.80 | 15.3 | 49.8 kN | 0.80 |
| 4 m | 0.42 | 1.93 | 5.33 | 14.8 | 49.8 kN | 0.80 |
| 6 m | 0.33 | 1.84 | 5.24 | 14.7 | 49.8 kN | 0.80 |

A value above 1.0 means that the plate yields before it buckles. The 4 and 6 m panels need the studs. The edges of the panel are taken as held. The pull in the studs after yielding, the concrete around them and their weight of about 320 kN per building are not in this check or in the model. 
| Rule for a stud | Source, printed page | Here |
|---|---|---|
| Height at least 8 diameters where it is pulled | ANSI/AISC 360-22 §I8.3, p. 16.1-116 | 180 / 19 = 9.5, met |
| Shear 0.65 Fu As, tension 0.75 Fu As, less 25% in earthquakes | §I8.3, pp. 16.1-117 to 118; AISC 341-22 §D2.8 | 62.2 kN and 71.8 kN |
| Spacing 4 to 32 diameters | §I8.3e, p. 16.1-119 | 237.5 and 250 mm lie between 76 and 608 mm, met |
| Spacing below 3 heights needs bars that anchor the stud, or ACI 318 | §I8.3, pp. 16.1-117 to 118 | **Open.** 250 mm is below 540 mm |

The numbers come from `mode` and `transfer` in [p25_h6.py](../../../components/nbc105/p25_h6.py).

## Comments for the reviewer

| Point | Comment |
|---|---|
| Plate and concrete are never added | A wall passes with the plate alone or with the reinforced concrete alone. Tests show that both work together, so this is on the safe side |
| Edition of AISC 341 | The rules come from the 2022 edition, read on 26 December 2026. Strength formula, φ and concrete cover are the same as in the 2010 edition used before, so no result changes |
| Concrete is not counted | The commentary to §H6.5b, printed p. 9.1-400, gives the reason: there is not enough research yet to add both strengths |
| Later standard with the same view | ANSI/AISC 342-22 §C6.3, printed p. 90, lets the concrete count only if a proven connection makes plate and concrete act as one. Without it only the plate counts. It also lets a plate inside concrete be taken as one that does not buckle |
| Plate strain in the nonlinear runs | AISC 342-22 Table C6.2, printed p. 92, allows a plastic shear strain of 13 times the yield strain at life safety, about 3.8%. The project already limits the wall to 0.60%, so its own limit is stricter. §C6.1, p. 89, covers shear without axial force, so this is a side reference |
| Edges of the plate | **Not met as written.** AISC 341-22 §H6.1, printed p. 9.1-124, and §H6.6c, p. 9.1-127, ask for steel or composite members along all edges, with the plate welded or bolted to them. Here the reinforced wall ends and the floors hold the plate. The supervisor has to accept this use of the rule, or steel sections have to be added inside the wall ends |
| Doors | §H6.4e, printed p. 9.1-125, asks for members around openings where the analysis needs them. The commentary, p. 9.1-399, names large doors. The plate ends at the 2 m doors, so its free edge needs a detail |
| Members beside the plate | §H6.3b, printed p. 9.1-125, designs them for the expected strength of the plate, 0.6 Ry Fy Asp. This check is open |
| Bond and buckling | The model has full bond. Studs have to be designed for the tension from buckling and for the shear between plate and concrete (§H6.6d, printed p. 9.1-127). See the next section |
| Crossing bars | The plate leaves 286 mm of concrete on each side. The [cages of the diagonal bars](../../../docs/source/components/nbc105/reinforcement_design.py.md) are chosen to fit into that depth with a clear gap to the plate. The trim bars at the doors have to fit as well, and the hoops of the wall ends have to stay on one side of the plate or pass through holes. This needs a drawing |
| IS 16700:2023 §8.5.8, p. 13 | Side reference. Its limit counts no plate and no diagonal bars |
| Splices | The plate needs splices, for example at each floor. Their welds have to carry the full plate shear |

## References

- Department of Urban Development and Building Construction (2025). *NBC 105:2025 Seismic Design of Buildings in Nepal*. Clauses and printed pages as above.
- American Institute of Steel Construction (2022). *ANSI/AISC 341-22 Seismic Provisions for Structural Steel Buildings*, §H6, printed pp. 9.1-124 to 9.1-128, commentary pp. 9.1-399 to 9.1-401.
- American Institute of Steel Construction (2022). *ANSI/AISC 360-22 Specification for Structural Steel Buildings*, §I8.3, printed pp. 16.1-116 to 16.1-119.
- American Institute of Steel Construction (2022). *ANSI/AISC 342-22 Seismic Provisions for Evaluation and Retrofit of Existing Structural Steel Buildings*, §C6, printed pp. 89–92.
- ACI Committee 318 (2025). *ACI CODE-318-25*, §A.11, pp. 629–630, and §18.10.7, pp. 364–366.
- American Society of Civil Engineers (2022). *ASCE/SEI 7-22*, Eq. 16.4-1, p. 190.
- CEN (2004). *EN 1998-1*, §7.11, printed pp. 186–187.
- Wang, X. et al. (2024). *Buildings* 14(7), 1972. <https://doi.org/10.3390/buildings14071972>. Plate cast between concrete panels, three tests.
- Li et al. (2025). *Buildings* 15(2), 291. <https://doi.org/10.3390/buildings15020291>. Steel ratio of a central plate, 3.96 to 5.28%.
- Wang, K. et al. (2022). *Materials* 15(1), 182. <https://doi.org/10.3390/ma15010182>. Share of the web plate in the shear.
- Wang, Y. et al. (2022). *Structures* 38, 279–291. <https://doi.org/10.1016/j.istruc.2022.01.091>. Background.
- Çıtıpıtıoğlu and Balkaya (2026). *Buildings* 16(24), 5131. <https://doi.org/10.3390/buildings16245131>. The wall element of this project against a building test.
