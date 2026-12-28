# Floor transfer at the NET20 gravity joints

[Implementation](../../../../components/nbc105/net20_slab.py) · [Tests](../../../../tests/test_net20_slab.py)

Run `python -m components.nbc105.net20_slab ../outputs/NET20_406` after the seven verified service-gravity captures. This reads the pinned archives without invoking OpenSees. The separate `Slab20` folder holds `Summary.csv`, `Joints.csv` and `BeamJoints.csv`. Each layout has 7,000 slab cells, 8,325 distinct slab joints and one row for each physical joint. The beam file is a filtered trace for 287 and 331. Do not add those rows again.

For each node, the downward transfer to the rest of the structure is the downward external slab load plus the signed global Z component of the assembled shell resisting vector. This convention makes an unsupported interior node sum to zero. The solver already includes this transfer. Adding it as an extra beam load would count it twice.

The external load is the 140 mm M45 slab self-weight of 41,987.598 kN from the source areas and material unit weight, plus floor finish, live and partition loads of 18,000, 48,000 and 18,000 kN respectively. All percentages use 125,987.598 kN. Other loads, including wall line loads, influence the coupled full-building response but are excluded from this denominator. A separate slab-only load case would be required to establish the response to surface loads in isolation.

Assignment takes precedence at column joints and wall or transfer-arm joints. The latter include nodes listed in wall-to-slab interpolation constraints, even if the weight of a particular node in the interpolation is small. The remaining beam-line category includes brace apex joints. Group totals are based on connectivity and cannot separate the share taken by each connected member or its base reaction.

| Layout | Beam-line joint share |
|---|---:|
| M0 | 36.691% |
| M1 | 37.420% |
| M2 | 36.691% |
| M3 | 38.102% |
| M4 | 37.371% |
| M5 | 38.776% |
| M6 | 37.663% |

M1 storey 13 gives 136.214 kN downward at node 3938, beam 287, and 136.217 kN at node 6998, beam 331. Each has a directly applied share of 23.623 kN. Across all layouts the largest residual at the 3,675 interior nodes per layout is below 0.000001 kN. The small residual establishes vertical equilibrium for this mesh. It does not verify slab reinforcement, punching, diaphragm flexibility, mesh convergence or seismic transfer.

## Repeating the mesh comparison

Keep the effective membrane and bending stiffnesses and physical area loads fixed. Remesh self-weight, floor finish, live and partition load contributions by cell area while preserving their six force and moment resultants. Preserve frame line loads, connections and edge compatibility. Vary diaphragm conditions separately. Compare integrated nodal forces along corresponding edges. [OpenSees ShellDKGQ](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ShellDKGQ.cpp#L1199-L1204) omits transverse shear strains, while [ShellMITC4](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/shell/ShellMITC4.cpp#L1283-L1298) includes them. A zero transverse section shear channel in the former cannot establish zero edge transfer. The [previous ETABS sensitivity](../../../validation/20261206_ETABS_OPENSEES_HANDOFF_FINDINGS.md) used a different building input.
