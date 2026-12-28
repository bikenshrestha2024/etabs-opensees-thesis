# Buckling brace tests

[Test](../../../tests/test_buckling_braces.py) · [Module](../components/nonlinear_time_history/buckling_braces.py.md)

One 350×350×16 brace is pushed and pulled along its axis in OpenSeesPy. The tests check the axial stiffness against EA/L, the first buckling load against the AISC 1993 column curve within 12%, the tension yield force, and the lower compression strength in the second cycle. A section that is not a square tube, or a brace without released ends, must stop the run.

The deformation limits follow ANSI/AISC 342-22 Table C3.4, printed pp. 38–39. The former common brace, SHS 350 × 16 with ribs of 90 × 14 mm, is compared with a calculation by hand for its clear length of 3.567 m. A longer brace may shorten more, and a tube without ribs may shorten less.

The fracture range follows Ashwin Kumar and Sahoo (2018), p. 359. The round and the square brace are compared with a calculation by hand.

A tube with four flat ribs keeps its width and wall, carries the added area in its stiffness and strength, and its buckling deformation stays below its yield deformation.
