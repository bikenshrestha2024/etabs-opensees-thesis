# Verifying Review 50

[Report and member tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_50/README.md) · [File hashes](Evidence.csv) · [Matched receipt hashes](Pair/Evidence.json) · [L5 force history receipt](Trial/Receipt.json)

Run `python -B -X utf8 docs/validation/20261230_REVIEW50/verify50.py` from the checkout with the Studio environment. This reads the checked-in evidence and indexed Office files offline. The verifier checks the two study identities, column-end coverage, simultaneous force balances, receipt chain, cumulative impact rows, cached workbook numbers and Studio readers. It starts no analysis.

## Scope and clocks

The [Review 49 comparison](../20261230_REVIEW49/Compare/README.md) supplied the completed L5R40 and original OutriggerBeamsT1 results. The registered Gorkha XY inputs span 41.785 to 49.285 s. Matching within one nanosecond yielded 3,011 shared states on 375 cuts. The two envelopes retain the 120 and 122 additional states respectively. Each frame has 376 paired samples. My and Mz peak gaps count column ends separately, so adding these counts would double-count some ends.

[Pair](Pair) retains the original column source hashes, end envelopes and flags. The matched GorkhaXY.json named in Pair/Evidence.json lives once in the public report folder. The L5 inventory, compressed 39,409 member rows and 4,875 signed extrema belong to one model only. The two earlier Kocaeli releases were left intact.

## Rebuilding from existing files

Use a fresh scratch directory outside all run folders. With the original Windows outputs available, call [pair50.py](pair50.py) with the existing Study49/GorkhaXY folder and scratch directory, then [impact50.py](impact50.py) with that same destination. Both commands validate the immutable source data before writing. The latter requires the completed Study46 archive readback. [note.py](note.py) and [workbook.mjs](workbook.mjs) take the scratch directory as their argument. They use python-docx and the bundled Node spreadsheet runtime respectively. Compare tables and numeric values because Office metadata can vary.

For future authorizations, retain time and paired local actions on every accepted step, including subdivisions. Verify each element's supported response and channel order before deriving ratios. [OpenSeesPy Element recorder](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html) and [eleResponse](https://openseespydoc.readthedocs.io/en/latest/src/eleResponse.html) describe these response queries. This review does not backfill unobserved states.

No numerical screen or reference here constitutes design approval. The B21 comparison requires a matching common-bar control to isolate the effect of brace and link changes.
