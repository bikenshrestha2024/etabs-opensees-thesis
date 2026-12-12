# components/model/readiness_workbook.py

Exports every nonlinear-readiness check into one Excel workbook so each can be reviewed individually in one place.
Main workbook sheets: `Review checklist`, `Workstreams` (dashboard status and claim problems), `Values in use`, `Missing inputs`, `Open items`; also `Review checklist` (check, evidence status, evidence found, draft confirmed, reference, reviewer, date, row status, notes),
`Evidence files` (path, SHA-256, size, model identity) and `Model identity`.

Row status is `OPEN`, `PLACEHOLDER_ENTRY` (reference or reviewer of 3 characters or fewer, such as "a"), `INCOMPLETE_REVIEW` or
`READY_FOR_SIGN_OFF`. It never ticks a check, sets a reviewer or approves a model for NLTHA. Refuses to overwrite an existing file.
GUI: readiness window button "Export review workbook (Excel)". [REF software rule; no external source]
