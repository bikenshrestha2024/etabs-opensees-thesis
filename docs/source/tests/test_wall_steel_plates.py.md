# Tests of the steel plates in the walls

[Test](../../../tests/test_wall_steel_plates.py) · [Module](../components/nonlinear_time_history/wall_steel_plates.py.md)

- One panel yields at fy/√3 × area, with free and with held in-plane rotation. Its first stiffness is G t l / h.
- A plate below 10 mm is refused. A wall row without a plate gets none.
- The pier shear holds the plate, and the saved history names its share.
- Eq. H6-1 of AISC 341 decides with a plate. A thin plate does not lower the limit of the concrete wall.
- The storey shear, the energy and the peak recorders count the plates with the walls.
