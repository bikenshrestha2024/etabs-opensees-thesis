# Reports and sources tab

[Source](../../../../components/ui/studio_results.py) · [Test](../../tests/test_report_sources.py.md) · [Sources](../validation/report_sources.py.md) · [Reports folder](../validation/report_folder.py.md) · [Workflow window](studio_device_workflow.py.md)

Tab 8 of the [workflow window](studio_device_workflow.py.md). The main GUI, Module 37 and both Studios open the same tab with **Reports & sources**.

The combined Trial 3 and Chi-Chi Excel and Word files appear alongside the dated reviews when the linked model and the report index verify. The combined files are snapshots. Their coverage can lag the live queue. Chi-Chi XY and YX use different reinforcement schedules.

| Table | Shows |
|---|---|
| Upper | Excel, Word and PDF reports of every stage, base shear against roof displacement, yield order, softening, layout comparisons and the NBC 105 check table of every linked layout |
| Lower | Clause with printed page, table, figure and equation, or paper with authors, title and DOI |

**Open the reports folder** copies the newest reports into `REPORTS` beside the cases and opens it. Looking at the table copies nothing.

`saved_results` reads the newest report of each run and stage. It opens the file in `REPORTS` when that is up to date. The column **Model** separates runs with beams held by the rigid floor from runs with released beams, and marks a short trial or a record that is not finished. A run without a report is not listed. Write the report in tab 4.

The newest [plain OpenSeesPy script](../model/direct_script.py.md) of each layout stands below its reports. **Open** shows it as text and never runs it.

## Trial 3 reports

For a linked case in `OutriggerBeams/T3/Cases`, the tab checks the model and configuration hashes from the layout's build record against the indexed Review 57 inputs. Matching cases can open the project copies of **Final sizes**, **Strength comparisons** and **Review 57**. The final schedule proposes six hoop legs at the affected storey 13 beams. The recorded histories used four legs. The six-leg check uses saved forces.

The tab also links the reviewed Word and Excel reports from Reviews 58–60 for the matching layouts. Each report relates to one short XY interval. Its window record must identify the same job, model and input receipt. Each format appears once per job. The tab prefers a verified, identical copy under the case reports folder, falls back to the indexed project copy and omits unavailable or altered reports. Opening a report checks its digest again. The [offline tests](../../tests/test_studio_results.py.md) cover these rules.

`source_rows` searches all columns. **Open the source** opens the PDF of the code at the page, or the DOI.

The tab calculates nothing.

## Review 61

Review 61 is a shared publication linked to matching models. The original four-leg windows and six-leg schedule have separate labels.

## Review 62

Review 62 adds one Office pair to the shared catalogue in both Studios. The existing study and model fingerprint checks still apply.

## Review 63

Both catalogues include the shared seven-window comparison. The M1 and M3 reports require the corresponding verified Critical job and model.

The shared report list also includes both Office formats for Northridge, Hector Mine and member details. The schedules can differ by run. Check the published interval and installed reinforcement before comparing layouts.
