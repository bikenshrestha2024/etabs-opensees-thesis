# Buckling brace tests

[Test](../../../tests/test_buckling_braces.py) · [Module](../components/nonlinear_time_history/buckling_braces.py.md)

One 350×350×16 brace is pushed and pulled along its axis in OpenSeesPy. The tests check the axial stiffness against EA/L, the first buckling load against the AISC 1993 column curve within 12%, the tension yield force, and the lower compression strength in the second cycle. A section that is not a square tube, or a brace without released ends, must stop the run.

The deformation limits follow FEMA 356 Table 5-7, p. 5-44. A tube with width / wall 25 may shorten 1.4 times its buckling deformation after buckling, one with 17.5 may shorten 3.0 times, and the values stay at 4 and 1 outside the range of the table.

A tube with four flat ribs keeps its width and wall, carries the added area in its stiffness and strength, and gets the limit of a stocky wall, because the rib halves the free width.
