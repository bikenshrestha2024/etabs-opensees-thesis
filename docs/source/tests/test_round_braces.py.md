# Tests of the round brace tube

The `workpoint` tests use a mock command recorder to check the [pinned CHS trial](../../validation/20261228_TAPER17/BraceBasis/README.md) without running a model. They verify saved section properties, material commands, workpoint geometry, the adjacent-member factor, the beam apex sensitivity, nominal and design force references and rejection of incompatible saved inputs.

[Test](../../../tests/test_round_braces.py) · [Module](../components/nonlinear_time_history/buckling_braces.py.md)

`brace_pulls` with a share of 0.3 must follow ANSI/AISC 341-22 §F2.3(b) for a stocky and for a slender brace and refuse any other share above 0.3.

The builder must give every steel leg one round tube and leave the damper hosts alone. One brace is then pulled and pushed in OpenSees: stiffness, yield force and buckling load must match its area and slenderness.

The limits are worked out by hand from ANSI/AISC 342-22 Table C3.4, row 4. The square tube must keep its old limits. The last tests check the recorder fibres, the names in tables and the buckling curve, and that a round tube cannot be combined with ribs.
