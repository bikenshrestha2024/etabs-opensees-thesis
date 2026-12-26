# Tests of the coupling beam elements

[Source](../../../tests/test_coupling_beam_parts.py) · [Coupling beam module](../components/model/lintel_beam_hinge.py.md)

One wall with one door is built in OpenSees.

- The listed parts are the elements and nodes that the solver holds, with the same tags.
- The mesh check of the full M0–M6 models has its own test, `test_r90_line_beams.py`.
- Both OpenSees Studio files show two beam parts of 600 × 1500 mm and no shell above the door. With `OPENSEES_LINTEL_BEAM_HINGE=OFF` they show the shells.
- Every model whose mesh allows it gets beams. A mesh with one panel per door, a model without doors and a request for shells keep the shells.
- A request for shells reaches the model as `OFF`, so it is not mistaken for no request.
- Both Studio files show the steel plates beside the concrete panels, with the element numbers of the solver.
- Both Studio files hold the steel stiffness of the saved model, in their own units.
- The mesh check lists exactly the plates that the builder adds, and the workflow audit counts them.
