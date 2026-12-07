# 01 ETABS import review

## 2026-12-07 — Incomplete export handoff

An interrupted import can leave the previous model data, configuration, report and ID lookup beside newer partial files. The Model review guard already checked the incomplete-import marker. Six workbench actions bypassed it and could use those leftover files after the worker exited.

The same guard now covers HTML refresh, the detailed gravity Excel workbook, the assembled mesh view, the ID lookup, the frame and area load audit, and the saved-export rebuild. It recognizes the marker in both `01_ETABS_EXPORT/00_MANIFEST` and the older `00_SOURCE_MANIFEST`. A rebuild also keeps its validated export selection for assembly, report messages, and optional categorized mirroring.

If the warning appears, inspect the worker log and retry Import for the owning export. After a successful retry, check `01_ETABS_EXPORT/00_MANIFEST/IMPORT_COMPLETION.json` for the recorded EDB and assembly-report digests. Earlier saved exports without these records can still use the workbench. The marker checks govern dispatch from these workbench actions. Independent CLI runs and native model equivalence require their own evidence.

- [Workbench guide](../../docs/source/components/ui/application.py.md#import-to-model-handoff)
- [Worker completion and retry contract](../../docs/source/tools/etabs_conversion_worker.py.md)
- [Verification and findings](../../engineering/agent_edits/2026-12-07/01-etabs-import-action-guards.json)

## Earlier evidence

- [Export 01 source findings](20261113_EXPORT_01/01_IMPORT_FINDINGS.md)
- [Export 02 import and nonlinear readiness](20261113_EXPORT_02/01_IMPORT_AND_NONLINEAR_READINESS.md)
- [Export root and native verification gates](20261115_EXPORT_ROOT_ROLE_AND_NATIVE_GATES.md)
- [Post-conversion source and solver ID mapping](20261123_POSTCONVERSION_ID_MAPPING_WORKFLOW_AUDIT.md)
