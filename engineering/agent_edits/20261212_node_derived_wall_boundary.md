# Edit record: wall boundary lengths from mesh node positions

- Date: 2026-12-12
- Model: Claude Sonnet 5.5 (session label)
- Files: components/nonlinear_time_history/wall_boundary_mapping.py (node_derived_pier_layout, node_derived_manifest, CLI --from-node-positions), tests/test_node_boundary_and_cr1_sweep_20261212.py, docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md
- Why: user instruction to take the boundary zone directly from shear-wall node positions instead of a hand-written manifest.
- Sweep: every registered cR1 key is a ratio below 1 (birrell correlation coefficients excluded); no further absolute-a1 uses found.
- Not changed: the building replay (no manifest supplied), approved_for_nltha. Research only, not design detailing.
