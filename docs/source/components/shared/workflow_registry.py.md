# Workflow navigation registry

`components/shared/workflow_registry.py` is the shared navigation owner for the existing numbered launchers. `OPERATIONS` defines immutable semantic IDs, proposed continuous display numbers, phases, current paths, and forwarding names. `LEGACY_CANONICAL` derives the existing index without changing historical numeric labels. `resolve_launcher` resolves exact semantic IDs or historical filenames, not bare numbers, and never executes a launcher.

The source review found that 17_BUILDING_FULL_NONLINEAR.py forwards to the same exploratory GUI as 15_BUILDING_NONLINEAR_TRIAL.py. Stage 18's historical full-building alias forwards through 17. Preserve both filenames until consumer migration, but do not claim an independent production solver. There are 34 independent navigation operations and 22 forwarding filenames, including the three operations absent from the old index. The 01–34 display order is proposed, not a physical renaming or mandatory dependency sequence. The frozen earlier 01–35 baseline remains immutable.

The readiness workflow's nine evidence rows retain their original evidence order and route names, now resolved by stable IDs. Existing engineering ownership CSV and physical analysis-stage identifiers have different purposes and are unchanged. No physical model, solver, numerical settings or scientific evidence is changed.

Tests: `python -m unittest discover -s tests -p 'test_workflow_registry_migration.py' -v`.

`proposed_migration()` returns all 56 current and historical names mapped to the proposed 34 paths. It rejects case-insensitive collisions and cross-owner overwrites. Proposed names do not become executable until migration. See [compatibility CLI](../../tools/run_workflow.py.md).
