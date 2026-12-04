# Workflow migration preflight tests

These solver-free tests verify the 56-to-34 map against the published archive table, case-insensitive uniqueness, restoration of earlier startup names, tracked reference scanning and CLI argument and exit-status forwarding. Run `python -m unittest tests.test_workflow_migration_preflight -v`.
