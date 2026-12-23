# Wall and coupling-beam check tests

[Source](../../../tests/test_wall_coupling_checks.py)

Checks element tag mapping around replaced headers, envelope files, grade parsing, the nonlinear run options and hinge node numbering above reserved tags. A small loaded wall checks that each pier cut returns the applied shear, weight and moment, with a stiff link beside one row. Older records must fall back to signed sums.
