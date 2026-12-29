# Independent check of the P36 M6 axial sensitivity

Run `python -B docs/validation/20261230_REVIEW44/verify44.py` from the repository root. The verifier uses the standard library and reads the release receipts offline. It checks source identities, the comparison with Review 43, clocks, 6,600 beam segments, member results, device work, sampled wall residuals and the Office files. It does not run a solver or contact GitHub.

The sensitivity is outside the P36 queue. Its physical input changed only the beam EA factor. The 40-mode periods and Rayleigh coefficients changed with the system. Component B excites X, component A excites Y. The original sample spacing was 0.005 s. The solver step was at most 0.0025 s with recovery by bisection. The accepted time histories and the 0.02 s member samples have different resolutions. Treat all maxima at their own timestamps.

## Reproducibility

The original workstation uses outputs/Study44 alongside Study21, Study26, Study38 and Depth650_4000. The paired baseline and trial folders are identified in AxialRunsYX.csv. The source-host scripts require those completed inputs and the hash-checked M6 mesh. They preserve the archived design. Run write-once scripts only in new analysis directories.

* Axial/axial44.py adapts the Review 26 XY analysis to YX. It compares each accepted device step, both base and roof axes, envelope forces, core strains and collector pairs. It records both cover loss and core flags.
* screens44.py and all44.py bind the original model by digest in memory. They call the same project demand functions for both cases. The reduced EA results are cross-checked against the previously indexed P36 rows. BeamSegmentsYX.csv.gz records the limit, shear bound, simultaneous sample, capped torque screen and uncapped comparison for each segment.
* Response/verify_yx44.py checks motion interpolation, sample offsets, wall forces, recorded strain and plate interaction independently. The secondary concrete screen uses the existing project stress criterion on net concrete. At a cut with variable link shear the split is unresolved. No constant steel share or subtraction of independent peaks is used.
* Device/work44.py independently integrates signed force against terminal travel. It compares work histories, frame coverage and replaced host tags. Device/SourceDigests.csv preserves the original Device/Evidence.csv. Storey peak forces and motions need not coincide.
* Office/report.py reads a directory containing the paired CSV tables. The workbook is rendered with render.mjs and checked by pack.py. The comparison report is distinct from the solver's single-run report.
* Release contains the three verified GitHub asset receipts. archive44.py records the single publication procedure for this sensitivity. Do not repeat the upload or download. Raw records, controls and individual reports are available from the [thesis release](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/tag/depth650-records-20261227).

## Technical references

OpenSeesPy documents [element-specific response sampling](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html), [Rayleigh damping](https://openseespydoc.readthedocs.io/en/latest/src/rayleigh.html) and the [viscous damper material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html). The strength limits, torque cap, reference comparisons and section assumptions are project choices. Read MemberYX.csv for the basis of each screen. No acceptance of the separate L5 model follows from this comparison.
