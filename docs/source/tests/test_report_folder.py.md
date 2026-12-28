# Tests of the reports folder

[Test](../../../tests/test_report_folder.py) · [Reports folder](../components/validation/report_folder.py.md) · [Public copy](../tools/publish_reports.py.md)

- The newest report of every stage is copied, and raw histories and model data are not.
- The originals keep their bytes.
- The index names the origin, model basis and SHA-256 of every file, without private paths.
- A second collection copies only new reports, and keeps a file that the reader changed.
- A file that is open in another program is named and the others are still copied.
- A publication of one study keeps the reports of every other study.
- The report writers and the layout comparison write into the folder.
- The public copy holds no private path, no node table and no trial.
- Every tracked file in `REPORTS` matches its index, and all seven layouts are there.

```powershell
python -m pytest -q tests/test_report_folder.py
```

- The damper sizing has its own place in the folder and is listed in the index.

It also checks that `add_file` adds or renews one line and leaves every other byte of the list.
