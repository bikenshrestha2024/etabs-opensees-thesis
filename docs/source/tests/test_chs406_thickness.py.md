# Checks on alternative brace thickness

[Tests](../../../tests/test_chs406_thickness.py) · [Source](../../../components/nbc105/chs406_thickness.py) · [Validation](../../validation/CHS406_THICKNESS.md)

Run `python -m pytest tests/test_chs406_thickness.py -q`. Synthetic checks reject swapped node mass, invalid layouts, duplicated layouts, inconsistent wall thickness and missing brace records. They exercise the separation of the stability case from ESM and of full-pin from face-to-face estimates. The signed analysis actions are verified independently in the comparison builder.
