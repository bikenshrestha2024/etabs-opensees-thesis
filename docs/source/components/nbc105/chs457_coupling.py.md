# Common CHS457 coupling beam reinforcement

[Source](../../../../components/nbc105/chs457_coupling.py) · [Results, standards and literature](../../../validation/CHS457_COUPLING.md) · [Test guide](../../tests/test_chs457_coupling.py.md)

Run this in the project environment with the saved native CHS457 archives, seven independent model exports, the original Forces tables and sibling Common480_SHS350x16_R84x15_P28 inputs. The call reads saved actions without starting OpenSees.

```python
from pathlib import Path
from components.nbc105.chs457_coupling import build

study = Path("../outputs/CHS457")
tables = build(study, study / "Coupling")
```

`build(study, out)` checks layout receipts, pinned R84 reinforcement and beam geometry, then adapts [the existing action reader](../../../../components/nbc105/chs457_forces.py). Its signed static components, spectral bounds and original peak cases must reproduce the archived diagonal indices for each layout. Results are written after all seven layouts have passed identity and coverage checks. Only the named Coupling directory is permitted inside the study. Choose an external destination to preserve a prior export.

| CSV and returned key | Rows | Meaning |
|---|---:|---|
| Schedule | 100 | One common proposal per physical beam, dimensions in mm, steel area per diagonal, angle in degrees and geometry margins |
| Checks | 700 | Original and revised member indices for every layout, controlling case and face for each trial, provenance hashes |
| Flags | 6 | Original signed governing ESM face vector in kN and kN·m and revised index at that same face |
| Summary | 49 | Seven layouts times seven action groups, counts and maxima |

The search retains a compliant original cage first. Otherwise it minimizes steel area, then bar count and finally favors the steeper angle within the candidate library. Both A sin θ and A cos θ must stay at or above their original values. This extra project guard avoids losing shear strength when a flatter cage is substituted. IS initial results are tabulated separately. All face indices are checked for regression, including those initial cases.

The existing [cage search](rc_section_design.py.md) supplies D16 to D32 combinations with D16 hoops. Roof inclination is capped at 13.5° for the straight-bar trial. Two additional layouts use 128 mm wide cages with three sets. The rows enclosed by each hoop are shown below. Sets A and C share a plane and B is staggered by 25 mm within a 50 mm pitch.

| Bars per diagonal | Height | A | B | C |
|---|---:|---|---|---|
| 2 × 8 D32 | 512 | 1–4 | 4–6 | 6–8 |
| 2 × 9 D32 | 576 | 1–4 | 4–7 | 7–9 |

The longest outer leg is 256 mm from 64 mm bar pitch, three intervals, one bar diameter and two hoop diameters. The [inclined envelope](../ui/p28_anchorage.py.md) screens both extensions by symmetry. Return clearance deducts another half cage height times sin θ. The vertical check includes half cage height divided by cos θ and limits each envelope to 1,875 mm from its centre. These checks leave the actual bars, hooks, connectors, splices and working tolerances for coordinated detailing. The stagger gap is a geometric diagnostic.

`Lepage_pitch_nominal` is (s/db)√(500/(60 × 6.894757293)) in consistent MPa units. The range flag covers normalized pitch alone. Actual material data and tests of comparable restraint would be needed before assigning rotation capacity. The trial is independent of the archived nonlinear hinges.

[CHS457 reruns](../../../validation/CHS457_RECHECK.md) distinguish M45 and the net M60 wall trial. The domain card applies only to plated walls. The review geometry and the solver receipts are checked separately.
