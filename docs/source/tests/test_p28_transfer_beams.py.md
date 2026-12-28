# Transfer beam and CHS geometry tests

[Tests](../../../tests/test_p28_transfer_beams.py) · [Model guide](../components/model/p28_transfer_beams.py.md)

Run `python -m pytest -q tests/test_p28_transfer_beams.py tests/test_p28_stub_ifc.py` in the project Conda environment.

The synthetic 25-storey fixture renumbers beams, reverses segment direction and order, and includes an adjacent nonselected span. Tests require rejection of missing, disconnected, inconsistent and duplicate tracks. A node with matching coordinates but a different identity cannot stand in for a connected joint. Invalid storey lists are rejected. Additional checks cover unchanged selection after trial deepening, clear face limits, separate stub placements at both exterior faces, hollow profiles, direction checks and exclusion of inactive device placeholders.

These tests perform no analysis or native Revit import.
