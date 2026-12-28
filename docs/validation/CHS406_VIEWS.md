# CHS406 · M45 model and placement review

[Study](CHS406.md) · [Exporter guide](../source/components/ui/chs406_views.py.md) · [Tests](../source/tests/test_chs406_views.py.md)

The review compares the saved CHS406 layouts to the same pinned R84 geometry and changed brace properties used by the [linear trial](../../components/nbc105/chs406.py). All seven layouts retain 28 mm embedded plates and M45 concrete. Open `REPORTS/ALL_LAYOUTS/Views/index.html` under `CHS406_NET45` for a local 3D view. Select a layout and storey, then toggle the assigned members. The **Analysis progress** link goes to the study dashboard.

## What the views contain

Each layout has 750 physical frame beams, 450 columns, 350 floor slabs, 225 wall portions, 225 plates and 100 coupling beams. Each coupling beam spans the actual opening. Each plate is centred between two 286 mm concrete leaves in a 600 mm envelope. The brace body is a hollow 406.4 mm diameter tube with a 19.05 mm wall and no ribs. The Studio selectors separate the 1100 and 1250 mm square columns.

| Layout | Active CHS legs | Reference damper legs | Elements per Studio | IFC objects |
|---|---:|---:|---:|---:|
| M0 | 0 | 0 | 18,350 | 2,100 |
| M1 | 20 | 0 | 18,370 | 2,120 |
| M2 | 0 | 20 | 18,370 | 2,120 |
| M3 | 56 | 0 | 18,406 | 2,156 |
| M4 | 36 | 20 | 18,406 | 2,156 |
| M5 | 112 | 0 | 18,462 | 2,212 |
| M6 | 72 | 40 | 18,462 | 2,212 |

The FVD symbols represent the saved device work points with reference Cd 5,200 kN·(s/m)^0.4, exponent 0.4 and stiffness 362,478.46 kN/m per leg. The exporter checks each source frame, pin pair and reference parameter against the pinned arrangement. FVD host members are excluded from steel brace counts. The linear study omits device forces. The symbols give no device rating, qualification or time-history result.

## Interpreting the Studio projects

Open `M0.osmodel` through `M6.osmodel` with OpenSeesPy Studio, or `M0.ospj` through `M6.ospj` with Tcl Studio. Each project contains 11,572 review nodes. Frame members may contain multiple segments. The 100 explicit coupling beams appear as 200 half spans plus 600 transfer arms. Each pair of coincident midpoint nodes from the solver becomes a single review node. Wall-to-slab, corner and jamb constraints remain in the solver. The exporter compares each displayed node and each structural element to the original mesh while accounting for these differences and the reference FVDs. It checks the identities of the 32 physical supports separately from diaphragm restraints.

**Use the study solver for forces and design.** Both Studio files show physical sizes and base material properties. The 3,400 concrete envelope panels coincide one-for-one with the 3,400 interior plate panels. Solving this display geometry would count concrete displaced by the plates. The [net-wall solver](../../components/nbc105/chs457_net.py) represents concrete area and inertia using an equivalent shell and separate steel plate. The solver also retains joint behaviour, shear flexibility and limit-state modifiers. The Studio files carry no loads, gravity or seismic masses, motions, inherited results or analysis cases. They cannot replace the gravity, P-Delta, ESM, MRSM or nonlinear analyses.

## Revit coordination

Link one IFC2X3 file per comparison using local project coordinates in metres. Match the IFC object tag or GlobalId with the layout’s `_members.csv`. The `_supports.csv` table identifies the 32 foundation coordinates. Use `_contacts.csv` to locate plate intersections. Physical members use solids and dampers use axis markers.

The bounding-box check identified **150 plate junctions per layout** and zero reserved opening envelope intrusions. Junctions require designed terminations or continuity details. The screen does not establish clearances for reinforcement, studs, anchors, gussets, moving dampers, splices or fabrication tolerances. The viewer shows schematic lines and panel projections. It gives no construction approval.

## Local validation

The exporter reconciled each layout with its own `Run/M*/Trial.json` and recorded the seven hashes in `Views.json`. The OpenSeesPy Studio v0.0.94 `load_project` and Tcl Studio v1.0.36-alpha `Project.load` source readers opened all 14 files headlessly. Their per-element connectivity and group memberships agreed. IfcOpenShell 0.9.0.post1 read all seven IFC2X3 files and verified the storey, member, hollow profile, concrete leaf and material associations. The local Edge check verified the 3D layout switch and storey 13 selection in M6, including 36 CHS legs and 20 damper legs, then switched to M0. Native desktop rendering and a Revit import were not tested.
