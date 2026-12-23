# Run all checks window

[Source](../../../../components/ui/opensees_studio_run_all.py) · [Queue](../model/run_all_checks.py.md)

The same window opens from the main GUI, Module 37 and both Studios through `RUN_ALL_CHECKS`. Tick the stages and limit states, check the site values, pick the earthquake pairs and press **Start**.

The run is a separate process. Closing the window does not stop it, and reopening the window shows the latest run. **Stop** ends the active solvers of that run only. Double-click a stage to open its result folder. Leave every site field empty to use the matched workbook.

In OpenSeesPy Studio the **Run All** button opens this window when the review is linked to a saved export.

**Then run the same stages for M0…M6** adds the other layouts beside the open export. They run one after another with the same choices. The table follows the open export, and each layout keeps its own run folder.
