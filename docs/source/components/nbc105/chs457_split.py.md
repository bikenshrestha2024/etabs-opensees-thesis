# Replay exterior beam capacity after moving bars

[Code](../../../../components/nbc105/chs457_split.py) · [Tests](../../tests/test_chs457_split.py.md) · [Results and limitations](../../../validation/CHS457_SPLIT.md)

Use the project Conda interpreter at repository root following the NET60 wall replay, frame and hook studies. Preserve the R84 reference schedules and the separate CHS457 geometric source.

```python
from pathlib import Path
from components.nbc105 import chs457_split

study = Path("../outputs/CHS457_NET60").resolve()
chs457_split.build(study, study / "Split")
```

The reader normalizes table line endings before comparing hashes. It rejects a changed bar schedule, cover depth, count, centroid, member grade, missing case or an original flexural envelope exceeding the frame check. It writes the governing row per end and 42 summaries, with actions in kN and kN m and reinforcement geometry in mm. No solver or model edits are launched.
