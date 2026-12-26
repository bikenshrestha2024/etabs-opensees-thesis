# Signed force transfer at beam stations

[Code](../../../../components/nbc105/net20_equilibrium.py) · [Derivation and results](../../../validation/NET20_EQUILIBRIUM.md) · [Tests](../../tests/test_net20_equilibrium.py.md)

Use `python -m components.nbc105.net20_equilibrium ../outputs/Common480_CHS406x20_P28 ../outputs/NET20_406`. Add `--layouts M1` for a single-layout review in its own subdirectory. The CLI writes six CSVs under `Equilibrium`. It reads the physical frame map, the applied load patterns, the saved signed end forces and displacements, and the matching net-wall Tcl domain. It runs no analyses.

The geometry reader expects unmodified NET20 export commands, 32 physical supports, offset-free PDelta frame sections, explicit coupling beams and axis-aligned slab rectangles. Adapt the reader and tests when the mesh, shell formulation or constraint definitions change. The existing signed reaction checks exclude the two preloads without support files.
