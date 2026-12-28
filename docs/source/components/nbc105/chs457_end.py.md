# CHS457 paired work-point forces

[Reader](../../../../components/nbc105/chs457_end.py) · [Method and references](../../../validation/CHS457_END.md) · [Regression](../../tests/test_chs457_end.py.md)

Call `build(study, out, geometry=None)` after the CHS457 domain and force tables have been verified. Select a new output folder. The optional keyword-only original geometry is passed directly to the common force verifier. The action and comparison files always come from the selected study. The sibling R84 export supplies the frozen source schedule. No history solver is started.

```python
from pathlib import Path
from components.nbc105 import chs457_end
study = Path("../outputs/CHS457").resolve()
chs457_end.build(study, study / "End")
```

- `Summary.csv` records the seven active and inactive layouts. Empty indices indicate no CHS legs.
- `Actions.csv` records each case for each pair, with signed applied joint forces and separate absolute component radii in kN. The first tag is numerically lower. The axial sign is tension positive. The horizontal sign follows the positive global direction indicated by plane.
- `Checks.csv` identifies the controlling case and node for each component separately for all 35 active layout and action combinations.
- `Detail.csv` holds the two independent AISC expected actions and a supplementary guard for the single centred eye in mm, kN and kN m.

Use `replay(rows(...))` to check the pair-row coverage and reproduce the component extrema from a published Actions file. A fresh native run or a change to the geometry, material or brace releases requires matched source receipts and a new extraction.

For the wall-grade sensitivity only, use `chs457_end.build(variant, variant / "End", geometry=study)` where `study` supplies the original CHS457 Studio topology. Passing this keyword requests a wall-card-specific receipt. Mixing the original M45 results into this branch is rejected. The original case should omit the keyword.
