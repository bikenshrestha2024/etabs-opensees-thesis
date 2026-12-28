# Signed wall and anchorage actions for the CHS study

[Study and limits](../../../validation/CHS457.md) · [Reader](../../../../components/nbc105/chs457_walls.py) · [Cut conventions](wall_section_actions.py.md) · [Tests](../../../../tests/test_chs457_walls.py)

Use the saved CHS457 run and the R84 model geometry. No structural analysis is launched.

```python
from pathlib import Path
from components.nbc105.chs457_walls import build, sections

root = Path("../outputs/Common480_SHS350x16_R84x15_P28")
study = Path("../outputs/CHS457")
index = build(root, study, study / "Walls")
geometry = sections(root, "M1")
```

The reader verifies the source script, layout, 457.2 × 19.05 mm trial metadata, case list and recorder hashes. Only layouts with a verified recorder set are reduced. Missing receipts remain pending. A mismatched capture stops the reader. The 36 snapshots comprise gravity, ULS gravity, two preload states, eight SLS static combinations, sixteen ULS static combinations including stability cases, and eight initial P-Delta cases. Do not sum the preload with an already combined state.

## Reproducing a signed cut

`sections(root, name)` reconstructs the existing WallSections mapping using the native node and element files. The 3,400 RC shells share ordered corner nodes with 3,400 plate shells. This preserves the sign convention when reusing the same sparse projection. The 100 wall-corner ties enter once, as a third contribution where the tie crosses the cut. The 100 coupling beams remain explicit beam pairs. Their joint face data are in `geometry.line_faces`.

Each layout has 225 pier identifiers. Some span several shell rows. The 375 row cuts each have bottom and top faces. A second geometry-based projection checks the 225 storey-bottom in-plane shear resultants separately for steel and RC, before adding corner forces. The comparison tolerance is 1e-7 kN. Positive P denotes tension. M in plane is positive in compression at the increasing horizontal coordinate. Forces are in kN and moments in kN·m.

The local `M1/Signed.npz` and equivalent archives store `actions[case, layer, row, face, component]` with dimensions 36 × 3 × 375 × 2 × 6. Read the axes from the file itself. To recover a complete signed vector for the first row of the first snapshot, use

```python
import numpy as np
with np.load(study / "Walls/M1/Signed.npz", allow_pickle=False) as data:
    total = data["actions"][0, :, 0, 0, :].sum(axis=0)
    print(data["cases"][0], data["members"][0], data["components"], total)
```

## Interpreting the tables

- **Index.csv** records layout coverage and the archive digest. The native MRSM captures contain component magnitudes after modal combination. A signed section cut needs the original signed terms for each mode before CQC. This reader excludes those envelopes from the static cuts.
- **Summary.csv** reports the two independent shear maxima, cross-check residual, force and moment balance of individual connector elements and support coverage in every case.
- **Piers.csv** retains the complete concurrent vectors at the largest absolute plate shear, total shear, plate axial force and total in-plane bending moment. Peaks can occur in different rows or on opposite faces. The row column is zero based.
- **Interfaces.csv** gives signed concurrent nodal actions at the largest force and moment norms for each family and case. Each connector is checked for translational and moment balance, including force lever arms, to 1e-5 kN and 1e-5 kN·m. Rows for shared plate nodes sum all adjoining steel shell terms at the same node before taking the norm. Forces refer to the model's global element-end convention.
- **Supports.csv** separates the reaction and the plate-end contribution at each of 32 physical support nodes. M1 has 14 such supports incident to steel plate shells. The plate action is already part of the load path. Do not add it to the support reaction. A blank reaction indicates a preload with no saved reaction file. A blank plate field means no steel shell is directly attached at that support.

Common shell nodes enforce compatibility. Their resultants do not resolve slip, load sharing between individual connectors, weld-line demand, anchorage development or local plate buckling. Those checks require independent connection evidence. No damage, nonlinear response or design acceptance follows from this extraction.
