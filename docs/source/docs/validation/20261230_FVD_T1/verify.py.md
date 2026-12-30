# Verify the Trial 1 damper comparison

[Verifier](../../../../validation/20261230_FVD_T1/verify.py) · [Plate calculation](plate.py.md)

Run in Python 3.12 from the checkout or the downloaded folder. This standard-library check reads the published evidence without opening a solver, writing files or changing the queue. Assertions must be enabled.

```powershell
python -u -B -X utf8 docs/validation/20261230_FVD_T1/verify.py
```

The published check requires the indexed FVD_T1 folder and the earlier FVD_M246 folder for the 188 element assignments. It rejects duplicate index entries, unindexed documents, missing files and changed hashes. It checks the seven workbook sheets, formula count, decision values, error cells and key Word references.

For a local review before indexing, use the following form.

```powershell
python -u -B -X utf8 docs/validation/20261230_FVD_T1/verify.py --work ../outputs/FVD_T1
```

This reads the 16 CSV files in Results, MembersFinal and Plate. It uses the original indexed assignments, bypasses the pending report index and checks the local workbook and Word note if present.

## What each check establishes

- Compare M2, M4 and both levels of M6 with the saved model identities, period, modal mass, installed brace counts and 80 damper tags. The two M6 levels share the building response. The 576 floor rows represent 432 full motion tests of the reduced model.
- Recreate the governing force, speed, piston travel and energy cases at each level. Include both Kocaeli orientations at the nominal setting. Verify the 19 half-step tests and recompute the changes for all 26 floor rows.
- Recalculate project margins from the 20 finished M2 histories and verify the matched 5.50 s interval. Terminal travel in the building and piston movement in the reduced model have separate checks.
- Keep the 23 numerical screens, 18 comparisons, four coverage gaps and absent brace distinct. Confirm the sampled interaction at 900 column ends and the five samples above unity on column 193.
- Recompute signed shear sums and interaction terms from the 28 flagged plate cuts. Compare floor counts, signed peaks and the fixed-force thickness sensitivities with the layout summaries.

This check concerns consistency of the dated evidence. It cannot infer all-step member data from 276 samples, or show how a building with changed sections would respond. See the plate calculation for the separate checks against the original signed histories.
