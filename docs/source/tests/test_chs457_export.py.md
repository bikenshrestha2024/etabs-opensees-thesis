# CHS457 exporter regression tests

[Tests](../../../tests/test_chs457_export.py) · [Exporter](../components/ui/chs457_export.py.md)

Run `python -m pytest -q tests/test_chs457_export.py` in the project environment. The small synthetic model has one active brace, an unmodified damper host and a column. Tests reject changed end releases, tube properties, non-brace sections, load vectors, masses, totals and stale receipts. They also check that a CHS writes one hollow IFC extrusion and that Studio requires the matching diameter and section. No solver or graphical application is started.
