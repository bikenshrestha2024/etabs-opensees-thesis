# CHS457 plate transfer and group actions

[Source](../../../../components/nbc105/chs457_transfer.py) · [Assumptions and references](../../../validation/CHS457_TRANSFER.md) · [Tests](../../tests/test_chs457_transfer.py.md)

Use the Conda interpreter in the repository after [plate recovery](chs457_plate.py.md) and [the frame trial](chs457_frame.py.md).

```python
from pathlib import Path
from components.nbc105 import chs457_transfer

study = Path("../outputs/CHS457").resolve()
chs457_transfer.build(study, study / "Transfer")
```

The replay checks all seven layout receipts, signed archives and scaled modal bounds through the existing plate reader. It also checks the original six wall excesses and 441 shank results. It requires the original M45 dimensions and case identities. Each output is a conditional comparison in kN, mm and MPa with the standalone ACI specimen strength identified in psi. Summary has 245 rows. Anchorage has 2,205 rows. Walls has 21 signed critical cuts with coupon sensitivities. Buckling has 18 elastic stability trials. The wall and anchorage tables do not represent an adopted reinforcement layout. No time histories or building models are started or changed.