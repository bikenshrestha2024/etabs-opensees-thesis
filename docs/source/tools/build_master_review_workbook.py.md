# build_master_review_workbook.py — One workbook for every review item in the repository

**Python source:** [tools/build_master_review_workbook.py](../../../tools/build_master_review_workbook.py)
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Writes one Excel file with sheets Start here, Review items (TO_BE_REVIEWED package items, readiness open items, current research items), Damped NLTHA inputs (the input register), Literature sources (one row per registry source with value counts), Lots and proposals (file list with short hashes) and Agent edits (the full index). Each reviewable row carries a Decision drop-down starting at PENDING, a reviewer name, a date and a comment.

## Explicit assumptions and known deficiencies
Discovery and layout only. It never approves a model, signs a lot or sets approved_for_nltha, and it refuses to overwrite a file. The research items are fixed text from the 2026-12-12 session. Literature values are grouped by source, not listed one by one (about 10,000 values).
