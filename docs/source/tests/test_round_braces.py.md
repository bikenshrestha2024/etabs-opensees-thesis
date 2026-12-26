# Tests of the round brace tube

[Test](../../../tests/test_round_braces.py) · [Module](../components/nonlinear_time_history/buckling_braces.py.md)

The builder must give every steel leg one round tube and leave the damper hosts alone. One brace is then pulled and pushed in OpenSees: stiffness, yield force and buckling load must match its area and slenderness.

The limits are worked out by hand from ANSI/AISC 342-22 Table C3.4, row 4. The square tube must keep its old limits. The last tests check the recorder fibres, the names in tables and the buckling curve, and that a round tube cannot be combined with ribs.
