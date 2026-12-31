# Final member sizes for M0 to M6 (Trial 3)

[Report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/README.md) · [Trial 1 and its checks](../20261230_OUTRIGGER_BEAMS/README.md)

On 30 December 2026 the user asked for the final size of every member from all finished nonlinear runs, allowed smaller beams in the upper storeys, and put new nonlinear runs on hold.
Trial 3 is Trial 1 with these beam sizes, the same in all seven layouts:

| Storeys | Beam (mm) | Trial 1 (mm) |
| --- | --- | --- |
| 1 to 11, and the ordinary beams of 12 and 25 | 650 × 1,050 | the same |
| 12, foot of the outrigger braces, 20 beams | 950 × 1,150 | 800 × 1,050, 900 × 1,150 and 1,100 × 1,150 |
| 13, outrigger and belt floor, 30 beams | 950 × 1,150 | 950 × 1,150 and 900 × 1,150 |
| 14 to 24 | 650 × 950 | 650 × 1,050 |
| 25, cap truss floor, 28 beams | 950 × 1,150 | the same |

The sizes of columns, walls, steel plates, coupling beams, braces, dampers and slabs stay as in Trial 1.

## Bars

One set of bars serves all seven layouts, in [Tables](Tables/Map.csv). Against Trial 1:

- Side face bars: every beam deeper than 750 mm needs 0.1 % of its web area on the two faces, not farther apart than 300 mm (IS 456:2000 §26.5.1.3 and §26.5.1.7(b)). All 750 beams meet this. The 650 × 950 beams first had two bars per face, 317 mm apart, and now have 3 Ø16. ACI 318-25 §9.7.2.3 (p. 153) with Table 24.3.2 (p. 503) would ask for about 190 mm if the bars worked at two thirds of yield in daily use. That is a side reference for crack width.
- Beams above the braces: 6 Ø28 on each side face instead of 3 Ø16, see the next section.
- Beams of storey 13 above the braces: six hoop legs of Ø16 at 100 mm instead of four, see [Six hoop legs](../20261231_SIX_LEGS/README.md).
- Shear walls: one mesh in two curtains for all piers, with one bar set for storeys 1 to 5 and one for 6 to 25. See [Confined concrete, wall mesh and coupling diagonals](../20261230_CONFINED_STRENGTH/README.md).
- Coupling beams: Ø32 diagonals that end inside the 2 m piers, except storeys 18 to 24, which keep 6 Ø36. The same page has the numbers.
- Hoops: `common_bars.py` raises them where the shared bars make a beam stronger in bending, and where the forces of the finished runs would pass 0.85 of the shear strength. The 0.85 leaves room for the earthquakes that were not run.

## Force along the beams above the braces

The user supplied the AISC research report of Roeder, Lehman, Berman, Tan, Asada and Sen (2019, project paper L427). Two points matter here.

- Its lighter beam rule gives nothing for our brace. KL/r is 35, the pull stays 5,752 kN and so does the beam size (pp. 10–12 and 48–49).
- The braces also push and pull the beam along its length, and this part does not fall when the beam yields (pp. 44–45). The floors of our model are rigid, so no beam showed it.

`brace_axial.py` checks this for the 56 beams. With both braces at their strength each half of the beam carries 6,488 kN, with one buckled brace 4,217 kN together with the pull. The seven finished runs contain up to 5,152 kN. With 3 Ø16 on each side face most beams could not carry this without the slab. With 6 Ø28 the highest use is 0.87.
The horizontal force is shared equally by the two halves. The joints at the wall and the column still have to be drawn for it.

## What counts as proof

- Gravity, ESM and MRSM (ULS and SLS) are solved again for all seven layouts, because the smaller beams change the weight, the stiffness and the forces.
- Each layout has one finished short nonlinear run of these sizes: M0 and M4 with Loma Prieta XY, M2 with Kocaeli XY, M1, M3, M5 and M6 with Gorkha XY. The nonlinear values in the report come from them, see [the review](../20261231_NONLINEAR_STRENGTH/README.md).
- The columns are compared with the confined strength that the nonlinear model uses. The highest use is 0.73 (roof column in M1), and no column is over.
- For the beams of another size, `estimate_beams.py` takes the forces of five earlier runs. It raises them where the new bars are stronger and compares them with the strength of the new size. This was an estimate, made before the runs. It gave 0.85 for the beams, and the run gave 0.91. The script skips beams that keep their size, and beam 287 of storey 13 had kept its size but got stronger bars. **Do not use this estimate for beams whose bars change.**

## Steps

Run from the project folder. `<outputs>` is the outputs folder of the solver files, which stay out of Git.

