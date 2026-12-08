# 02 — OpenSees/OpenSeesPy solver tasks

The existing working analysis implementations remain in `components/model/`, `components/gravity/`, `components/modal/`, `components/response_spectrum/`, `components/nonlinear_time_history/`, `components/sections/`, and `components/shared/`. These are **canonical source paths today**; editing the pointers here changes no structural behavior.

The new `src/thesis_core/` neutral schema and `src/opensees_engine/` minimal benchmark form an **opt-in standalone prototype**. It does not handle the full RCC core wall, slab mesh, FVD, BRB or 25-storey model, and must not replace working launchers.

Use `python tools/run_standalone_benchmark.py` only for the demonstrated small elastic benchmark. It requires OpenSeesPy but does not need ETABS. Project-scale acceptance remains blocked by the existing engineering gates.

[Beginner guide](../engineering/topics/OPENSEES.md) · [future dependency boundary](../engineering/rules/MODULE_BOUNDARIES.md)

## Find an NLTHA run

Select the transfer root or its `07_NONLINEAR_TIME_HISTORY` directory as the destination for Module 31. A managed run has a `00_INPUT_SOURCE/CASE_MANIFEST.json` and a `02_RESULTS/DIRECT_EXISTING_NLTHA_STATUS.json`. The manifest identifies an input-only check, a verified short XY/YX pair or a full numerical pair. Read the detailed status for the checked endpoints and history fingerprints. [ETABS handoff](../01_ETABS/README.md#hand-off-a-completed-transfer-to-openseespy) · [Direct NLTHA runbook](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#4-running-nltha-immediately-on-the-existing-exported-model)

### Review saved runs and response packages

- Open the `02_RESULTS` status for the recorded outcome and both orientation endpoints. Use the solver log and first-step evidence for an interrupted or failed run. [Triage guide](../docs/programs/21_NLTHA_TRIAGE.md)
- For verified paired histories, Module 31 can publish or retry the response ZIP without another solve. Keep the solver status and publication receipt together in `02_RESULTS` and the managed ZIP in the sibling `07_EXPORT_ZIP` folder. [Package publication and verification](../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results)
- Generate the private Excel register with `--verify-response-packages` after copying results to another machine. The saved-run sheet links verified ZIPs and reports whether each covers a truncated trial or a full record. The comparison, literature and engineering acceptance links remain in the register. [Excel verification guide](../docs/source/tools/build_thesis_delivery_workbook.py.md#verify-local-response-packages) · [Thesis evidence index](../docs/00_THESIS_DELIVERY_INDEX.md)

## Standalone OpenSeesPy verification (B01–B12)

Use launcher 35 for the standalone Studio and keep generated records with the local verification evidence. The acceptance matrix identifies the native evidence needed to extend each benchmark finding to the thesis model. [Launcher guide](../docs/programs/35_VERIFICATION_STUDIO.md) · [Thesis acceptance matrix](../tools/verification_studio/THESIS_VALIDATION_MATRIX.md)

## Completed user-submitted B01–B12 benchmark run (2026-11-16)

The independent Verification Studio v2.1.0 single-file run records **11 native component PASS + 1 analytical-only PASS (B12), 58/58 recorded metrics passed** with OpenSeesPy 3.8.0. [Engineering evidence and open acceptance gates](../REVIEW_MAIN/00_MODEL/20261116_B01_B12_STUDIO_RESULTS_AND_ACCEPTANCE.md).

The **main model-readiness GUI now includes “OpenSees B01–B12 verification”**, launching the standalone Studio in a separate Python process. This does not change model readiness status or the production solver.

### Import a local Studio run

```powershell
python tools/verification_studio/import_verified_runs.py --results "<PRIVATE_RUN>" --project "<PRIVATE_CASE>"
```

The importer accepts the run or its `cases` subfolder. Use `--project` for the owning export, including when starting from a nested analysis folder. The summary records B01–B12 evidence consistency and keeps thesis equivalence and full-record acceptance at `NOT_VERIFIED`.

### From the main thesis GUI

Open **NLTHA Readiness / Evidence Dashboard**, then use **OpenSees B01–B12 verification** to start the standalone benchmark GUI. After the run, choose **Import B01–B12 evidence** and select the run or its `cases` folder. Both the dashboard and CLI write the summary to `REVIEW_MAIN/VERIFICATION_STUDIO/B01_B12_COMPONENT_EVIDENCE_SUMMARY.json` in the owning export. The dashboard records the child-process log in `09_SOFTWARE_DIAGNOSTICS/RUNS/READINESS_TOOL_LOGS/`.

[Output review checkpoint](../engineering/agent_edits/2026-12-06/02-opensees-studio-evidence.json)
