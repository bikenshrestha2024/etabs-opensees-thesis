# Results and sources tab

[Source](../../../../components/ui/studio_results.py) · [Test](../../tests/test_report_sources.py.md) · [Sources](../validation/report_sources.py.md) · [Workflow window](studio_device_workflow.py.md)

Tab 8 of the [workflow window](studio_device_workflow.py.md). The main GUI, Module 37 and both Studios open the same tab with **Results & sources**.

| Table | Shows |
|---|---|
| Upper | Word and Excel reports, base shear against roof displacement, yield order, softening, layout comparisons and the NBC 105 check table of every linked layout |
| Lower | Clause with printed page, table, figure and equation, or paper with authors, title and DOI |

`saved_results` reads the newest report of each run. The column **Model** separates runs with beams held by the rigid floor from runs with released beams, and marks a short trial or a record that is not finished. A run without a report is not listed. Write the report in tab 4.

`source_rows` searches all columns. **Open the source** opens the PDF of the code at the page, or the DOI.

The tab calculates nothing.
