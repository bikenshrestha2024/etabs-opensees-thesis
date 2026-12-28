# Test of the sizes and strengths on the run form

[Source](../../../tests/test_size_strengths.py) · [Module guide](../components/ui/size_strengths.py.md)

A small made-up design goes through `size_cells` and `strength_rows`. The test checks that every member type has its size, that unconfined and confined values stand side by side, that a wall web shows no hoops and that steel members show the same value twice. It checks the diameter over wall of the round brace against its limit. The two drop-down lists of `Panel` must narrow the table to one member type and one size.
