# Wall and coupling-beam section forces

[Source](../../../../components/nbc105/wall_section_actions.py) · [Combinations](linear_foundation_combinations.py.md) · [Reinforcement design](reinforcement_design.py.md)

`WallSections` turns shell nodal forces into the forces a wall is designed for. Each pier row gives P, V in plane, V out of plane, T, M in plane and M out of plane at its bottom and top. Each coupling beam gives the same six at its left and right end.

- P is positive in tension. M in plane is positive when the +X or +Y end is compressed.
- `wall_elements` maps every source shell to its solver elements. A shell that the wall-edge plan split keeps both parts.
- The wall corners of the core are joined by five-node connectors. Their force is added to the pier cuts they cross. Without them the base cut of M1 missed 1,181 kN.

M1, ULS, 23 December 2026: wall and column base shear equals the applied base shear, 25,174 kN in X and 25,549 kN in Y. The vertical sum differs by 2,308 kN, which is the load applied directly at the base nodes.
