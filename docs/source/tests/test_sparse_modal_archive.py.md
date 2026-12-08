# V160 sparse modal archive tests

Run `python -m pytest -q tests/test_sparse_modal_archive.py`. The tests distinguish the three archived modal logs, check the V167 digest with both checkout and release line endings, and verify byte-identical publication. They also exercise failed publication on changed input and refusal to write inside the source archive. [Audit guide](../tools/audit_sparse_modal_archive.py.md)
