# Review 48 verification

[Report and tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_48/README.md) · [M5 inputs](Trial/Inputs.json) · [Signed cut receipt](Trial/Receipt.json) · [Evidence digests](Evidence.csv)

Run `python -B -X utf8 docs/validation/20261230_REVIEW48/verify48.py` with Python 3.12. The verifier reads the indexed reports, original job registration, compressed evidence, trial identities and release receipt. It checks the two horizontal components in their YX order, the signed envelope, member classifications and the cached workbook results. It requires neither a solver nor network access.

The single release archive was checked against all 295,306,016 bytes read back from GitHub. The uncompressed local history stays in the original trial folder. The archive digest is in the [receipt](Archive/L5R40_M5_Kocaeli_YX_ULS_1/trial_L5R40_M5_Kocaeli_YX_ULS_1_864c72066002.zip.verified.json).

To rebuild the tables in the original Windows study tree, run [build_tables.py](build_tables.py) from the repository root. The program requires the verified original outputs. From an empty staging directory run a copy of [build48.py](Office/build48.py) with the outputs folder as its argument, then [workbook48.mjs](Office/workbook48.mjs) with Node and the workbook library available. Use the original case IDs and compare the underlying numeric values. These steps do not dispatch a trial.

Trial 1 and its common reinforcement variant have distinct run folders. This review contains only the L5R40 Kocaeli YX addition and prior results for context. The [monitor](../../../docs/source/components/ui/trial_runs.py.md) reports live status independently of the archived results.
