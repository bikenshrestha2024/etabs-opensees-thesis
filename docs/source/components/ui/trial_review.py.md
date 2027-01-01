# Checks for a completed trial

The M5 Gorkha XY shortcut is restricted to the four registered comparison folders. T3 critical uses its own [local report reader](trial_t3_reports.py.md). The progress label distinguishes pending receipts, local results, missing files and a mismatched report. Ratios rounded to 1.000 stay open. T3 results never inherit an earlier M5 review.

[Module](../../../../components/ui/trial_review.py) · [Monitor](trial_runs.py.md) · [Tests](../../tests/test_trial_runs.py.md)

Double-click a completed trial or select **Member checks**. For a run with the final sizes `verdict` writes PASS, FAIL or OPEN above the table. Only deciding checks count. A comparison above 1, for example the shear of a wall as if it had no steel plate, is named *Comparison, no failure* and stands in grey at the end. The list of runs shows `short`, the verdict with the highest deciding ratio, for example *PASS · highest 0.776*. Amber marks comparisons above one or missing data. The sampled column check uses axial force and both moments at the same time. Clear **Above 1 or missing** to view every group. A blank ratio means the member is absent or the evidence is missing, as indicated in the Result column. Select a row to read its basis.

Each check names its clause in the column **Code or source**. Select a line to read the limit, the document, its authors and the DOI below the table. The filters choose member and result. The list is [check_sources](../validation/check_sources.py.md).

The viewer verifies the indexed TrialSources table, four file hashes for the chosen run and the checks and column tables in the report index. A mismatched run, active case or incomplete receipt has no final results. The Excel and Word buttons check each file before opening it. New trials need their own indexed binding after the interval has been audited.

For M5 Kocaeli, both axes use the complete member table published in Review 48. The paired column histories come from Reviews 46 and 49 for XY and YX respectively. Do not add the sampled interaction to the count of original references. The 1700 mm sensitivity uses unchanged force tuples and is excluded from the installed section results.

## Completed interval update

The reader also indexes T1_INTERACTION/ClosedRuns.csv and ClosedChecks.csv. It verifies file digests, variant path, run identity and the four local receipts before offering a detailed view. The progress labels separate over-limit screens, reference groups above one and evidence gaps. A missing receipt stays unresolved. The live M5 comparison remains available for a newly completed unindexed Gorkha run.

T1 critical uses a separate `Critical` variant under `OutriggerBeams/T1/Critical`. A common Kocaeli receipt cannot supply results for this variant even if all four local receipt files match.

## Review 52

The current catalogue includes the separate B21 Gorkha XY result. It verifies the pinned identity, indexed checks, summary counts, concurrent plate interaction and sampled column interaction. A local match requires the B21 path and all four receipts. Both Office buttons verify Review 52 before opening it. The historical reader still reproduces the eight Review 51 intervals.

## Review 61

The local detail line shows the declared plate reference. This distinguishes a change of comparison basis from a change of response.
