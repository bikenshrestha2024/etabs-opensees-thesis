# Reproduce the CHS406 coupling beam trial

[Module](../../../../components/nbc105/chs406_anchors.py) · [Checks](../../tests/test_chs406_anchors.py.md) · [Detail and code references](../../../validation/CHS406_ANCHORS.md)

From the repository, supply a completed private CHS406_NET45 archive. Keep the matching Common480_SHS350x16_R84x15_P28 reinforcement archive and the CHS406 geometry source beside it. Run the net M45 extraction and wall reinforcement review first. The required inputs include the run receipts, signed member records, Forces/Coupling.csv, WallBars/Schedule.csv and WallBars/Openings.csv.

```python
from pathlib import Path
from components.nbc105.chs406_anchors import build

tables = build(Path("../outputs/CHS406_NET45"))
```

The [coupling reader](chs457_coupling.py.md) verifies the model with `net45=True`. The [signed check](chs457_coupling_bars.py.md) reproduces each baseline governing case and ratio before testing the proposed bars. Failed checks remain visible in the exported tables. The routine runs no solver and changes no model, phases or loads.

The five tables in Anchors share the key `member`. Schedule covers one common tower. Checks adds the layout key, Summary groups by layout, Interfaces lists each beam end and intersected wall schedule, and Paths gives a straight segment per main bar. Position the bars in the original global millimetre coordinates with start (x1_mm, y_mm, z1_mm) and end (x2_mm, y_mm, z2_mm). Each combination of member, diagonal, lane and row is unique. An `OPEN` release disallows treating these as approved bar bending, reinforcement or fabrication schedules. The CSV does not carry hoops, headed studs, steel inserts, hooks or splices.
