# Public copy of the reports

The public index distinguishes [the 12 m wall comparison](../../validation/20261224_Braces12m.md) from the archived 6 m X area studies. Preserve the archived files and their hashes. For a new comparison keep the member interactions alongside the combination totals.

[Source](../../../tools/publish_reports.py) · [Test](../tests/test_report_folder.py.md) · [Reports folder](../components/validation/report_folder.py.md)

Copies `REPORTS` of a study into [REPORTS](../../../REPORTS/README.md) of this repository.

```powershell
python tools/publish_reports.py "<study>/REPORTS" REPORTS
```

| Left out | Reason |
|---|---|
| Short trials and stopped records | They are not results |
| Single figures and data cards | The Word file and the result book hold them |
| `9_MODEL_CHECKS`, `MRSM_Results` workbooks and tables with a node column | They hold nodes and elements of the model |
| Files that still name a folder of the computer or an e-mail address | Private |
| Folders named with `--without` | For example an older layout comparison |
| Files above 20 MB | Size of the repository |

The folder of the study is removed from links and text of the copied files. A folder beside it becomes `../`. The local originals stay as they are. The tool prints each file that it leaves out for another reason than being a trial or a figure.

A second study, for example the common member sizes, goes into its own folder with `--study`:

```powershell
python tools/publish_reports.py "<other study>/REPORTS" REPORTS --study Common_sizes
```

A new publication replaces the files of the last one of the same study. Reports of other studies and files that you added by hand stay. The test compares every tracked file with `INDEX.csv`.
