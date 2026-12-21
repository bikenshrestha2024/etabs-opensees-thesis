# nodal_transfer_report.py — outputs for the transfer check

[`nodal_transfer_report.py`](../../../../components/validation/nodal_transfer_report.py) writes the result of
[`nodal_transfer.analyse`](nodal_transfer.py.md) for checking:

* `Nodal_Transfer.json`: full result with the read-first note. With a live domain the launcher also writes
  `Nodal_Transfer_Snapshot.json`, which `39_NODAL_TRANSFER.py --snapshot` can re-check later.
* `Free_DOF_Imbalance.csv`, `Snapshot_Consistency.csv`, `Unresolved_Elements.csv`, `Constraint_Transfer.csv`,
  `Family_Pairs.csv`, `Family_Interfaces.csv`, `Support_Share.csv`: written with the shared `write_table`, which
  refuses nonfinite numbers. Nonfinite inputs are reported by name and kept out of these tables.
* `Nodal_Transfer.png`: vertical and X support reaction per element family.
* `Nodal_Transfer.xlsx` (openpyxl, shared `style_workbook`) and `Nodal_Transfer.docx` (python-docx). Each is skipped
  with a printed message when its library is missing; the JSON, CSV and PNG are always written first.

`save_snapshot` and `load_snapshot` store the snapshot as plain JSON. `load_snapshot` can merge a
`{element tag: family name}` file. It reuses `_jsonable` from
[`stiffness_conditioning_report.py`](stiffness_conditioning_report.py.md) rather than repeating it.
