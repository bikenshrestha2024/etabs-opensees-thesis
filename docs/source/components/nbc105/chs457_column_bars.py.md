# Column detailing from the shared M45 end-force envelope

[Source](../../../../components/nbc105/chs457_column_bars.py) · [Tests](../../tests/test_chs457_column_bars.py.md) · [Calculations and code references](../../../validation/CHS457_COLUMN_BARS.md)

Run `build(source, study, out)` after regenerating the CHS457 M45 beam schedule. It verifies the saved linear trial through the existing frame reader and reconstructs beam end strengths from the revised schedule. It checks the same 450 columns in every layout, rebars by position and storey, member forces at both ends, capacity shear and both directions at each joint. All five CSV files belong together. Rebuild them whenever forces, beam cages or the position of the transfer storeys change.

The 72 mm centre offset remains unchanged when reducing longitudinal diameter at storey 14. Check the sleeve and tie path separately. A force index within one does not establish anchorage, torsion detailing, the response of an independent frame or performance in a nonlinear history.
