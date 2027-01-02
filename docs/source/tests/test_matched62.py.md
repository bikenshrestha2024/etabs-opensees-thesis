# Comparison checks in Forms 46 and 47

[Tests](../../../tests/test_matched62.py) · [Scope and evidence](../components/ui/matched62.py.md)

The tests check that a change has a known, nonzero reference. They reject a mismatched motion, schedule, setup, time range, duplicate or incomplete set. They verify the two weighting choices, all seven hardware rosters, complete windows and historical action counts. A hidden Tk window checks table navigation separately from active monitors. No analysis process is required.

Use `python -B -m pytest -q tests/test_matched62.py tests/test_layout_effects.py tests/test_layout_report.py tests/test_layout_comparison.py` from the project root.
