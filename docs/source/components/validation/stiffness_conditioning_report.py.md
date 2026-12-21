# stiffness_conditioning_report.py — outputs for the ill-conditioning check

[`stiffness_conditioning_report.py`](../../../../components/validation/stiffness_conditioning_report.py) writes the
result of [`stiffness_conditioning.analyse`](stiffness_conditioning.py.md) for checking:

* `Stiffness_Conditioning.json`: full result with the read-first note. Infinite values are written as text.
* `Diagonal_Contrast.csv`, `Nonpositive_Diagonals.csv`, `Extreme_Directions.csv`: written with the shared
  `write_table`, which refuses nonfinite numbers.
* `Diagonal_Contrast.png`: log10 diagonal contrast per DOF type, labelled with the softest node.
* `Stiffness_Conditioning.xlsx` (openpyxl, shared `style_workbook`) and `Stiffness_Conditioning.docx`
  (python-docx). Each is skipped with a printed message when its library is missing; the JSON, CSV and PNG are
  always written first.

`save_matrix` and `load_matrix` store K as COO arrays with one (node, DOF) owner per equation in a compressed
`.npz` (no pickled objects), so a matrix taken from any domain can be checked later with
`38_STIFFNESS_CONDITIONING.py --matrix`.
