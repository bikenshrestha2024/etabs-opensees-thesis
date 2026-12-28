# NET60 vertical wall steel

[Source](../../../../components/nbc105/chs457_vertical.py) · [Evidence](../../../validation/CHS457_VERTICAL.md) · [Tests](../../tests/test_chs457_vertical.py.md)

Call `build(study, out)` after the signed wall extraction and mode-wise replay. The first argument is the NET60 study directory, the second its separate Vertical folder. Use Path objects. The procedure rejects mismatched load cases, receipts and cut inventories. It writes Bands, Schedule, Checks and Summary CSVs and returns those four tables.

Actions use kN and kN m. Dimensions and steel areas use mm and mm². Compression is positive in the output. A web ratio is a fraction over the 600 mm gross width. Boundary bars replace the two web curtains in the edge strips. The search assigns one schedule per length and five-storey band with a design ceiling of 0.98. Separate IS initial diagnostics cannot select a cage. OUTSIDE_CURVE means the axial force is outside the interaction domain. The original model, R84 history and opening geometry remain unchanged.
