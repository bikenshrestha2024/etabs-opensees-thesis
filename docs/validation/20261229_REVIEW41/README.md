# Recheck the Kocaeli XY supplement

Run these commands from the project root using Python 3.12 with assertions enabled. They only read archived data.

```text
python -B docs/validation/20261229_REVIEW41/verify41.py
python -B docs/validation/20261229_REVIEW41/verify_extract.py
```

[Review 41](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_41/README.md) contains the tables and reports. [The M0 page](../20261227_DEPTH650_4000/QuickResults/Runs/05_M0_Kocaeli_XY/README.md) links the completed diagnostic. Preserved.csv records byte counts and hashes for the three prior tables. Receipts.csv in the report folder contains the new release assets. Earlier receipts remain in their original reviews.

PeakLedger.csv contains 375 sets of simultaneous signed forces at each cut's maximum absolute total shear. SignedPeaks.csv.gz stores the separate sampled interaction and shear envelopes with their controlling states. The interaction reference uses the 345 MPa study assumption, 0.9 factor and shear-reduced stress. The whole-pier screen uses 1.3 times absolute total shear over 0.9 × 0.6 × 345 MPa × plate area. These are study comparisons. Do not combine extrema from different times or transfer the M0 plate share to M5.

BeamStrains.csv.gz preserves 3,300 segment peaks. BeamPeaks.csv groups them into 750 physical beams. BeamSources.csv and Crosscheck.csv document source checks. The extraction and Office generation scripts preserve the local workflow and depend on the original sibling study directories. Use the two offline verifiers above to check this release without a solver, live queue, or local project outputs.
