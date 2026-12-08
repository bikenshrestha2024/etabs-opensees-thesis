# 19 — Load-path and connectivity audit

**Current launcher:** [`16_AUDIT_LOAD_CONNECTIONS.py`](../../16_AUDIT_LOAD_CONNECTIONS.py)  
**Historical command:** `python tools/run_workflow.py 20_AUDIT_LOAD_CONNECTIONS.py` (compatibility dispatcher).

## Goal
Inspect direct node sharing and missing node references in an assembled export. This audit reads the serialized model and prints JSON without running OpenSees.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
Pass the folder containing `OpenSees_Complete_Model_Data_V118.json`.

```powershell
python 16_AUDIT_LOAD_CONNECTIONS.py "<assembled export folder>"
```

To save the report under the owning export, use:

    python 16_AUDIT_LOAD_CONNECTIONS.py "<assembled export folder>" --save

Every save creates a fresh run at
`09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LOAD_CONNECTION_AUDIT/<run>/`.
The source manifest fingerprints the exact serialized model bytes parsed
by the audit and records the launcher SHA-256. The report is written
atomically to `02_RESULTS/Load_Connection_Audit.json`. The manifest records
`PREFLIGHT_ONLY_NO_SOLVER_RUN` on successful publication. Stdout retains
the audit JSON and stderr identifies the saved copy. Keep saved reports
local when their `folder` field identifies a private project location.
[Historical diagnostic evidence](../../Diagnostic_Evidence/README.md)

## Validation and results
The audit reports shared node IDs. Review ties, diaphragm constraints and other force-transfer mechanisms separately before drawing load-path conclusions.

Node and support catalog entries must have unique integer identities. When two
keys such as `1` and `01` in the same catalog refer to the same integer ID, the
audit reports the ambiguity and stops. A single integer-string key remains
compatible with an integer element reference. Repeated keys in the serialized
JSON also stop the audit before parsing can discard an entry.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)

## 2026-12-05 — valid-node connectivity and indexed wall sharing

Baseline `c11fcc5635bf0036913b0a20f40782fe9a642955`, launcher blob `80e9869f6e090aabe7c51af80eb3d980d47e6a1f`. Direct node sharing counts now normalize integer tags once, exclude references absent from the supplied node inventory, and retain missing-reference occurrences in the original frame-then-shell order. Wall membership is counted once per distinct source wall object (not per cell); a node occurring in at least two such objects is a shared-wall node. All-frame union is built once. Existing JSON keys and ordering are retained; invalid/mixed-tag exports can legitimately produce corrected counts. The supported_nodes field describes intersection with the supplied support map only, not independently verified physical foundation classification. No change to gravity, mass, restraints, solver or material definitions.

Local exact baseline copy (Git blob matched) and patched copy: synthetic regression RED 1 failure, GREEN 1 pass; 30 randomized valid-input complete-report comparisons exact; compilation passed. Synthetic 800 wall objects / 3,200 cells / 1,200 frames / 12,000 nodes, seven paired file-read-inclusive repetitions: median 341.102 to 12.791 ms (26.67x), complete report equality. Not native solver timing. Regression added to existing repository test file; exact candidate CI pending. Node inventory/coordinate geometry, constraints, actual 32-foundation force recovery, fractional/boolean malformed tag rejection and native ETABS agreement remain outside this bounded correction. No native EDB/workbook was used.

Follow-up: reject fractional, floating-point and boolean node tags instead of coercing them to integer IDs. Integer JSON tags and integer strings are accepted. The first candidate reproduced both invalid-tag failures; the corrected copy passed both subtests and the mixed-tag regression. Fresh 30 randomized valid-report comparisons exact; compilation passed. Repeated synthetic benchmark: 342.320 to 13.613 ms (25.15x), exact complete output. Full repository CI for the revised head remains pending.
