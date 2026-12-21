# storey_stiffness_report.py — outputs for the storey stiffness screen

[`storey_stiffness_report.py`](../../../../components/validation/storey_stiffness_report.py) writes the result of
[`storey_stiffness_profile.screen`](storey_stiffness_profile.py.md):

* `Storey_Stiffness.json`: full result, source and the read-first note.
* `Storey_Stiffness_Profile.csv`: every case, axis and storey, with its stiffness, ratio to the storey above, ratio to
  the mean of the three above and its status.
* `Soft_Storeys.csv`: the `IRREGULAR` rows only (header only when none).
* `Storey_Stiffness_Profile.png`: stiffness against storey on a log scale, one panel per axis, soft storeys circled
  in red.
* `Storey_Stiffness.xlsx` and `Storey_Stiffness.docx`. Each is skipped with a message when openpyxl or python-docx
  is missing.

CSVs go through the shared `write_table`; a missing value is an empty cell.
