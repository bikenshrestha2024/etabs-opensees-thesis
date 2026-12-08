# V150 archive audit tests

Run `python -m pytest -q tests/test_material_validation_archive.py` from the repository root. The tests check report consistency, byte-identical managed copies, workbench reopening, wall plot lookup, and refusal to publish invalid evidence or write into the source archive. [Audit guide](../tools/audit_material_validation_archive.py.md)
