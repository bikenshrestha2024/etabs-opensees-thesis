# V141 slab load-path archive tests

Run `python -m pytest -q tests/test_v141_worked_example_archive.py tests/test_v141_slab_benchmark.py`. The archive tests verify the archived workbook against the validation note, reject a misdirected nodal formula and check that managed copies preserve the files and their hashes. [V141 archive audit](../tools/audit_v141_worked_example_archive.py.md)
