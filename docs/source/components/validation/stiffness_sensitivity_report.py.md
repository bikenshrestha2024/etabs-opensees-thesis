# stiffness_sensitivity_report.py — outputs for the stiffness sensitivity study

[`stiffness_sensitivity_report.py`](../../../../components/validation/stiffness_sensitivity_report.py) writes the
result of [`stiffness_sensitivity.run`](stiffness_sensitivity.py.md):

* `Stiffness_Sensitivity.json`: full result, source and the read-first note.
* `Sensitivity_Summary.csv`: one row per case. It holds T1–T3 and their percent change, the peak drift and its
  storey, the drift and roof change, and the base-shear share (%) of each element family, for X and Y.
* `Variants.csv`: every change with its basis, property, factor, target and as-built modifier.
* `Storey_Response.csv`: per case, direction and storey: force, displacement, drift ratio, shear and secant
  stiffness.
* `Unsupported_Elements.csv`: element properties OpenSees did not accept.
* `Stiffness_Sensitivity.png`: T1 change per variant and drift profiles in X and Y.
* `Stiffness_Sensitivity.xlsx` and `Stiffness_Sensitivity.docx`. Each is skipped with a message when openpyxl or
  python-docx is missing.

All CSVs go through the shared `write_table`. A nonfinite value (for example an infinite storey stiffness when a
storey does not move) is written as an empty cell, never as a number.
