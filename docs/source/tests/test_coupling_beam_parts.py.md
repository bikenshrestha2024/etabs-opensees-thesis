# Tests of the coupling beam elements

[Source](../../../tests/test_coupling_beam_parts.py) · [Coupling beam module](../components/model/lintel_beam_hinge.py.md)

One wall with one door is built in OpenSees.

- The listed parts are the elements and nodes that the solver holds, with the same tags.
- The mesh check accepts the beam elements and refuses a model without them.
- Both OpenSees Studio files show two beam parts of 600 × 1500 mm and no shell above the door. With `OPENSEES_LINTEL_BEAM_HINGE=OFF` they show the shells.
