# Live linear OpenSeesPy mesh

[Source](../../../../components/model/linear_domain.py) · [Run window](../ui/opensees_studio_run_all.py.md) · [Assembly](assembly.py.md)

Run `python -m components.model.linear_domain STUDY --open` in the thesis environment. STUDY contains M0 through M6. Use a dedicated worker because the builder clears the current OpenSees domain. The worker stages model files in a temporary folder, preserves the original exports and never starts a time history.

For each layout, the [complete model builder](../../../../components/model/assembly.py) creates three unloaded domains. One uses 1D + 1L gravity. Two use the separate seismic source for the ULS and SLS stiffness settings. The same builder supplies the linear solvers. This is an independent rebuild rather than an inspection of a running solver. Check the actual gravity, ESM, MRSM and initial P–Delta results separately.

The [OpenSeesPy output commands](https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html) return solver node and element tags, coordinates, ordered connectivity, fixities and constraint sets. The audit compares these with the converted geometry and the [wall-edge plan](elastic_wall_edges.py.md). It checks coordinates to 10⁻⁹ m, the 32 foundation tags and the [rigid diaphragm](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html) retained and constrained sets. The source master column is checked individually with [getRetainedNodes(tag)](https://openseespydoc.readthedocs.io/en/latest/src/getRetainedNodes.html). This does not test every multipoint constraint coefficient. A graph search starts at supports and uses installed elements, including edge connectors and retained braces, without diaphragm ties.

Each [ShellMITC4](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) uses the solver node order. The split children carry the parent area ID. Connectors are separate elements. Braces replaced by FVDs are omitted from the linear domain without assigning viscous stiffness. Check the omitted host count against the bound review. The Studio project tree shows source geometry. Use Mesh.html in OpenSees_mesh for actual OpenSees tags. Domains.csv records model and configuration fingerprints. This test cannot establish mesh convergence, member strength, conditioning, native ETABS equivalence or design acceptance.

Test with `python -m pytest tests/test_linear_layout_matrix.py`.
