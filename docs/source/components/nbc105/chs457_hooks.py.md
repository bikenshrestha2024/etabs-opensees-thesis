# CHS457 exterior beam projection and clash checks

[Code](../../../../components/nbc105/chs457_hooks.py) · [Geometric assumptions and code clauses](../../../validation/CHS457_HOOKS.md) · [Tests](../../tests/test_chs457_hooks.py.md)

Use the project Conda interpreter at repository root after [the frame calculation](chs457_frame.py.md).

```python
from pathlib import Path
from components.nbc105 import chs457_hooks

study = Path("../outputs/CHS457")
summary = chs457_hooks.build(study, study / "Hooks")
```

The default path checks the archived M45 frame end and joint CSV hashes after line-ending normalization. A separate net-wall trial must pass the freshly returned frame calculation as `frame_tables=tables`. The reader checks exact row equality to the supplied results and requires the same RC column cage records in all seven R84 source layouts. Recompute after changing reinforcement. The code writes Summary.csv, Ends.csv and Conflicts.csv, in millimetres and kN, under the specified output. Only geometry is checked. The scripts have no solver or project-write side effects.
