# NBC 105:2025 coverage register form

[Source](../../../../components/ui/opensees_studio_nbc_coverage.py)

Opens from the converter (Module 37), the OpenSeesPy Studio, the Tcl Studio and the main GUI
(Group 1 button "NBC 105:2025 coverage register"). It works for a view-only export because it
reads no solver data. The top line gives the overall status and the number of open register rows
and mandatory gates. The left list shows each clause and annex with its indexed sections, sections
with a test and register rows. Select a group to list its sections with printed page, approval and test,
and select a section to see the evidence it still needs. The open mandatory gates are listed below.
The definitions are in [the coverage view](../nbc105/coverage_view.py.md). Nothing in this form is a
compliance approval.
