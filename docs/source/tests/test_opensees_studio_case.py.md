# Saved assembly selection tests

Temporary saved assemblies exercise exact input hashing, a successful legacy local launcher bundle, explicit rebuild selection, the V156 review boundary, and import receipts. The tests also cover incomplete imports, failed reports, stale configurations, unexpected units, invalid node references, linked input files, and out-of-case role script paths. Synthetic role scripts fail if executed to exercise the reader boundary.

```sh
python -m pytest -q tests/test_opensees_studio_case.py
```

[Test source](../../../tests/test_opensees_studio_case.py) · [Saved assembly loader](../components/ui/opensees_studio_case.py.md)
