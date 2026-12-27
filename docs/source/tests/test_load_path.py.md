# Tests of the gravity load path

[Test](../../../tests/test_load_path.py) · [Module](../components/gravity/load_path.py.md)

One 6 m bay with four columns, five beams and a 140 mm slab carries a floor finish of 1.5 kN/m². The whole 54 kN must reach the supports. The check passes with the current floor element and fails with the one used before 26 December 2026. It also fails when the number of supports is wrong. A floor with two braces below it shows that their part is not counted as slab. A brace that holds a damper is listed but not built, and brings nothing. A brace that is missing without a damper stops the check.

### Partial floor assignments

The reported mean intensity divides the unfactored pattern by the meshed area of only its source floor objects. Repeated nodal contributions identify the same object once. Unresolved sources give an empty intensity. This changes the display only. Check roof and occupied levels separately in the U800 baseline.
