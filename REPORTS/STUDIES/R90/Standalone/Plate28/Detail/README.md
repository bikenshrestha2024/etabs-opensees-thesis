# P28 member design and recorder audit

**Research comparison. The proposed changes have no combined building approval.**

Download this directory intact and open [index.html](index.html) locally. Read the [assumptions, references and remaining limitations](../../../../../../docs/validation/P28_DETAIL.md) before using the [proposed sections](RC/Layouts.csv). The active P28 geometry and reinforcement stay unchanged.

- [Reserve beam schedule](Beam/Reserve_Beams.csv) and [25 sets of linear checks](Beam/Reserve_Checks.csv)
- [Alternative column cages](Beam/Single_Columns.csv) and [joint checks](Beam/Single_Joints.csv)
- [Coupling diagonals](RC/Diagonals.csv), [boundary confinement](RC/Boundary.csv) and [trial extensions](Stubs/Locations.csv)
- [Individual rib, box and CHS screens](Brace/Summary.csv), [anchorage demands](Brace/Anchorage.csv) and [wall connections](Plate/Summary.csv)
- [Motion windows](Window/Summary.csv), [link alternatives](Window/Hoops.csv) and [selective depth trial](RC/Selective.csv)
- [All local attempts](History/Inventory.csv), [coupling hinge states](History/Coupling.csv), [core and cover events](History/MaterialEvents.csv) and [recorders](Channels/Index.csv)

Units are metres, kN, seconds and kNm except where labelled. For bar faces the three entries are count, diameter in mm and layers. A utilization exceeding one is a flag for that check. A lower ratio does not close other limit states. CSV files omit the private project files, record pairs, large response arrays and Revit geometry.
