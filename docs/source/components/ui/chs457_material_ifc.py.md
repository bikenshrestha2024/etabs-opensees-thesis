# CHS457 Net60 Revit coordination files

[Source](../../../../components/ui/chs457_material_ifc.py) · [Tests](../../tests/test_chs457_material_ifc.py.md) · [Geometry source](chs457_export.py.md) · [P28 group and anchorage limitations](../../../validation/CHS457_TRANSFER.md)

After the [original CHS457 geometry](chs457_export.py.md) and [trial overlay](chs457_detail_ifc.py.md) exist, use the project Conda interpreter from the repository root.

```python
from pathlib import Path
from components.ui.chs457_material_ifc import build

page = build(Path("../outputs/CHS457"))
print(page)
```

Open `REPORTS/ALL_LAYOUTS/Revit/Net60/index.html` under that study. For one M0–M6 layout, choose Insert → Link IFC in Revit. Replace the earlier link because the products have the same geometry and GlobalIds. The comparison links the original contact lists and the original optional anchorage overlay. Keep that overlay separate. Its 2,400 mm plate extensions and beam-end projections are research envelopes. The raft, connection qualification and construction clash review remain unresolved.

The writer accepts the known CHS457 IFC2X3 generator format. It checks the IFC and member-register hashes against Revit.json, all product tags, GlobalIds, families and the pairing of every wall with its plate by source objects and storey. It appends IfcMaterial associations and a shared CHS457_Trial property set for each material. It updates the file and project labels while preserving the original geometry, product IDs, placements, units, contact evidence and colour styles. Each CSV records the companion wall or plate ID. The Net60.json file records source IFC and generated file digests.

The M60 trial applies to 225 plated wall objects per layout. Each wall has two concrete leaves, 286 mm each, adjoining one separate centred 28 mm plate. The wall envelope stays 600 mm thick. All 750 ordinary beams, 450 columns, 350 slab objects and 100 coupling beams retain M45. Steel braces and damper axes receive no concrete assignment. Foundation strength and reinforcement cannot be inferred from a wall material label.

Read back the IFCs independently before use. Compare IfcRelAssociatesMaterial to IfcRelDefinesByProperties and the CSV by GlobalId. Check each IfcWall for two 0.286 m leaf profiles, each IfcPlate for a 0.028 m profile and all remaining products for unchanged quantity and geometry. Importer display and native Revit material behavior require a live project check. This is a coordination copy for a linear sensitivity. It does not modify analysis inputs, create a native Revit model or approve the design.

The paired trial maps 225 wall products per layout to CHS457_WebTrial property sets. These show proposed bar schedules and separate short-pier and net-transfer flags. No fabricated bars or clearance checks are implied.
