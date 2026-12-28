# M60 Studio view regression tests

[Tests](../../../tests/test_chs457_material_studio.py) · [Project writer](../components/ui/chs457_material_studio.py.md)

Run `python -m pytest -q tests/test_chs457_material_studio.py` in the project Conda environment. The small two-format fixtures check unit conversion, wall, plate and slab separation, retention of coupling beam properties, removal of legacy controls and destination metadata. An unknown section must fail. The full project writer also verifies the source sidecars and serialized models. The test does not start an installed Studio or perform an engineering acceptance check.
