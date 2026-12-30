# Wall confinement at M50

**The project distinguishes the concrete grade, the unconfined cylinder strength and the strength inside the hoops.** Keep M50 for the code calculations. The [grade mapper](../../../components/sections/concrete_grade.py) uses 0.8 × 50 = 40 MPa as the unconfined cylinder input. The separate requested 50 MPa unconfined comparison sets that input directly. Both cases retain 35,355 MPa initial modulus and 0.002 peak strain for plain concrete to isolate the strength effect. Neither changes the M50 web shear cap of 4.384 MPa.

## What ran

The nine completed records use M45, giving 36 MPa unconfined cylinder strength. At each record's actual orientation the reader validates the in-model reinforcement digest, all 1,150 end-zone shell assignments, the corresponding material strengths and strain parameters, and both outer panel positions on 3,200 shells. Fe550 and the run's hoop rules reproduce the 50.832–61.473 MPa confined strengths. The S2 X12 pier between grid lines 10 and 14 used 50.832 MPa, peak strain 0.006120 and estimated limit 0.009958.

The largest recorded vertical compressive strain at those confined panel positions was 0.002154156 in M0 Loma Prieta XY, S1. Across all records the maximum fraction of local peak strain was 0.3520 and of local estimated limit was 0.2163. The M2 S2 X12 envelope reached 0.001463933. These are component envelopes without a simultaneous cut-force time. They are not principal strut strains and are never combined with peak forces as though recorded together. Intermediate strips without verified individual material tags are excluded.

The [project adapter](../../../components/nonlinear_time_history/designed_reinforcement.py) uses separate ConcreteCM laws for web and end panels. Its historic end law derives from a rectangular zone across the gross thickness and is homogenized over the panel. Net thickness is used for the concrete and bar ratios. The archived assignment does not isolate the unconfined cover within the end panel. Future portal models need to represent or homogenize the two discrete cage groups on opposite sides of the plate without attributing their confinement to the entire end.

## Proposed portal geometry

Use the steel-link option from [the wall comparison](README_wall.md), with X and Y schedules distinct. Each closed Ø16 link at 45 pitch encloses four corner bars. Only concrete inside the individual hoop centrelines receives confinement, excluding longitudinal steel. Plain areas include outer cover, gaps between groups, the interior strip at the plate and web concrete. The plate and bars are counted once. The confined share of boundary concrete ranges from 26.48% to 34.55%.

[Mander, Priestley and Park](https://ascelibrary.org/doi/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29) link confinement to the actual transverse arrangement. The [project implementation](../../../components/sections/mander_confinement.py) uses the lower directional pressure, a 0.06 hoop strain assumption and the 0.6 assessment coefficient. Fe550 gives the following theoretical local values. The tables also provide a separate 415 MPa pressure sensitivity. The existing transverse steel design credit remains 415 MPa.

| X piers at S1 and S2 | Project conversion | Direct unconfined input |
|---|---:|---:|
| Plain peak, MPa | 40 | 50 |
| Theoretical confined peak, MPa | 123.810 | 143.190 |
| Strain at theoretical peak | 0.022952 | 0.020638 |
| Estimated hoop limit | 0.029513 | 0.026060 |
| Core stress at 0.002, MPa | 47.783 | 50.762 |
| Core stress at 0.0035, MPa | 67.264 | 73.320 |

The unusually dense hoops imply directional reinforcement ratios summing to about 16% at the base. The peak values are extrapolations. Both base peaks occur before the estimated hoop limit but beyond 0.020 if that separate cutoff applies, and well after the 0.006 plain-cover loss marker. The latter is a reporting threshold for plain concrete. Neither strain is an automatic confined ConcreteCM cutoff. The analysis does not credit the theoretical peak throughout the wall.

## Effect on the end comparison

Apply one common compressive strain of 0.002 across the end strip as a monotonic reference. Both plain and confined stresses are evaluated from the project Tsai equation with the [OpenSees ConcreteCM compression envelope](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/ConcreteCM.cpp#L3757-L3770) before its descending-line transition. Bar stress is 200,000 × 0.002 = 400 MPa. The plate is limited by the existing concurrent shear-reduced 335 MPa comparison. The total forces include the 5% adverse case and the portal gravity allowance. The same end demand and plate contribution enter both columns. Only the hoop-core concrete changes between them.

| Scope | 40 MPa plain | 40 MPa with confined cores | 50 MPa plain | 50 MPa with confined cores |
|---|---:|---:|---:|---:|
| Overall maximum | 0.85707 | 0.84661 | 0.80864 | 0.80771 |
| Storey 2 maximum | 0.76818 | 0.75539 | 0.71489 | 0.71385 |
| M2 S2 X12 between grids 10–14 | 0.66111 | 0.65305 | 0.62374 | 0.62303 |
| Frozen RC alone, overall | 1.47296 | 1.41910 | 1.24394 | 1.24005 |
| Frozen RC alone, storey 2 | 1.20108 | 1.15716 | 1.01434 | 1.01116 |

The composite maximum is M0 Loma Prieta XY at 8.4675 s on S1. The S2 maximum is L5R40 M5 Kocaeli XY at 4.24 s on the 6 m Y18 pier. A different strain, pressure or material law can change both the magnitude and sign of the difference. For example, at the reduced 415 MPa pressure input the base core reaches 49.443 MPa at 0.002 under the direct 50 assumption, below the plain reference at that strain.

The design end comparison stays **0.98123**. This common-strain calculation uses a different concrete and steel reference, so the gap to 0.98123 cannot be assigned to confinement. Only the change within each matched pair isolates that effect. The frozen RC demand still exceeds the end comparison. The shear transfer required by the portal calculation remains open. [FSAM](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) also accounts for biaxial effects and damage. Neither this monotonic check nor the [ConcreteCM inputs](https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html) establish cyclic capacity, panel compatibility or actual redistribution.

## Replay

`python -B docs/validation/20261230_REVIEW56/confined_wall56.py ../outputs/Study56/Review --verify` reads the nine signed histories and checks every cell of ConfinedWall56 (12 comparisons), ConfinedWallCards56 (300 geometry and material rows) and ConfinedWallSaved56 (nine prior assignments). The report uses compression magnitudes. The OpenSees concrete inputs use negative compression. The script imports no solver commands and refuses to replace existing files.
