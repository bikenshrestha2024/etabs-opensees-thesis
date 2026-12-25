# application.py — source documentation

Click **M0** through **M6** under **Saved layouts** to open that model’s Direct OpenSeesPy controls and previous results. **M0–M6 ESM / MRSM** opens a separate seven-layout run. Neither action starts a solver. Skip ETABS export when using these saved models. [Instructions](opensees_studio_run_all.py.md#load-m0m6-directly).

See [shared FVD and motion controls](studio_device_workflow.py.md) for selection persistence, study provenance and solver comparison.

**Python source:** [components/ui/application.py](../../../../components/ui/application.py)
**Git baseline content SHA:** 161215192a5a81092db6bc79f54170bde1996848
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

The RC fiber-section exporter passes both SteelMPF yield stresses as positive magnitudes and uses positional curvature and hardening arguments. Its concrete core and surrounding cover patches share the hoop-centreline boundary. The export regression executes the generated Python with OpenSeesPy and checks compression after reversal and the sum of the concrete patch areas. [SteelMPF command](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/SteelMPF.html) · [PEER report, Appendix B.3](https://peer.berkeley.edu/publications/2015-12)

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 13 November 2026 — Main launcher information architecture

**Purpose / source:** The existing Python Tk application shell in `components/ui/application.py` has been reorganized for a sequential structural-engineering workflow without changing the ETABS COM extractor, source mappings, solver entrypoints or numerical code.

**Seven operational stages:** Import & audit; Build the model; Gravity & NBC setup; Linear analysis; Nonlinear analysis; Material laboratory; Review & results. Each stage has two specifically labelled tool groups. Previously always-visible 3-column button stacks have been replaced with a native `ttk.Notebook`; no physical analysis is run when navigating tabs.

**Operator controls:** The original ETABS .EDB, output folder, read-only import action and assembled-model rebuild remain above the stages. All 41 static tool actions (plus four dynamically listed saved visualizations) retain their original Python callbacks. A global text search indexes all registered buttons and opens the exact original action on selection. It does not invent or infer sources and is not a search of model results.

**Responsiveness and accessibility:** Reduced minimum window to 1000×700 and form minimum width to 1000. Each tab contains two groups rather than three full-height columns. Standard Windows controls remain keyboard focusable. The main conversion log has both scrollbars, Copy Log and first/latest controls. Source directory utilities are compact rather than occupying three full-width rows. Notebook tab visibility on narrower Windows/DPI installations requires manual QA.

**Engineering gates:** Visual categorization is not approval. The workflow preserves existing source-read-only ETABS import, prerequisite checks and independently launched analytical modules. Tab order is explanatory, not a batch dependency solver; do not interpret a later tab as passed unless its real gate evidence exists.

**Verification:** `tests/test_main_launcher_workflow_layout.py` checks compile-time AST, original callback registration count, known module launch handlers, search and log. Native Windows 125%/150% scaling, ETABS COM and dynamic menu keyboard navigation still require manual verification.


## 2026-11-15 — export organization and readiness message

The ETABS export GUI now exposes a default-on **Create SHA-verified categorized export copies** checkbox. After native extraction+assembly, the app uses the existing `components.inputs.export_mirror.export_mirror` to copy root generated evidence into `01_ETABS_EXPORT/01_SOURCE..09_REVIEW`, and writes `01_ETABS_EXPORT/00_MANIFEST/analysis_stage_index.json`. It **never relocates/removes** original flat files or changes solver source paths. An already-existing categorized file with different content causes a distinct `EXPORT_ORGANIZATION_NEEDS_REVIEW` log, not a false model conversion failure; the operator must inspect the file hash conflict. Running export a second time is not a reason to overwrite evidence. This is a synchronous copy stage and may take time for the project's large generated HTML/JSON files.

The success dialog now distinguishes `elastic_assembled` from `analysis_ready` and `nonlinear_ready`: a clean assembly error list is **not** physics, source equivalence or material-calibration acceptance. Stage viewers only discover candidates until SHA/case status and native engineering checks pass.


## 2026-11-15 V162 — compact source filters in storey Plotly view

The `structure_postscript` within `components/ui/application.py` previously created a separate two-column/tall source-filter card above the Plotly 3D scene, showing Storey, Element, Section, ETABS object ID and topology tag simultaneously. It is now a compact flexible filter row with the frequently needed Storey / Element / ETABS property controls always visible, while exact source object/topology filters remain accessible under an HTML `Source object filters` disclosure. The original Plotly hover/clicked object detail is preserved and occupies its own readable row.

**Concrete correctness fix:** the original source filter had `gd.data.forEach(... original[i] ...)` using an original trace snapshot. The shared ID highlighter adds a temporary Plotly selection trace after that snapshot. Running a storey/section filter after highlighting could dereference `original[i] === undefined` and fail; the loop is now confined to `gd.data.slice(0,original.length)`, and visibility changes target exactly `meta.map((_,i)=>i)`. The selected highlight overlay is therefore not modified/hidden by source filters. These are purely visualization trace changes, not OpenSees geometry, physical stiffness, links, or engineering calculations.

The prefix/storey/member selector is injected separately by `components/model/id_audit.py` into all three exported Plotly 3D/browser views (and related Plotly HTML). See `REVIEW_MAIN/00_MODEL/20261115_V162_PLOTLY_VIEW_ID_CLASSIFICATION_AND_USABILITY.md`. Regression: `tests/test_shared_3d_prefix_selector.py`. Native ETABS and actual local Chrome UI interaction are not tested by the CI source checks.


## 2026-11-16 — runtime stage visibility, ID lookup guard and on-demand assembled mesh

The Import tab's ID lookup button now checks for an actual nonempty HTML before invoking the browser. While an ETABS worker is active, it refuses to show a possibly stale prior-run lookup and explains that the audit is generated during late assembly. After the run, a missing file produces a Tk warning identifying its expected path and the Excel audit status, not Edge ERR_FILE_NOT_FOUND.

The conversion status parses the worker's [STEP START]/[STEP OK] records and displays the current stage, elapsed time, and time since a log line. It logs the selected saved floor_subdivisions at worker start, explicitly distinguishing FE mesh refinement from visualization resolution. The value is never changed by this UI improvement.

Each launch now tails its own timestamped diagnostic log. The **Open worker log** action resolves the selected export and opens its active attempt, its most recent timestamped log, or its legacy log. [Worker completion and retry guide](../../tools/etabs_conversion_worker.py.md)

The new Import action "3D actual assembled 4×4 mesh (on demand; no ETABS rerun)" creates the view in a background thread from fingerprint-matched, already-assembled OpenSees V118 model files. It neither invokes ETABS nor changes real ShellMITC4 or gravity elements; see docs/source/components/ui/assembled_mesh_view.py.md.

Four ETABS source 3D/load HTML views are still generated during conversion and remain available by their existing buttons, but the converter no longer automatically opens four browser tabs at completion. They share a single local plotly.min.js via Plotly's include_plotlyjs='directory' output; this avoids repeating the library payload in each HTML. Browser output is local/offline; keep plotly.min.js alongside the source views if moving them. Actual runtime reduction is not established until the user's ETABS_Conversion_Worker.log stages are profiled.

Validation: tests/test_assembled_mesh_view.py and existing GUI workflow layout checks. Native ETABS OAPI and Windows GUI QA remain required. No structural calculation, source EDB or mesh-count policy was altered.


### Performance regression follow-up: November 15 to November 16

Source comparison 9041cb6 (November 15) to cb4c296 (November 16) shows 119 intervening commits. A separate ETABS child worker was introduced with mandatory project EDB hash and optional workbook preflight, plus default enabled SHA verified export mirror. The optional role preflight had independently digested the full EDB for every one of the four source roles, even when no registry was configured. It now computes that EDB checksum once per preflight. Workbook hashes still require source equality, and the EDB is still hashed by the separate project-output provenance stage; no source verification has been disabled.

SHA verified categorized export mirroring is now optional/off by default. The original model and existing categorization mechanism remain available through the checkbox for deliberate use. This prevents hashing/copying all flat artifacts as mandatory import completion work. More granular worker logs mark project hash/layout, optional workbook verification, ETABS CreateObjectProgID, ApplicationStart, OpenFile, source point/diaphragm progress, area/frame extraction, assembly, and optional mirroring. An Import button opens the current worker log and a prolonged-no-output warning remains advisory, never forcibly kills ETABS.

This instrumentation does not prove which stage took ~19 minutes on the actual Windows machine. The private time-stamped worker log is the required discriminating evidence. No 4x4 FEM shell mesh, column offsets, ETABS assignments, gravity loads, or analysis solver is changed by this patch.


### Same-export concurrency protection

The Import-stage separate 4/8/16 slab-mesh workflow and "Rebuild assembled model from saved ETABS export" now reject invocation while the main ETABS worker is still writing the same export folder. Previously users could start a second whole-building mesh assembly and large formula workbook while the original conversion was incomplete, increasing disk/CPU contention and risking inconsistent source inputs. This is a real concurrency risk, not proof that the current 19-minute worker run suffered such overlap. The read-only on-demand assembled 3D viewer also remains unavailable until conversion finishes. No physical mesh reductions or sources are applied.

### November 16 batched source inspector and assembly heartbeat
The original ETABS source structural view remains a grouped high-rise overview. The detailed connectivity inspector now compresses all source-element lines by (category, story, ETABS section/property), serializing every source object to indexed metadata for the exact ID dropdown, click-to-select and single spotlight. No engineering mesh is rebinned; the original ETABS object geometry is the source of this display. The 3D load inspector groups identical pattern/story/UDL-value surfaces and frame arrow records, preserving per-point original hover IDs and numeric values. Trace counts are logged with `[VISUALIZATION COMPACTION]`. All source audit CSV/JSON output remains unchanged.

The Tk main conversion status consumes `[ASSEMBLY PHASE START]` and `[ASSEMBLY HEARTBEAT]` lines emitted by `components/model/assembly.py`, providing measured progress through conforming source-panel ShellMITC4 refinement, spatial node indexing, frame splitting and load-path stages. This visibility does not imply numerical solver progress. A Windows ETABS native run and browser interaction benchmark are required for final performance acceptance; test source figure compaction with `tests/test_source_view_compaction.py`.

### 2026-11-17: optional detailed gravity formula workbook

The Gravity & NBC tab now provides **Generate detailed storey-gravity Excel from saved model (no ETABS)**. The operation is available only after the main conversion ends and only when the selected export contains the complete assembled model, matching config and final report. A background worker starts the distinct Python CLI, so Excel's formula expansion does not freeze Tk or start CSI ETABS. Duplicate clicks are guarded; the user receives the workbook path or an explicit error. It does not alter the numerical model, supports or gravity load pattern.

The normal ETABS Import and `prepare_complete_export` keep the source ledger, reconciliation and CSV/JSON mandatory but defer the expensive mesh-level formula workbook by default. `Gravity_Storey_Workbook_Status_V131.json` makes the deferred status explicit. See `docs/source/components/gravity/storey_loads.py.md` and `REVIEW_MAIN/08_SOFTWARE_SECURITY/20261117_GRAVITY_EXCEL_EXPORT_PERFORMANCE_ROOT_CAUSE.md`.


### 2026-11-17 — Import-stage gravity Excel call to action
The Import tab's source audits group now includes **Generate full gravity load-path Excel (on demand; no ETABS rerun)**. This invokes the same validated, asynchronous `_generate_storey_gravity_excel` callback already on the Gravity/NBC stage. It requires a completed source export, compatible assembled model/config and a successful report, and never calls ETABS or rebuilds ShellMITC4 cells. The workbook is `Gravity_Storey_Load_Breakdown_V131.xlsx`: mesh-cell pressure formulas and node-level gravity source-load path for ETABS/Excel source-load review, available when needed rather than blocking all conversions. **It is not a native support reaction calculation** and does not, by itself, resolve differences among 32, 76 and 97 restraints. Actual solved reactions require separate ETABS/OpenSees joint reaction comparison, support ID crosswalk, fixity checks and equilibrium gates. Both GUI access points share a single guarded callback. Regression: `tests/test_gravity_excel_import_action.py`.

## Import audit terminology
Lowest-elevation six-DOF fixities in the topology/load-only preview are explicitly preview-only. The connected solver chooses its own support profile. The primary thesis model retains 32 physical supports and 44 additional wall mesh points pending source-matched edge transfer. Production readiness and literature-based exploratory execution are distinct; import success does not approve either physical model.

## Import to Model handoff

Use **Continue to OpenSees Model** on the Import tab after transferring the ETABS model or selecting an existing case folder. The Model tab shows the selected folder and contains the saved-export rebuild and assembled mesh viewer. Opening the tab does not run ETABS, rebuild the model, or copy any files. The completed worker's saved load view stays associated with the folder used for that worker, even if the folder field changes before completion. See the worker's report for assembly errors and engineering readiness.

HTML refresh, detailed gravity Excel, assembled mesh view, ID lookup, frame and area load audit, and saved-export rebuild all check the selected export for an incomplete-import marker before using its files. This covers canonical and legacy marker locations. Retry Import for the same export to clear the warning through successful completion. When a saved-export rebuild starts, runtime refresh, assembly, the report path, and optional categorized mirroring use the same checked export. [ETABS import review](../../../../REVIEW_MAIN/01_ETABS_IMPORT/REVIEW.md)


2026-11-26: Gravity/NBC exposes the existing elastic comparison rebuild through a manifest-bound shortcut. Results exposes the existing full migration audit using the selected export root, explicit confirmation, SHA duplicate and format checks, and a child process; logs and reports remain local. Nonlinear displays the selected folder, without altering the newer native launchers or engineering gates.


2026-11-26: the main import callback validates the original export-root boundary before writing conversion logs. Case-dependent specialist actions in Import, Linear/Results and Nonlinear use `_launch_selected_tool` and the existing `_model_review_folder` guard, rather than reading an unvalidated entry. Saved source-view actions prefer the selected export, not a previously completed worker from another case. Native solver behavior and model acceptance are unchanged.

Direct Tk callback errors append to `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS/callback_errors.log` under the running workbench. The callback checks the output path and its parents for links and falls back to stderr when it cannot write. With the launcher active, callbacks retain the original traceback in the launcher stream. [Startup diagnostics](../../../programs/01_MAIN_GUI.md#startup-diagnostics)


2026-11-26: the main Gravity launcher requires successful binding of the selected export manifest by default, avoiding its standalone idle fallback to an unrelated default project. Independent standalone Gravity remains available for explicit manual model selection.

## 2026-12-05 — explicit elastic settings shortcut

The main Gravity/NBC action labelled "select JSON + rebuild" passes `custom_elastic_settings=True` to the existing gravity rebuild owner after manifest binding. It therefore opens the state-specific picker, instead of silently selecting the automatic diagnostic JSON. The separate automatic and custom Gravity buttons remain available. Cancelling the picker stops the rebuild before workbook selection or new output creation. The current owner validates the selected ULS/SLS settings and preserves source export ownership. This is a UI intent correction, not native stiffness validation. The historical ULS JSON is a suggested diagnostic reference only on this explicit path. Regression: `tests/test_main_launcher_workflow_layout.py`. Native Windows interaction remains pending.

## 2026-12-08 — research component results destination

The workbench's saved component graphs action validates the selected export and passes it to Module 14 as the owner of new baseline runs. A blank selection or missing default placeholder uses the standalone repository diagnostics location. Current and archived saved results can still be selected in the viewer. [Module 14 guide](../../../programs/08_COMPONENT_RESULTS.md)

## OpenSees Studio menu

From **Model**, open **37 — OpenSees Studio — converted model and analyses** to
pass the selected export through the existing project tool boundary. Module 37
also runs directly as its own workbench. [Module 37 guide](../../../programs/OPENSEES_STUDIO.md)

Use **Launch OpenSeesPy Studio (ogunc)** or **Launch Tcl-capable Studio
(sumonrh)** in the OpenSees Studio menu. **Open Studio project…** routes
`.osmodel` and `.ospj` files to their respective editions. The menu delegates
launching and checks child processes through Tk's event loop.
[Module 37 setup](../../../programs/OPENSEES_STUDIO.md)

The Studio owns its own project files. These menu actions require only the Studio setup and use no ETABS case selection or engineering evidence. [Studio launcher source guide](opensees_studio.py.md)

## Taylor scenarios and model review

The Load path and devices group launches the same workbook inspector used in the NLTHA window. Import must finish before staging. Each candidate uses a fresh folder outside the export. See the [workflow](../nonlinear_time_history/taylor_case.py.md).

**Run damped NLTHA** opens the shared [run form](studio_damped_nltha.py.md) through `DAMPED_NLTHA`.

## Separate model sources

Select **ETABS → OpenSeesPy** to choose an EDB, set its export folder and run conversion, or review an existing export. Select **Direct OpenSeesPy** for a saved M0–M6 study. Choose its parent folder once, then click a layout to open its checks. **M0–M6 ESM / MRSM** opens the batch controls. Start runs explicitly in the checks window.

The Direct tab shows the selected folder and model identifier. Its Studio buttons, FVD and history controls use that selection. Each path keeps its own folder and active stage in this window. Returning to ETABS restores the EDB and expected storeys. Import and rebuild actions stay on the ETABS path. Wait for an active conversion to finish or cancel it before switching.

A Studio link to a saved M0–M6 folder with an assembly configuration starts on Direct and loads the case without running it. If the model or configuration changes on disk, reselect the layout before opening linked tools.
