# NBC 105 Calculation Book · Trial 3

[Open the guide](../../programs/NBC_CALCULATION_BOOK.md) · [Published Excel and Word files](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NBC_BOOK) · [Published nonlinear evidence](../20261231_FINAL_RUNS/README.md)

## Scope of this edition

The 2 January 2027 edition uses main at `f07d227f298b`. The [published summaries](../20261231_FINAL_RUNS/QuickResults/Sizes) cover seven initial short windows and 32 further windows. This gives 39 interval rows. The live controller counts the 126 subsequent jobs separately. The evidence here excludes pending uploads, running cases and other unpublished analyses.

| Evidence | Result | Interpretation |
|---|---:|---|
| Project checks | 942 | Each is within its specified project limit for the saved window. |
| Reproduced ratios | 715 | Saved demand divided by saved limit agrees at the published precision. Includes 39 axial checks. Normalized operands cannot independently verify the denominator. |
| Summary only | 227 | Insufficient published operands for direct division. |
| Earlier bars | 0.87665 | M2 Kocaeli XY, damper comparison. |
| Latest bars | 0.82374 | M2 Hector Mine YX part 1, storey 13. Design force 2,471.21 kN divided by assumed 3,000 kN. |
| References above one | 210 | From 32 matched pages. Do not count these as 210 failed members or discard them. |
| Peak net RC comparison | 1.60899 | M0 Northridge XY, storey 7. Verify shear allocation between RC, jambs and plate. |
| Plate N–M–V comparison | 1.21644 | M5 Northridge XY, storey 1. Check the interaction model and transfer. |
| Coupling transfer comparison | 1.31178 | M3 Chi-Chi YX, storey 6, beam 469 with the earlier schedule. |
| Peak linear family check | 0.9792 | M2 beam 822 at 36 m, ESM SLS. |

Three M1 cover crossings still require damage and restraint review. Verify the brace force path, plate anchorage, transfer through the wall openings and damper qualification. The project comparisons establish no full-record decision or approval. Material laws in the nonlinear model and reference stresses for linear design are distinct. Do not increase a brittle resistance because a core fibre is confined.

## Reproduction and integrity

- The linear snapshots contain the derived tables for 25 storeys in each of seven layouts. The build compares elastic case identities, wall dimensions, weights, Rayleigh periods, gravity reactions, 378 saved combinations, 700 ESM rows, 2,688 E0 modal rows and 2,100 MRSM storey rows. MRSM recombines signed modal forces with equal damping and checks 84 force scaling cases. Model/source equivalence beyond the recorded identities needs independent confirmation.
- Run `python docs/validation/20270102_NBC_BOOK/build_book.py <staging-directory> --snapshot` only where the saved elastic cases and model views are installed. Compare the seven deterministic gzip files with Manifest.json. Views.json records the 14 Studio files and seven Revit IFC member views. Neither raw accelerograms nor private analysis folders belong in this chapter.
- Run `python docs/validation/20270102_NBC_BOOK/build_book.py <staging-directory>` to prepare the Office pair from installed snapshots and published nonlinear files. Inspect the dated examples and source checks before publishing another edition. Do not replace a newer edition. The shared report index verifies both files. Form 47 reads the current published nonlinear summary and does not open any workers.
- Office check for this edition used Excel recalculation on 30 sheets with 32,867 formulas. All 87,733 numeric entries in the 28 calculation and review tables matched the saved projections within absolute or relative tolerance of 1e−7. The workbook is an audit of the fixed case. Changing a formula input does not recompute the underlying analysis, snapshots or curated summary. Word rendered six pages.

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
