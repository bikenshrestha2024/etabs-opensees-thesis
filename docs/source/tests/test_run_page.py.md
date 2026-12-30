# Test of the page of a finished run

[Source](../../../tests/test_run_page.py) · [Module guide](../components/nonlinear_time_history/run_page.py.md)

Uses a small saved run and made-up member rows. It checks that the page names the highest deciding check and its member, that a side value above 1 does not decide, that a check above its limit stands in the first line, that each check keeps its code clause, that the data link carries its SHA-256, that no local path is written, and that the list of runs follows from the pages.

The list of runs names the building that it belongs to. It also checks the curves, the storey and member files, the links to the Excel and Word files, and that a small picture keeps the colour of a small mark.
