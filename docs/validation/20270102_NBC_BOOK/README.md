# NBC 105 Calculation Book · Trial 3

[Open the guide](../../programs/NBC_CALCULATION_BOOK.md) · [Published Excel and Word files](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NBC_BOOK) · [Published nonlinear evidence](../20261231_FINAL_RUNS/README.md)

## Scope of this edition

Board 61 joins the [published summaries](../20261231_FINAL_RUNS/QuickResults/Sizes) with the [Form 46 archive](../20270102_FORM46) through M6 Hector Mine XY part 1. The 55 published windows include 48 in the main queue and seven original windows. The viewer may show newer published rows. Only complete section pairs with matching run, layout, earthquake, orientation and part are used. A pending native assignment excludes that window from reinforcement groups. Each unavailable corrected wall peak stays blank.

### Job and reinforcement checks

**Run plan** uses the [published assignments](../20270102_PAIR_BARS/Tables/Queue.csv). The split for Hector Mine XY part 2 occurs between M3 and M4. **Analysis settings** compares all 164 [published settings](../20270102_PAIR_BARS/Tables/Settings.csv). Only the design file for each of the seven layouts differs between Line bars and Paired. These tables record intended inputs. They supply no live progress information.

| Schedule | Planned | Verified installations | Plan only |
|---|---:|---:|---:|
| Original · four legs | 7 | 7 | 0 |
| Earlier · six legs | 12 | 12 | 0 |
| Line bars | 41 | 36 | 5 |
| Paired · door bars | 73 | 0 | 73 |

The original intervals have no order or setup hash. The ordered jobs carry their schedule's setup hash. Match each published response to its run, layout, motion, orientation, part, time window and schedule. Confirm the full table hash and model prefix against the verified recorder archive and check the published design prefix for Line bars or Paired. For older schedules check the archived design and table hashes. A proposed schedule or isolated proof run cannot supply a project peak. The Paired series is blank in this edition.

The coupling beam settings now describe one midspan shear hinge per beam. The [assembly](../../../components/model/lintel_beam_hinge.py) joins the beam halves with a zero-length shear spring. The [saved configuration check](../20261231_FINAL_RUNS/saved_evidence.py) identifies `TESTED` as the pinching option. This corrects the former description of end hinges. The analysis and saved forces are unchanged.

Of 1,334 project checks, 1,061 reproduce by division at the published precision. The other 273 have no separate operands here. The 48 detailed pages contain 582 reference comparisons, including 293 above one. A low project ratio leaves the independent checks below open.

### Section comparisons

The Board 58 replay supplied 49 intervals through M0 Hector Mine XY part 1. Six further intervals have the model and expected plate strength checks. The reduced-strength sensitivity and the legacy values remain limited to the first 49 intervals.

| Sampled comparison | Peak | Intervals above one |
|---|---:|---:|
| Whole wall N–M, expected plate yield 379.5 MPa | 0.98215 | 0 of 55 |
| Whole wall N–M, model plate yield 345 MPa | 1.05748 | 5 of 55 |
| Whole wall N–M, reduced sensitivity 310.5 MPa | 1.14537 | 17 of 49 |
| Signed coupling beam diagonal demand | 1.16780 | 48 of 55 |

M5 Northridge XY governs the three wall comparisons. The legacy 0.98088 peak used the wrong modulus. M5 Northridge YX governs the signed diagonal check. These results leave transfer and detailing open.

- **Wall envelopes** shows the whole-pier axial force and bending interaction for concrete, reinforcement and plate. The old comparison used the numeric modulus in kN/m² directly as MPa, a factor of 1,000 too high. The corrected replay uses E = 200,000 MPa. The plate yield inputs are 345 MPa for the J2 model, 379.5 MPa for the expected-strength comparison and 310.5 MPa for sensitivity. Each maximum retains its own cut, local time and simultaneous forces. The reported V is outside this N–M calculation. See [wall replay](../20270102_FORM46/wall_replay58.py).
- **Section comparisons** shows the model-strength wall peak alongside the sampled plate peak and the independently recovered all-step plate N–M–V peak. For M0 Hector Mine YX part 1 the latter two are 0.85820 and 0.86374. They may occur at different cuts and times. Web shear, restraint, interface and anchorage remain independent checks.
- For coupling beams, **Signed diagonals** adds the tension contribution to shear and bending. The numerator is |V| + 2|M|/L + max(N, 0) tan θ for tension-positive N. The earlier sampled reference used |N|. The M5 Northridge YX part 1 signed peak is 1.16780 for beam 722 at 4.74 s. The earlier 1.18161 belongs to beam 836 at 2.30 s. Verify compression transfer, anchorage and the assumed hinge response separately. See [sampled section checks](../20261231_FINAL_RUNS/real_sections.py).

### Earlier baseline for comparison

These figures refer to the Board 56 snapshot at `b9c5acc50` through M3 Hector Mine YX part 2. They remain available to distinguish the earlier 45 windows from subsequent publications.

