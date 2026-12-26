# Member design table

[Source](../../../../components/nbc105/member_design_table.py) · [Test](../../tests/test_member_design_table.py.md) · [Reinforcement design](reinforcement_design.py.md) · [Sizing schedule](sizing_schedule.py.md)

One table with every designed beam zone, column storey, steel brace, wall pier, coupling beam, floor panel, beam-column joint and damper direction. The reinforcement design writes it as `Member_Design_Table.csv`. The sizing schedule copies it as `Member_Design_<layout>.csv` and shows the governing member of each storey on the **Members** sheet.

```powershell
python -m components.nbc105.reinforcement_design "<export>"
```

In the GUI and both Studios press **Run all checks**, then **Sizes and load combinations · Excel + Word**.

| Columns | Meaning |
|---|---|
| `P_compression_kN`, `P_tension_kN` | largest axial force of all combinations |
| `V_major_kN`, `V_minor_kN`, `T_kNm`, `M_major_kNm`, `M_minor_kNm` | largest shear, torsion and moments, one component at a time |
| `V_design_kN` | shear used for the hoops, with the capacity design shear where that is larger |
| `earthquake_factor` | factor on the earthquake part of members beside a brace, Annex B §§6.1–6.2, printed pp. 93–94 |
| `clear_cover_mm` | 25 beam, 40 column, 40 wall and coupling beam, 20 slab |
| `steel_needed_mm2`, `steel_provided_mm2` | longitudinal steel area |
| `steel_pct`, `steel_min_pct`, `steel_max_pct` | percentage with its limits, Annex A §§4.1.2, 4.2.2, 5.1(4), 5.3(4), printed pp. 60–78 |
| `use_at_2_75E` | review value at the full Annex B factor, never a failure |
| `connection_kN` | force for the brace end connection, 1.1 × 1.25 × yield force, Annex B Eq. 3.1, printed p. 87 |
| `floor_pull_kN`, `floor_steel_mm2` | horizontal part of one brace or damper leg along the beam line, and the extra steel for it. Not in the beam bars |
| `wall_length_mm`, `wall_length_over_thickness` | the whole connected wall with its openings, for piers only, Annex A §5.1(3), printed p. 76. A coupling beam is only the part above a door |

Slab rows give shear, moment and steel for one metre of width. See [slab design](slab_design.py.md). Joint rows compare the hoops in the joint with those needed, and the column and beam strengths, Annex A §4.4, printed pp. 70–74. Damper rows come from [damper sizing](../sections/damper_sizing.py.md).

## Limits

- The largest forces of a row come from different combinations. The design itself uses N, V, M and T that act together.
- Beam steel needed is the provided area times the bending use, which is on the safe side.
- Brace plates, welds, damper pins and foundations are not in this table.
- A calculated design, not a project drawing.

A wall pier with a steel plate has a row of its own for the plate, with its size and its use in bending and shear. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).
