# OpenSees Studio workbench controller

Use [Saved layouts](opensees_studio_run_all.py.md#load-m0m6-directly) above the code references to switch directly to a verified assembly. The workbench rechecks the model hash before displaying its results.

For linked M0–M6 exports, `--stage RUN_ALL_CHECKS --linear-layouts` opens the [linear preset](../model/linear_layout_matrix.py.md) without starting a run. It verifies the supplied model and optional config digests first.

See [shared FVD and motion controls](studio_device_workflow.py.md) for selection persistence, study provenance and solver comparison.

The scrollable model page groups input links and keeps the stage controls reachable. Link Kobe SLS study accepts XY and YX input receipts plus modal evidence from the same assembly. The case header shows the beam-weight basis.

The controller opens a standalone Tk window or a child of the thesis workbench. It selects a saved ETABS export, reads its assembly and configuration fingerprints, and shows the converted node, frame segment and shell panel counts. The launcher's optional `--model-sha256` lets a returning Studio viewport reopen the same saved model. The controller verifies the selected case again before dispatching a view, analysis, or evidence action. [Controller](../../../../components/ui/opensees_studio_module.py) · [Case loader](opensees_studio_case.py.md)

**Open converted model in Studio** uses the configured Tcl-capable
edition when it can open a project directly. Each edition's project action selects its own format,
preserving the same model fingerprint and FVD configuration. **Set
executable…** saves each edition independently. **Open saved Studio
project…** reopens a linked case through its material receipt and chooses the
configured edition by extension. For an independent ogunc project, the
path is copied for **Ctrl+O**. Modules 01 and 02 open this workbench with
their current export selection. Source file hashing, project generation and
saved-run discovery use worker threads, and Tk owns window updates.
[Shared project writer](opensees_studio_project.py.md)

The six analysis shortcuts open the existing Gravity, Modal, ESM, MRSM and linear/nonlinear time-history controls. Generated builder binding uses the case's export manifest, and ESM receives the exact case folder as an explicit constructor argument. The analysis tools retain their own input and execution gates. View-only exports disable analysis controls. [Program guide](../../../programs/OPENSEES_STUDIO.md) · [Analysis navigation](../../../programs/00_PROGRAM_INDEX.md)

**NBC 105:2025 load cases and combinations** starts the same case-bound
combination table available from both Studio Run pickers. The process checks
the model, configuration and source EDB fingerprints before showing the table.

**NBC 105:2025 Part 1**, beside the export selector, opens the same reference as the converter and the two linked Studio analysis selectors. You can read the clauses or review scope before selecting an export. [Part 1 desktop reference](nbc105_part1.py.md)

**Diaphragm and slab load transfer** opens a read-only view for the selected assembly. Select a storey to see the original slab load patterns and the slab portion of structural self-weight. The assembly fingerprint, shared structural joints, and per-node load-ledger reconciliation come from the same assembly in the GUI and both Studios. [Load audit](../model/load_audit_review.py.md)

**Numbered operations** opens the current numbered workflow beside the model,
with direct routing to case-aware controllers and an options dialog for
canonical commands. A selected export can be used for input readiness before
the assembly exists. Case-based operations check assembly identity, and
command dialogs refuse a changed selection before dispatch. The attached
Studio viewport opens this tab with `--operations`. [Operation routes](studio_workflow.py.md)

**Browse stage folder** opens the named stage directory in the owning export. A stage folder can contain results for several model versions. **Linked analysis and results** opens the shared [live report](opensees_studio_runs.py.md). The workbench verifies the selected export and updates the report in the background while it is open. **Find saved runs…** searches manifested runs in the owning export and requires the assembled-model SHA-256. The match identifies the assembly bytes. Interpret the run's limit state, support and mass policies, records and engineering acceptance from its own evidence.

Focused tests cover owner dispatch without execution, failure cleanup, exact model matching on a shared rebuild owner, changed selections, and the standalone event loop. [Test guide](../../tests/test_opensees_studio_module.py.md) · [Engineering acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

For a saved ULS FVD pilot, **Open selected run or model** opens the existing comparison with a file selector for previewing verified recorder CSVs, including physical support reactions and device histories. The complete files remain available in the run folder.

## W42 wall-only diagnostic

The converter and both Studio Analysis case lists open the same local W42 coupled-wall time-history controls. Saved metrics and signed histories appear in the standard Results viewers on the matching export. See the [model and source guide](../nonlinear_time_history/coupled_wall_history.py.md) for geometry, citations and limits.

The converter's saved-run table opens a linked LTHA history in the same verified CSV preview used for other analyses. An older LTHA run with no history CSV opens its results folder.

## Physical foundations

Gravity Results opens the saved physical-foundation mapping audit as a table in the converter and both Studio editions. The receipt binds the ETABS source and OpenSees assembly. The audit records joint identity, coordinates and restraint flags.

## Inspect the regular mesh

Choose the rebuilt export in the converter or linked Studio workbench. Open the slab and diaphragm review to inspect the number of independent groups, assigned nodes, and grid pitch in metres. The common case loader checks the [rigid floor plan](../model/load_and_diaphragm_audit.py.md). Both Studio project formats receive the same member tags, Z-normal planes and independent retained nodes. Their materials evidence identifies the spatial grid. The 3D mesh viewer labels the actual spacing. The slab workbook defaults to the current hash-checked root on these exports.

Rebuild open Studio review projects from the new assembly. Never attach a prior mesh's responses by node number. The geometry view and assignments do not establish that the rigid-floor assumption satisfies the displacement screen.


## Diagrams

**Diagrams…** draws the selected result table: member actions for one source frame, or a storey, floor, pier,
coupling-beam or brace table over the building height
([component transfer](../shared/component_transfer.py.md)).

`DAMPED_NLTHA` opens the [damped run form](studio_damped_nltha.py.md). Other stage forms first offer to [update old case code](../model/case_runtime.py.md).

**Run all checks** (`RUN_ALL_CHECKS`) opens the [combined run window](opensees_studio_run_all.py.md) for the linked export.

Click a saved layout to load its verified assembly into the workbench and bring its [individual linear controls](opensees_studio_run_all.py.md#load-m0m6-directly) forward. The batch button opens a separate seven-layout window. Finish pending Studio operations before switching layouts.
