# Tests of the buckling of a ribbed tube

[Test](../../../tests/test_strip_buckling.py) · [Module](../components/sections/strip_buckling.py.md)

Two plates with known results come first: held at both edges (factor 4) and free at one edge (0.425 + (b/a)²). A plain square tube must buckle like four plates.

Then three ribs with the same steel are compared on the tube of the braces. The rib of 70 × 18 mm looks best in the code table, but the whole face buckles at the stress of the former 90 × 14 mm rib. The chosen 84 × 15 mm rib must be at least 12% better. The last test checks that the shortening limit of a brace uses the worst of wall, rib and whole section.
