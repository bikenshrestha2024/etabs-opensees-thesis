# Preview50 sizing tests

The replay reads saved numerical results. The isolated builder writes only new Trial F exports. The published comparison is in [Review 32](../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_32/README.md). Use the project Python environment from the repository root. The original Study28, Taper17 and Cage17 folders must be available beside the checkout in outputs.

| Tool | Use |
|---|---|
| [replay.py](replay.py) | Read 49 action sets per layout. Check frame topology and cage provenance before applying a trial. |
| [resume.py](resume.py) | Verify existing job receipts and identify the next fully settled layout. The option below processes one offline job. |
| [collect.py](collect.py) | Join the checks by force model and keep Trial F geometry separate. Always supply a new destination. |
| [rebuild.py](rebuild.py) | Generate seven Trial F elastic exports in an isolated copy of the Preview50 engine. |
| [cages.py](cages.py) | Recompute the beam and column reinforcement coordinates and project the bars at joints. |
| [audit_trial.py](audit_trial.py) | Reconcile the sections and mass, walk the wall mesh and verify each settled Preview50 stage. |

```powershell
python -B tools/preview50_sizing/resume.py --one
python -B tools/preview50_sizing/collect.py ../outputs/Study32 ../outputs/Study32/NewPublication
python -B tools/preview50_queue/stage.py verify
```

The published first pass used Replay with Cage17 and A through D, then Revised with E and F. To reproduce against available files, pass a fresh folder to replay.py followed by --layouts M5 M0 M1 M6. Omit --trials to run every trial. Each layout has its own completion receipt. The two passes must have identical force digests. Existing or incomplete folders are never overwritten. Review 32 includes M6 after its combination outputs were complete. Future resumes wait for all 13 stages. Use a new evidence source for P36 updates with --evidence containing verified ReviewChecks.csv, Methods.csv and IFC.csv and preserve the profile identities. Trial F IFC records come from [the coordination export](../preview50_wall/trial_ifc.py).

## Method and exclusions

Take units as kN, m, s for model actions and mm, MPa for sections. Each case has one gravity combination, 16 ULS and 8 SLS combinations for each of ESM and MRSM. The [project action reader](../../components/nbc105/reinforcement_design.py) combines opposite signs to form 25 groups. Signed static terms stay paired. Spectrum components use independent adverse signs. Report SLS and static references separately. No additional independent frame or amplified collector actions were included in the new replay.

