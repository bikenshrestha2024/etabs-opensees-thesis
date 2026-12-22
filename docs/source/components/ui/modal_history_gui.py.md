# modal_history_gui.py — window of the modal time history

**Python source:** [components/ui/modal_history_gui.py](../../../../components/ui/modal_history_gui.py)
**Opened from:** the main window (**45 — Modal time history of all records**) and the linear time-history window.

The window collects the inputs of [launcher 45](../../45_MODAL_TIME_HISTORY.py.md), starts it in its own process and shows
its log. `command_lines` turns the fields into the arguments of the launcher; no calculation is done here, so the window, the
command line and both OpenSees Studio editions give the same result.

- Without an output folder the run goes to a new folder in the linear time-history stage of the project.
- With a project folder the suite tables are listed in OpenSees Studio. The launcher refuses a project whose model data is not
  that of the response spectrum run (SHA-256).
- **Comparison with the response spectrum** opens the figure of the last run.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md)
