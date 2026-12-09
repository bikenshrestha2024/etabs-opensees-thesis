# V132 worked example archive regression tests

Run `python -m pytest -q tests/test_worked_example_archive.py` from the repository root. The tests check the release inventory, sidecar discrepancy, scope of the saved analyses, standard index and byte-verified copies. They also check rejection of modified evidence, failed publication status and protection of both archive locations. [Audit guide](../tools/audit_worked_example_archive.py.md)
