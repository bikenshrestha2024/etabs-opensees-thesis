# components/model/readiness_workbook.py

Exports every nonlinear-readiness check into one Excel workbook so each can be reviewed individually in one place.
Main workbook sheets: `Review checklist`, `Workstreams` (dashboard status and claim problems), `Values in use`, `Missing inputs`, `Open items`; also `Review checklist` (check, evidence status, evidence found, draft confirmed, reference, reviewer, date, row status, notes),
`Evidence files` (path, SHA-256, size, model identity) and `Model identity`.

The checklist links each of the 16 readiness checks to its own worksheet.
Individual sheets show the saved evidence, identity status and review fields.
Enter reviewer notes in the checklist to see them on the linked detail sheet.

Row status is `OPEN`, `PLACEHOLDER_ENTRY` (reference or reviewer of 3 characters or fewer, such as "a"), `INCOMPLETE_REVIEW` or
`READY_FOR_SIGN_OFF`. It never ticks a check, sets a reviewer or approves a model for NLTHA. Refuses to overwrite an existing file.
GUI: readiness window button "Export review workbook (Excel)". [REF software rule; no external source]
