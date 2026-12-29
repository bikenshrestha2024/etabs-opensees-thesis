# Reproduce Review 38

[Read the decisions and tables](/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38/README.md). The compact checks below operate on committed data with no solver, queue or network access. Use Python 3.12 with assertions enabled. Devices uses psutil on Windows.

```
python -B docs/validation/20261229_REVIEW38/verify38.py
python -B docs/validation/20261229_REVIEW38/Devices/verify.py docs/validation/20261229_REVIEW38/Devices/Pair
```

Evidence.csv lists SHA-256 and byte counts for the deliverables and their calculation inputs in this review, excluding the manifest itself. The last two Chi-Chi YX ZIP, workbook and report receipts appear in the release folder under Receipts.csv. Windows.csv identifies the model, input and verified ZIP for every window. The two new completion records came from the native run folders while the dispatcher was paused. The status file was left untouched. No extra job was launched.

## How the comparison was made

1. Preserve the 1,821 displayed Review 37 records. Read the M5 and M6 Chi-Chi YX completion markers, inputs and peak histories, require the correct 4 s diagnostic gates and join 63 new member results. Raw legacy extrapolations are excluded by the established Studio display logic. The original RC bar calculation remains a coverage gap wherever its input is inapplicable.
2. Check ordered RC and plate nodes, shell construction, material parameters and reinforcement rescaling in exported OpenSees commands. The geometry does not include a calibrated independent connector slip response.
3. Align native clocks and signed wall histories, checking SHA-256, unique float32 sample identities and monotonic order. Take an explicit contemporaneous tuple first. Reconstruct RC only for a time and force match with a known link force. Use envelopes as bounds elsewhere. Apply the project multiplier to the whole pier separately. The ledger preserves missing components.
4. Verify links and diagonals, tube envelopes and simultaneous apex forces, and dashpot work. See [coupling](Coupling/README.md), [braces](Braces/README.md) and [dampers](Devices/README.md). Only the cumulative 42-window tables are distributed when a 40-window subset existed. The earlier baseline is retained under Review 37. Blank archive fields in the intermediate tables reflect the local completion snapshot. Use the final Windows.csv and Receipts.csv for release hashes.
5. Resolve IFC product identities through rectangular swept solids. Check every centred plate and both skin offsets. Mapping.csv.gz contains existing GUIDs and marks the hypothetical U55 dimensions as held. The parser is specific to these exports. It cannot determine actual restraint, anchor forces or construction clearances.

## Source files and reruns

Native re-extraction requires the original sibling outputs tree, including Study37, U55, Study33, the secured model exports and the P36 response histories. No records of ground motion or private workspace paths are added here. The scripts document the extraction on the frozen queue snapshot. Use a separate working copy because the scripts expect the old directory structure and assert the expected sets.

* Under outputs/Study38, addtwo.py constructs identifiers for the two Chi-Chi completions. inspect_panels.py accepts a source CSV plus an empty output directory. Run once on U55_AUDIT/Sources40.csv into Base and once on Extra.csv into Extra. partition.py produces the signed cut ledger, high-demand samples, coverage and location summaries.
* gather.py uses the frozen Study37/P36 extractor as a template. It admits the two completed histories even when the dispatcher still lists them as running. The P36 folder here gives the adapted extractor. The earlier and newer sets must be disjoint before merging. Raw member output is available in the per-window archives.
* The component notes list their individual commands. Local extraction uses Braces/Tables42, Coupling and Devices/Pair. compile38.py creates the Studio and workbook inputs in Office/Release. geometry.py checks existing IFCs and the ideal plate. matrix.py recomputes the 49 NLTHA summaries and carries forward frozen linear rows. Copy U55_AUDIT/Settings.csv into Office/Release/ElasticSetup.csv. The final archive receipts supersede local snapshots.
* In Office, report.py creates the workbook source and Word report. render.mjs takes the installed spreadsheet runtime dependency path. pack.py takes the spreadsheet skill directory. The archived verifier checks the exported Office packages, including formula caches. Re-rendering requires the original document and spreadsheet toolchain.

Only prior analyses and algebraic sensitivity calculations are included. These scripts do not grant a release, replace a missing analysis with a calculated percentage, or modify any Studio inputs.
