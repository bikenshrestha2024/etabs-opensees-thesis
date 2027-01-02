# Unit check and one definition per check

2 January 2027. [unit_check.py](unit_check.py) · [Units.csv](Units.csv) · [Test](../../../tests/test_unit_check.py)

## The error

`real_sections.wall_curve` multiplied the strain of the steel plate by `wall_steel_plates.E`, which is 2 × 10⁸ kN/m², as if it were MPa. The plate therefore reached its yield stress at once. Codex found it. Only this comparison after the runs was wrong. The analyses, the member checks, the sizes and the bars do not use it.

| Whole wall section, 49 runs | Highest | Runs above 1 |
| --- | ---: | ---: |
| Published on 2 January with the wrong stiffness, plate at 379.5 MPa | 0.981 | 0 |
| Corrected, plate at its expected strength 1.1 Fy = 379.5 MPa | 0.982 | 0 |
| Corrected, plate at 345 MPa as in the model | **1.057** | **5** |

The governing place is the 2 m end pier X12_Z0-2.5_X16-18 at the foot of storey 1 in M5 Northridge XY at 4.76 s, pulled up with 40,701 kN. The value above 1 means that the steel of this pier yields there. The strain of the plate decides, and it is at 0.41 of its limit. All rows of [Sections.csv](../20261231_FINAL_RUNS/QuickResults/Sizes/Sections.csv) are calculated again. The old values stay in `Original D/C` of the [replay of Codex](../20270102_FORM46/wall_replay58.py) and in commit `5c32b4824`.

## Search for the same error elsewhere

1. Every place in the active code with a stiffness in kN/m² was read, 14 in all. Each one feeds an OpenSees model in kN and m, a ratio of two stiffnesses in kN/m², or a comparison of model input. A test keeps `wall_steel_plates.E` out of the strength checks.
2. `unit_check.py` repeats 15 checks of the 49 finished runs from the recorder files in N, m and Pa. It calls no strength function of the project. All of them agree with [Checks.csv](../20261231_FINAL_RUNS/QuickResults/Sizes/Checks.csv) within 0.5 %. The small differences come from rounded limits and from peaks between two saved samples.
3. By hand: 1 √f′c is 0.498 MPa for 36 MPa, the expected wall strength of PEER TBI 2017/06 Eq. 4-2 is 8.52 MPa, the cracking torque of a 650 × 1,050 mm beam is 273 kNm, and the plate alone gives 17.1 MPa on the wall area in storeys 1 to 5. The functions of the project give the same.
4. The bending strength of column 193 in both directions is 7,898 kNm by a hand sum over fibres and 8,221 kNm in the table, 4 % apart. The hand value uses a simple core strength of 58 MPa.

Not repeated here: joint shear, the core strains, the member strengths of gravity, ESM and MRSM. Their loads and storey forces are recalculated in the [calculation book of Codex](../20270102_NBC_BOOK/README.md).

| Check | Runs | This program over the published value |
| --- | ---: | --- |
| Axial force of columns, whole wall shear of a storey, wall concrete share, beam shear, drift, damper force, damper stroke | 20 to 49 | 1.0000 |
| Shear of columns | 49 | 0.998 to 1.000 |
| Shear of piers, shear of plates | 49 | 0.995 to 1.000 |
| Strains of walls (ACI 318-25 Appendix A limits) | 49 | 1.000 to 1.004 |
| Rotation of coupling beams | 42 | 0.9995 to 1.000 |
| Braces, shortening and extension | 14 to 26 | 1.001 |

## One definition per check

Claude and Codex read the same recorder files. Their numbers differed because they answered different questions or took another strength. From now on each question has one function and one table. Both agents, the forms, Excel and Word read that table.

| Question | One function | One table | Strength | What decides |
| --- | --- | --- | --- | --- |
| Does a whole pier reach its strength under axial force and bending? | `section58.wall_curve` | Sections.csv, `wall_section` | 345 MPa first, 379.5 MPa beside it | Plate strain |
| Does the plate alone carry its own part? | `wall_steel_plates.elastic_use` | Sections.csv, `beside` of `wall_section` | 379.5 MPa | Plate strain |
| Do the diagonals of a coupling beam carry shear, bending and tension? | `real_sections.beam_use` | Sections.csv, `coupling_signed` | 550 MPa | Rotation |
| The same with compression counted like tension | `saved_evidence._beam_envelopes` | Coupling.csv | 550 MPa | Upper bound only |
| Is the shear of a pier safe? | `record_demands` | Checks.csv, `wall_shear_pier` | Plate alone, 0.9 × 0.6 × 345 MPa | This check |
| Design stress on the concrete without the plate, NBC 105:2025 Annex A §5.2, pp. 76–77 | `study55` | Form 46, Net RC shear | 0.8 × 0.62 √fck | Design value, for information in NLTHA |

Form 46 and Form 47 took the wall value from a replay that had to be repeated by hand after every run. They still use it where it exists. For a newer run they now read Sections.csv, which the publisher writes as soon as a run ends. The 310.5 MPa case stays with the replay. A test demands that both sources give the same number, pier and time.

## References

ACI 318-25 §22.2.2, pp. 439–440. PEER TBI 2017/06, Eq. 4-2, p. 4-29. ASCE/SEI 7-22 §18.2.4.6, p. 207. NBC 105:2025 main code §5.5.3, p. 37, and §9.3.3, pp. 47–48.