1. `screen_beams.py <outputs> <result file> M0` screens smaller beams with held Trial 1 forces.
2. `build_sizes.py <outputs>` builds Trial 3. It stops if anything but the listed beams differs from Trial 1.
3. `../20261230_OUTRIGGER_BEAMS/run_trials.py <outputs>/OutriggerBeams/T3 --layout M0 --workers 2`, then the same with `--states SLS --stages MODAL COMBINATIONS RAYLEIGH DRIFT MRSM`, for M0 to M6. Linear only.
4. `../20261230_OUTRIGGER_BEAMS/check_trials.py <outputs> <results>/M0 T3_M0 --tables <bar tables>` checks every member, for M0 to M6.
5. `../20261230_OUTRIGGER_BEAMS/common_bars.py <outputs> <results> <new results>/Tables T3` makes one common set of bars. Then step 4 again with the new tables, until no member is over. With the table of step 6 as a fifth argument it also raises hoops for the forces of the runs.
6. `estimate_beams.py <Trial 1 tables> <new tables> <estimate table> <run folder> ...` makes the estimate from the finished runs.
7. `brace_axial.py <T3>/Cases/M5 <results>/M5/T3_M5_AISC.json <bar tables> <table>` checks the force along the beams above the braces. `brace_axial.py --runs <table> <saved model> <run folder> ...` reads it from finished runs.
8. `../20261230_CONFINED_STRENGTH/common_wall_bars.py` and `confined_columns.py` make the wall and coupling bars and the column tables. Then step 4 again with the new bar tables.
9. `../20261231_SIX_LEGS/six_legs.py` gives the storey 13 beams above the braces six hoop legs. Then step 4 again.
10. `final_sizes.py <outputs> <results> <nonlinear review> <table of step 7> <recorded forces> <report folder> <column tables of step 8>` writes Excel, Word, figure and tables.
11. `../20261230_OUTRIGGER_BEAMS/studio_and_revit.py studio <outputs>/OutriggerBeams/T3 M0` and `... revit <outputs>/OutriggerBeams/T3 M0` write the files for both Studios and Revit.
   The files were written before Trial 3 had a nonlinear run, so their dampers come from Trial 1. The script first proves that nodes, braces and damper places are the same.

## Text for the thesis: connections

On 31 December 2026 the user decided to keep the model as it is and to state this in the thesis:

> Connections are designed to stay elastic and are not modelled. Their flexibility will be studied by varying the damper spring stiffness.
>
> Steel braces are modelled as pinned between work points, without rigid end zones. This tends to underestimate their stiffness and their strength after buckling (Rahmani Qeranqayeh and Vasseghi, 2019). A linear check of layout M5 with 35 % stiffer braces, the upper limit for rigid ends, raised the largest brace force by 17 % and shortened the first period by 1.2 %. All members stayed within their limits.

Reference: Rahmani Qeranqayeh, M. and Vasseghi, A. (2019). Evaluation of concentric braced frame modeling methods. 8th International Conference on Seismology and Earthquake Engineering (SEE8), IIEES, Tehran, 11–13 November 2019, paper SM-05510277. No DOI. Project paper L428.

No run with another spring stiffness exists yet, so the text says "will be studied". Change it to "is studied" when that run is finished and reported, or leave the second sentence out.
Still open for the first sentence: the damper ends follow the maker of the damper, and the studs of the wall plate below the base are not checked. The other connections are in the [connection checks](../../source/components/nbc105/brace_end.py.md).

What the paper supports (L428, PDF pp. 1–2, no printed page numbers): in OpenSees models of one tested steel frame of two storeys, pinned gussets underestimate the brace strength, and models without rigid end zones are too weak. It prints no percentages and does not name the stiffness.
The stiffness follows from the lengths: the model uses 4.84 m between work points and the clear length is 3.57 m, so with rigid ends the brace would be about 35 % stiffer. M2 has no steel braces and is not affected.
A linear check of M5 with braces 35 % stiffer gives 17 % more force in the outrigger and belt braces, 1.2 % less first period and no member over its limit. The brace use rises from 0.69 to 0.81. The check covers M5 at ULS and no time history. See [stiffer braces](../20261231_STIFFER_BRACES/README.md).

## Checks of the joints

The earlier joint check used the bars that each layout needs. `check_trials.py` now also checks all joints with the bars that are really installed, at 550 MPa.

## Rules

- NBC 105:2025 Annex A §4.1.1(a) and (c), p. 60: beam width and a depth of at most a quarter of the clear span
- NBC 105:2025 Annex A §4.1.2 and §4.1.3, pp. 60–64: bars, hoops and the shear of a yielding beam
- NBC 105:2025 Annex A §4.4, pp. 70–74: strong column and joint shear
- NBC 105:2025 main code §5.4.1.2, p. 33: soft storey. §5.5.3, p. 37: drift
- NBC 105:2025 main code §9.3, pp. 45–48: nonlinear time history analysis
- NBC 105:2025 Annex A §5.1, p. 76, and §5.3(4), p. 78: wall mesh in two curtains and at most 6 % steel in a wall end
- NBC 105:2025 Annex A §5.5, pp. 78–80, and Table 4.3, p. 74: diagonal bars of coupling beams and their anchorage
- ACI 318-25 §A.7.2.2, p. 624, §RA.10.2, p. 629, and §22.4.2, p. 440: columns and coupling beams in nonlinear runs, and the largest axial force
- ANSI/AISC 341-22 §F2.3(a) and (b), p. 9.1-69: force of the braces on the beam above
- IS 456:2000 §40 and §41: shear and torsion. §26.5.1.3 and §26.5.1.7(b): side face bars
