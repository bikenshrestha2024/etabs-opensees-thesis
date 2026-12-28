# Tests of the brace ends, plate welds and studs

[Test](../../../tests/test_brace_end.py) · [Module](../components/nbc105/brace_end.py.md)

The tests compare the connection force and the shear lag factor with their formulas. All checks of the chosen sizes must stay within 1.00. A shorter weld, a slot without side plates and a shorter plate inside the beam must fail. A heavier tube must need more of the gusset and the studs.

The stud forces must add up to the force and the moment on the plate. The stud use in the walls must match the existing wall plate calculation. Every row must name its rule with a page. The drawing must be valid and show every stud of one face.
