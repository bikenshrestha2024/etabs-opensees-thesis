# Strengths, cover, bars and curves of every member, M0 to M6

User request of 31 December 2026: show confined and unconfined strength, cover, cube or cylinder strength, bars and hoops in section, plan and 3D, stress and strain, and hysteresis.

- **Form:** second tab of [46 MAIN NLTHA RUN](../../source/components/ui/member_details_tab.py.md)
- **Excel, Word and pictures:** [MEMBER_DETAILS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_DETAILS/)
- **Revit:** [member data in the IFC files](../../source/components/ui/member_ifc.py.md)

## Which concrete strength is used

| Members | Cube (MPa) | Cylinder, unconfined (MPa) | Confined (MPa) | Clear cover (mm) |
| --- | --- | --- | --- | --- |
| Beams 650 × 1,050 | 45 | 36 | 39.6 to 51.3 | 25 |
| Beams 650 × 950 | 45 | 36 | 40.1 to 49.1 | 25 |
| Beams 950 × 1,150 | 45 | 36 | 50.3 to 63.4 | 25 |
| Columns 1,300 × 1,300 | 45 | 36 | 56.4 to 62.6 | 40 |
| Wall ends, 600 thick | 45 | 36 | 51.4 to 62.1 | 40 |
| Coupling beams 600 × 1,500 | 45 | 36 | not used | 40 |

The nonlinear runs use 36 MPa for the cover and the confined strength inside the hoops. Gravity, ESM and MRSM use the design stress of 20.1 MPa. The beam values above belong to the [latest continuous bars](../20261231_BEAM_BARS/README.md). The earlier beam schedule has 38.9 to 59.3 MPa.

## Matching recorded and calculated loops

The exporter verifies the finished run and its bar schedule with `run_queue.bars`. It checks the original reinforcement file against the saved digest and compares the installed section ID and concrete law for every selected beam and column with their calculated curve. A missing or unverified match stops the export. The recorded force range is separate from the peak magnitude of the reference cycle. Neither is a code acceptance check.

## Saved curve verification on 2 January 2027

The tables include M2 Hector Mine YX part 1 and M0 Hector Mine YX part 2. The [combined Excel and Word reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/) include both. The separate illustrated member package remains the earlier 37-interval snapshot. M0 part 2 has a local Z column trace, so the local Y calculation is excluded from that comparison.

The 39 completed Trial 3 intervals include seven critical runs and 32 queue runs. They use 20 latest and 19 earlier bar schedules. No new analysis was launched. Each of the first seven has 84 of 2,228 frame zones with an ID different from the earlier baseline. Of those 84, 56 have no saved comparison curve. All 78 selected frame sections matched the installed section and core. Thirteen selected column traces use local Z and have no equivalent local Y overlay. The local Y cycle is shown only for matching local Y records.

The [verification module](verify_curves.py) checks hashes for the completion record, job identity, wall boundaries and member binary, confirms model and bar identity, and checks convergence evidence, timestamps, channel order and units. It rejects unverified inputs. The [exporter](report_details.py) requires the local history for each finished job. Run the command below to rebuild with a later snapshot. Each signed extreme has an elapsed time, location and concurrent coordinate. Independent extrema must never be paired.

| Evidence | What was checked |
| --- | --- |
| [Clock and roof pairs](Tables/Clock_Audit.csv) | 95,039 accepted states including the initial states, 11,389 member samples, 4,200 retries. No relaxed steps. All 156 roof and shear magnitudes agree with the Response table within its rounding of 0.05 mm or 0.5 kN. |
| [Family envelopes](Tables/Curve_Audit.csv) | 101,487 selected traces. 1,778 zones on 750 beams, 450 columns, 225 RC wall panels and 100 coupling hinges per interval. 1,500 brace and 420 FVD histories across applicable layouts. Blank fields indicate absent members or inapplicable measures. The widest deformation range selects the end, axis or panel. The extrema apply to those traces only. |
| [Recorded loops](Tables/Recorded_Loops.csv) | 198 representative ranges, one per present family per interval. Sampled frame and wall channels can miss intermediate peaks. The coupling, brace and FVD histories use every accepted state. The concrete and bar panel response is distinct from a steel plate or a concrete coupon. |
| [Pier forces](Tables/Pier_Audit.csv) | 375 cuts per interval. The signed components at each of 8,775 pier peaks sum within 0.01 kN. The RC reference, maximum total and sampled plate peak can occur at different cuts or times. Neither equilibrium nor a first-yield check demonstrates anchorage. |
| [Model checks](Tables/Reference_Audit.csv) | 124 stored laws with monotonic and cyclic series, 406 section cycles, one brace cycle and three damper cycles. Check finite coordinate pairs, complete section and brace protocols, confined peaks before strain limits, shear hinge points, tube area and Maxwell inputs. These are numerical consistency checks. |
| [Current project screens](Tables/Member_Screens.csv) | 942 checks. Largest D/C 0.87665 for FVD force. Gross axial 0.79145 uses 0.80 P₀ with the 36 MPa cylinder and installed bars. Biaxial D/C 0.73491 includes the confined core. Archived reports can apply a different shear formulation. |
| [Independent references](Tables/Member_References.csv) | 222 comparisons above unity, 38 rounded near one and 208 other references. Retain the code and yielding comparisons for review. Project screening cannot waive an applicable code requirement. |

