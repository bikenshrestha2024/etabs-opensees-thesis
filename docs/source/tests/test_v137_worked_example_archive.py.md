# V137 literature example archive tests

Run `python -m pytest -q tests/test_v137_worked_example_archive.py tests/test_literature_demo_evidence.py`. The tests verify release identity, both saved histories and their viewer readback, managed output layout and the archived teaching and smoke-check scopes. They reject a changed AT2 sample and inconsistent absolute acceleration. [Audit guide](../tools/audit_v137_worked_example_archive.py.md)
