# Workflow migration preflight tests

Three tests verify 56-to-34 mapping and case-insensitive uniqueness, tracked documentation/script/workbook reference scanning with unsupported binaries accounted for, and compatibility CLI argument forwarding, unknown-ID rejection and exit status. Run `python -m unittest tests.test_workflow_migration_preflight -v`. These are solver-free tests.
