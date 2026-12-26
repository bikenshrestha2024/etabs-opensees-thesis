# Coupling beam diagonals at the revised rises

[Exporter](../../../../components/ui/p25_rise_ifc.py) · [Tests](../../../../tests/test_p25_rise_ifc.py) · [Steel boundary links](p25_boundary_ifc.py.md) · [Section calculations](../../../../components/nbc105/r90_plate_detail.py)

**All 2,880 illustrative diagonal paths intersect vertical boundary steel and return possible stud contact.** This geometry cannot be used for fabrication or as proof of anchorage. An isolated strip check misses the steel in the path of the developed bars.

Run `python -m components.ui.p25_rise_ifc "../outputs/Common480_SHS350x16_R90x14"`. To target a named study use `--study Boundary25` followed by the study suffix as part of the same name. The Python function `generate(root, study="Boundary25")` returns the path to `Rise.ifc`. In Revit link this file with one selected host, the shared steel and the studs. Hide `R90_BridgeBars_P25.ifc`, the earlier cage. All seven layouts share these four openings per storey.

| Levels | Per diagonal | Rise over 2,000 mm | Straight extension per end | Nominal outer face reserve | Remaining strip width |
|---|---|---:|---:|---:|---:|
| 1–24 | 2 × 7 D36 | 694 mm | 1,944 mm | 92 mm | 5.5 mm |
| 25 | 3 × 8 D25 | 294 mm | 1,350 mm | 88 mm | 0.5 mm |

Each diagonal group occupies a different side of the plate. The bars are centred within the available strip and have a normal pitch of two diameters. Strip margins include assumed hoop envelopes and the project 25 mm allowance on each side. The roof margin becomes negative when the assumed face reserve exceeds 88.5 mm. The [design assumptions](../../../validation/R90_PLATE_DETAIL.md) and NBC 105:2025 Annex A §5.5 govern the source calculation. The positions here illustrate one symmetric proposal.

`Rise_contacts.csv` identifies each bar, opening, IFC ID, end coordinates and intersecting steel or stud tags. End positions use the full development distance **along the diagonal** measured from the vertical jamb. Reported gaps are conservative segment-envelope bounds capped at +25 mm. A negative value flags contact and does not measure the cut required. Each arm passes through the jamb flange. Stud screens consider the head and stem separately. Trim, hoops, bends, couplers, wall reinforcement and fabrication tolerances are outside this layer. Saved analytical models remain unchanged.
