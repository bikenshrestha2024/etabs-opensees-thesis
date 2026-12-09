# 2026-12-09 — Output writers against the shared stage-path helpers (prompt 01 Step 4, static)

Base: `551b1fd` (main). SOFTWARE_ONLY. Tools reused, none added: `tools/audit_output_stage_ownership.py` (run with `--report-dir` outside the repo), `components/inputs/output_contract.py::create_case_run`, `components/inputs/output_layout.py`. The reports were written to a temporary folder and are not committed.

## Measured
| Item | Result |
|---|---|
| Active Python files scanned by the ownership audit | 485 (the strict navigation audit counts 992 modules; the two tools use different scopes) |
| Possible write calls found | 1,375 across 12 owner groups (largest: TOOLS 311, COMPARISONS 246, GRAVITY 155, NLTHA 151) |
| Declared run-stage calls (`create_case_run`, `owned_run_destination`, `analysis_output_folder`) | 72 |
| Contract violations | 0 |
| Cross-owner declarations for review | 12 |
| Dynamic-stage declarations for review | 2 |
| Legacy-reference candidates (review queue) | 33 |
| Parse errors | 0 |
| Layout and ownership tests | 27 passed, 1 skipped, 15 subtests (`test_crossmodule_output_stage_ownership`, `test_audit_output_layout`, `test_canonical_esm_output_routing`, `test_esm_single_output_owner_20261123`) |
| Files that mention a literal stage folder name outside the two helpers | 34 (most are readers, GUI labels or audits; not individually classified) |

The audit's own assessment is `STATIC_INVENTORY_NOT_RUNTIME_OUTPUT_OR_ENGINEERING_VERIFICATION`. A declaration is not proof of a write, and a clean result does not prove files land where they should.

## Findings
- **W1 (no violation).** Zero contract violations and no parse errors. Most active writers already go through `create_case_run` or `owned_run_destination`.
- **W2 (flag reviewed, looks intended).** `components/gravity/gui_and_reports.py` lines 502 and 556 create `ETABS_EXPORT` runs (`BEAM_FORCES`, `ANALYSIS_LOT_REFERENCE`/`COMBINED_REFERENCE`) with state `SOURCE_ONLY`. They consolidate ETABS source tables, so the stage matches the content even though the module owner is GRAVITY.
- **W3 (open question).** `components/modal/rayleigh.py` line 195 defaults to `analysis_output_folder(..., stage='ESM')`, so the modal Rayleigh ledger lands in `03_ESM` and not `04_MODAL`. It reads `NBC105_ESM_Story_Weights_Assembled_V118.csv`, which may be why. Same pattern in `components/validation/etabs_comparison.py` line 253 and `seismic_review_bundle.py` line 107 (ESM stage from comparison modules). Whether Rayleigh output belongs in 04_MODAL is a decision for you; moving it is a writer-plus-reader migration and was not attempted.
- **W4 (dynamic stage).** `components/validation/component_baselines.py` line 30 passes the stage as a variable; the audit cannot resolve it statically.
- **W5 (not done).** The 34 literal-stage files and 33 legacy-reference candidates still need classification into reader, label, audit or writer. Top candidates by legacy references: `components/ui/organized_results.py` (12), `components/equivalent_static/organized_exports.py` (7), `components/validation/design_checks.py` (6), `components/validation/etabs_comparison.py` (6).
- **W6 (existing guard).** A test already fails when a writer leaves the standard (`test_crossmodule_output_stage_ownership.py`); prompt 01 Step 4.2 therefore needs no new test, only the classification in W5.

## Not changed
No writer, reader, path or code was edited. Atomic temp-file writes, manifests and refusal to overwrite another case are already described in `docs/OUTPUT_FOLDER_STANDARD.md` (manifest SHA check, linked-destination rejection); not re-verified here.

## Verdicts
Software: static audit exit 0, 27 layout tests passed. Numerical: not applicable. Native: not run. Engineering acceptance: unchanged.

## Next single action
Classify the 33 legacy-reference candidates (reader / label / audit / writer) starting with `components/ui/organized_results.py`, and decide W3 with you.

## Erratum (added 2026-12-09, later session)
The "34 files mention a literal stage folder name" count above used a pattern that also matched file names such as `NBC105_ESM_...` (`05_ESM` inside `NBC105_ESM`). With a lookbehind that rejects letters and digits before the stage number, 37 files contain a literal stage folder name or `OpenSees_Analysis_Results`. The separate stage-literal inventory combines these files with the ownership-audit queue. [Stage-literal classification](20261209_STAGE_LITERAL_CLASSIFICATION.csv) · [Rayleigh stage and classification review](20261209_RAYLEIGH_STAGE_DECISION_AND_LITERAL_CLASSIFICATION.md)

## Follow-up at `085af45e`

The strict ownership audit scanned 485 Python files and found 1,375 possible write calls, 33 legacy-reference candidates, zero contract violations and zero parse errors. The follow-up opened the cited ranges in all 33 candidates, covering 95 marker occurrences. Nineteen files had a reader or discovery role, seven had writer or destination-routing logic, 12 had labels or metadata, and eight contributed to audits. A file can have several roles. These counts describe the inspected markers and their callers. [Candidate ledger](ledger/20261209_OUTPUT_LEGACY_REFERENCES.csv)

- The Rayleigh file flagged in W3 is the empirical ESM preamble. Its default stage corresponds to the ESM story-weight ledger that the consumer searches first. The flagged ETABS comparison and seismic bundle calls select existing ESM input locations. [Rayleigh stage decision](20261209_RAYLEIGH_STAGE_DECISION_AND_LITERAL_CLASSIFICATION.md#part-a--where-should-the-rayleigh-output-live) · [Story-weight reader](../../components/inputs/project_workbooks.py#L1163) · [Comparison selector](../../components/validation/etabs_comparison.py#L250) · [Review bundle reader](../../components/validation/seismic_review_bundle.py#L88)
- The two dynamic stage declarations resolve in their callers. Component baselines use the shared `SOFTWARE_DIAGNOSTICS` stage for both directions. The worker-payload helper validates LTHA or NLTHA before calling the run-directory owner. [Component baseline](../../components/validation/component_baselines.py#L19) · [Worker-payload owner](../../components/inputs/output_contract.py#L831)
- ESM's linked-first and direct-first workflows reached different discovery branches. When OpenSees Direct wrote a canonical `03_ESM/STATUS` batch and the linked ETABS workbook finished later, the automatic comparison searched the historical `ESM_Runner_Status` directory and could stay pending. The recorded-result reader checks both locations for the selected case using the Direct writer's stage resolver. [ETABS-linked comparison](../source/components/equivalent_static/etabs_linked_excel.py.md)
- The Module 31 workbook readback used the first same-name archive found. A stale preferred copy could prevent the workbook from reaching a matching copy already in the evidence tree. The workbook now tries the in-scope paths in order and links the first archive to pass the existing receipt, source and orientation checks. [Workbook archive verification](../source/tools/build_thesis_delivery_workbook.py.md#verify-local-response-packages)

The gravity preload call from `assembly.py` to `solver_stack.py` still has a legacy default destination. Before moving that output, trace the native and isolated-runtime consumers and test their ability to reopen both current and historical evidence. [Assembly preload call](../../components/model/assembly.py#L1864) · [Gravity writer](../../components/gravity/solver_stack.py#L561)
