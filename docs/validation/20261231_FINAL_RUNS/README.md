# Short nonlinear runs with the final sizes, M0 to M6

The [Form 46 acceptance review](../20270102_FORM46/README.md) includes the M3 and M5 Hector Mine YX part 1 publications. The 34 detailed pages and seven original intervals have separate provenance. Counts in the dated notes below refer to those earlier editions.

## Hector Mine YX on 2 January 2027

M2 part 1 and M0 part 2 add 46 project checks and 6,288 accepted states. Both used the latest bars. Neither crossed the frame cover cutoff. All 46 project checks stayed below unity. **M2 still needs review at the S4 X pier and S6 coupling beam.** These are separate windows of the record. Comparing them cannot establish the effect of a damper.

| Window in the 45.29 s record | States | Bisections | Highest project D/C | Net RC peak | Plate N-M-V | Transfer / Vn |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| M2, 5.43–15.43 s | 4,284 | 283 | FVD force 0.82374 | 1.38589 | 0.85452 | 1.14728 |
| M0, 27.87–32.87 s | 2,004 | 3 | Beam shear and torsion 0.54848 | 0.66847 | 0.43674 | 0.87421 |

The M2 pier X12_Z12-14.5_X16-18 carried 5,026.23 kN in concrete at 2.675 s of the interval. The net RC comparison exceeded unity at ten X and three Y piers. The separate RC and jamb link screen peaked at 0.69711. The S6 beam 469 transfer comparison peaked at 2.800 s. In all, 77 M2 coupling beams exceeded this comparison. The M2 hinge rotation screen reached 0.21928. M0 part 2 had no pier or beam over these three independent comparisons. Both runs retained the 1e-7 tolerance with zero relaxed steps.

## Follow-up of the 210 references above unity

The 32 published Chi-Chi, Northridge and Hector Mine intervals supplied 74,925 accepted states including the initial state of each interval. **All 210 references above one have a linked project check below one in the same run.** The [location review](Evidence/Reviewed.csv) follows the reported run, part, bars, storey and object. A further diagnostic exceeds one on 115 rows, comprising 70 wall, 14 plate and 31 coupling comparisons. The other 95 have no additional flag in these comparisons. Several definitions can refer to a single pier. These are counts of comparisons, and design acceptance still requires separate evidence.

### Earlier review of M0 and M1, Hector Mine YX part 1

M0 and M1 contributed 4,324 and 4,332 accepted states, respectively. The 12 new comparisons above unity have links to the installed members or storey group. Three have a further diagnostic above unity. The full location scan found the following independent peaks.

| Layout | Net RC at S4 X12_Z12-14.5_X16-18 | Net RC at S6 Y12_Z20-24_X6-12 | Highest plate interaction | S6 coupling beam 469 transfer / Vn |
| --- | ---: | ---: | ---: | ---: |
| M0 | 1.39395 | 1.02425 | 0.86374 | 1.15785 |
| M1 | 1.32281 | 1.09062 | 0.85623 | 1.14519 |

M0 recorded 5,055.47 kN at 2.6800 s and M1 recorded 4,797.47 kN at 2.6725 s on that X pier against a net RC reference of 3,626.72 kN. Each case has 13 piers above this reference. The project RC and jamb link screens peak at 0.72303 and 0.68737 elsewhere. Times are local to the interval. No new capacity or change to the load distribution is assumed.

In the combined workbook, **Interval review** gives the separate X and Y peaks and **Repeated locations** groups the 95 net RC, two plate and 88 coupling locations with at least one excess. Two X piers exceed the net RC reference in 26 of 32 intervals. At 50 coupling locations the sampled transfer sensitivity exceeds one in 31 of 32 intervals. Each ID counts once per interval per comparison. The 12 earlier and 20 latest intervals cover different motions.