| Evidence | Result | Interpretation |
|---|---:|---|
| Project checks | 1,088 | Each is within its specified project limit for the saved window. M3 Hector Mine YX part 2 peaks at 0.56240 for shear walls. |
| Reproduced ratios | 845 | Saved demand divided by saved limit agrees at the published precision, including 41 axial checks. Normalized operands cannot independently verify the denominator. |
| Summary only | 243 | Insufficient published operands for direct division. |
| Original four-leg schedule | 0.87665 | Seven windows. M2 Kocaeli XY, damper comparison. |
| Earlier six-leg schedule | 0.85349 | Twelve windows. M3 Chi-Chi YX, shear wall comparison. |
| Line bars | 0.82374 | Twenty-six windows. M2 Hector Mine YX part 1, storey 13. Design force 2,471.21 kN divided by assumed 3,000 kN. |
| References above one | 239 | From 38 matched pages. These are action references with separate checks and can repeat across windows. |
| Peak net RC comparison | 1.70484 | M3 Gorkha XY, storey 6, original bars. Verify shear allocation between RC, jambs and plate. |
| Plate N–M–V comparison | 1.21644 | M5 Northridge XY, storey 1. Check the interaction model and transfer. |
| Coupling transfer comparison | 1.31178 | M3 Chi-Chi YX, storey 6, beam 469 with the earlier schedule. |
| Peak linear family check | 0.9792 | M2 beam 822 at 36 m, ESM SLS. |

The 270 native rows separate beam and column cores and covers, wall boundaries and webs. Direct M1 cover ratios of 1.04009 at beam 287, 1.00268 at 641 and 1.06819 at 321 supersede earlier kinematic estimates. Inspect local damage and bar restraint. All 45 windows have separate transfer diagnostics for 225 piers and 100 coupling beams per window. Verify the brace force path, plate anchorage, transfer through the wall openings and damper qualification. These short windows establish no full-record decision or approval.

## Calculation audit and system eligibility

The 84 checks cover seven layouts, both limit states, two directions and three eccentricities. Full gravity, active weight, Rayleigh and adopted periods, ESM force distribution and MRSM force scaling reconcile to the saved values within 0.001 kN or 0.000001 for periods in seconds and multipliers. These are arithmetic tolerances. Base shear from modal combination is checked against the saved CQC value. The separate displacement multiplier remains one.

The [NBC 105:2025 code](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) gives system coefficients in Table 5-2 and force equations in §§6.1–6.2. Holding the spectrum, weight and adopted period fixed, replacing row 20 dual-system factors with row 10 composite-wall factors increases the ESM benchmark by 25.641% ULS and 4.348% SLS. For M0 X at ULS the comparison is 29,521.835 versus 37,091.536 kN. The dual-system assumption still requires independent verification of the moment frame. Neither force percentage is a multiplier for NLTHA results.

## Reproduction and integrity

- The linear snapshots contain the derived tables for 25 storeys in each of seven layouts. The build compares elastic case identities, wall dimensions, weights, Rayleigh periods, gravity reactions, 378 saved combinations, 700 ESM rows, 2,688 E0 modal rows and 2,100 MRSM storey rows. MRSM recombines signed modal forces with equal damping and checks 84 force scaling cases. Model/source equivalence beyond the recorded identities needs independent confirmation.
- Run `python docs/validation/20270102_NBC_BOOK/build_book.py <staging-directory> --snapshot` only where the saved elastic cases and model views are installed. Compare the seven deterministic gzip files with Manifest.json. Views.json records the 14 Studio files and seven Revit IFC member views. Neither raw accelerograms nor private analysis folders belong in this chapter.
- Run `python docs/validation/20270102_NBC_BOOK/build_book.py <staging-directory>` to prepare the Office pair from installed snapshots and published nonlinear files. Inspect the dated examples and source checks before publishing another edition. Do not replace a newer edition. The shared report index verifies both files. Form 47 reads the current published nonlinear summary and does not open any workers.
- The 37 workbook sheets and nine Word chapters use the same published summary and verified linear tables as Form 47. Formula inputs do not recompute the underlying analysis, snapshots or curated summary. The stored schedules are linked by table identity, as the published label “earlier” covers both original and earlier reinforcement. The published key `latest` and response key `new` still identify Line bars.

## Source notes

- [Nepal NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) — §§1.2, 3.2, 4–7 and 9.3. Site spectrum, force, drift and nonlinear requirements. Check the printed cross-reference for drift.
- [PEER TBI 2017](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf) — Sections 2 and 6, Appendix D.11 and Table E-1. Classify each action and protect the outrigger force path. Supplemental guidance.
- [OpenSees · Element Recorder](https://opensees.berkeley.edu/wiki/index.php/Element_Recorder) — Converged step responses are observations from the model. Check time, sign, section and axis before forming a pair.
- [OpenSeesPy · ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) — Maxwell series model. Dashpot speed differs from terminal speed.
- [OpenSeesPy · spectrum](https://openseespydoc.readthedocs.io/en/latest/src/responseSpectrumAnalysis.html) — Modal analysis and response combination are separate operations.
- [NISTIR 6936](https://www.nist.gov/publications/guidelines-testing-passive-energy-dissipation-devices) — Prototype and production tests for energy dissipation systems. Obtain device-specific evidence.
- [Al-Subaihawi et al. · Elsevier 2024](https://www.sciencedirect.com/science/article/pii/S0141029624009106) — Hybrid tests coupled a tall building model with a physical viscous damper. A test on another device cannot certify this one.
- [Yang et al. · MDPI 2026](https://www.mdpi.com/2075-5309/16/23/4699) — Performance targets include displacement and acceleration in an adaptive outrigger. Different control system.
- [Kavyashree and Rao · Springer 2026](https://link.springer.com/article/10.1007/s42452-026-09861-x) — Compares control strategies for damped outriggers. Its response measures inform comparison, without supplying project capacity limits.

### Local models for the Paired schedule

Views.json records 14 unchanged OpenSees views and seven refreshed IFC member files. Each IFC regenerated in memory with member_ifc.add_member_data matched the local property sets exactly. The base IFC hash and its configuration and model identifiers match the Period basis entries. These links provide geometry and member data for inspection. Identify the actual solved schedule in the run receipt. The [Form 46 audit](../20270102_FORM46/README.md) covers the separate nonlinear evidence.
