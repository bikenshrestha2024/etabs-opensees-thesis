# fvd_layout_report.py — outputs of the FVD layout study

[`fvd_layout_report.py`](../../../../components/sections/fvd_layout_report.py) writes the result of launcher 43:

* `FVD_Layout_Study.json`: device set, layouts, ranking, device demand, settings and the read-first note.
* `Layouts.csv`: every layout of every export, with device counts per role and axis, and the skipped ones with the
  reason.
* `Layout_Ranking.csv`: rank within each direction and basis. It lists devices, the total horizontal coefficient,
  the mode and its period against the bare period, effective mass ratio, Maxwell and dashpot ξ, the peak force and
  its device, the largest amplitude, status and flags.
* `Device_Demand.csv`: every device of every screened layout, with its amplitude, β, Maxwell and dashpot energy, peak
  force, stroke and flag.
* `FVD_Layout_Ranking.png`: the top 15 layouts per direction and basis (Maxwell bars, dashpot dots).
* `overrides/<layout>_<basis>.json`: inactive, unreviewed override files for the chosen layouts.
* `FVD_LAYOUT_STUDY.json`: the same runs in the [fvd_study](fvd_study.py.md) format. The launcher checks it loads.
* `FVD_Layout_Study.xlsx` and `FVD_Layout_Study.docx`. Each is skipped with a message when openpyxl or python-docx
  is missing.

The ranking files are absent when the launcher runs with `--no-screen`.
