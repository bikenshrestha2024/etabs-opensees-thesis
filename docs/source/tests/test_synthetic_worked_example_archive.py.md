# V133 synthetic time-history archive tests

Run `python -m pytest -q tests/test_synthetic_worked_example_archive.py tests/test_worked_example_archive.py` from the repository root. The focused tests check V133 release identity and all six histories, preservation of adjacent recorder metadata, separate viewer scopes and rejection of invalid history data. The V132 suite checks the refactored archive publication path. [Audit guide](../tools/audit_synthetic_worked_example_archive.py.md)