Apply only the frame cages from [the archived checker](../../docs/validation/20261228_TAPER17/Cage17/check.py). Compare the same member identities, endpoints, dimensions, axes and force tables. No old loads or old wall capacities transfer. Beam section axial force must be zero for this method. Use [the RC section functions](../../components/nbc105/rc_section_design.py) for flexure, equivalent torsion, links and column interaction. Check 1,778 beam zones at 6,600 sample positions, 450 column segments and 900 directional joint rows. Apply the 1.20 strong-column comparison at 864 non-roof rows. The existing checker omits roof hierarchy checks. The beam-to-wall anchorage check is open. Review the applicability of the seismic detailing requirements with the engineer. [NBC 105:2025, Annex A and Annex B](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

The apex sensitivity uses the vertical component of expected tension without credit for residual compression under the project CHS basis. It is a capacity scenario. Use only active CHS pairs. A replaced viscous damper host contributes no parallel axial brace. The trial retains 200 GPa steel, 406.4 × 20 mm tubes and full workpoint lengths. The project includes 1.05 on beam demand and a 4 MPa stress screen. Do not treat these comparisons as an approved resistance model. The underlying source documents parameters and assumptions. [Brace and frame calculation guide](../../docs/source/components/nbc105/reinforcement_design.py.md)

| Trial | Receiver b × h in mm | End bars each face | Middle bottom bars |
|---|---|---|---|
| A | 1200 × 1200 | 6Ø40 | 12Ø40 |
| B | 1250 × 1250 | 6Ø40 | 13Ø40 |
| C | 1300 × 1250 | 5Ø40 | 14Ø40 |
| D | 1200 × 1200 | 5Ø40 | 12Ø40 |
| E | D with four retained heavy ends | 5Ø40 or 9Ø40 | 12Ø40 |
| F | 1250 × 1250 | 5Ø40 or 9Ø40 | 13Ø40 |

Every trial alters the same 56 receiver lines, even in layouts with no active CHS. Middle top bars follow typical ends. Use eight-leg Ø16 links at 75 mm. The four nine-bar ends are 287 END, 295 START, 321 END and 331 START. E and F also tighten middle links on 317, 327, 536 and 541. Wall-end trials on 298, 306, 795, 798, 799 and 802 are in the schedule. Link, mechanism and hierarchy ratios use full precision. A flag counts a failed check at a location, and several checks can govern the same member.

A fixed-force comparison freezes zone extents, self-weight, geometry, stiffness and periods in the analysis. Check cover, bar spacing including aggregate limits, congestion, rebar continuity, revised clear lengths, slab effects, walls and connections in the rebuilt design. No nonlinear or construction approval follows. The [held manifest](../preview50_queue/README.md) defines reference motions. MatchedJobs.csv pins the changed schedule and leaves every new target digest blank until a real rebuild.

## Review 33

Run from the checkout with the Study28 Preview50 inputs and the original Cage17 and Taper17 exports in the sibling outputs folder. Existing cases and audit directories are protected. The 56 changed spans are keyed by object, and the new section is restricted to that list. The private engine checks the section on every segment. Floor masses, wall cells and section properties are reassembled. The 32 support locations come from the verified gravity case. The mesh audit checks incidence only.

```powershell
python -B -m tools.preview50_sizing.cages ../outputs
python -B tools/preview50_sizing/rebuild.py M5 M2 M3 M4 M0 M1 M6
python -B tools/preview50_sizing/audit_trial.py ../outputs ../outputs/Study33/Audit
```

Use only unbuilt layouts on resumption. The M0 to M6 frame schedules include no wall or coupling reinforcement. The possible clashes use straight centreline projections to the joint axis. Check the actual development paths. The first new elastic solve requires separate resource clearance. See [the trial queue](../preview50_queue/README.md).

For the Review 33 snapshot, use `python -B tools/preview50_sizing/collect.py ../outputs/Study32 ../outputs/Study33/Index --bound-study ../outputs/Study33`. The bound study contains the 49 completed M2 combination results in M2Forces/M2, the seven builds and the held job manifest. Both the collector and the resume check reject duplicate copies of the M2 replay. M2 has no active CHS so its frame summary requires the ten RC and joint checks. The other five braced layouts require two additional steel and mechanism checks. Missing mechanisms are not zero demands. Validate the FVD load path separately.

## Review 36 • Beam ends at the 54 Trial F nodes

Use `python -B -m tools.preview50_sizing.assigned` to validate every beam and column segment and check the plate map against the mesh. The assignment audit refuses duplicate, missing and mismatched geometry. Actual reinforcement use in the nonlinear engine is still unverified.

Run the offline support inventory with `python -B -m tools.preview50_sizing.support_audit ../outputs ../outputs/Study36/Supports` in a fresh study. The source and receiver tags must match each of the seven assemblies. `python -B -m tools.preview50_sizing.projection` reads that snapshot and writes a new Paths directory only if all seven projections agree. Wall-end strip counts are capacity bounds on the number of parallel bars in one layer. They omit ties, hooks, wall bars and the perpendicular plate.

For a new output use `python -B -m tools.preview50_sizing.routing <fresh-folder> M5` once per eligible layout, substituting its ID. G36 retains four and five top bars at the two ends of beams 269 and 341. H36 uses four top bars throughout. Both use four bottom bars and increase the depth of these 900 mm wide beams from 1150 to 1250 mm. All main bars there are Ø40. The separate function `routing.local_ends(outputs_path, layout)` returns each end under the 49 frozen Preview50 combinations for F and both alternatives. Compare the same source digests with Review 35. These checks use the existing axial-free beam assumption. They exclude changes in mass, stiffness, force distribution and the separate bar routing study. Do not pool trial IDs or assign the research geometry to the queue.
