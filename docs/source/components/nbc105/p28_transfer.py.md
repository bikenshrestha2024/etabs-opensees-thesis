# P28 · Connection between the steel web, concrete and horizontal edges

[Source](../../../../components/nbc105/p28_transfer.py) · [Tests](../../../../tests/test_p28_transfer.py) · [Original connector studies and clauses](p28_connectors.py.md) · [Tower reference](../../../validation/P28_LINEAR.md)

**The horizontal boundary can take force off the studs, but that force still needs a qualified path into the frame.** In this comparison a high assumed line stiffness reduces peak stud slip. A higher assumed individual stud stiffness reverses much of that benefit. Keep all scenarios open. No joint or anchorage detail is released.

## How to reproduce

Run with the project Conda environment from the repository root. The seven pinned P28 layouts and the local sealed P28_linear report are required. This program reads existing coordinates and load data. No building solver or history runs start here.

```powershell
python -m components.nbc105.p28_transfer "../outputs/Common480_SHS350x16_R90x14_P28"
```

The builder writes to REPORTS/ALL_LAYOUTS/P28_joint/Transfer. It checks model and configuration pins, identical geometry of 225 plated piers and 100 headers across M0–M6, template masks and supporting file hashes. The combined study calls `project_demands(out, source)` again with its own Net_wall.csv to write Joint_demand.csv separately. For each supplied trial, layout, state and method it requires one governing row per pier. The enclosing building review verifies trial coverage and force provenance.

## Analysis and units

The unit-displacement experiment uses [the same Q4 elements and two-face shank ceiling](p28_connectors.py.md). Each 3,800 mm high coupon has one 28 mm steel web at the wall centre and two 286 mm concrete leaves. It repeats the exact retained head pattern for each of 60 distinct station masks. Steel has E = 200 GPa and ν = 0.30. The two linear concrete membranes use E = 0.5 × 33.54102 GPa and ν = 0.20 as a fixed diagnostic condition. This assumption does not redefine the building's ULS or SLS stiffness.

Both concrete leaves have fixed base translations, prescribed 1 mm horizontal top translation and zero vertical top movement. The vertical edges are free. Each retained 19 × 160 mm head location connects the nearest concrete leaf and steel through two in-plane translational springs of 100 kN/mm each. These stiffnesses have no cyclic calibration. No interface adhesion is added. Horizontal steel edges transfer to the common end restraints through springs along two axes. The integration weights are tributary widths that sum to the edge width once. A 1 m strip of 28 mm steel has axial EA/L of 12,000 or 40,000 kN/mm at nominal lengths of 467 or 140 mm. This dimensional comparison motivates a sweep. Actual welds, boundary elements and concrete bearing have different force and deformation distributions.

Define η = (Ktest − KRC) / (Ktied − KRC) from the recovered horizontal force per unit displacement. KRC uses the two concrete leaves alone. Ktied enforces identical steel and RC displacements at every node. Thus η describes the incremental stiffness of one fixture. Approximate 0.75 and 0.90 steel modulus factors in the whole building explore sensitivity to this range. They do not reproduce spatial slip, confinement, axial interaction, face buckling, discontinuous splices or the actual boundary conditions.

## What the scenarios show

| Scenario | End stiffness, kN/mm per m | Minimum η | Peak stud shear ratio | Peak slip, mm | Peak end resultant, kN/mm |
|---|---:|---:|---:|---:|---:|
| StudOnly | 0 | 0.480 | 2.468 | 1.535 | 0 |
| Edge12 | 12,000 | 0.753 | 1.007 | 0.627 | 9.91 |
| Edge40 | 40,000 | 0.886 | 0.440 | 0.273 | 15.44 |
| Sparse40 | 40,000 | 0.882 | 0.461 | 0.287 | 15.88 |

The table applies a horizontal **total panel force** of 0.6 Ry Fy t b at the top platen with Ry = 1.1 and Fy = 345 MPa, the same steel-based upper transfer target used previously. It is a sensitivity with one fixed support condition. The peak end resultant includes normal and tangential spring forces per unit width. Do not treat it as the required weld shear alone. Eighteen 2 m coupons exceed the shank shear ceiling under Edge12. Under Edge40 the worst 1 mm assumed bow interaction index is 0.928 and the 2 mm index is 2.393. At 400 kN/mm per stud the sampled Edge40 shear ratio reaches 1.423. The largest change in peak shank demand when both element dimensions were halved in the selected specimens was 4.81%. Near-unity comparisons are sensitive to mesh and restraint. Maximum relative force residual was below 2 × 10⁻¹² across the reference mesh.

The [American Institute of Steel Construction, *Seismic Provisions for Structural Steel Buildings*, ANSI/AISC 341-22, §H6.6c–d, printed p. 9.1-127](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181) distinguishes all-edge attachment, local buckling tension and the collective connector requirement. The latter depends on the smaller expected shear strength of plate and RC. The RC contribution remains unconfirmed. **No demand reduction is claimed** for this collective requirement. The separate full-transfer fixture loads the concrete and supports the steel alone, giving peak ratios 3.258 for the dense grid and 4.235 for the staggered grid at 100 kN/mm. Local steel stresses, breakout, reinforcement, edge and group action, welds, load reversals, buckling restraint and HBE/VBE connections all require further verification. A lower average demand alone does not demonstrate load redistribution.

## Files and limits

- Transfer.csv and Summary.csv give the spring tests and counts by width. Verification.csv varies the spring and mesh for the controlling pattern at each width and each scenario. The peak may shift to another pattern under those changes.
- Demand.csv and Joint_demand.csv project observed in-plane pier shear magnitudes onto the linear fixture at each matching panel. They report the row with the largest stud ratio, its concurrent slip and peak edge line resultant for that panel, and the number above unity. They omit direct axial, moment, joint force and out-of-plane load effects. These are estimated demands from force scaling. No stud forces were recorded in the global solver.
- Panel_map.csv links the source pier IDs to the fixed masks. Grids.csv uses the [baseline coordinate arrays](p28_connectors.py.md) and gives the optional reduced mask only.
- **Sparse_studs.ifc replaces the dense stud overlay. Link one only.** Sparse_faces.csv contains 450 face IDs. The alternative keeps every second available station per occupied row, reversing start parity by row and face. Head count drops from 383,198 to 191,568 per tower. Proposed additional net gravity weight drops from 1,008.016 to 503.927 kN before welds and boundary steel. Both options require updated mass before adoption. No proposal changes the global ledger.
- Sparse_restraint.csv shows why the lower count is unsuitable for acceptance. All 60 masks lose the number of co-located opposite-face sites used in the earlier restraint screen. Pitch interruptions persist. No previous buckling credit transfers. Only coordination proxies are provided and native Revit interference checking remains open.
