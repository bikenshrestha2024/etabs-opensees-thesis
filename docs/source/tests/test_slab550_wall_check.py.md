# Centred wall plate accounting checks

[Tests](../../../tests/test_slab550_wall_check.py) · [Source guide](../components/nbc105/slab550_wall_check.py.md)

Run `python -m pytest -q tests/test_slab550_wall_check.py`. These fixtures distinguish missing and duplicate deductions in weight, membrane stiffness and the concrete section's second moment. They also check that the design field represents steel force divided by concrete force.
