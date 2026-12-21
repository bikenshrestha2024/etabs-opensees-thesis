# stiffness_history_report.py — outputs for the stiffness change check

[`stiffness_history_report.py`](../../../../components/validation/stiffness_history_report.py) writes the result of
[`stiffness_history.run`](stiffness_history.py.md):

* `Stiffness_Change.json`: full result and the read-first note.
* `Stiffness_Change_Summary.csv`: one row per case and channel (base shear against roof in X and Y, each device):
  number of half cycles, reference and its basis, stiffness at peak amplitude, minimum and last, their ratios, the
  period-elongation indicator, total work, threshold and status.
* `Half_Cycles.csv`: every half cycle, with start and end time, displacement and force, amplitude, offset, secant
  stiffness, ratio and work.
* `Stiffness_Change.png`: `K / K_ref` against time for base shear against roof, X and Y, one line per case.
* `Stiffness_Change.xlsx` and `Stiffness_Change.docx`. Each is skipped with a message when openpyxl or python-docx
  is missing.

CSVs go through the shared `write_table`; a missing or nonfinite value is an empty cell.
