# Workflow registry migration tests

Three solver-free regressions verify semantic ID uniqueness and continuous display order, explicit forwarding resolution (including historical Stage 17), exact literal reference matching and reverse inventory, and readiness GUI route compatibility without changing evidence row alignment. Run from the root with `python -m unittest discover -s tests -p 'test_workflow_registry_migration.py' -v`. These are not a native GUI startup or engineering acceptance test.
