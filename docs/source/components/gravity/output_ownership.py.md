# Gravity output ownership — source documentation

**Source:** `components/gravity/output_ownership.py`  
**Status:** Implementation-level output-routing contract; does not certify native ETABS/OpenSees agreement.

## Purpose

Every *new* gravity file belongs to the selected model's single `02_GRAVITY/RUNS/<model-name>` workspace. Within it:

- `00_INDEXES/`: SHA-verified case registry, latest upload pointer, and small evidence pointers. **No duplicated plots**.
- `01_LOGS/`: GUI action log. Actual solver logs remain with individual solved cases.
- `02_RESULTS/<strategy>/<load-profile>/<timestamp>/`: one immutable full solver run per support strategy, with its JSON, Python runner, logs, Excel and plots. Individual runs are not overwritten.
- `03_EXCEL/`, `04_FIGURES/`: reserved for future stage-level summary exports; do not duplicate existing case artifacts to populate them.
- `05_COMPARISONS/`: timestamped 32/76/97 comparison and two-condition sensitivity runs.
- `06_REVIEW/`: source restraint and native-equivalence preflight reports.
- `07_EXPORT_ZIP/Gravity_Evidence_Upload/`: independently versioned evidence packages; package content necessarily copies files into a ZIP, but the registry no longer copies preview plots.

## Physical source and acceptance

`SCENARIOS` are **different boundary-condition models**, not copies of a single result:

1. `ETABS_NONZERO_REACTION_DIAGNOSTIC` = primary 32 physical foundation supports (historical identifier retained); the other 44 mapped wall mesh points require independently verified edge/constraint transfer, not added foundations. This is **not automatically** native ETABS equivalence.
2. `ETABS_SOURCE_SUPPORTS` = 76 mapped-point restraint sensitivity configuration, not 76 physical foundations.
3. `CONTINUOUS_WALL_BASE_FIXED` = 97-node fixed wall-base sensitivity.

The registry binds source model hash, input fingerprints, support-set identity, gravity load profile, and exact response SHA256. The output library must not combine or select cases based on matching load totals alone.

## Migration policy

Old `OpenSees_Analysis_Results`, `02_GRAVITY/<support strategy>`, legacy root indexes and `REVIEW_SNAPSHOTS` are **read-only compatibility evidence**. Do not automatically remove, move, hard-link or repackage them as fresh runs. New organized case indexes store one JSON pointer to the source response and do **not** create duplicate PNG folders. Native Windows test must verify GUI output location, historical reads, 32/76/97 case selection and source SHA consistency before merging.

Use `tests/test_gravity_single_owner_layout.py` and the existing gravity evidence/registry tests. The output routing controls no numerical model properties and implies no NBC 105 certification.
# Saved rebuilds and their gravity workspace

The original export keeps `02_GRAVITY/RUNS/<model-stem>`. A model under `02_MODEL/REBUILDS/VERIFIED_CLEAR_BEAM/<rebuild-id>` uses the sibling workspace `02_GRAVITY/RUNS/<model-stem>__<rebuild-id>`. New runs, comparisons, reviews and ZIPs use that workspace. A saved case in the legacy shared workspace can be reopened only after the selected model path, all model input fingerprints and the exact result digest are verified.

Within each gravity workspace, `05_COMPARISONS` contains derived plots and tables, `06_REVIEW/Gravity_Evidence` contains expanded evidence, and `07_EXPORT_ZIP` contains archives. The navigation pointer keeps the result digest and links to its actual registry. These paths let existing solver runs and historical ZIPs remain readable in their original locations.


## 2026-12-05 — gravity index destination guard

The index helper checks the complete canonical filename and its ancestors before returning a read/write path or creating the directory; linked legacy flat indexes are refused rather than followed. Dot aliases and trailing dots are rejected before directory creation. Regular canonical precedence and regular legacy fallback are unchanged. This is a preflight guard, not protection against concurrent replacement, hard-link aliases or all Windows reparse points. Baseline `49324f2af841272f706efdd29c51a02ef02409c5`, complete owner blob ba2848f29266f8fae32c5820620945c3bee799a3 copied and verified locally. Actual filesystem tests on copied owner: RED 8 assertion failures across five methods, GREEN all five passed, compilation passed. Actual repository regressions added; exact CI and Windows runtime pending. No physical or numerical model changes.

On Python 3.12 and later, the same guard checks Windows directory junctions
before resolving a gravity destination. A junction in `00_INDEXES` or one of
its ancestors stops the operation before it creates an index directory.
