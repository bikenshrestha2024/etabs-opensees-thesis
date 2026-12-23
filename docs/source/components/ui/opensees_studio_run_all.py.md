# Run all checks window

**Select M0–M6 linear stages** selects both states, one worker and the [linear stages and comparison](../model/linear_layout_matrix.py.md). Neither LTHA nor NLTHA starts with this preset. Use the linked Studio dock to share the same conda runner and project files.

[Source](../../../../components/ui/opensees_studio_run_all.py) · [Queue](../model/run_all_checks.py.md)

The same window opens from the main GUI, Module 37 and both Studios through `RUN_ALL_CHECKS`. Tick the stages and limit states, check the site values, pick the earthquake pairs and press **Start**.

The run is a separate process. Closing the window does not stop it, and reopening the window shows the latest run. **Stop** ends the active solvers of that run only. Double-click a stage to open its result folder. Leave every site field empty to use the matched workbook.

In OpenSeesPy Studio the **Run All** button opens this window when the review is linked to a saved export.

**Then run the same stages for M0…M6** adds the other layouts beside the open export. They run one after another with the same choices. The table follows the open export, and each layout keeps its own run folder.


## Linear core trials

Choose **Pier, coupling & pending loads** to inspect the [core review](../model/core_review.py.md) during reruns. Active neighbouring layouts appear below the stage list. Open the trial projects through their launchers to use the shared OpenSeesPy controls in both editions.
