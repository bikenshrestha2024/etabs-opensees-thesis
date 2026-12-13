# OpenSees Studio workbench controller tests

The controller tests bind analysis controls through mocked owner windows and exercise real saved-run manifests in a temporary export. They verify matching results, rejection of changed model identity or unavailable builders, view-only behavior, and Tk event-loop ownership.

```bash
python -m pytest -q tests/test_opensees_studio_module.py
```

[Test source](../../../tests/test_opensees_studio_module.py) · [Controller source guide](../components/ui/opensees_studio_module.py.md)

The stage tests write both project formats for all six analysis stages from
a temporary saved assembly and verify the project title, hashes and empty
analysis definitions. They check refusal after model replacement, review
routing across all numbered operations, selection failure, import isolation
and the live ETABS fallback guard. Desktop launches are mocked.
