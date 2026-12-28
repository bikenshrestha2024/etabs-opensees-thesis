# P28 frame beam reinforcement sensitivity

[Source](../../../../components/nbc105/p28_joint_bars.py) · [Tests](../../../../tests/test_p28_joint_bars.py) · [Section model](rc_section_design.py.md) · [Brace end study](p28_leg.py.md) · [Transfer study](p28_transfer.py.md)

**Proposal for review only.** This schedule preserves the 480 × 1000 mm beam section and the minimum longitudinal steel area of each saved face. It leaves the original design, analysis, Revit layers and histories unchanged. The tested beam envelope has very little reserve.

## Repeat the postprocessing

From the repository root, run in the project environment after both states of every trial have finished.

```python
from pathlib import Path
from components.nbc105.p28_joint_bars import build

root = Path("../outputs/Common480_SHS350x16_R90x14_P28")
batch = root / "OpenSees_Python/20261226_105000_396531/BeamChecks_P28"
out = root / "REPORTS/ALL_LAYOUTS/P28_joint/Bars"
print(build(batch, out, baseline="verified"))
```

The seven P28 baselines and 18 joint sensitivity sets cover B90P90 and B75P75 in M0–M6 plus B90P75 and B75P90 in M1 and M6. Each set provides 49 signed cases, reduced to 25 rows after pairing positive and negative earthquake actions. One row is gravity, eight each cover ULS ESM and MRSM and four each cover SLS ESM and MRSM. The postprocessor verifies common frame geometry, support faces, original bars and beam tags before using the 3,300 beam segments in 750 spans and 1,750 zones.

## Checks and limits

- `Sources.csv` identifies the seven model, configuration and schedule hashes. The saved forces include the plate and connection stiffness assigned by each parent trial. This postprocessor does not solve a new building model.
- `Pairs.csv` compares 625 original and proposed [beam checks](combination_checks.py.md). At each beam cut, ESM uses paired signs for axial force, bending and torsion. MRSM uses all eight sign combinations. The existing pair check scales the hoop ratio by the case shear relative to the governing shear. Check the full hoop envelope separately.
- `Beams.csv` records each face as [count, diameter in mm, layers], side steel as [rows, diameter in mm], tie diameter, spacing, legs, section tags and governing pairs. The [beam designer](reinforcement_design.py.md) chooses bars for the combined demands with each face's saved area as a lower bound. The proposed ties retain or increase both diameter and leg count and retain or reduce spacing.
- Full hoop checks use the larger of analysis shear and the gravity plus plastic-end capacity shear. Replacing the moment capacities of both ends changes the sway contribution at every zone, even where the local bars are unchanged. The screen pairs this envelope with maximum absolute torque across the study and checks concrete stress, total steel per length and the two outer legs. The component maxima need not coincide.
- `Summary.csv` counts distinct zones. Multiple combinations can flag the same zone. The steel and hoop calculations use the repository's implementation of Nepal NBC 105:2025, *Seismic Design of Buildings in Nepal*, Annex A §§4.1.2–4.1.3, printed pp. 60–64, and BIS IS 456:2000, *Plain and Reinforced Concrete — Code of Practice*, §§26.5.1, 38–41 and Tables 19–20. SLS rows are strength screens. Service crack widths and deflections require their own checks.

## Recorded result for this batch

| Check | Saved | Proposed |
|---|---:|---:|
| Zones over 1.0 in any paired beam check | 378 | 0 |
| Peak paired beam use | 1.044616 | 0.999910 |
| Zones over 1.0 in the full hoop envelope | 16 | 0 |
| Peak hoop use | 1.007242 | 0.999904 |

The original paired peaks and counts match the parent study's `Checks.csv` for all 625 beam rows. All 2,362 repeated beam flags occur in ESM. The proposed schedule changes longitudinal bars in 420 zones and hoops in 66 zones across 266 beams. The controlling pair is beam 580 END, B75P75 M2, SLS ESM X with positive eccentricity. The maximum hoop use is beam 319 MIDDLE.

The proposal requires a fresh check of joints, strong-column hierarchy, anchorage, placement, independent 25% frame resistance, stiffness assumptions and history response before adoption. Annex B adjacent-member amplification and separate IS wall shear comparisons remain in the parent study. The beam screen provides no connector, weld, plate-buckling or damper qualification.
