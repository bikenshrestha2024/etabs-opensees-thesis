# Reproduce the common M45 coupling beam trial

[Source](../../../../components/nbc105/chs457_coupling_bars.py) · [Evidence and references](../../../validation/CHS457_COUPLING_BARS.md) · [Tests](../../tests/test_chs457_coupling_bars.py.md)

Run from the repository after producing the common M45 WallBars/Schedule.csv and WallBars/Openings.csv. Keep the CHS457 M45 run archive and its sibling Common480_SHS350x16_R84x15_P28 reinforcement source available. The entry point reads saved records only. It checks all 150 adjoining wall sections and 100 window positions against the trial before writing tables.

```python
from pathlib import Path
from components.nbc105.chs457_coupling_bars import build

tables = build(Path("../outputs/CHS457"))
```

The [existing coupling reader](chs457_coupling.py.md) verifies each model, force receipt and face pairing. The common check reconciles all original per-action ratios and governing cases against Forces/Coupling.csv. The M45 wall and trim geometry used for the lateral placement sweep is fixed in the source, so update the matching regression tests if the adjacent design changes.

The output directory CouplingBars contains Schedule.csv keyed by member, Checks.csv keyed by layout and member, and Summary.csv keyed by layout. `gross_envelope_ok` checks only cover and placement within the gross concrete envelope. `jamb_clear` and `fig_5_1_width_ok` are independent. The schedule always stays open for detailing review.
