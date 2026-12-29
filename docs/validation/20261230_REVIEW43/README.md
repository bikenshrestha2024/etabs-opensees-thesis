# Review 43 evidence

Run `python -B docs/validation/20261230_REVIEW43/verify43.py` from the root of this revision with Python 3.12 and assertions enabled. This checks the manifest, index, prior rows, signed shear balance, device pairing, trial identities, workbook caches and Word tables offline. The verifier reads the 133 unchanged diagnostic cards and work order in Review 42. It does not launch analysis.

## Provenance

* The P36 M3 and M4 Kocaeli XY releases contain the original solver outputs and individual spreadsheets and reports. Receipts.csv binds six assets. Windows.csv and Sources.csv extend the 45 previous intervals without changing them. Keep the eight early histories with limited channels visible.
* Study42 acquisition and recorder programs are preserved in [Review 42](../20261229_REVIEW42/). Acquisition contains the compact results from the release-verified merge. Audit retains per-layout channel, brace and shear checks. Forces.csv distinguishes the maximum absolute shear cut from the maximum pier ratio cut. DevicePairs.csv compares 20 physical tags. The 0.02 s member samples and the accepted-step series have different time bases.
* Prereq, inspect_inputs.py, compare43.py, Tables and Office preserve source-host replay code. They depend on the existing study tree and are separate from the offline verifier. The prerequisite table preserves the elastic header stiffness label. The wall section assembly separately calls wall_steel_plates.net_concrete for a plated wall. The 600 mm dimension includes the plate. Never add steel to 600 mm of concrete in shear recovery.
* The two Studio catalogs use the existing assignment models. Review 43 changes evidence only. The 28 original and eight supplemental IFCs remain identified by their original hashes. The diagnostics use equal Cd at both M6 levels. Inspections.zip contains 112 additional input receipts. The two M6 Kocaeli receipts in Review 42 are reused by digest. All 114 solver input inspections record no new response. Pending L5 results stay separate from P36.

The project uses [OpenSeesPy element responses](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html) with explicit channel and clock checks. The present results are short-window numerical screens for the thesis.

## Storage estimate

At the 0.0025 s nominal step, 850.5 s across 133 windows plus initial states produces 340,333 records. Each signed record contains one time and 375 × 24 actions in 64-bit form. This consumes 22.82 GiB before any extra substeps. Using 414,339,921 bytes per window from the finished M4 P36 directory as a rough allowance for the other output gives a combined estimate of 74.15 GiB. With 102.85 GiB free at the review and the 18 GiB reserve, about 10.70 GiB would remain above the reserve. This estimate includes the first trial and excludes future reports, other processes and archives. Recheck actual usage after each completed trial and retain the storage gate.
