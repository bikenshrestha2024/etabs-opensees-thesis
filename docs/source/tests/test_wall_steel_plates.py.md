# Tests of the steel plates in the walls

[Test](../../../tests/test_wall_steel_plates.py) · [Module](../components/nonlinear_time_history/wall_steel_plates.py.md)

- One panel yields at fy/√3 × area, with free and with held in-plane rotation. Its first stiffness is G t l / h.
- A plate below 10 mm is refused. A wall row without a plate gets none.
- The pier shear holds the plate, and the saved history names its share.
- Eq. H6-1 of AISC 341 decides with a plate. A thin plate does not lower the limit of the concrete wall.
- The storey shear, the energy and the peak recorders count the plates with the walls.
- One setting of the study puts the plate into every wall pier and leaves it out above the doors.
- The weight counts steel in place of concrete. The elastic plate takes the force that its stiffness gives.
- The elastic plate is checked by Eq. H6-1 and as a plastic strip. Hand values are used for shear alone, axial force alone and bending alone.
- The bars of a pier stay the same with a plate. A plate that is too weak is named and fails the combination.

## Taper verification

The two-level fixture exercises a thickness change, wrong floor order, a missing object and an excluded header. The 25-level study separately checks the weight increment against displaced concrete.
