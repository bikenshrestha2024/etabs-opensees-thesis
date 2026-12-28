# Tests for the Net60 IFC comparison

[Tests](../../../tests/test_chs457_material_ifc.py) · [Export and readback guide](../components/ui/chs457_material_ifc.py.md)

Run `python -m pytest -q tests/test_chs457_material_ifc.py` in the project Conda environment. The tests cover wall-only M60 material assignment, wall and plate pairing, tag and GlobalId mismatches, wrapped IFC references and incomplete manifests. Unit tests use synthetic excerpts. The separate seven-layout readback requires the original CHS457 geometry and an IFC reader.