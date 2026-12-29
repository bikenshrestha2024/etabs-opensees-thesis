# Member checks and locations

For P36 NLTHA a matching indexed `TAPER17_REVIEW_28/CompositeWindows.csv` adds the signed [pier force split](../nonlinear_time_history/composite_shear.py.md) to the whole-pier row detail. The sampled time and all-step peak remain separate. An exact model, run, case, window, storey, pier and screen ratio must match. Legacy solid-RC extrapolations have no valid bar ratio. Their archived values remain in the note, and the separate whole-pier exceedance stays visible.

[Panel](../../../../components/ui/member_checks.py) · [Tests](../../tests/test_member_checks.py.md) · [Run form](studio_damped_nltha.py.md)

The Depth650 notebook reads indexed P36 results for gravity, ESM, MRSM, frame-only and NLTHA checks. Select a result in Progress and peaks, then choose **Check selected run**. **Clear filters** clears the run and filters. The Studio file and the local reports must agree on model SHA-256. The report catalogue checks the CSV digest. The selected run uses its exact output directory name. A changed model, unknown run or absent record has no pass status.

`Panel.load` reads the table on tab selection or refresh. A red row means the recorded demand exceeds its project screen. Amber identifies a reference comparison, including first yield. Purple marks an unavailable check. An absent component has no ratio. The row detail gives the basis, caveat and original run. A time is in seconds of the original earthquake. A dash means that the source has no verified value. Coverage is per metric and location, with extra M6 Loma Prieta receiver segments. The panel has no solver or queue commands.

Select one method at a time. ULS and SLS are separate filters. Only screens have a Screen D/C value. **Ref. ratio** shows a demand divided by a comparison value, such as first yield or the RC-only shear limit. Reference exceedances need review. An empty or missing check supplies no positive evidence. Results are grouped by layout, motion and member to avoid ranking dissimilar limits against one another. The two receiver subsets and whole-beam search have different coverage.

The extended table uses the indexed MethodChecks.csv for the unchanged P36 model. An older installation with only MemberChecks.csv can show NLTHA alone. Taper17 is a separate model and appears only in the separate study report. Changing methods exits the exact-run view. Only an exact NLTHA output name selects that run.

Studio selects the highest numbered ReviewChecks.csv across report roots. It verifies a single matching index entry per copy, rejects inconsistent copies, duplicate checks and active wall bar extrapolations, and preserves the reviewed signed cut note once. The legacy method and composite files remain a fallback only where no numbered review exists.
