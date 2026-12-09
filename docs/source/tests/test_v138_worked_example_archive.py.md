# V138 startup and wall archive tests

Run `python -m pytest -q tests/test_v138_worked_example_archive.py tests/verify_v168_diagnostics.py`. The V138 tests verify release evidence, truncated trial status, wall return-code handling with both newline styles, and byte-verified copies. They reopen both isolated geometries through the existing history reader. [V138 audit guide](../tools/audit_v138_worked_example_archive.py.md)
