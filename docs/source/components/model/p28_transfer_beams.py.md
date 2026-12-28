# P28 beam selection as the outrigger level moves

[Source](../../../../components/model/p28_transfer_beams.py) · [Tests](../../../../tests/test_p28_transfer_beams.py) · [Saved linear and motion comparisons](../../../validation/P28_DETAIL.md) · [Reference termination study](../ui/p28_stub_ifc.py.md)

## How the member list changes

The M1 study identified five level-13 beams with excess shear stress under the saved component envelope. Its [selective depth table](../../../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/RC/Selective.csv) and [span ledger](../../../../REPORTS/STUDIES/R90/Standalone/Plate28/Detail/RC/Spans.csv) establish the candidate locations. These are the observed plan coordinates in metres.

| X | Y interval | Level 13 object | Level 25 object |
|---:|:---|---:|---:|
| 6 | 0 to 6 | 287 | 518 |
| 12 | 0 to 6 | 303 | 520 |
| 12 | 12 to 18 | 311 | 521 |
| 18 | 0 to 6 | 321 | 522 |
| 18 | 12 to 18 | 331 | 523 |

The asymmetric fifth location is intentional. No sixth span is automatically assigned. The current P28 layouts share these objects. The function uses endpoint geometry and diaphragm elevations so it still works if the object numbers change.

```python
from components.model.p28_transfer_beams import select, SWEEP_LEVELS

moving_beams = select(payload, (11, 25))
common_beams = select(payload, SWEEP_LEVELS)
```

Use the physical IDs in the returned set for **every segment** of each selected BEAM. `select` reads the payload without altering it. It verifies 25 unique elevations, distinct requested storeys, shared node IDs between successive segments, a single connected span on each prescribed track and a consistent width of 480 mm and depth of either 1,000 or 1,200 mm on each span. One storey yields five physical members. With the cap at level 25 the count becomes ten. Use distinct level values if the selected storey coincides with the cap.

For a comparison at a given outrigger position, supply the same level list to M0–M6, including the controls without steel. If the position moves, a second run with the beam section changes moved as well measures the effect of both changes. To study position alone, keep one beam schedule fixed across all positions. The example `SWEEP_LEVELS` uses the union of 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23 and 25. Its 60 members are a separate trial that changes the building. Recompute mass, load paths, stiffness and response before comparing with a ten-member trial.

**The five tracks identify candidates.** They cannot establish which span will govern a relocated outrigger. Recheck every member, adjacent bay and storey, including the opposite side. Preserve any additional governing locations across the comparison and repeat the analysis with their weight and stiffness. The selector does not move braces or dampers and does not generate new reinforcement.

## Coordination layers

Call `build(root, out, levels=(13, 25))` using the pinned original R90 P28 root and a separate output directory. It checks seven layout fingerprints, compares locations and physical beam ends at all 125 positions, verifies the saved Reserve and Selective hashes from the P28 detail receipt, reproduces the level-13 selection, and verifies the projected stub lengths against the original bars. All candidate spans in the pinned source use the 625 mm column deduction and 300 mm wall allowance, giving 5,075 mm between assumed faces. These allowances require review against actual joint details.

- `Mapping.csv` covers all potential locations. `Sources.csv` holds per-layout source digests and counts. `Schedules.csv` maps each alternative to a file. Identical schedules share the same file.
- Link **one** beam layer with its origin and axes unchanged. `Selected.ifc` is the selected schedule. `Level13.ifc` gives the five-beam comparison. `Sweep.ifc` gives the 60-beam union. Filter the reference beams and stub envelopes at these locations to avoid counting duplicate alternatives.
- Each clear-span beam extends down 1,200 mm from the floor datum. A separate orange proxy shows the corresponding exterior extension beyond the far column face at the same depth. Its projection uses the old termination proposal. Neither the deeper stub nor the old hook layout is approved. Verify end angles, bend radii, confinement, congestion, openings and gravity effects independently.
- Link the matching `CHS35_M*.ifc` file from the **same directory** only. These 323.9 mm outside diameter × 35 mm wall trial tubes have constant thickness and one hollow extrusion per steel leg from pin to pin. This geometry intentionally overlaps the host where connections would lie. No taper, rib, collector, FVD or fabricated weld detail is present. The earlier reduced-length CHS studies with tapered ends are separate. M0 and M2 have no steel layer.
- `Pins.csv` gives the 296 source leg identities, nodes and axis coordinates. `Index.csv` identifies the current IFC hashes. The installed Revit 2027 IFC2X3 schema field-count and reference readback for the default schedule found no such errors across eight files and 8,440 entities. Native import and clash detection remain unverified.

Use these layers solely for coordination. The tables describe geometric alternatives and carry no solver or design acceptance.
