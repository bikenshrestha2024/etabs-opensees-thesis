# Thesis knowledge base — what / when / why / how / where / which / who

Use this index to find current ETABS and OpenSeesPy workflows, source owners, evidence requirements and output locations.

## Start here

- [07 — Thesis review backbone](../07_REVIEW_MAIN/README.md) — numbered directory gateway for all discrepancy and independent verification cases; original REVIEW_MAIN records remain authoritative.

- [Workflow cards (CSV)](01_WORKFLOWS/WORKFLOW_CARDS.csv) — fifteen code-linked modules with all requested questions, owner roles, prerequisites and acceptance gates.
- [Folder architecture](02_REPOSITORY_STRUCTURE/README.md) — where files belong, canonical location, how to add new files safely and what must not move.
- [UI speed and accuracy](03_UI_PERFORMANCE/README.md) — background evidence hashing, stale results, feedback and native solver speed gates.
- [Physical engineering checks](04_ENGINEERING_GATES/README.md) — separation of numerical, source, material and code status.
- [Coordinated operations and code-amendment gate](06_COORDINATED_RUNBOOK/README.md) — source-to-solver workflow, owner roles, review statuses and 2025 IS 16700 amendment check.
- [Knowledge ownership and update policy](05_PROVENANCE_OWNERSHIP/README.md) — source, reviewer responsibilities and explicit gaps.
- [Knowledge map audit](../tools/audit_knowledge_map.py) — offline machine-readable paths and completeness checks, without importing OpenSees or disclosing private inputs.

## Usage

1. Choose the task in the [workflow CSV](01_WORKFLOWS/WORKFLOW_CARDS.csv).
2. Open the exact canonical source and guide in the row.
3. Before changing a model, follow the evidence/acceptance gate and source hash.
4. Run the prescribed launcher from [the existing canonical launcher index](../docs/programs/00_PROGRAM_INDEX.md); do not choose by root filename sorting.
5. Record failed steps and differences in [REVIEW_MAIN](../REVIEW_MAIN/07_TIME_HISTORY/20261112_KOBE_LINEAR_PARTIAL_BATCH_AND_PERFORMANCE_REVIEW.md), preserving previous evidence.
6. Run the navigation audit after changing a workflow card or its source or guide path.

## Navigation audit

```sh
python tools/audit_knowledge_map.py --json-out audit/knowledge-map.json
```

The audit prints JSON to stdout. `--json-out` writes the same fields to a local file under the ignored `audit/` directory in this example. `PASS_NAVIGATION_ONLY` means the cards and their paths passed validation. `INVALID` means the report contains register or link errors. Both statuses include card counts, missing paths and errors. Exit codes are `0` for a navigation pass, `1` for an invalid register and `2` for a command or report destination error. [Audit source guide](../docs/source/tools/audit_knowledge_map.py.md)

Keep original project EDBs, Excel inputs, unlicensed PDFs and SeismoMatch sessions private. The X-only first-step core-wall failure remains open. [Tracked matched waveform verification](../Input_Records_V141/README.md) · [Engineering acceptance gates](04_ENGINEERING_GATES/README.md)