**Scope of counts.** The [member report](../20261231_MEMBER_DETAILS/README.md) also reviews seven original windows. Its 222 supplementary ratios above one and 38 near unity use rounded interval summaries across 39 windows. The 210 here use unrounded comparisons on 32 matching pages. The M2 coupling shear of 1.0000215 is one example that rounds to unity. Never add these totals. The three M1 beam cover crossings remain open independently of the governing core checks.

### Which concrete strength enters the calculation

The [column replay](Evidence/Columns.csv) covers 450 columns in each of 39 saved intervals. Across 95,039 states including initial states, [the replay](column_replay.py) verifies the installed bar area, core law, cover law and native force envelope. It also verifies the forces at every shared sample time. The governing axial column is unchanged between the sampled and finer records for each of the 39 intervals.

The Trial 3 model uses uniform M45. The 45 MPa cube value becomes 36 MPa plain cylinder strength in this model. The [section builder](../../../components/nonlinear_time_history/designed_reinforcement.py) assigns a [Concrete01](https://openseespydoc.readthedocs.io/en/latest/src/Concrete01.html) cover and uses [Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html) for the confined frame core. The installed hoops determine the peak and the limiting strain. The [strength table](Strengths.csv) shows the separate wall ends. The web and cover retain unconfined properties.

For columns, [axial_limit](../20261230_CONFINED_STRENGTH/confined_columns.py) evaluates 0.80 P0. In N and mm², P0 = 0.85 × 36 × (Ag − As) + 550 × As. The [biaxial comparison](column_runs.py) uses concurrent sampled N, My and Mz on a section with a confined core. The core strain check uses its own confinement-dependent limit. Substituting the core peak throughout the gross section would also strengthen the cover incorrectly.

M5 Northridge YX illustrates the different locations and sampling. S1 column 1010 carries 49,644.32 kN at 4.8525 s against 30,420 kN on 0.40 fck Ag (1.63196) and 69,421.52 kN on 0.80 P0 (0.71511). S2 column 1009 governs the published axial ratio at 48,810.78 / 61,672.70 kN (0.79145) at 4.8600 s. Its finer axial recorder peaks at 48,819.27 kN at 4.8550 s (0.79159). Times start at the interval. The monitored model and original ratios are unchanged.

| Independent project peak | 32 matched pages | All 39 saved intervals |
| --- | ---: | ---: |
| Confined column core strain | 0.18216 | 0.18216 |
| Axial load with biaxial bending | 0.70154 | 0.73491 |
| Sampled axial limit | 0.79145 | 0.79145 |
| Pier shear against plate capacity | 0.85349 | 0.85349 |
| Residual wall shear including jambs | 0.72303 | 0.75871 |
| Plate strain | 0.39573 | 0.40705 |
| Brace shortening | 0.38968 | 0.38968 |
| Coupling hinge rotation | 0.40648 | 0.40648 |

### Follow-up at the reported location

| Original comparison | Flags | Related check at the reported location | Peak related ratio | Further finding |
| --- | ---: | --- | ---: | --- |
| Gross RC shear | 32 | Total shear on plate capacity | 0.85349 | 24 of the same piers exceed the net RC reference |
| Individual pier without plate | 31 | Total shear on plate capacity | 0.85349 | 24 of the same piers exceed the net RC reference |
| Storey without plates | 32 | Concurrent axis shear on plate capacity | 0.69344 | 22 groups contain a pier above the net RC reference |
| Column axial | 32 | Compression / 0.80 P0 | 0.71511 | Separate factored design check still required |
| Plate interaction | 14 | Independent vertical strain envelope | 0.36764 | All 14 have concurrent N-M-V above one |
| Brace compression | 21 | Shortening beyond buckling / allowance | 0.18166 | Check gussets, restraint and receivers |
| Brace tension | 17 | Extension beyond yield / allowance | 0.19427 | Check connections and cyclic fracture |
| Coupling shear | 31 | Hinge rotation / plateau | 0.40648 | All 31 have sampled transfer sensitivity above one |

**Walls and plates.** [Pier envelopes](Evidence/Piers.csv) cover 225 piers per interval. All 375 signed cuts balance total shear against plate, RC and link contributions at each accepted step. The net RC check uses the RC channel alone on 0.8 times the length times the net concrete thickness against 0.62√fck. It exceeds one in 740 of 7,200 pier-intervals across 95 pier IDs. The largest is 1.60899 at M0 Northridge XY S7 X6_Z24-26.5_X16-18. The governing residual check includes the jamb links and uses a different area and expected strength. Neither a plate capacity nor a confined core strength establishes the transfer across that interface.

Concurrent plate interaction exceeds one in 22 pier-intervals. X12_Z0-2.5_X16-18 accounts for 14 and X6_Z0-2.5_X6-8 for eight. M5 Northridge XY gives the largest ratio of 1.21644 at 4.7600 s. M5 Northridge YX gives the largest fixed-force thickness bound of 62.22 mm at 4.7525 s. Both times start at the interval. At those two S1 piers only, **65 mm** would cover all recorded thickness bounds with a maximum recalculated net RC ratio of 0.98788 at the affected piers. This assumes unchanged forces and a 600 mm wall. Recheck plate continuity and transition, restraint, anchorage, net concrete, weight and redistribution before adoption. No modified section was analysed.

**Columns and braces.** M5 Northridge YX column 1010 carries 49,644.32 kN against a project axial cap of 69,421.52 kN. Changing only the 0.40 fck Ag denominator to M50 and 1,400 mm square still leaves 15 of 32 saved peak comparisons above one. Use factored demands to evaluate that limit. Keep the saved frame core and wall end confinement separate from cube strength and cover concrete. Brace force excursions beyond buckling or yield must be read with the same member’s deformation history and the connection checks.

**Coupling beams.** The [hinge implementation](../../../components/sections/coupling_beam_hinge.py) uses a 0.01% rise on its TESTED plateau. The original peak of 1.0000402 lies inside this numerical range. The [sampled transfer table](Evidence/Coupling.csv) uses the [Review 58](../20261231_REVIEW58/cuts58.py) sensitivity (|V| + 2|M|/L + |N| tan θ) / Vn at each common time before taking the maximum. It exceeds one in 2,308 of 3,200 beam-intervals across 88 IDs. The largest is 1.31178 for M3 Chi-Chi YX beam 469 at S6 and 3.04 s. The diagnostic against 0.87 Vn exceeds one in 2,518 rows. With Ø40 at unchanged count and angle, 39 rows would still exceed that latter comparison. The [project fit estimate](../20261230_CONFINED_STRENGTH/common_wall_bars.py) for 14Ø32 at S6 gives a 1,860 mm projected end including cover. Ø40 increases this to 2,313 mm, beyond the 2,000 mm pier. The Fe550 length estimate uses an extrapolation. Confirm independent shear resistance, diagonal development and transfer into the plated wall.

The [PEER tall building guidelines, Chapter 6 and Appendix E](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) provide context for distinguishing force and deformation checks. The extra comparisons here remain project diagnostics. Missing proof and incomplete records prevent design clearance.

**Reproduction.** Run `python -B docs/validation/20261231_FINAL_RUNS/saved_evidence.py <queue-folder> <new-output-folder>` against the completed local records. To add new intervals only, pass `--prior docs/validation/20261231_FINAL_RUNS/Evidence` and use a fresh target. Compare the [manifest](Evidence/Manifest.json) and CSVs before replacing the snapshot. The tool does not dispatch analyses. It checks hashes and interval identity, replays signed actions in chunks and verifies the original ratios. Later pages without matching saved evidence show **No match** in Studio. See [the calculation guide](../../source/docs/validation/20261231_FINAL_RUNS/saved_evidence.py.md).

## Review of 39 saved intervals on 2 January 2027

The [942 governing checks](QuickResults/Sizes/Checks.csv) were within the project limits. Beams, columns, joints, walls, plates, coupling beams and drift had evidence for 39 of 39 intervals. Braces were present in 26 and dampers in 16. The highest ratio was 0.87665 for the M2 Kocaeli XY damper force, using the assumed rating. The [damper groups](QuickResults/Sizes/Dampers.csv) use separate force and travel limits. Device qualification remains open.

**Overall acceptance remains open.** The [32 individual run pages](QuickResults/Runs/) contain 383 supplementary comparisons. Of these, 81 of 144 exceeded unity on the earlier reinforcement and 129 of 239 on the latest reinforcement. The other seven intervals have a [separate review](../20261231_REVIEW63/README.md). Their 170 governing checks already count toward 942. The earthquake selections differ between schedules, so counts alone cannot measure the effect of reinforcement.

| Supplementary comparison | Peak ratio | Layout and motion | Storey | Review needed |
| --- | ---: | --- | ---: | --- |
| Wall shear against the RC reference | 2.28694 | M5 Chi-Chi XY | 2 | Trace shear across plate, concrete and jambs and verify transfer and anchorage |
| Column axial reference | 1.63196 | M5 Northridge YX | 1 | Check column 1010 with simultaneous bending, confinement and restraint |
| Plate interaction | 1.21644 | M5 Northridge XY | 1 | Compare with recorded strains and verify the assumed composite connection |
| Brace compression and tension | 1.10608 and 1.02324 | M1 Northridge XY | 13 | Review brace 1238, its connections and force transfer to the receiver |
| Coupling shear | 1.00004 | M5 Chi-Chi XY | 7 | Retain the excess for member 468 and verify diagonal force transfer |

The peaks can occur at different times. The combined workbook lists the governing location for each schedule on **Review by bars**. No limit, force, size or material assignment changed in this review. Each layout has two Studio review files and a Revit IFC geometry export. Check the analysis files for confined frame cores and wall ends. The cover and wall webs use the unconfined model. The review files do not reproduce every nonlinear material or bar assignment.

[Northridge review through M3 XY](Northridge_M3_review.md) records the 32-interval snapshot, including reinforcement differences and comparisons above unity.

User requests of 31 December 2026 and 1 January 2027: run the nonlinear time history of all seven layouts with the final sizes, start with the earthquakes that have no finished run yet, finish YX and XY of one earthquake together, and use the newest bars in every new run. The intervals are the ones [already chosen for every record](../../source/components/nonlinear_time_history/peak_window.py.md).

These are short sizing trials. They are no full records under NBC 105:2025 main code §9.3, pp. 45–48, and no design approval. One direction at a time is the project check. NBC 105:2025 main code §9.3.2.3(c), p. 47, asks for the pair of components together.

### Which check decides beside each comparison

The project uses these supplementary ratios to identify design stress, concrete-only demand, first yield or initial buckling. Its linked nonlinear checks are separate. These columns give independent peaks over the 32 pages. The peak objects and times can differ.

| Comparison | Highest | What its limit is | Check that decides | Its highest D/C |
| --- | ---: | --- | --- | ---: |
| Wall shear | 2.29 | 0.62 √fck of a concrete wall without a plate, NBC 105:2025 Annex A §5.2, p. 77 | Shear of a pier on its steel plate alone, ACI 318-25 §A.11.3.2.1, p. 630 | 0.85 |
| Column compression | 1.63 | 0.40 fck Ag for factored design forces, IS 13920:2016 §7.1, p. 7 | 0.80 P0 using 36 MPa and installed steel, ACI 318-25 §22.4.2, p. 440. Confined core strain checked separately. | 0.79 |
| Plate forces together | 1.22 | First yield of the plate at 1.1 Fy, ANSI/AISC 341-22 Table A3.2, p. 9.1-6 | Strain of the plate, ACI 318-25 §A.11.3.2.1(c), p. 630 | 0.40 |
| Brace compression | 1.11 | Buckling force, ANSI/AISC 360-22 §E3, pp. 16.1-40–41 | Shortening after buckling, ANSI/AISC 342-22 Table C3.4, p. 38 | 0.39 |
| Brace tension | 1.02 | Yield force, ANSI/AISC 360-22 §D2(a), p. 16.1-32 | Extension after yield, ANSI/AISC 342-22 Table C3.4, p. 39 | 0.19 |
| Coupling beam shear | 1.00004 | Force at which the diagonals yield, NBC 105:2025 Annex A §5.5(2), p. 79 | Rotation, Naish et al. 2013, Table 5, p. 1074 | 0.41 |

The column limit of IS 13920 holds where it applies. Read from the saved design runs of all seven layouts, the largest compression is 0.56 of 0.40 fck Ag in gravity, 0.91 in ESM and 0.81 in MRSM, all in M1 except gravity in M0 and M2.

The load path still has to be designed: the connections and the beams beside a brace for its full force (8,571 kN in tension and 8,321 kN in compression in M1 Northridge XY), and the studs and the anchorage of the plate. The form and the combined Excel and Word reports show the deciding check beside every comparison.

### Codex's member table of 2 January and two corrected comparisons

All nine project values of that table (beam 0.77100, column 0.79145, wall 0.85349, plate 0.40705, coupling beam 0.40648, brace 0.38968, damper 0.87665, damper stroke 0.36853 and drift 0.45102) are the same in [Checks.csv](QuickResults/Sizes/Checks.csv). Four of its further values are above 1. [real_sections.py](real_sections.py) repeats two of them for every run with the saved forces of the same moment and writes [Sections.csv](QuickResults/Sizes/Sections.csv) after every run. Until the evening of 2 January the plate had a wrong stiffness there, a mix of kN/m² and MPa that Codex found. All rows are corrected, and the other checks were repeated in base units without a second error ([unit check](../20270102_UNIT_CHECK/README.md)).

| Value above 1 | What it compares | Checked again | What decides |
| --- | --- | --- | --- |
| Plate 1.22 | The plate alone with its own part of the forces | Whole wall section with concrete, confined ends, bars and plate: **0.98** with the plate at its expected 379.5 MPa and **1.06** at the 345 MPa of the model, above 1 in 5 of 49 runs. The steel of one end pier yields at the foot of storey 1 in Northridge. | Plate strain 0.41 |
| Coupling beam 1.31 | Shear, bending and axial force, with compression counted like tension | Compression does not load the diagonals. With tension alone **1.17**. Shear by itself reaches 1.00, as planned for a beam that yields. | Rotation 0.41 |
| Wall shear 1.70 | 0.8 × 0.62 √fck of NBC 105:2025 Annex A §5.2, p. 77, a design limit, on the concrete without the plate | 0.76 with the real strength (Codex) | Shear of the pier 0.85 |
| Beam cover 1.07 | Crushing of the 25 mm outside the stirrups at 0.006, one place in M1 | The concrete inside the stirrups of the same beam is at 0.44 (Codex) | Shear and twist of the beams 0.77 |

The tension in the coupling beams stays open. The hinge of the model has no axial force in its strength, so up to 1,764 kN of tension would lower the shear of a yielding beam by about 16 % at that moment. The largest tension of all runs is 2,116 kN. The straight bars (8 Ø20 and 18 Ø12, 4,549 mm², 2,502 kN at 550 MPa) could carry it, but they end 150 mm inside the wall and get no credit. Your supervisor should confirm whether they are anchored or the slab bars take this tension. The calculation of Codex in [study55.py](../20270102_FORM46/study55.py) keeps its own definition, and its value stands beside the new one.

## Order

126 runs, 802 s of shaking. YX runs first and XY follows, each with M0 to M6. Then the next earthquake starts, so both directions of an earthquake are complete early.

| Place | Earthquake | Intervals in YX | Intervals in XY |
| --- | --- | --- | --- |
| 1 | Chi-Chi | 1 | 1 |
| 2 | Northridge | 1 | 1 |
| 3 | Hector Mine | 2 | 2 |
| 4 | Kobe | 1 | 2 |
| 5 | Landers | 1 | 1 |
| 6 | Gorkha | 1 | 1 |
| 7 | Loma Prieta | 1 | 1 |
| 8 | Kocaeli | 1 | 1 |

## Bars

The sizes are the same in all runs. The bars changed once, on 1 January 2027 at 00:31.

| Runs | Beam bars | Column bars |
| --- | --- | --- |
| Original XY intervals of 31 December, M0 and M4 Loma Prieta, M2 Kocaeli, M1, M3, M5 and M6 Gorkha | [Earlier bars with four hoop legs at S13](../20261231_REVIEW63/README.md) | Earlier positions |
| Chi-Chi YX in M0 to M6, Northridge YX in M0 to M4 | [Tables of 30 December](../20261230_FINAL_SIZES/Tables/) | Places of 30 December |
| All others | [Continuous bars](../20261231_BEAM_BARS/README.md), a stirrup leg for every bar | Same bars, one bar or one pair in every stirrup corner |

The new bars passed gravity, ESM and MRSM in all seven layouts before the first run with them. `nonlinear_setup.py --second` compared every bar of the seven models with the table. A finished run always keeps the set that its identity file names, and the [results page](QuickResults/Sizes/README.md) shows it for every run.

The first five earthquakes had no finished run on these sizes. Seven XY runs finished on 31 December 2026 and are not repeated: Loma Prieta in M0 and M4, Kocaeli in M2, Gorkha in M1, M3, M5 and M6. They have four hoop legs instead of six in the storey 13 beams above the braces, and the earlier rotation limits of the coupling beams (0.0425 instead of 0.0387 rad in storeys 18 to 24). Their results are in the [review of the finished runs](../20261231_NONLINEAR_STRENGTH/README.md).

### Repeat of two runs, 1 January 2027

M0 and M1 Chi-Chi XY were the first runs with the new bars. Both ended at 0.245 s of 4 s, at 01:26 and 01:35, and the queue then held all new runs. No member failed, and the solver had no difficult step. OpenSees has [room for 509 result files](../../source/components/nonlinear_time_history/full_recorders.py.md), and the new bars need about 560. The first save then missed a file.

`nonlinear_run.py` now takes the corrected recorder module from `Recorders` beside the runs (`own_recorders`), and its hash is in the identity file of each run. The locked solver code did not change. Both runs start again from the beginning, and the two ended folders are kept in `Ended_Early`. The finished runs need 478 to 485 files, so none of them lost a value.

## What the model holds

`verify_members.py` reads the files that the solver uses and stops at the first difference. It passed for all seven layouts before the first run.

| Member | In every layout | Model |
| --- | --- | --- |
| Beams | 3,300 elements | Fibre sections with confined core and unconfined cover, bars with yield and hardening |
| Columns | 450 elements | The same, 1,300 mm square |
| Shear walls | 3,200 shells | Nonlinear layered shells, all 225 piers with hooped ends, steel plate in every shell |
| Coupling beams | 100 beam elements | Hinges at their strength with tested pinching |
| Slab | all floors | Elastic with cracked stiffness |

| Layout | Steel braces, with buckling | Dampers, Cd 5,200 and α 0.4 |
| --- | --- | --- |
| M0 | 0 | 0 |
| M1 | 20 | 0 |
| M2 | 0 | 20 |
| M3 | 56 | 0 |
| M4 | 36 | 20 |
| M5 | 112 | 0 |
| M6 | 72 | 40 |

Strength of the M45 concrete in the model. The cube strength of 45 MPa is a plain cylinder strength of 36 MPa. The hoops raise it. The values belong to the new bars. The first set has 38.9 to 59.3 MPa in the beams and the same values in columns and walls. [Mander et al. 1988](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804))

