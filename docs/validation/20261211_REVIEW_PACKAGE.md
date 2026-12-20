# Review package builder (2026-12-11)

> **Archived 2026-12-20.** The package built on 2026-12-11 was moved, unreviewed, to [archive/review_packages/20261211_TO_BE_REVIEWED](../../archive/review_packages/20261211_TO_BE_REVIEWED/README.md) during Phase 3 de-duplication: 20 of its 26 items were copies of repository files, and one copy was already out of date. See [archive/review_packages](../../archive/review_packages/README.md). The builder is unchanged; a new run still writes `TO_BE_REVIEWED/`.

`python tools/build_review_package.py --out TO_BE_REVIEWED --scratch <run scratch dir>` copies every item to be reviewed into `TO_BE_REVIEWED/files/` and writes `REVIEW_INDEX.xlsx` (hyperlinks to the copies), `.docx` and `.json`. Each row records what, how, where, when, why, whose, values and review points, plus a PENDING decision and comment column. Nothing is marked approved. Results are exploratory only. Hub: [00_NLTHA_WORKFLOW_HUB.md](../00_NLTHA_WORKFLOW_HUB.md).

Layout (rebuilt 2026-12-11): numbered folders per topic (`01_FVD_dampers` to `07_Governance`), `visuals/` (6 PNG figures), `index.html` dashboard, `REVIEW_INDEX.xlsx` (sheets: Review index with hyperlinks, FVD devices, Run results, Open items, Figures), `REVIEW_INDEX.docx` (with figures) and `REVIEW_INDEX.json`.

The `.xlsx` is generated and not tracked (the repo keeps distributed workbooks under `excel/` with a hashed catalog, enforced by `tests/test_excel_publication.py`). The same sheets are tracked as `tables/*.csv`.
