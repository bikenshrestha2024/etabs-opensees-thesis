# Buckling brace tests

[Test](../../../tests/test_buckling_braces.py) · [Module](../components/nonlinear_time_history/buckling_braces.py.md)

One 350×350×16 brace is pushed and pulled along its axis in OpenSeesPy. The tests check the axial stiffness against EA/L, the first buckling load against the AISC 1993 column curve within 12%, the tension yield force, and the lower compression strength in the second cycle. A section that is not a square tube, or a brace without released ends, must stop the run.
