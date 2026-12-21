# Elastic M6 boundary histories

[Source](interface_shapes.py) · [Modal extraction](layout_basis.py.md) · [Boundary test](interface_cut.py.md) · [Tests](../../tests/test_interface_review.py)

Run `python -B -m tools.kobe_recovery.interface_shapes` from the private One_Metre directory with the project on PYTHONPATH. Use the reference environment and the registered M6 diagonal study. This one-time capture requires a new NodePhases/Interface folder. Preserve an existing evidence bundle.

The extractor reads the six coordinates at each node before the ordinary OpenSees wipe. Each vector is normalized by the square root of its translational nodal mass product, using this elastic reference model's mass convention. See the OpenSeesPy [nodeEigenvector](https://openseespydoc.readthedocs.io/en/latest/src/nodeEigenvector.html) and [modalProperties](https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html) documentation. This reconstruction applies only to the saved model with that mass assignment.

Compare the source and basis receipts, periods, signed axes and all 40 link projections. A global sign per eigenvector can differ. A reordered or rotated cluster needs a fresh review. The M6 export held 20,755 nodes and 96 modes. Reconstructing the relative motion along each damper axis from its two endpoints gave a maximum absolute projection error of 1.14 × 10⁻¹⁸. Verified.json records the sign map and archive digests. This verifies the interface to the original elastic basis. The [preload tangent](condition_trace.py.md) defines a different eigenproblem.

Keep the mode arrays and all model data private. The main [comparison](interface_review.py.md) distinguishes prescribed, reduced and coupled tower histories.
