# CHS457 plate, stud and foundation trials

[Implementation](../../../../components/nbc105/chs457_plate.py) · [Verification and limitations](../../../validation/CHS457_PLATE.md) · [Tests](../../../../tests/test_chs457_plate.py)

Run from the repository root after [static cut recovery](chs457_walls.py.md) and [spectrum replay](chs457_modes.py.md).

```python
from pathlib import Path
from components.nbc105.chs457_plate import build
study = Path("../outputs/CHS457")
summary = build(study, study / "Plate")
```

This reads existing local results. Keep every output outside Run, Modes and Walls. The reader checks the seven CHS receipts, case schedule, archive and spectrum digests, layer and face order, dimensions, row elevations, finite values, modal signs and 225 panel identities. It requires all seven layouts. Keep initial P–Δ, ESM, MRSM, full gravity and factored gravity separate. The 36 static records include two preloads used as centres for 12 spectrum cases. Each layout supplies 46 action states in seven families.

| Output | Interpretation |
|---|---|
| Summary.csv | 245 rows for layout, action family and foundation trial. Repeated web results across different embedments are the same cuts. Counts refer to nine base pier sections, distinct from the 32 supports. |
| Cuts.csv | 11,025 pier and family envelopes. Peak signed edge tension intensity and peak absolute shear are independently selected. Negative edge intensity means compression. The row index starts at zero. |
| Anchorage.csv | 2,205 critical pier, group and trial rows. Six centre and radius fields preserve the controlling input in kN and kN·m. Local x is relative to pier centre. Elevation z starts at footing top. |
| Connectors.csv | 12 idealised two-face arrays on clear wall regions, independent of the five embedded base trials. Negative spare heads indicate a deficit relative to the upper transfer target. |
| Qi.csv | Two published control calculations. Keep paper input geometry distinct from P28. |
| Development.csv | Four independent US deformed-bar comparisons. No current reinforcement schedule is revised. |

The H6 web shear index is conditional on stiffening. The shank interaction is the sum of two powers. Neither metric can establish assembly acceptance. The model still has shared plate and RC nodes. The outputs contain no actual connector force history.

For foundation coordinates, read `nx` and `nz` from Anchorage.csv once per pier and chosen trial. For each zero-based index i, the offset relative to the grid centre is (i − (n − 1)/2) times pitch. Elevation of the centre is −embed_mm/2. The 4 m X extensions use even nx to clear Y12 at their midpoints. The other widths and the independent above-ground connector grids retain their ordinary centred spacing.
