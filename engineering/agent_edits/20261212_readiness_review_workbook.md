# Edit record: readiness review workbook

- Date: 2026-12-12
- Model: Claude Sonnet 5.5 (session label)
- Files: components/model/readiness_workbook.py (new), components/model/readiness_gui.py (button), components/model/README.md, docs/source/components/model/readiness_workbook.py.md, tests/test_readiness_workbook_20261212.py
- Why: user asked for an Excel file to review every readiness check individually in one place.
- Observed: the user's screenshot shows all 16 checks confirmed with reference "a" and reviewer "a"; the workbook flags such rows PLACEHOLDER_ENTRY. The existing syntactic guard still accepts them; approval stays unticked.
- Not changed: approval logic, approved_for_nltha. Discovery only.

## Update: one main workbook
Sheets now: Review checklist, Workstreams (dashboard status and claim problems), Values in use (flattened available project values and PEER research values), Missing inputs, Open items, Evidence files, Model identity. GUI button renamed "Export MAIN review workbook (Excel)". Culprit elements are not included until a replay finishes.
