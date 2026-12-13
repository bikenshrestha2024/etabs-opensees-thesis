# OpenSees Studio workbench controller tests

The controller tests bind analysis controls through mocked owner windows and exercise real saved-run manifests in a temporary export. They verify matching results, rejection of changed model identity or unavailable builders, view-only behavior, and Tk event-loop ownership.

```bash
python -m pytest -q tests/test_opensees_studio_module.py
```

[Test source](../../../tests/test_opensees_studio_module.py) · [Controller source guide](../components/ui/opensees_studio_module.py.md)
