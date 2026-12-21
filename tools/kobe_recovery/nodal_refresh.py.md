# Stress and action changes at one committed state

[Implementation](nodal_refresh.py) · [Nodal audit](nodal_phases.py.md) · [Native wall responses](wall_scan.py.md)

The isolated M6 worker freezes the converged seismic preload at zero time. It queries static reactions and every global element end action, then records the material and section responses below. It calls `reactions("-dynamic")`, reads those responses again and compares every end action and reaction with the earlier reading. A change in time or nodal displacement invalidates the test. This is a repeatability check at rest. It cannot measure damage progression, step-size error or stress evolution during strong motion. An earlier change caused by the first static force query would precede this comparison.

| Per-node CSV field | Quantity checked on the incident elements |
| --- | --- |
| `delta_wall_kPa`, `delta_wall_strain` | Maximum absolute difference over five plate components at four points and all seven layers of each retained wall. [WallScan](wall_scan.py) reads 119,000 paired vectors per observation. |
| `delta_frame_kPa`, `delta_frame_strain` | All fibers at all five Lobatto sections of every force-based RC frame segment. [FiberSection3d](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/section/FiberSection3d.cpp#L1297-L1313) returns y, z, area, stress and strain. |
| `delta_steel_kPa` | Uniaxial material stress of each retained steel truss. |
| `delta_slab_kN_m`, `delta_slab_kNm_m` | Maximum membrane or shear force per metre, and maximum bending or twisting moment per metre, respectively. [ShellDKGQ](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/element/shell/ShellDKGQ.cpp#L574-L594) supplies four sets of eight stress resultants per slab. |
| `delta_end_kN`, `delta_end_kNm` | Maximum absolute change across global force and moment components of the element ends at this node, including arms, hinges, beam halves and devices. |
| `delta_reaction_kN`, `delta_reaction_kNm` | Same comparison for the node's reaction, including restrained and transferred components. |

Material stresses live at integration points. Each endpoint or corner inherits the largest absolute component change of any incident element for that channel. These are incident material changes, with no interpolation or averaging into fictitious nodal stress. Element ends use their own six-component block. A blank means no attached channel. In particular, the diaphragm masters carry constraint equations without elements, and a spring or Maxwell force alone supplies no continuum stress. The counts in a channel refer to distinct nodes with that observation. One integration point may affect several rows.

Any nonzero difference is retained for review in this repeatability diagnostic. Its magnitude matters separately. The count of changes is neither a strength limit nor evidence of a failed member. The worker writes no production history and installs no global recorder.

## Terminal transient evidence

The bounded M6 audit reads the same channels at the last committed step using
dynamic reactions both times. It records 40 device axial forces separately
and checks the six transferred force and moment resultants of each unloaded
upper arm about a common origin. `Terminal/Nodes.csv` contains all 20,755
nodes, including the 25 diaphragm masters. The RC fiber checks include
columns, beams and core edge frame segments represented by force-based elements.
Coupling beam halves and hinge arms contribute end actions.

After the response readings, `GimmeMCK(0, 0, 1)` with a zero time increment
forms the current structural stiffness. UmfPack exports the sparse matrix
with `printA`. The worker verifies identical time, translation, rotation,
velocity and acceleration before and after extraction. The tangent comes
from a terminal diagnostic. The run ends there. The matrix and equation map
have individual hashes. An assembly failure leaves an incomplete audit for
review. See [Scott (2020), GimmeMCK coefficients and zero-step example](https://openseesdigital.com/2020/05/17/gimme-all-your-damping-all-your-mass-and-stiffness-too/)
and [NIST GCR 17-917-46v1, §5.2.2](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89).
