# One folder for every report

[Source](../../../../components/validation/report_folder.py) · [Test](../../tests/test_report_folder.py.md) · [Reports tab](../ui/studio_results.py.md) · [Public copy](../../tools/publish_reports.py.md)

`REPORTS` stands beside the cases M0 to M6 and holds every Excel, Word, PDF, web and table report. A case with another name keeps its own `REPORTS` inside itself.

```powershell
python -m components.validation.report_folder "<folder that holds M0 to M6, or one case>"
```

The button **Open the reports folder** in tab 8 does the same and opens it.

| Folder in `REPORTS` | Content |
|---|---|
| `<layout>/1_GRAVITY` | Load path, storey, diaphragm, pier, coupling beam and brace tables of 1.0D + 1.0L |
| `<layout>/2_STATIC` | Support actions of the equivalent static cases |
| `<layout>/3_MODAL`, `4_SPECTRUM`, `5_LINEAR_HISTORY` | Workbooks and figures, one folder for each limit state |
| `<layout>/6_NONLINEAR/<run>` | Excel, Word, result book and check tables of a full record |
| `<layout>/6_ELASTIC_BUILDING/<run>` | Time history with an elastic building, where only the dampers are nonlinear |
| `<layout>/6_NONLINEAR_TRIALS/<run>` | The same for a short trial or a record that was stopped |
| `<layout>/7_STEEL_DESIGN`, `8_CODE_CHECK`, `9_MODEL_CHECKS` | Designed steel, NBC 105:2025 check table, support and weight audits |
| `ALL_LAYOUTS` | Layout comparisons, member checks over all earthquake records, linear review and outrigger storey study |
| `INDEX.csv` | Layout, stage, model basis, origin and SHA-256 of every file |

| Rule | Reason |
|---|---|
| New nonlinear reports, result books, member histories and layout comparisons are written here | One place to look |
| Other stages keep their files, and the newest report of each is copied | Other programs read the originals |
| An original is never moved or changed | It is the evidence of the run |
| A file that you changed stays, and the fresh copy gets `_2` | Your notes are not lost |
| A file that is open in Excel or Word is named and skipped | Windows locks it |
| Raw histories, model data and logs are not copied | They are data, not reports |

To add a new kind of report, add a row to `STAGES` or `BESIDE`.

The folder calculates nothing. A report is research output and not a design approval.

The load combination tables go to `8_LOAD_COMBINATIONS` of each layout, and the [sizing schedule](../nbc105/sizing_schedule.py.md) goes to `ALL_LAYOUTS/SIZING_SCHEDULE`.

Public copies of further studies are in `STUDIES/<name>` with the same folders inside. See [public copy](../../tools/publish_reports.py.md).

The [stiffness report](stiffness_basis_report.py.md) is saved in `Stiffness_Basis` beside the cases and goes to `ALL_LAYOUTS/STIFFNESS`. Launcher 41 writes the same report for one case, and the newest of these goes to `8_STIFFNESS` of that layout.

## Damper sizing

`ALL_LAYOUTS/FVD_SIZING` holds the [damper size of M2, M4 and M6](../sections/fvd_building_sizing.py.md) with the response of all layouts, one folder for each calculation.

## Common bars

`ALL_LAYOUTS/COMMON_BARS` holds the Excel and Word report of the bars that M0 to M6 share ([guide](../nbc105/common_design_report.py.md)).

`add_file` adds the line of one published file to `INDEX.csv`, or renews it. Every other line keeps its bytes, so two programs can add lines without a conflict in the rest.
