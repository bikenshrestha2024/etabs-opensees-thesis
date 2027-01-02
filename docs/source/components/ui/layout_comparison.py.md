# Comparison of M0 to M6

[Module](../../../../components/ui/layout_comparison.py) · [Tests](../../../../tests/test_layout_comparison.py) · [Numbers](../nonlinear_time_history/layout_effects.py.md) · [Script of the reports](../../../validation/20261231_FINAL_RUNS/layout_report.py) · [Page with the results](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md)

Three views of the [Results tab](size_results.py.md). The page on GitHub, the Excel workbook and the Word report use the same functions, so they always say the same.

| View | Shows |
| --- | --- |
| Layouts M1 to M6 against M0 | Mean change of 25 measures in percent and the layout with the lowest value |
| Effect of outrigger, belt, cap and dampers | Mean, lowest and highest change by each system, in how many intervals it is lower, and the reading |
| Balance of the goals, M1 to M6 | Mean change of each goal, and the mean of all goals with and without the column force |

A minus sign and blue mean less than the reference, orange means more. The layout filter is off in these views, because a comparison needs all seven layouts. Earthquake, direction and bars can be chosen. The views stay empty when no interval of the choice is finished in all seven layouts with equal bars.

`sentences(rows)` describes the matched intervals. `proposal(rows)` identifies how the lowest score changes when the column-force goal is omitted. The [supplement](matched62.py.md) compares event and window weights and reports independent references. Excel and Word open the same comparison from both forms.
