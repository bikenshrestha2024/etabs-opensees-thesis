# M60 physical wall views for both Studio editions

[Source](../../../../components/ui/chs457_material_studio.py) · [Tests](../../tests/test_chs457_material_studio.py.md) · [CHS457 input verification](chs457_export.py.md) · [Net wall card](../../../../components/nbc105/chs457_net.py)

Run from the repository root with the project Conda interpreter and the seven existing CHS457 layouts available.

```python
from pathlib import Path
from components.ui import chs457_material_studio
index = chs457_material_studio.build(Path("../outputs/CHS457"))
print(index)
```

The routine verifies the original CHS457 trial hashes, both Studio project sidecars, section groups, pin locations and 32 physical supports using the common exporter. It writes separate review files in `REPORTS/ALL_LAYOUTS/StudioNet60` under the local CHS457 trial. Each layout has an OpenSeesPy Studio file and a Tcl Studio file. `Views.json` records the original and derived project hashes, wall material, separate solver card, project sizes and index hash.

The display uses the physical 600 mm envelope and one central 28 mm plate per wall panel. The 3,400 wall panels and 3,400 steel panels must match by ordered node tuples. Display concrete uses the project assumption 5,000 √60 MPa. OpenSeesPy Studio expresses the modulus in kPa directly on the membrane plate section. Tcl Studio uses kN/mm² and its concrete panels reference the new material tag 8. The 200 explicit coupling segments keep their previous review properties with an M45 section label. The remaining material assignments, nodes, frame and device work points, constraints and connectivity are preserved. Round-trip JSON verification compares every original element with the written element and allows only the Tcl concrete wall material tag to change.

**View only.** Use the separate `CHS457_NET60/Run` study for numerical results. The domain accounts for displaced concrete using the equivalent shell and limit-state modifiers in the net-wall solver. Solving the display geometry would double count the displaced concrete. These projects deliberately omit inherited analysis cases, applied loads, motions and links to the M45 results. Open the copies directly with their indicated Studio editions. The script does not run a solver, install a Studio or change the active model.
