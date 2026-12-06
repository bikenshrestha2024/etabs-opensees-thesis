# Root-numbering regression fixtures

`tests/test_root_numbering.py` uses temporary directories and the active repository inventory. Tests cover missing numbers, invalid and unregistered paths, case-insensitive collisions, program index order, guides linked to the wrong launcher, and strict CLI exit codes. The launcher README fixture checks that a link to the program index works and that a copied launcher row and broken link are flagged. Run `python -m unittest discover -s tests -p 'test_root_numbering.py' -v` from the root. See the [audit guide](../tools/audit_active_repository.py.md).
