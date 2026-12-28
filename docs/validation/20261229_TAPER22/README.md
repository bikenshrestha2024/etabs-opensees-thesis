# Verification record for the 19-window review

[Workbook, Word and tabular results](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_PROGRESS/README.md) · [Earlier validation](../20261228_TAPER20/README.md) · [17-window input](../20261228_TAPER20/Study20/MethodChecks17.csv)

Run `python -B docs/validation/20261229_TAPER22/verify22.py` from the repository root. It reads the archive offline, verifies source and report digests and reproduces key comparisons. No solver or queue is opened. The source scripts are snapshots for use in the original study workspace with its sibling inputs. Do not run the generators in the archived directory.

## Evidence

- P36 contains the previous 1,121 checks and the M2 and M3 Gorkha XY additions. All 19 archive digests agree with the publisher. The new ZIP, Excel and Word assets were independently downloaded and hashed. Beam strain extrema cover 3,300 segments in each window. Individual receiver traces and the worst beam in the whole building answer different questions.
- Actions contains separate M3, M5 and M6 ULS and SLS native action sets, spectra, modal files and independent frame inputs. Absolute workstation paths in the modal metadata were shortened to the local file name. Models contains build records and reduced stage receipts without workstation paths. Earlier M0 and M1 results remain in the previous validation folder.
- Cage, BarTrials, Taper and M6 cover the original section schedules, the two storey 20 ends and the independent elastic and compatibility checks. M6/Ends covers the separate four storey 6 locations, including 64 signed section cuts and seven trials across 41 actions. All alternatives use saved forces. P36 nonlinear results cannot validate them.
- The M5 ESM bound takes the largest absolute axial force, shear and moment at the same cut across the two earthquake signs. The signed check uses one sign throughout. Each envelope searches its own maximum. MRSM modal envelopes do not give a concurrent time history.
- The M6 wall-end comparison applies factors 1, 1.005 and 1.05 to the magnitude of bending moment, then adds the unchanged equivalent torsional moment and divides by the resisting moment. The allowance in the reinforcement selector differs from the trial review. Neither establishes anchorage.
- Workpoint length for a brace or damper leg is 4.8415 m with a 3 m horizontal projection and 3.8 m rise. M6 has 72 CHS legs and 40 damper legs. Avoid counting the replaced brace hosts as extra steel. The elastic check does not credit the dampers with a static resisting force.

## Review limits

These are research screens. Plate sharing assumes compatibility and does not verify connectors, plate development or transfer into wall boundaries. Verify applicable limits, cyclic strain and rotation, wall anchorage, material properties and reinforcement detailing before adopting a configuration. A completed solution alone cannot release the full-record queue.

[Project design basis and checks](../20261228_TAPER20/README.md) · [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) · [PEER Tall Buildings Initiative](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf)