| Section | Confined strength (MPa) | Strain at hoop fracture |
| --- | --- | --- |
| Beams 650 × 1,050 | 39.6 to 51.3 | 0.0061 to 0.0100 |
| Beams 650 × 950 | 40.1 to 49.1 | 0.0065 to 0.0100 |
| Beams 950 × 1,150 | 50.3 to 63.4 | 0.0090 to 0.0118 |
| Columns 1,300 square | 56.4 to 62.6 | 0.0093 to 0.0103 |
| Wall ends, 600 mm | 51.4 to 62.1 | 0.0097 to 0.0125 |

Tables: [Members.csv](Members.csv), [Strengths.csv](Strengths.csv), [Settings.csv](Settings.csv). Gravity, ESM and MRSM of the same bars passed in every layout before the run folder was made. `nonlinear_setup.py --final` stops otherwise.

## Which strength decides

- Bending and axial force: strain of the confined concrete against the strain at hoop fracture.
- Shear of beams and columns: the hoops at their real yield strength, ACI 318-25 §A.11.3.2, p. 630. The codes give no higher shear strength for confined concrete. The design strength of IS 456:2000 §40 stays in the tables as a named reference.
- Shear of walls: ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. The plate alone or the concrete alone, never added.
- Coupling beams: rotation of the hinge, [Naish et al. 2013](https://doi.org/10.14359/51686161), Table 5, p. 1074. Braces: shortening after buckling and extension after yield, ANSI/AISC 342-22 Table C3.4, pp. 38–39. Dampers: force and stroke with the design margins.
- Beam-column joints: the shear in the middle of each joint at every saved moment, from the end forces of its beams and the column below, against the joint concrete and its hoops, NBC 105:2025 Annex A §4.4.1, pp. 70–72 ([guide](../../source/components/nonlinear_time_history/joint_shear.py.md)).
- Columns use axial load and bending together against the confined section at each sampled force state. `column_runs.py` reads both sets of bars. The standalone axial cap uses plain cylinder strength.
- Drift: 2.5 % at ULS, NBC 105:2025 main code §5.5.3, p. 37.

## Drift, displacement, base shear, D/C ratios and sizes

The [results page](QuickResults/Sizes/README.md) has the top displacement, the largest drift, the base shear and the highest D/C ratio of every finished run, the same values of ESM and MRSM, and one line for each member size with the decision. The third tab of the form shows them ([guide](../../source/components/ui/size_results.py.md)). Excel and Word are in [EARTHQUAKE_SETS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/).

The [comparison of M0 to M6](QuickResults/Sizes/Layout_Comparison.md) says what the outrigger, the belt, the cap and the dampers change, and which layout is proposed. `layout_report.py` writes it after every run, with its own Excel and Word ([guide](../../source/components/nonlinear_time_history/layout_effects.py.md)).

The publisher adds every finished run by itself. `check_runs.py` compares the members of a run with their limits. Its list has every check that decides in the report of a run. Since 1 January 2027 that includes six wall checks that stood only in the run reports: shear of all walls of one direction, shear of a whole wall, strain of the diagonal concrete and of the horizontal bars, shear angle, and the least horizontal steel. Then `size_report.py` adds the response and writes tables, pictures, Excel and Word. Both only read the run folders. A size stays as long as no check is over 1.00. If one goes over, its bars change first, then its size, in all seven layouts.

## Start, pause, results

- [46 MAIN NLTHA RUN](../../programs/MAIN_NLTHA_RUN.md) opens the form. Its first tab is the [run queue](../../source/components/ui/run_queue.py.md): all earthquakes in YX and XY, the order, start, pause and resume for one run or all, and the data of each run. No black window opens.
- `Start_Queue.cmd` in the run folder `OutriggerBeams/T3/Nonlinear_M0_M6` goes on after a restart of the PC. Finished runs are never repeated. A run that was lost by a restart is listed as stopped, and it is not started again by itself. **Start next** in the form starts it again and keeps the old folder.
- Every finished run goes to [QuickResults](QuickResults) with page, tables and figures, and its ZIP, Excel and Word files go to the GitHub release. After each finished set the page of the earthquake shows M0 to M6 side by side.
- The [Chi-Chi review](Chi_Chi_review.md) separates the two reinforcement editions. Reference coverage appears in the combined workbook and report. The publisher uses the authenticated GitHub account and its [ID-based no-reply address](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference). Commits by another editor can precede a result without changing its author.

```
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs> --final <checked design>
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs> --final
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs> --final --watch
python -B docs/validation/20261231_FINAL_RUNS/verify_members.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs> --linear <results of check_trials.py>
python -B docs/validation/20261231_FINAL_RUNS/linear_methods.py <outputs>      # gravity, ESM and MRSM apart, for Methods.csv
```

## Member review of every finished run

The publisher writes the full member report of a run (Excel, Word, table and figures) to the local folder `Reports/<job>` before the run goes to GitHub. The form opens it from the tab **Member review**, which lists every finished run with PASS or FAIL, and under **Progress and individual sizes**. Until 31 December 2026 the queue wrote no such report and the list knew only the seven runs made before it, so a finished run showed "No indexed member review for this trial yet". See the [reader](../../source/components/ui/trial_t3_reports.py.md).

## After every finished run

Trial 3 exports the indexed event and combined Excel and Word reports for partial
directions as each page is published. The combined export uses the staged pages
so the newest matching references are included. The run count and reference
coverage are separate. The seven original windows stay in the governing table
and their supplementary evidence stays in Review 63.

Compare layouts with matching direction, part and reinforcement using the
**Bars** filter. In Northridge YX, M0–M4 used earlier bars and M5–M6 used
the new bars. Northridge XY uses the new bars in every published layout.

The combined [reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/)
separate damper force and travel by layout and installed beam bars. M6 can
have its largest force at storey 25 and its largest travel at storey 13.
Each location includes the record direction and the device axis. The
[saved-run checks](../../source/components/sections/damper_sizing.py.md)
reject duplicate device rows and incomplete counts. The trial ratings still
require device qualification.

### 2 January 2027, through Northridge XY M4

All 800 governing checks were within their project limits in 33 of 133
short intervals. The 170 checks from [Review 63](../20261231_REVIEW63/)
are counted once. Of 314 supplementary comparisons on the other 26 run
pages, 174 exceeded unity. Overall member acceptance remains open.

[M4 Northridge XY](QuickResults/Runs/026_M4_Northridge_XY/Checks.csv)
used the new beam bars. Its 20 omitted host frames match the 20 installed
dampers. Each device has 2,463 states including the initial state. Force
and travel with margins reached 0.73457 and 0.33877 of the trial ratings
at storey 13 on the Y axis. Eight supplementary ratios exceeded unity,
including gross wall shear at 2.08123 and plate interaction at 1.10833.
Review load sharing and anchorage before accepting the wall and plate.

The publisher does these steps by itself, about three minutes after a run ends:

1. Member report of the run in Excel and Word, and all checks against their limits, also joints and columns bent in both directions.
2. New results page, table and decision about the sizes. The form reads them again without a restart.
3. Page, tables, figures and reports to GitHub, and the ZIP to the release.
4. The same files into the program folder that the form uses.

Runs from Kobe on use the [paired bars](../20270102_PAIR_BARS/README.md). M4 to M6 of Hector Mine XY part 2 use them too, while M0 to M3 of that interval keep the line bars they started with (user decision of 2 January 2027). The comparison of all seven layouts therefore leaves that interval out. Its six pairs with equal bars still count for the effect of each system. That page also gives the rule and the deciding check of the five comparisons above 1. `linear_methods.py` reads the paired bars since 2 January 2027.
