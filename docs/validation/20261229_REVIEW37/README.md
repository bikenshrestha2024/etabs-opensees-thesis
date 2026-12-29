# Review 37 verification

Run from the repository root with assertions enabled. The three verification commands use only archived results. On Windows the last two use psutil for low priority.

```
python -B docs/validation/20261229_REVIEW37/verify37.py
python -B docs/validation/20261229_REVIEW37/Span/verify.py
python -B docs/validation/20261229_REVIEW37/Shifted/verify.py
```

[Public evidence](/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_37/README.md) includes the Office files, interpreted tables, geometry identities and the short-window ledger. Evidence.csv records byte counts and SHA-256 values. The figure is generated from bar coordinates by plot_cage.py. Independent source-stage descriptions follow.

- [Sharing](Sharing/README.md) bounds the P36 action split at the M5 cut and compares net concrete and in-plane plate demands. Its raw cut table uses gzip. [Beam](Beam/README.md) evaluates alternatives at the wall. [RobustFit](RobustFit/README.md) documents the R1168 coordinates. Fit and FitShort cover earlier alternatives. [Span](Span/README.md), [Routing](Routing/README.md) and [Shifted](Shifted/README.md) address the separate set of 36 shorter receivers.
- Working scripts retain their isolated Study37 paths and depend on the original local model and archive tree. Source-stage filenames in the subfolder notes refer to that tree. In the repository, selected tables use the subfolder prefix, e.g. RobustFit_Bars.csv. Remaining detail tables are losslessly compressed in the respective subfolders. The two arithmetic verifiers resolve the compressed copies directly.
- The original 40-window receipts, 343 load definitions, wall schedules and trial frame records are in the sibling U55_AUDIT catalogue. The CHS basis, frame and site checks, axial sensitivity, transfer and accepted-step recorder validation remain open.
- advance.py, collect34.py, review37.py and WallStudy preserve offline extraction steps. MethodChecks.csv.gz is the intermediate input before channel checks. Use the published ReviewChecks.csv for decisions. CompositeCuts.csv.gz holds the 15,000 sampled records and associated envelopes.
- elastic_ratio.py reads the local Preview50 model and action files. It checks ordered nodes, local axes, areas and parent geometry for the 200 panels split into two per file. Each of 84 files has 3,400 co-located pairs. The focus rows are subsets of the 55 mm group. The identity is (Gp tp)/(factor Gc tc) with G = E / [2(1 + ν)]. Using Nxy magnitudes tests proportionality only. No CQC maxima were summed.
- derive.py reads the original Trial F section bundles and study outputs to create the receiver index, per-method maxima, adjacent-sample interaction and illustrative stiffness comparison. The earlier 17 mm column gap and the two unverified transfer planes prevent a coordinated detail release.
- Office contains the report writer and workbook renderer. They expect the Study37/Office working layout, selected CSVs in Release, the existing U55 catalogue, Python with python-docx and lxml, the local artifact-tool package and spreadsheet verification tools. The emitted workbook has 17 sheets. The M5 peak worksheet retains live arithmetic for the concrete, shear sharing and whole-pier comparisons.

The signed split at 47.4575 s remains unavailable. None of these verification commands launches or resumes an analysis.
