> **MANDATORY FIRST READ:** Before any edit, read `AGENTS.md`, [the current 32-support/44-mesh and gravity/NBC load-purpose contract](READ_FIRST_PHYSICAL_MODEL_CONTRACT.md), and `.agents/skills/etabs-opensees-read-first/SKILL.md`. This supersedes *historical descriptive* classifications of 76 mapped base nodes as 76 physical foundations. Full gravity benchmark is 1.0D+1.0L; seismic weight uses NBC 105:2025 §5.2/Table 5-1 separately. Preserve native evidence and all existing engineering gates.

# Canonical cross-agent research engineering contract
Status: governance policy; not structural verification. Existing `AGENTS.md`, established decisions, source guides, and existing agent skills remain in force and must be merged rather than overwritten.

## Before ANY edit
1. Read `engineering/migration/README.md`, `docs/programs/00_PROGRAM_INDEX.md`, and the relevant active module guide; search existing functions, aliases, tests, issues, and PRs before creating a file.
2. Classify candidate as EXISTING / EXTEND / REPLACE_WITH_MIGRATION / NEW_WITH_JUSTIFICATION. Maintain `engineering/registry/CANONICAL_MODULES.csv`; do not create `*_latest.py`, `*_fixed.py`, or version-numbered active source duplicates.
3. Record git base SHA, exact changed paths, user-preserved files and test plan; make an isolated branch/PR for nontrivial changes.
4. Verify actual numerical source and source EDB/workbook identity; do not invent material/earthquake/reference numbers.
5. Never silently change load/mass, pier/opening treatment, frame overlap, units, stiffness or accepted research decisions. Distinguish solver success, ETABS equivalence, component validation, and code acceptance.
6. Test the smallest affected unit, then integration and engineering gates where available; report native Windows/ETABS and full-model tests as PENDING unless actually run.
7. Save reproducible manifests, optional evidence and missing-file lists. Do not upload confidential models, personal paths, credentials or unlicensed full texts.
8. Record actual editor/tool in `engineering/agent_edits/` when changes are made; unknown providers are UNKNOWN, never inferred from Git commit author.
9. Coordinate with other AI tools through [agent_edits/HANDOFF.md](../agent_edits/HANDOFF.md): read it and the edit index, claim files, record the edit, regenerate `agent_edits/INDEX.*`.
10. Do not merge major reorganization without compatibility, regression, security and human engineering review.

Read `ENGINEERING_GATES.md`, `MODULE_BOUNDARIES.md`, `PROVENANCE.md`, and `AI_ATTRIBUTION.md` only when those topics are touched. Platform rules and verified source evidence always take precedence over repository suggestions.

## Performance and uniform documentation
Apply the [repository-wide performance and documentation standard](../../KNOWLEDGE_BASE/03_UI_PERFORMANCE/README.md) to every new or materially edited active module. Preserve precision and physical contracts, require measured output equivalence, retain the `[REF ...]` citation convention and source guides, and keep archived evidence immutable.

## Literature values and NLTHA
See [LITERATURE_VALUES_AND_NLTHA.md](LITERATURE_VALUES_AND_NLTHA.md): one callable value module, one source per component, regenerate registers, test, merge and push order, and the NLTHA run gates.
