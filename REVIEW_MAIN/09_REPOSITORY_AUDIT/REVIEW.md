# Repository audit review

## Layout and component catalog publication · 2026-12-07

The repository layout audit and component README catalog previously wrote directly to their requested JSON paths. Both now use the shared atomic publisher, so a failed write or replacement leaves an earlier report readable. The output paths follow the shared checks for symbolic links and detectable Windows junctions. JSON escaping preserves filesystem names containing undecodable bytes. The catalog still publishes complete diagnostics when `--check` finds stale links and returns exit code 2. [Publication contract](../../docs/source/components/inputs/output_contract.py.md) · [Audit verification](../../engineering/agent_edits/2026-12-07/09-layout-catalog-publication.json)

The two JSON reports each stand on their own. The integrated and cross-module audits have separate multi-file report writers. Review those bundles for consistency across a failed refresh of individual reports. Native engineering and independent semantic review gates remain open.

## Active inventory publication · 2026-12-07

The active inventory used separate reads for the source it parsed and the SHA-256 it reported. A save between the two reads could put the symbol list and digest out of agreement. Each entry now uses one byte snapshot for both operations. The report identifies its `WORKING_TREE` scope and records the checkout's Git HEAD when available. Use the per-file hashes to identify inspected contents and the pinned discovery report when a review requires immutable Git data. [Active inventory guide](../../docs/source/tools/audit_active_repository.py.md) · [Pinned discovery guide](../../docs/source/tools/repository_semantic_discovery.py.md)

The `--output` path still accepts a new or existing JSON report. The shared atomic writer publishes the report after serialization, and a failed replacement preserves the prior report. A strict gate failure can still produce a complete diagnostic report and return exit code 2. The regression checks cover both cases. [Findings and verification](../../engineering/agent_edits/2026-12-07/09-repository-audit-publication.json)

## Historical checkpoint

The November review records its original Git baseline, discovery counts, dated findings, reviewed source samples and scientific gates. Static inventory counts and audit publication checks establish software evidence. Native solver, source-model equivalence and engineering approval still require independent evidence. [2026-11-16 checkpoint](20261116/README.md)