### Engineering limits

- The frame uses Concrete01 for cover and Concrete04 for core. The 36 MPa cylinder is the project's 0.8 conversion from 45 MPa cube. Wall ends and webs use different ConcreteCM inputs. Peak and cutoff order is checked against the model tables. [Mander et al. compression tests](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1827)) support the dependence on transverse restraint. The project's two separate wall cages still require confirmation against the assigned boundary law.
- M0, M1 and M2 Hector Mine YX first windows have RC reference peaks 1.39395, 1.32281 and 1.38589 on the S4 X pier X12_Z12-14.5_X16-18. Their current RC and link share screens are 0.72303, 0.68737 and 0.69711. Verify the plate path through studs, splices, base anchorage and adjoining members. [RC wall research](https://apps.peer.berkeley.edu/publications/peer_reports/reports_2015/webPEER-2015-12-kolozvari.pdf) does not qualify a central plate. See the [earlier transfer studies](../20261226_CURRENT_BUILDING/README.md) for the sensitivity of 55 and 36 mm details to changes in connector spacing and welds.
- The coupling hinge uses Pinching4 slip in metres and shear in kN. Compare hinge rotation after yield with its own limit. The tests by [Naish et al.](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51686160&m=details) inform the backbone. They do not prove development of these exact cages at wall openings.
- M1 Northridge XY brace 1238 has +8,570.63 kN at 3.780 s and −8,321.05 kN at 4.785 s. The gross tube yield is 8,375.99 kN and nominal buckling is 7,523.03 kN. Check connection forces against the applicable expected strengths, both directions and required rotation. A pin idealization cannot supply that evidence. See [Uriz and Mahin](https://peer.berkeley.edu/sites/default/files/web_peer808_uriz_patxi_uriz_stephen_a._mahin.pdf), [AISC 341-22 F2.6c and H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) as comparative guidance, and the [previous connection assumptions](../../source/components/nbc105/brace_end.py.md).
- [OpenSees ViscousDamper](https://openseespydoc.readthedocs.io/en/stable/src/ViscousDamper.html) uses a Maxwell spring in series. Integrate sign(F) × (|F|/5200)^2.5 on the actual time steps with trapezoids and add ΔF/362478.461 in metres. Largest terminal travel reconstruction error was 0.000634 mm. Minimum terminal work was 6.548 kJ, including spring energy. The project allowances are 1.15 × 1.30^0.4 on force and 1.30 × travel + 10 mm. The proposed 3,000 kN and ±125 mm require model-specific supplier tests including velocity, temperature and repeated cycles. See [PEER 2011/103](https://peer.berkeley.edu/sites/default/files/webpeer-2011-103-dimitrios_konstantinidis_james_m._kelly_and_nicos_makris.pdf).
- [NBC 105:2025 §9.3](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=69) concerns motion pairs and response statistics. Short windows and component swaps cannot be counted as independent full records. The last step is not a residual drift measurement. [PEER TBI](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) distinguishes force and deformation checks. No project-specific test validation or approval is claimed.

### Transfer evidence and independent checks

The [connection calculation](../20261227_JOINTS_AND_PILOT/Steel/README.md) uses project sensitivities of +11,517 and −10,470 kN for the tube. The recorded positive and negative peaks reach about 74.4% and 79.5% of those force targets respectively. These percentages are comparisons between demands, not connection capacities. The [earlier gusset and embed detail](../20261226_CURRENT_BUILDING/README.md) still requires verification of concrete breakout, weld access, receiver reinforcement, group effects and post-buckling rotation with the actual member geometry. The wall plate must develop its forces into the foundation. The [elastic strip sensitivity](../20261231_REVIEW62/README.md) leaves effective restraint and attachment stiffness open.

For a device submittal, require the signed force–velocity bounds and force–displacement cycles at project speeds, displacement, temperature and repeated-cycle energy. Check the spring and end fittings as well as the piston. The project model predicts 3,000 kN at about 0.253 m/s of dashpot speed. [Taylor Devices test methodology](https://taylordevices.com/wp-content/uploads/25-Test-Methodology.pdf#page=8) illustrates testing practice. No supplier has confirmed this specific device.

The earlier Form 46 check built every menu entry for each of the 37 intervals and checked finite line coordinates. Of 1,147 selections, 1,039 produced plots. The remaining 108 comprise 37 unavailable full-record residuals, two damper views for each of 22 undamped runs, and three layout comparisons for each of nine incomplete sets of matching runs. This verifies availability and numerical plotting consistency. It does not independently validate every physical quantity.

## Where the bars stand

Requests of the user on 31 December 2026: main bars in the stirrup corners, no bent beam bars, a regular column layout, main bars, side bars and stirrups of the coupling beams, a check of braces and dampers, beam bars that sit on their stirrups, a stirrup leg for every beam bar, and hoops of the wall ends that match the main bars.

| Member | Latest detailing | Earlier schedule or model simplification |
| --- | --- | --- |
| Beam along X | One bar size and number from the first to the last support, at the full height | Earlier bars that change along the line |
| Beam along Y | The same, 20 to 40 mm further inside, under the bars along X. The stirrup is lower by the same distance. In storey 12 the beams along X are the lower ones | Earlier bars, 65 mm inside in storeys 1 to 11 and at the full height above. Stirrup of full height |
| Column | One bar or one pair in contact in every stirrup corner | Same bars at other places, bending strength 3 % lower to 5 % higher |
| Wall end | One closed hoop on each side of the steel plate, with a tie at every main bar | One cage over the whole wall thickness in every run. It gives a little less confined strength |
| Coupling beam | One diagonal near each face, inside the bars of the pier. Around them 4Ø20 top and bottom, 9Ø12 at each face and stirrups Ø12 at 150 mm with 4 legs | Shear hinge from the diagonals only, in every run |
| Brace, damper | To scale between the axes: storey 3.8 m, bay 6.0 m, 3.06 m of 4.84 m clear of column and beam | Hinged between the axes |

**Columns.** The layout is the same from all four sides.

| Bars | Storeys | Layout | Bending strength against the earlier places |
| --- | --- | --- | --- |
| 56 (44Ø40 + 12Ø36) | 1 | 28 pairs | 3 % higher |
| 48Ø36 | 1 to 7 | 20 pairs and 8 single bars | Same |
| 28Ø36 | 2 to 13 | 28 single bars | 5 % lower |
| 20Ø36 | 4 to 25 | 20 single bars | 1.5 % lower |

Two full layers 100 mm apart were also checked. They give 1 to 6 % less bending strength than the earlier places, so pairs are better. IS 456:2000 §26.1.1 allows bars over 32 mm in a bundle only in columns. All 450 columns pass gravity, ESM and MRSM in M0 to M6, with a largest use of 0.736.

**Beams.** The bars run straight through the whole grid line. The [beam bar page](../20261231_BEAM_BARS/README.md) has the rule, the checks and the table of all lines. Every bar stands at its own stirrup leg, at the top and at the bottom, so no small bars are needed. The confined strength inside the lower stirrups is 0 to 2 % higher than the table counts ([table](Tables/Beam_Hoops.csv)).

**Wall ends.** The steel plate divides every end, and no leg can pass it. Each side has its own closed hoop Ø12 at 100 mm that touches the main bars. A tie Ø12 stands at every main bar between the corners. Small bars Ø12 hold the corners at the plate.

| Pier (mm) | Bars of an end | Confined strength, models (MPa) | With these hoops (MPa) | Force of the confined end against the models | Steel needed for one leg (mm²) | Ø12 (mm²) |
| --- | --- | --- | --- | --- | --- | --- |
| 2,000 | 6Ø36, 6Ø25 | 62.1, 60.4 | 64.5, 61.8 | 2 to 3 % lower | 89, 91 | 113 |
| 4,000 | 12Ø36, 12Ø25 | 56.0, 55.2 | 56.3, 55.6 | 4 % lower | 86, 74 | 113 |
| 6,000 | 18Ø36, 18Ø25 | 51.9, 51.4 | 57.9, 56.5 | 5 to 6 % higher | 79, 83 | 113 |

The strip between the hoops and the plate counts with 36 MPa in the force. The steel for one leg follows NBC 105:2025 Annex A §4.3(c), pp. 67–70. The strip counts as core there, because it cannot spall between hoop and plate ([table](Tables/Wall_Ends.csv)).

**Length of the boundary elements.** NBC 105:2025 Annex A §5.3(2), p. 78, sets 0.2 times the wall length at each side, and every wall has exactly that. The central part is three times as long as one boundary element.

| Pier (mm) | Walls | Each boundary element (mm) | Central part (mm) | ACI 318-25, concrete and bars (mm) | ACI 318-25, with the steel plate (mm) |
| --- | --- | --- | --- | --- | --- |
| 2,000 | 100 | 400 | 1,200 | 758 | 805 |
| 4,000 | 50 | 800 | 2,400 | 1,367 | 1,552 |
| 6,000 | 75 | 1,200 | 3,600 | 1,609 | 2,166 |

NBC decides. The ACI columns are a comparison: §18.10.6.4(a), p. 358, asks for the larger of c − 0.1 lw and c/2, with c the neutral axis depth at the nominal strength under the largest factored axial force. They are the largest values of all storeys and layouts. Counted with concrete and bars, ACI asks for more than NBC in storeys 1 to 6 ([table](Tables/Wall_Length.csv)). So the boundary elements are not too long by either code. In the 19 finished nonlinear runs the concrete of the central part reached a compression strain of 0.0016 at most, below the 0.0020 at its peak stress ([table](Tables/Wall_Strains.csv)). Whether the lowest storeys should follow ACI as well is a question for the supervisor.

**Less beam steel in storey 1 than in storey 9.** The base is fixed and the walls carry most of the load at the bottom. The design drift is 0.18 % in storey 1, 0.65 % in storey 9 and 0.71 % at most in storeys 15 to 18. Beam 620 in storey 1 has to carry 860 kN·m and beam 612 in storey 9 has to carry 1,674 kN·m at the start. The 5Ø25 of storey 1 are above the least steel of NBC 105:2025 Annex A §4.1.2, p. 60.

**Coupling beams.** The two diagonals carry the whole force, as NBC 105:2025 Annex A §5.5(2), p. 79, asks. Around them stand 4Ø20 main bars at the top and 4Ø20 at the bottom, 9Ø12 side bars at each face, and stirrups Ø12 at 150 mm with four legs: one outer stirrup, and one inner stirrup between the diagonals. A main bar stands in every stirrup corner. ACI 318-25 §18.10.7.4(c), pp. 368–369, asks for 0.20 % steel in both directions and at most 305 mm spacing. NBC 105:2025 Annex A Fig. 5-1, p. 80, shows the same arrangement. Main and side bars end 150 mm inside the wall, so that they do not add bending strength.

## Files

| File | Content |
| --- | --- |
| `Tables/Members.csv` | 1,677 members with place, storey, layouts, zones, plate and gravity force |
| `Tables/Curves.json` | 406 sections of the new and the earlier bars, their stress and strain curves and their loops under growing cycles |
| `Tables/Recorded_Loops.csv` | Widest recorded loop per plotted family and interval, bar schedule and installed frame strengths |
| `Tables/Beam_Hoops.csv` | Stirrup height and confined strength of every beam section and level, against a stirrup of full height |
| `Tables/Wall_Length.csv` | Boundary elements and central part of the three wall lengths, NBC beside ACI |
| `Tables/Wall_Strains.csv` | Largest compression strain in both parts in every finished run |
| `Tables/Wall_Ends.csv` | Hoops, confined strength and steel of the six kinds of wall ends, against the models |

```powershell
python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>
python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder> [loops.csv]
python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py>
python -B docs/validation/20261231_MEMBER_DETAILS/wall_ends.py
python -B docs/validation/20261231_MEMBER_DETAILS/wall_length.py <outputs folder>
```

`report_details.py` takes an optional third path for staging the CSV. Without it the export updates `Tables/Recorded_Loops.csv`. The exporter reads completed intervals only.

`build_details.py` reads the files of the models with the first set of bars and stops where a strength, a plate or a hinge differs from the tables of the final sizes. The confined strength of the new beam bars comes from the function of the models, after it gave the saved strength of every running section.

## Check of the running models

`verify_cards.py` starts at every beam, column, brace and wall element and follows it down to its material cards.

| Model | Beams, columns and braces (MPa) | Walls (MPa) | Bars and braces (MPa) |
| --- | --- | --- | --- |
| Chi-Chi YX, M0 to M6 | 36.0 to 62.6 | 36.0 to 62.1 | 550, braces 345 |

Every strength is in the tables. The scripts also hold ten or eleven old cards, for example concrete of 55.8 and 67.1 MPa and bars of 402.7 MPa. No member uses them.

The finished XY runs of M4, M5 and M6 have one strength that is no longer in the tables: 58.2 MPa in four beams of storey 13. These runs still had four hoop legs there. Six legs give 58.6 to 58.8 MPa. The current M4 and M5 models have six legs.

## Open

- The latest [run setup](../20261231_FINAL_RUNS/README.md) has the new beam bars and column bar positions in all seven layouts. Earlier and latest schedules coexist in the queue. The wall ends keep one hoop over the whole thickness in the model. The two hoops of the drawing give the same or a little more confined strength.
- The 14 columns with 28 pairs have hoops Ø10 at 60 mm. IS 456:2000 §26.5.3.2 accepts Ø10 around bars of 40 mm. ACI 318-25 §25.6.1.2, p. 543, asks for a No. 4 bar, about 13 mm, around bundles. Hoops Ø12 at 85 mm have the same steel and are closer to it.
- These 14 columns have 3.99 % steel, just under the 4 % of NBC 105:2025 Annex A §4.2.2, p. 65. Their bars need couplers, because laps would double the steel.
- The two hoops of a wall end hold each other only through the steel plate and its studs. The supervisor has to accept this or ask for bars through holes in the plate.
- The diagonal cages are 128 mm wide. NBC 105:2025 Annex A Fig. 5-1, p. 80, asks for half the beam width, 300 mm. The steel plate of the wall takes this room. The supervisor has to accept this or the diagonals need another arrangement.
- One diagonal on each side bends the coupling beam sideways. The slab has to hold it.
- In 58 of 2,500 places one layer of beam bars has no room beside the column bars. See the [beam bar page](../20261231_BEAM_BARS/README.md).
- The calculated loops hold the axial force constant. In an earthquake it changes.
- The recorded loops come from short intervals with one XY or YX component assignment per run. They are research output and no design approval.


## Sampled cover and core review

[Cover evidence](Tables/Cover_Audit.csv) covers both ends of 128,700 beam segments and 17,550 columns across the 39 intervals. Peak compressive strain and cutoff counts agree with the original Material_States.csv outputs. The 0.006 compression cutoff applies to the cover. It marks a loss of cover resistance in the model. Local spalling and bar restraint need review even when the paired confined core has capacity remaining. Sampling may miss peaks between recorded times.

| Record and bars | Beam | Peak time (s) | Cover ratio | Core ratio at that sample |
| --- | --- | ---: | ---: | ---: |
| M1 Northridge XY, latest | S13, 321 I | 5.30 | 1.06897 | 0.43955 |
| M1 Gorkha XY, earlier | S13, 287 I | 5.32 | 1.03962 | 0.47029 |
| M1 Northridge YX, earlier | S10, 641 I | 4.94 | 1.00209 | 0.54027 |

The original [Review 63 replay](../20261231_REVIEW63/cover63.py) indexed the section by subtracting 100000. The [recorder mapping](../../../components/shared/response_recorders.py) starts at 100001. Use the latter here and in Form 46. For M1 beam 287 the correction changes the core limit at the cover peak from 0.01028065 to 0.01032128. The cover peak and first crossing remain unchanged. Keep the earlier results as a historical snapshot.

Curves and drawings cover three sets of bars since 2 January 2027. New runs use the [paired bars](../20270102_PAIR_BARS/README.md).
