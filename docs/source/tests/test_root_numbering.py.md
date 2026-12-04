# Root-numbering regression fixtures

`tests/test_root_numbering.py` uses temporary directories and the existing active repository inventory. Tests verify missing numbers, short aliases, invalid names, unregistered paths, case-insensitive collisions, missing registered paths, launcher-table order and links, and strict CLI exit codes. Run `python -m unittest discover -s tests -p 'test_root_numbering.py' -v` from the root. See the [audit guide](../tools/audit_active_repository.py.md).
