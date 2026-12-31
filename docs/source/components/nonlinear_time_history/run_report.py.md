# Excel and Word report of a run

Plated-wall reports label total-on-solid-RC checks as gross RC references in the findings and dashboard. Review the [signed component forces](composite_shear.py.md) and independent plate screen separately.

[Source](../../../../components/nonlinear_time_history/run_report.py) · [Tables](report_tables.py.md) · [Figures](report_figures.py.md) · [Tests](../../tests/test_run_report.py.md)

```powershell
python -m components.nonlinear_time_history.run_report "<run folder>"
python -m components.nonlinear_time_history.run_report "<run folder>" --member beam 742
```

Every run writes its report when it ends. The form has the buttons **Excel and Word report** and **Member history**. A run that still goes or was stopped can be reported too. Its missing parts are named, never filled in. A new report gets a new folder and never replaces an earlier one.

The report goes to `REPORTS/<layout>/6_NONLINEAR/<run>` beside the cases, see [reports folder](../validation/report_folder.py.md). A run outside a case keeps it in the run folder.

| File in `RUN_REPORT` | Content |
|---|---|
| `Run_Report.xlsx` | Dashboard, settings, one sheet for each kind of member, material states, histories, energy, checks, figures, literature |
| `Run_Report.docx` | Main results, model, rigid floor and beam release, response, members, material states, checks, limits, clauses with pages, references with title, authors and DOI |
| `Run_Report.json` | Status, main results and list of missing parts |
| `figures` | One PNG per figure |

The dashboard numbers are formulas that read the other sheets, and its charts are Excel charts. Its member sheets hold the peaks of every element: axial force in tension and compression, shear, bending moment, torsion, rotation and material state. The sheet **Histories** follows the critical member of each kind. `--member` saves every step of any other member. Kinds are beam, column, wall, pier and coupling beam.

The Excel file needs the package `xlsxwriter` and the Word file `python-docx`. A missing package is named and the other file is still written.

The report names the direction of the run. One direction is a project check, because each run is long. NBC 105:2025 §9.3.2.3(c) asks for two analyses of each pair, with the two components interchanged.

The report is a research output. It is not a design approval.

## Whole earthquake, steel plates and strengths

The Word report shows the whole earthquake with the calculated seconds marked, the forces of the steel plates in the walls, and the unconfined and confined strength of the governing sections. A program that loaded the run already gives it as `run`. The run then holds the tables and the figures, and the [page of the run](run_page.py.md) uses them.

## Braces that buckle or yield

`_brace_sentence` counts the braces from their forces: at least 95 % of the buckling load or of tension yield (`report_tables.NEAR`). Before 31 December 2026 it searched the state for the word "buckling". Round tubes use other words there, so the reports of M5 and M6 said that no brace came near its strength although some had buckled.

## Yielding and softening

The main results name the order in which the member types yield and the share of the early stiffness that is left at the largest roof displacement. The report also has figure 25 and the table of members past yield.

The dashboard and the Word report also show how many whole walls are above the shear limit on the planes through their openings.
