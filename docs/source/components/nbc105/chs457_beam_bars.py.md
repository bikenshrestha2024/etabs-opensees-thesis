# Common M45 beam reinforcement builder

[Source](../../../../components/nbc105/chs457_beam_bars.py) · [Tests](../../tests/test_chs457_beam_bars.py.md) · [Design scope](../../../validation/CHS457_BEAM_BARS.md)

Run from the repository root in the study environment with the matching archived inputs available.

```python
from pathlib import Path
from components.nbc105 import chs457_beam_bars

root = Path("../outputs")
study = root / "CHS457"
tables = chs457_beam_bars.build(
    root / "Common480_SHS350x16_R84x15_P28", study, study / "BeamBars"
)
```

The helper calls the same verified frame loader as [the original trial](chs457_frame.py.md). Keep changed layouts in separate output folders. Review new flags before replacing a published study. To recheck columns, call the [column builder](chs457_column_bars.py.md) after this step. Its reader uses `apply_schedule` to validate each keyed face area and moment against the current bar mark. The returned beam rows supply the joint calculations only. The prior design's stored utilization fields remain historical.

The force model and trial bar geometry are separate. Rebuilding the reports does not modify the closed analysis domains, Studio projects or nonlinear fibers.
