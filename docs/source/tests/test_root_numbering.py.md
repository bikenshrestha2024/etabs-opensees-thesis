# Root-numbering regression fixtures

`tests/test_root_numbering.py` uses temporary directories and the existing active repository inventory. Tests verify missing numbers, short aliases, invalid names, unregistered paths, case-insensitive collisions, missing registered paths and strict CLI exit codes. It does not run ETABS, OpenSees or any numbered launcher. Run `python -m unittest discover -s tests -p 'test_root_numbering.py' -v` from the root. See [audit guide](../tools/audit_active_repository.py.md).
