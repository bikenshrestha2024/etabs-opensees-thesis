# Tests of the stiffness report

[Source](../../../tests/test_stiffness_basis_report.py) · [Module guide](../components/validation/stiffness_basis_report.py.md)

The tests compare the hand formulas with small OpenSees models of a slab strip, a wall strip and a brace. They check the factors of NBC 105:2025 Table 3-1 on a small case, the storey ratios, the exponent k of the load and the refusal of results from another model. They open the workbook and the Word file to check the formulas, stored values, comments, clauses and sources. One test runs launcher 41 with a prepared result.
