# V159 material profile archive regression

Run `python -m pytest -q tests/test_material_profile_archive.py`. The tests verify the historical worker outcomes, the nonfinite SteelMPF rows and missing Excel values, the E-SFI partial history, and the difference between opening a fitted card and recording a fit. They also check byte-identical managed publication and rejection of workbook digest changes before creating output. [Audit guide](../tools/audit_material_profile_archive.py.md)
