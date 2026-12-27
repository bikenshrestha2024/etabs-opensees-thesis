# Corrected receiver study for U800

The frame has 800 × 1,000 mm beams and 1,300 mm square columns. Coupling members remain 600 × 1,500 mm over the fixed 2,000 mm openings. The analysis retains M45, Fe550, a 36 mm central plate in wall piers and 564 mm of net concrete. Treat all results as research screens. No construction release, ETABS equivalence or nonlinear qualification follows from the calculations.

## Replay from repository root

Use the project interpreter with assertions enabled. Run after the local Build folder contains Weights.csv, 343 AppliedFactors.csv records and 1,575 PierSizing.csv rows and the corresponding numerical case files are present.

~~~powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
& $py -B ../outputs/Level800/Plate/recheck.py
~~~

Options are mutually exclusive. Use --grid for the fixed stud and diagonal layouts alone, --geometry to check model and loading identities as well, or --actions for the force envelopes before PierSizing.csv arrives. After --actions use --finish to check the pier and opening schedules and produce the complete Summary.csv and Evidence.csv. With both complete runs present, use --compare in either folder to check both evidence registers and write Comparison.csv beside that invocation. The percentage change is the 750 mm peak relative to 800 mm. Different cases may govern. Geometry and action-only checks do not create a full design summary.

All model identities come from the local weight register. The analyses of the earlier receiver elevation are excluded. The checking methods are derived from the Direct800 and Compare750 scripts. No older result files or pinned model hashes are used in execution. The commands read the four supplied Grid.csv, Mass.csv, NodeMass.csv and ShellMass.csv files unchanged and do not launch an earthquake.

## Verified geometry and load assignments

Identity.csv covers all seven layouts. It checks the exact receiver assignments against Ends/Mass.csv, model node elevations and Ends/Summary.csv. The side and head offsets are 2.910 and 2.455 m. The resulting receiver force centroids above the datum are 47.72276 m at M1–M2, 47.84345 m at M3–M4 and 70.64345 m at M5–M6. M0 has no receiver force. The 217,000 studs add 570.826343 kN after concrete displacement. The 2,550 assigned stud force rows and 1,100 shell references per layout match the corrected exports. Centroid agreement checks the supplied load mapping only.

SeatOptions.csv tests 200 opening edges under three alternative details. Each face uses the retained stud locations in the two adjoining panels where present. The exclusion box expands the inclined diagonal envelope by the 16 mm stud-head radius. A further 25 mm measures the working allowance. A counted intrusion is a projected conflict. Physical intersections require a coordinated three-dimensional detail.

| Each inclined group at levels 3–5 | Staggered seat margin | Square end margin | Head-box entries over 24 seats |
|---|---:|---:|---:|
| 10Ø36 at tan α = 0.5 | +1.99 mm | −157.22 mm | 0 |
| 16Ø32 at 22° | +155.81 mm | −45.73 mm | 120 |
| 8Ø40 at 27.5° | −196.06 mm | −327.20 mm | 0 |

All 120 projected overlaps of the 16Ø32 alternative occur at x = 10 or 14 m on the central pier. Ten affect each of those 12 seats. The Ø40 alternative enters the 25 mm work zone 48 times. Changing the stud layout requires updated mass and force paths. The 1,942 mm assumed seat uses individually staggered ends. Under [NBC 105:2025 Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102) the diagonal length uses 1.5 times tension development. The 40 diameter Fe550 estimate is an extrapolation from [Table 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) requiring approval. The maximum admissible ratio from seat and roof cover appears in max_Ld_db.

## Interpreting a completed demand assessment

* Sources.csv links all 49 applied combinations per layout to the models and wall-action hashes. Keep static gravity, stability, seismic participation and full D + L distinct. ESM is a comparison at this height. Pair absolute gravity and seismic components at the same case and face for each diagonal. The formula is 1000(V*/sin α + N/cos α)/(1.74 fy), with V* the larger of V and 2M/span, in kN, mm and MPa. This supplements the NBC shear equation with axial and moment equilibrium.
* Headers.csv and Alternates.csv include full axial demand. Allocation.csv separately assigns one third of gravity axial at levels 3–5 to two straight central Ø28 bars. All seismic actions and gravity shear and bending stay on the diagonals. The gravity split remains conditional on compatibility, restraint and development. Routes.csv deducts the central pair before counting ordinary and interrupted horizontal bars. The wall stress comparison in Stress.csv is separate from the earthquake trigger.
* CommonBoundaries.csv applies 9 MPa onset and 6.75 MPa continuation to gross and net sensitivities. Routes.csv flags confined edges with no template through route_checked = False. Jambs.csv and Hooks.csv explore continuous wound ties. Acceptance as closed rectilinear links, terminal geometry, cover, congestion, interfaces and cyclic behaviour remain unresolved under [Annex A §§4.2.3 and 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88). The 4.4% practical congestion reference applies to enlarged wall zones. Keep the 4% column limit. ShortSegments.csv retains the local 2,000/600 = 3.333 geometry question. The 12 m coupled line alone cannot waive the local 4.0 criterion in [§5.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99).
* Exchange.csv imposes full cut transfer through the studs. Contact.csv checks an assumed 20.25 MPa projected bearing pressure. Concrete.csv and Slip.csv test ideal monotonic redistribution and assumed 75, 112.5 and 150 mm contact. The [AISC 341-22 H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) comparison uses the steel upper bound because the lesser expected concrete capacity is unknown. The Ø19 shank shear ceiling assumes Fu 450 MPa and a 25% seismic reduction. Sensitivities do not establish concrete group strength, cyclic force versus slip, weld and boundary continuity or actual interface demand. Panel.csv assumes simply supported edges and out-of-plane springs. The 1 mm mode shape is arbitrary. Trimmers.csv gives uncredited receiver alternatives with base metal checks under [AISC 360-22 Table J2.5 and §J4.2](https://www.aisc.org/2022spec).
