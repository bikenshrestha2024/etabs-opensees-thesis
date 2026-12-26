# Revit 2027 launcher tests

[Tests](../../../tests/test_revit406.py) · [Launcher guide](../components/ui/revit406.py.md)

Run `python -m pytest -q tests/test_revit406.py`. Tests cover previous duplicate IFC description fields, missing cards, mismatched selection, incomplete exports, physical counts, rejection of metadata-only assemblies, temporary manifest cleanup on startup or failure, the built-in Link IFC fallback during low memory or an SDK failure, and count mismatches in the native import log. The tests intercept desktop launches. Native Revit import and visual inspection are separate checks.
