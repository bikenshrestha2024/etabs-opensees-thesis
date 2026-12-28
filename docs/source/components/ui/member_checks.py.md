# Member checks and locations

[Panel](../../../../components/ui/member_checks.py) · [Tests](../../tests/test_member_checks.py.md) · [Run form](studio_damped_nltha.py.md)

The Depth650 notebook reads an indexed snapshot of finished quick checks. Select a result in Progress and peaks, then choose **Check selected run**. **All windows** clears the run and filters. The Studio file and the local reports must agree on model SHA-256. The report catalogue checks the CSV digest. The selected run uses its exact output directory name. A changed model, unknown run or absent record has no pass status.

`Panel.load` reads the table on tab selection or refresh. A red row means the recorded demand exceeds its project screen. Amber identifies a reference comparison, including first yield. Purple marks an unavailable check. An absent component has no ratio. The row detail gives the basis, caveat and original run. A time is in seconds of the original earthquake. A dash means that the source has no verified value. Coverage is per metric and location, with extra M6 Loma Prieta receiver segments. The panel has no solver or queue commands.
