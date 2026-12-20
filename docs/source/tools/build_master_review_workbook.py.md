# build_master_review_workbook.py — One workbook for every review item in the repository

**Python source:** [tools/build_master_review_workbook.py](../../../tools/build_master_review_workbook.py)
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Writes one Excel file with sheets Start here (clickable list), Review index (every ID R-nnn links to its row), and one sheet per domain: ETABS side (source model, drawings), Conversion (ETABS to OpenSees mapping and materials), OpenSees side (everything after conversion), Input data, Process and tools. Each domain row links back to the index and lists other IDs with the same file or group. Items come from the review packages listed in `REVIEW_PACKAGES` (a new `TO_BE_REVIEWED/` package, and the 2026-12-11 package archived unreviewed at `archive/review_packages/20261211_TO_BE_REVIEWED/`), readiness open items and current research items; Damped NLTHA inputs (the input register), Literature sources (one row per registry source with value counts), Lots and proposals (file list with short hashes) and Agent edits (the full index). Each reviewable row carries a Decision drop-down starting at PENDING, a reviewer name, a date and a comment.

## Explicit assumptions and known deficiencies
Domains come from a fixed group table (unknown groups land in Process and tools where they are visible); no keyword guessing. Discovery and layout only. It never approves a model, signs a lot or sets approved_for_nltha, and it refuses to overwrite a file. The research items are fixed text from the 2026-12-12 session. Literature values are grouped by source, not listed one by one (about 10,000 values).
