# Reports and sources tab

[Source](../../../../components/ui/studio_results.py) · [Test](../../tests/test_report_sources.py.md) · [Sources](../validation/report_sources.py.md) · [Reports folder](../validation/report_folder.py.md) · [Workflow window](studio_device_workflow.py.md)

Tab 8 of the [workflow window](studio_device_workflow.py.md). The main GUI, Module 37 and both Studios open the same tab with **Reports & sources**.

| Table | Shows |
|---|---|
| Upper | Excel, Word and PDF reports of every stage, base shear against roof displacement, yield order, softening, layout comparisons and the NBC 105 check table of every linked layout |
| Lower | Clause with printed page, table, figure and equation, or paper with authors, title and DOI |

**Open the reports folder** copies the newest reports into `REPORTS` beside the cases and opens it. Looking at the table copies nothing.

`saved_results` reads the newest report of each run and stage. It opens the file in `REPORTS` when that is up to date. The column **Model** separates runs with beams held by the rigid floor from runs with released beams, and marks a short trial or a record that is not finished. A run without a report is not listed. Write the report in tab 4.

The newest [plain OpenSeesPy script](../model/direct_script.py.md) of each layout stands below its reports. **Open** shows it as text and never runs it.

`source_rows` searches all columns. **Open the source** opens the PDF of the code at the page, or the DOI.

The tab calculates nothing.
