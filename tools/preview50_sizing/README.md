# Preview50 sizing tests

These tools read saved numerical results. They cannot launch NLTHA or write a case. The published comparison is in [Review 32](../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_32/README.md). Use the project Python environment from the repository root. The original Study28, Taper17 and Cage17 folders must be available beside the checkout in outputs.

| Tool | Use |
|---|---|
| [replay.py](replay.py) | Read 49 action sets per layout. Check frame topology and cage provenance before applying a trial. |
| [resume.py](resume.py) | Verify existing job receipts and identify the next fully settled layout. The option below processes one offline job. |
| [collect.py](collect.py) | Join the checks by force model and keep Trial F geometry separate. Always supply a new destination. |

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
