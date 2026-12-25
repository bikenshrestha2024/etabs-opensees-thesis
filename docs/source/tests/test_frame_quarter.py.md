# Independent frame regression tests

The bar design gets one extra combination for each static ULS pair: frame members carry the forces of the frame alone, beams that end on a wall and the walls get only gravity, the whole building stays unchanged, and the brace rule does not raise these forces. The 25% follows the larger shear of the saved static and spectrum records, and records of another model are refused.

Run `python -m pytest tests/test_frame_quarter.py` for reference-shear selection, invalid input handling, member acceptance, retained frame spans, concurrent signs, command selection and reporting. The [Size480 integration run](../components/nbc105/frame_quarter.py.md) requires the private linear records and OpenSeesPy.

`test_second_order_forces_follow_a_cantilever` compares the second-order forces with the exact answer of one column: base moment H·h + P·u with u = H / (3EI/h³ − P/h).
