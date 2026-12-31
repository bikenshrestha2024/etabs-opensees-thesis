# Review 61 · Uniform M45 in all seven layouts

[Word comparison](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61/Trial3_Review61.docx) · [Excel workbook](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61/Trial3_Review61.xlsx) · [Assignment audit](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61/UniformGrade61.csv) · [Member maxima](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61/MemberChecks61.csv) · [Beam diagrams](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_61/BeamSupports61.html)

## Decision

Keep a single M45 concrete grade on all 25 storeys in M0 through M6. M50 is the maximum permitted **cube** grade. No higher grade is assigned at any floor. The records support this input decision. Acceptance of all members remains open.

Each building has 3,300 beam segments representing 750 beams, 450 columns, 225 wall piers, 100 coupling beams and 7,000 slab shells. The seven verified reinforcement packs and the wall and floor shells agree on M45. The coupling hinge geometry uses 45 MPa. It has a force–deformation law. It does not have concrete fibres at every section. The slab assignment is a grade check only.

[NBC 105:2025, Annex A §1.2, printed p. 55](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=78) defines the design strength symbol by the cube test. IS 456:2000 §6.1 Table 2 and Note 1 use the 150 mm cube at 28 days. The project assumes a conversion factor of 0.80 in [concrete_grade.py](../../../components/sections/concrete_grade.py) and [DesignedModel](../../../components/nonlinear_time_history/designed_reinforcement.py). This factor was neither measured for the project nor imposed by OpenSees. The [Concrete01](https://openseespydoc.readthedocs.io/en/latest/src/Concrete01.html) and [ConcreteCM](https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html) material inputs receive the assigned compressive peaks.

| Quantity | Assigned M45 | M50 limit, calculation only |
| --- | ---: | ---: |
| Characteristic cube strength, MPa | 45 | 50 |
| Frame cover and wall web peak, MPa | 36 | 40 |
| Beam core, MPa | 38.913–58.222 | 42.921–62.643 |
| Column core, MPa | 56.410–62.638 | 60.770–67.226 |
| Wall boundary, MPa | 51.368–62.131 | 55.580–66.699 |

The peak ranges assume the original four-leg schedule on storey 13 and the installed restraints. See [Mander, Priestley and Park (1988), pp. 1807–1808](https://web.itu.edu.tr/darilmazk/file/Mander_Priestley_Park_StressStrainModelforConfinedConcrete.pdf#page=4) and [Review 60](../20261231_REVIEW60/MethodsConfinement60.md). Each calculated crushing strain exceeds its paired peak strain. The wall comparison checks the derived strain limit separately from the ConcreteCM law. Higher core strengths do not change the cube grade or automatically increase a design shear limit. An unconfined model input of 45 MPa would correspond to 56.25 MPa cube under this conversion, above the user limit. M50 and amended bar layouts are estimates only. No earthquake run used them here.

## What changed

The **Installed cores** table now includes a direct audit of the XY material assignments in all seven run folders, including the two still in progress. Per layout, every one of 3,300 beam segments and 450 column sections uses a Concrete04 confined core and a Concrete01 cover. Of 3,200 wall-pier shells, 1,150 use the restrained boundary assignment and 2,050 use the web material. The remaining 200 wall shells belong to the coupling-beam regions. The audit checks both edge tags against each shell's boundary assignment and verifies the live model record against its separate assembly copy. This check does not require, or imply, a finished response.

- The Trial 3 controller exited before M0 reporting. Review 60 restored its output from the completed record. A subsequent change in the plate check declaration caused the Studio reader to reject all five original reports. The reader now verifies the declared unit and basis for each version and rejects mixed or duplicate checks. Original reports use 0.9 Fy for interaction. The later expected-strength comparison uses 1.1 Fy. Plate shear is separate. A change in denominator cannot demonstrate lower demand.
- The five short XY windows cover M0 and M4 Loma Prieta, M2 Kocaeli, and M5 and M6 Gorkha. All 13,868 saved states are from those five intervals. M1 and M3 were still in progress at the review cutoff. Their response fields remain empty. The saved controller queue can lag independent completion receipts.
- The two Studios share an indexed, checksum-checked list of reports for matching Trial 3 model and configuration identities. In Live trials, use the sizes window for Review 61, grades, member maxima and the hoop diagrams. The seven OpenSeesPy models, seven Tcl projects and seven Revit IFC exchanges match their linked geometry receipts. Nonlinear materials belong to the analysis pack. No native Revit edits were made.
- All 2,228 assignment keys agree between the two schedules. Only 84 zones on 28 storey-13 receiver beams changed, from four to six Ø16 legs at 100 mm. This change has no recorded nonlinear response. M6 cap-truss beam 608 has linear hoop use 0.999933327 at storey 25. The previous display rounded it to 1.000.
- The separate 770 support flags affect 416 narrower beams. Forty section sketches show proposed support positions. Four middle zones on storey 18, beams 316, 326, 544 and 549, would also require relocation of two Ø25 bars. The illustrations assume paired vertical legs. Hook fit, anchorage, longitudinal continuity and revised strengths are unverified. No bars were changed. See [NBC 105:2025 Annex A §4.1.3](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=83).

## Outstanding checks

The 147,716 original rows consist of 140,577 screen rows with none over unity and 7,139 reference rows with 1,346 above unity. These are repeated physical locations and different comparison rules. They do not count failed members. Three equal beam-core rows on M4 and M6 were retained because the segment counts agree with the map. Full precision identifies 36 over-unity reference groups. Original Studio summaries include values rounded to 1.000.

- Of 4,500 column ends, 21 exceeded the sampled design interaction. The largest confined comparison was 0.94213 in M0. Column 193/J reached its design ratio of 1.35663 at 9.835 s. The confined peak time is unavailable. The separate axial reference reached 1.570588 in M5.
- M2 plate interaction reached 1.49658 under the earlier 0.9 Fy check. The 1.1 Fy comparison reached 1.072198. Keep both visible alongside yielding and strain. For the 600 mm wall, total shear less the simultaneous plate contribution includes RC and jamb links. At 4.525 s in M2 one cut gave a residual ratio of 0.70984, including 0.26927 from RC. The five-window RC-only peak on the net-area reference was 0.73163. The signed extrema do not reconstruct all sampled residual times.
- Coupling shear reached 1.000022 of the hinge yield reference, while the rotation screen peaked at 0.221466. Brace compression reached 1.087839 of the buckling reference and tension reached 1.021811 of yield. Post-buckling shortening measures deformation beyond onset. No new resistance was assigned to remove these flags. Dynamic joint demand and restraint assumptions remain open. The damper force and stroke screen maxima were 0.876648 and 0.327524 with the same Cd 5,200 and α 0.4 at both installed levels.

## Reproduce without a solver

From the project root run `python -B docs/validation/20261231_REVIEW61/verify61.py`. Use `verify_frozen57.py` here for the original register after the schedule and GUI changes. It requires the original local Git objects. Reviews 58, 59 and 60 have their own unchanged offline checks.

Run `audit61.py` with the local OutriggerBeams/T3 directory and a fresh output directory. The other generators use the published compact tables. See the [source guides](../../source/docs/validation/20261231_REVIEW61). These tools do not release queues, launch solvers, alter inputs or change the original publications.
