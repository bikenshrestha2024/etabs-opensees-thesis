# Wall and coupling-beam check tests

[Source](../../../tests/test_wall_coupling_checks.py)

Checks element tag mapping around replaced headers, envelope files, grade parsing, the nonlinear run options and hinge node numbering above reserved tags. A small loaded wall checks that each pier cut returns the applied shear, weight and moment, with a stiff link beside one row, also when a shell is split into several. A push out of the wall plane must return its shear, moment and torsion. Older records must fall back to signed sums.

The whole-wall tests join piers only across an opening, add the piers at one instant, use the net area, and read the saved histories of a run that has no live sum.
