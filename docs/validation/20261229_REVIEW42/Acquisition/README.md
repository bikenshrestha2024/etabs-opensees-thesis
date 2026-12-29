# Kocaeli XY and YX diagnostic acquisition

Run from the repository root with the existing etabs_env312 interpreter. The scripts read completed P36 runs and verified local files. They launch no analyses and access no network. Keep the prior reports intact. Every destination below must be a new directory underneath ../outputs/Study42/Acquisition.

```powershell
$python = 'D:/condaenvs/etabs_env312/python.exe'
$acq = '../outputs/Study42/Acquisition'
$prior = 'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_41'
& $python -B -X utf8 "$acq/acquire.py" M2 XY M2_XY
& $python -B -X utf8 "$acq/acquire.py" M1 XY M1_XY
& $python -B -X utf8 "$acq/merge.py" $prior Merged42 M2_XY M1_XY --require-release
& $python -B -X utf8 "$acq/verify.py" "$acq/Merged42"
```

Use only the completed additions in that invocation. A single input is enough. A new isolated P36 run is identified by the matching Study42/Kocaeli/<layout>_<direction> reservation and preflight identity. A frozen queue result is identified from the original log. Both require a completed diagnostic and all source hashes. Acquisition checks the official timing, orientation, matched inputs, model, design, integration clock and finite channels before adding reviewed rows. A duplicated case or missing recording prevents a verified result.

The individual extracts append their own rows to a fixed Review 41 prefix. The merge command reads only their additions, verifies them against the prior model identifiers and appends them to the selected previous review. Supply a reviewed report directory with entries in REPORTS/INDEX.csv or a prior verified merge directory. Prior history tables retain their exact byte prefixes. NewChecks, Motion, CaseStoreys, Storeys, Solver, coverage and other diagnostics describe only the newly included cases. The merged Motion table includes layout and run. The Receipts table adds orientation. Use --require-release for publication, after the existing independent release workflow has verified all three asset receipts per new case. Omitting that flag permits local preliminary checks with pending archive fields.

For a regression check use acquire.py M0 XY <fresh-name> --replay. It verifies 16 outputs against the published Review 41 files including both compressed tables. Merge that replay only into Review 38. Adding it to Review 41 is correctly rejected as a duplicate.

Interpretation remains conditional on the original P36 model. Separate peak total shear tuples from the sampled signed plate interaction history. The 55 mm columns are fixed-force sensitivities. They cannot establish revised building response. A reference above 1, missing RC calculation and over-limit screen have distinct meanings. No full-record acceptance is implied.
