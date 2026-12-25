# 37 — OpenSees Studio

## Run every check yourself

For the seven-layout study, open **Run all checks → Select M0–M6 linear stages**. Check the site values, then press **Start**. **Storeys 3–23** opens the placement study. **Compare M0–M6** reads the individual solver files and separate reruns. See the [result guide](../source/components/model/linear_layout_matrix.py.md). Use the linked project launcher so both editions have the thesis dock.

1. Open **Run all checks** from the main GUI, Module 37 or the dock of either Studio.
2. Tick the stages and ULS, SLS or both. Check the site values. M0 to M6 start with the study values.
3. Pick the earthquake pairs. Enter 2 s for a first try and 0 for the full record.
4. Press **Start**. The table shows each stage, its time and its main result. Double-click a row to open its folder.

The stages are gravity, all NBC 105:2025 load combinations, reinforcement design, ESM drift with P-Delta, modal, response spectrum, linear time history and NLTHA with dampers. The nonlinear RC stage is off at first because a full record takes many hours. The run goes on when the window is closed.

The [reinforcement design](../source/components/nbc105/reinforcement_design.py.md) chooses bars for every beam, column, wall and coupling beam from N, V, M and T. The nonlinear RC model then uses those bars. The last stage writes a [table of results against NBC 105:2025](../source/components/nbc105/case_check.py.md).

From a terminal:

```powershell
python -m components.model.run_all_checks "<export folder>" --duration 2
```

See the [guide](../source/components/model/run_all_checks.py.md).

## Run a damped-outrigger NLTHA

1. Open **Run damped-outrigger NLTHA with FVDs** from the main GUI, or **Run damped NLTHA** in Module 37 or the dock of either Studio.
2. Pick the ground-motion pairs, direction and limit state. Tick **All linked M0–M6** to compare the layouts.
3. Leave **Solver** on AUTO and press **Start** with 0.3 s. When the trial finishes, set **Seconds** to 0 for the full record.
4. Watch progress in the table. **Pace** shows the iterations and seconds per step of a running nonlinear model, and **Left h** the hours that remain at that pace. **Open run folder** shows the histories and device results.
5. Select a finished run and press **Result figures** for its drift, storey force, damper and energy figures. To compare layouts, select one finished run of each with Ctrl and press **Compare layouts**. **Check all records** compares every member of M0 to M6 with its limit over all finished records and writes Excel and Word files. **Study windows** finds the shortest useful piece of every linked earthquake pair.

For every beam, column, wall, coupling beam, brace and FVD nonlinear in all layouts, press **Nonlinear M0–M6** in **Run all checks**, then **Set all M0–M6 nonlinear** and **Start**. The runs go on after the window closes. [My own checks](MY_OWN_CHECKS.md#run-the-full-nonlinear-m0-to-m6-series-yourself) has the same from a terminal. The main GUI, Module 37 and both Studios start the same runner, so all of them use the settings of the [speed and accuracy study](../validation/20261223_NLTHA_SPEED/README.md).

To open the results, use **Reports folder, curves, code clauses and literature** in the main GUI, or **Reports & sources** in Module 37 or the dock of either Studio. It lists the reports, base shear curves, yield order and layout comparisons of M0 to M6. Below them it lists the clause, printed page, table and figure of NBC 105:2025, or the paper with authors, title and DOI, behind each check. Double-click a row to open it. The [plain OpenSeesPy script](../source/components/model/direct_script.py.md) of the newest nonlinear run of each layout is there too. **Open the reports folder** opens [one folder](../source/components/validation/report_folder.py.md) with every Excel, Word, PDF and table report. See the [tab guide](../source/components/ui/studio_results.py.md) and the [list of sources](../source/components/validation/report_sources.py.md).

This form runs now and saves research results. **Production NLTHA** is the separate gated form and still needs its 16 engineering checks.

If a window asks to update the case code, choose **Yes**. Older cases carry an old copy of the code. The model is unchanged and the old copy is kept. See [case code updates](../source/components/model/case_runtime.py.md) and the [runner guide](../source/components/nonlinear_time_history/damped_outrigger.py.md).

## Find the best outrigger storey and review the dampers

1. Open **Outrigger storey sweep and FVD review** from the main GUI, or **Outrigger storey study** in Module 37 or the dock of either Studio.
2. Link the M0–M6 folder and press **Run sweep**. The first run solves M0 for ULS and SLS. Later runs take a few minutes.
3. Read the best storey for each layout and method. **Drift chart** shows Storeys 3 to 23.
4. **Damper review** lists the evidence on brace replacement, the beam-midpoint joint and the damper ratings. Enter your decisions in `FVD_Replacement_Review.json`. The program leaves them blank and keeps what you enter.

See the [sweep guide](../source/components/model/outrigger_storey_sweep.py.md) and the [review guide](../source/components/sections/fvd_replacement_review.py.md).

## FVD sizing, motion selection and Krylov timing

Open **FVDs & motions** on the main form, or **FVD sizing & motions** in
Module 37 or either linked Studio dock. Reopen the updated app after upgrading.

1. On **Ground motions**, link the folder of 16 registered files. Choose Kobe,
   select multiple pairs or use **All eight**. **Save selection** persists the
   choice for this model. Open LTHA or NLTHA and confirm the selection, preliminary
   mode, scale and duration. A custom manifest remains separate.
2. On **Inverted-V sizing**, use **Link sizing study** with the folder containing
   `Layouts_Study`. **Recheck sizing** recalculates the common choice from the
   archived reduced response tables. The motion selection does not narrow this
   comparison. Use **Link M0–M6 folder** for a new family and **Open case** for
   a specific model. Select a leg and use **View inverted V** on a damped layout.
   **Stage separate sizing** opens the independent Storey 13 tool. The model
   requires separate engineering checks and activation.
3. Choose **Source study** for the parent SLS case. On **Kobe · Newton vs Krylov**
   select XY or YX, replay each 0.10 s method and use **Compare latest prefixes**.
   Only the separate linked 48-device case has this replay. **Full workflow**
   opens the shared readiness controls and **Module 37 · both Studios** returns
   to the project launchers.
4. To compare at higher drift, run **Krylov 9.00 s** in XY and YX and choose
   **Compare up to 9.00 s**. The panel shows the latest shared step. Run
   **Newton 9.00 s** for a repeatable reference when an equal-clock Newton
   timing is unavailable. The 9 s runs start from gravity and sample the
   original time series from zero. They cannot pass the 40.94 s drift check.
5. On **NLTHA readiness**, choose **Check M0–M6**. Select a row to read the
   remaining checks. **Review evidence** opens its bound checklist. **Inspect
   wall sets** shows pier and spandrel groups. **SLS preload** checks the
   exported elastic layout with the retained braces. **Preload files** opens
   the result folders. Recheck after the worker exits. The **Open NLTHA form**
   button keeps the selected layout's own independent readiness checks.

See the [sizing evidence, assumptions and measured differences](../source/components/ui/studio_device_workflow.py.md).

## Daily workflow

1. Start Module 37 from the main GUI with the intended export. Check the state,
   assembly fingerprint and beam policy under **Analysis & readiness**. A fresh
   gross-length ULS export cannot inherit a clear-length SLS quantity or wall-edge audit.
2. Use **Link registered ground motions** for the eight matched pairs. If you have
   an existing supplemental Kobe study, use **Link Kobe SLS study** and select the
   XY and YX Inputs.json files in order and then Corrected_Modal_Verification.json.
3. Use **Open linked case** for either edition or the saved Windows launcher below.
   Rebuild old projects with missing shell sections. Opening an old model through
   a vendor file association bypasses the linked controls.
4. In **Direct OpenSeesPy**, choose **Model & readiness** and **Cases & combinations**.
   The vendor tree shows static review profiles. The dock and main GUI share
   the source assembly and stage forms for gravity, modal, ESM, MRSM, LTHA and NLTHA.
   Changes made only to the review copy do not edit the solver assembly.
5. On the linked SLS case, read the original Kobe clocks, or replay one direction
   with Newton for 0.10 or 40.94 s. **Krylov 0.10 s** benchmarks the same prefix.
   Check **Logs** and **Linked analysis and results**.
   The [supplemental study](../source/components/ui/studio_kobe_replay.py.md)
   does not release M0–M6. Check wall assignments, confinement, brace response,
   damper schedule and joint capacity separately on each nonlinear layout.

### Reproduction findings

The checked SLS and ULS exports shared panel geometry but had different source
fingerprints. Gross beam lengths increased the model preload by 8,652.44 kN
relative to the corrected clear-beam case. Audit each source independently.
The linked Tcl check recognised 25 retained diaphragm masters and 10,400 shell
panels. Portable review excluded the stability solve. For both Kobe orientations,
ten 10 ms steps matched the original 211 story/base and 97 device columns exactly.
The earlier control peaks of 0.6583% and 0.7186% exceeded the SLS target.
These measurements establish short-run reproducibility only.

After conversion, use **Open converted model in Studio** on Module 01's
**Import** tab or **OpenSees Studio** menu. It opens Module 37 with the
selected export and sends the converted project to the Tcl-capable edition
when it supports opening a project at startup. To inspect the case first,
open Module 37 from the **Model** tab or the **Studio workbench** button in
Module 02. You can also start Module 37 directly.

```powershell
python 37_OPENSEES_STUDIO.py --export 'D:\Thesis\Saved export'
python 37_OPENSEES_STUDIO.py --export 'D:\Thesis\Saved export' --operations
```

Save both named project files and their linked results from the configured
OpenSeesPy environment.

```powershell
python -m components.ui.opensees_studio --save-case-projects 'D:\Thesis\Saved export' --project-name Storey13_SLS
```

This writes separate Tcl and OpenSeesPy projects with their evidence files
beside them. On Windows, open the matching `.cmd` file to start the linked
analysis controls and results from Explorer. Use a new project name when
saving a new revision.

The saved projects contain the gravity cases, the ESM storey forces and combinations, and the sized
dampers. The OpenSeesPy project also has the modal, spectrum, MRSM and linear history cases. Run the ESM
drift stage of **Run all checks** first, because its forces are read from there. M2, M4 and M6 show their
dampers under **Materials**. The other layouts have no dampers and show only the reference size.
[What each edition receives](../source/components/ui/opensees_studio_cases.py.md)

In either linked Studio, use the ordinary **Run** button to select gravity,
modal, ESM, MRSM, LTHA, NLTHA, or NBC load cases and combinations. In OpenSeesPy
Studio, **Run All Cases** opens the guided sequence and its prerequisites.
The main GUI's Module 37 exposes the same stages and combination table.
The source model and case inputs remain in their owning export, and new
results appear in both Studio viewers. Open a named file via Module 37's
**Open saved Studio project…** or its paired Windows launcher to use this
workflow. A project opened directly in an unmodified Studio executable
opens the geometry and material review.

## Choose a Studio edition

| Module 37 name | Native project | How to open the selected case |
| --- | --- | --- |
| OpenSeesPy Studio (ogunc) | `.osmodel`, kN–m–tonne–s | **Prepare project…** copies the generated path and starts 0.0.93 or 0.0.94. Press **Ctrl+O** in Studio and paste it. [ogunc v0.0.94](https://github.com/ogunc/opensees-studio/releases/tag/v0.0.94) |
| Tcl-capable Studio (sumonrh) | `.ospj`, kN–mm–tonne–s | The workbench opens the project directly. The installed Windows build provides Tcl import/export and a Python/Tcl Script Console with OpenSeesPy. [sumonrh v1.0.36-alpha](https://github.com/sumonrh/OpenSeesStudio/releases/tag/v1.0.36-alpha) |

Use **Set executable…** in each edition's row to select its own
`OpenSeesStudio.exe`. The paths are saved independently for your Windows
account. Use the individual rows to choose an edition or **Start blank** for
an independent project. **Open saved Studio project…** routes by file extension.

For the ongoing direct OpenSeesPy Kobe study, open **Direct Kobe pilots** on
**Linked Analysis Results** in either edition. The same report opens from the
direct monitor. It reads the staged research results produced by the isolated
OpenSeesPy worker. See the [direct Kobe workflow](../../tools/kobe_recovery/README.md#current-direct-openseespy-kobe-study).

In installed Studio, **Structure → Damper → Numerical method** selects the
local `ViscousDamper` integrator. Both generated M6 Studio projects and the
direct OpenSeesPy worker use **Dormand–Prince 5(4) (1)**. The wizard's example
stiffness, damping coefficient and exponent belong to the blank project.
Use the **M6 inverted V · device geometry review** project to inspect the
native run's damper placement and properties. Earlier Studio projects can
have different placements and device coefficients.
[Kobe material integration comparison](../../tools/kobe_recovery/m6_fvd_clock.py.md#numerical-method-in-the-studio-damper-editor)

Open **ETABS grid plan** from the main GUI or Module 37 to compare the source
grid with the OpenSees base in global metres. Once an ETABS grid capture is
linked, newly generated projects show the same grid in both linked Studio
editions. [Capture and display guide](../source/components/ui/etabs_grid_display.py.md)

For ogunc, **Options → Solver** selects the OpenSeesPy engine. On Windows,
ogunc 0.0.93 and 0.0.94 use 64-bit Python 3.12 for OpenSeesPy 3.8.0.0. For a custom
installation, you can select the compatible environment's Python executable.
The sumonrh installer is discovered under `%LOCALAPPDATA%\Programs\OpenSees Studio`.
[ogunc solver settings](https://github.com/ogunc/opensees-studio/blob/v0.0.93/src/opensees_studio/services/engines.py)

For shell launches, you can set `OPENSEES_STUDIO_PY_EXE` and
`OPENSEES_STUDIO_TCL_EXE` to override the saved paths independently.
`OPENSEES_STUDIO_EXE` is supported for older configurations.

```powershell
python -m components.ui.opensees_studio --edition openseespy
python -m components.ui.opensees_studio --edition tcl
python -m components.ui.opensees_studio 'path/to/case.osmodel'
python -m components.ui.opensees_studio 'path/to/case.ospj'
```

## Review the selected assembly and materials

The handoff is written under the selected export's
`09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio`. Both editions use the saved geometry,
element tags, the 32 physical-foundation support policy and the saved
diaphragms. Frame and shell review stiffness comes from the PEER 2015/12
Appendix B.3 material transfer. Conventional braces use the 200 GPa
steel-profile modulus in Guerrero Bobadilla et al. Table 5.
[PEER report](https://peer.berkeley.edu/publications/2015-12) ·
[Guerrero Bobadilla et al., Table 5, p. 5](https://doi.org/10.1016/j.soildyn.2025.109700)

For the Storey 13 study, select the saved candidate case that contains
`OpenSees_Element_Overrides_V125.json`. Both editions show the same 20
Maxwell FVD links at their verified brace endpoints and 92 conventional
braces. ogunc stores a `ViscousDamper` material for each `TwoNodeLink`.
sumonrh exposes the same link under **Devices** and emits Maxwell and
`twoNodeLink` commands in Tcl. The existing override keeps its saved activation
state. To use the reviewed devices on a separately converted assembly, use
**Link FVD review…** and select the saved FVD case folder. Linking requires
matching model inputs, frames, shells, restraints, loads and configuration.
The review records both source EDB fingerprints. Open a fresh Studio project
to see the linked devices. The link lives in diagnostics and leaves the
solver assignment file and its activation state under the thesis workflow.
[Storey 13 configuration](../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) ·
[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

For the Storey 13 layout comparison, open the selected export in the
converter and choose **Link Taylor FVD assignments…** with the sized workbook.
The [placement check](../source/components/sections/fvd_placement.py.md) finds the following diagonals in the selected model.

| Layout | Outrigger | Belt | Cap | Maxwell links |
| --- | --- | --- | --- | --- |
| M0 | No | No | No | 0 |
| M1 | Yes | No | No | 0 |
| M2 | Yes | No | No | 8 X and 12 Y on outrigger diagonals |
| M3 | Yes | Yes | No | 0 |
| M4 | Yes | Yes | No | 8 X and 12 Y on outrigger diagonals, steel belt |
| M5 | Yes | Yes | Yes | 0 |
| M6 | Yes | Yes | Yes | M4 plus 8 X and 12 Y on aligned cap diagonals |

The Storey 13 X positions use B–C and F–G on grids 3 and 4 in M2, M4 and M6.
The Y positions use grids C, D and F across 2–3 and 4–5. Each bay carries
both slopes. M6 repeats those positions at Storey 25. All 36 belt diagonals
remain steel. Refresh the Taylor link and regenerate both project formats
before using an older M4 or M6 preview. Superseded belt runs are a different
model configuration and cannot serve as corrected histories.

The converter checks 20 placements at each damped level and publishes the nominal
Maxwell parameters and placement groups to the results page and both native
project formats. Each review carries the exact export and workbook fingerprints.
Nonlinear research runs record their actual device activation in their own
run evidence. The base assembly continues to represent conventional braces in
the static and linear analysis workflow.

To inspect proposed locations before sizing is complete, use **Link FVD
locations…** with the Taylor workbook after importing the placement sheet.
Open the linked case in either Studio and select the **FVD locations**
groups for the damped levels. These groups identify the original braces
by their verified solver tags. [Taylor staging workflow](../source/components/nonlinear_time_history/taylor_case.py.md)

The neighboring `.materials.py` defines the complete OpenSeesPy RC fiber
templates, PEER wall web materials, Guerrero BRB core and the FVD cards in
kN–m–s. Run it in a fresh domain, including the sumonrh console if desired.
The `.materials.json` records the assembly fingerprint, each device and
material assignment, units, citations, and assumptions. The RC templates use
the documented assumed bar layouts. The BRB entry is an unassigned reference.
[Project schema and citations](../source/components/ui/opensees_studio_project.py.md)

## Open load inputs and analysis cases

The linked projects include the unfactored load patterns and the saved gravity
profiles. OpenSeesPy Studio lists the patterns in its Model Explorer. Tcl
Studio lists them under **Loads → Load Cases** and **Load Combinations**.
Use **Link registered ground motions…** in Module 37 to attach the verified
matched pairs. Both editions then use the same waveform files. Select a
**GUI controls** entry in **Analysis Cases** or **Run Analysis** to open the
corresponding thesis form with the selected export. Existing runs still open
in **Results**. [Load and motion adapter](../source/components/ui/opensees_studio_inputs.py.md)

### NBC equivalent static and response spectrum

Choose **Equivalent static (ESM)** or **Response spectrum (MRSM)** to open
the source-bound OpenSeesPy analysis controls. The linked project supplies
the converted case. Each run saves the source identity and calculated
responses in the same export. Both Studio editions can open the saved
tables, and the thesis workbench can open the full files.

Select the member actions CSV for ESM or the component envelope CSV for
MRSM and choose **Diagrams…**. Enter the ETABS source frame ID to
view axial force, both shears, torsion and both bending moments at the
OpenSees reporting stations. Signed ESM actions are gravity-relative. MRSM
ordinates are component-wise CQC peaks.

Gravity, ESM and MRSM runs also list the component tables: storey shear by
element family, diaphragm transfer, wall piers, coupling beams, braces and
dampers, floor load path and joint transfer. **Diagrams…** draws the selected
table over the building height; the joint table is read as a table.
[Definitions and limits](../source/components/shared/component_transfer.py.md)

**NBC 105:2025 load combinations** also offers **Run first-order ESM and
MRSM combinations** for the bound ULS export. OpenSeesPy recovers reactions
and RC member actions using the 32 physical foundations. The first-order
MRSM combination uses a residual-mass correction with its CQC actions.
[Native linear combination verification](../source/components/nbc105/linear_foundation_combinations.py.md)

## Return to the numbered operations and results

### In-app Analysis and Results

Register the source edition once to link the existing Analysis and Results controls. The validated
versions are ogunc `v0.0.93` and `v0.0.94`, and sumonrh `v1.0.34-alpha` and `v1.0.36-alpha`. Their source checkouts
must be able to run in the GUI's Python environment. For ogunc, install the
upstream Qt visualization dependencies in that environment or in
`.thesis-deps` inside its source checkout.

```powershell
python -m components.ui.opensees_studio --edition openseespy --configure-native-source 'C:\Studio Sources\ogunc'
python -m components.ui.opensees_studio --edition tcl --configure-native-source 'C:\Studio Sources\sumonrh'
```

From Module 37, open the linked case in the chosen edition.

- In ogunc, select a GUI run in **Analyze → Cases**, the toolbar **Case** selector,
  or **Results → Show Results Of**. Its files are available under **Run outputs**
  in the existing Results dock.
- In sumonrh, select a GUI run in **Analysis → Run Analysis → Saved analysis case**
  and choose **View results**. The same selector is available directly from the
  existing **Analysis Results** viewer.

The lists refresh while Studio is open. Saved CSV tables and text are displayed
in the viewer using the run's original units. Figures and workbooks open from
their saved files. Opening an unrelated project clears the linked list. Edits
within a linked project publish a separate revision.
Use the thesis GUI to execute these saved cases again. The linked launcher
requires the configured source edition. [Native source adapter](../source/components/ui/opensees_studio_native.py.md)

### Workbench links

Analysis launched in either linked Studio edition publishes its outputs and
the original model revision to the same export. The other edition can select
that run in its existing Results viewer. In the thesis GUI, choose
**Find saved runs and revisions** to inspect the outputs or open an editable
copy of a model revision in its originating Studio edition.
[Studio exchange guide](../source/components/ui/opensees_studio_exchange.py.md)

Keep the case selected in Module 37 and use **Numbered operations** to find
launchers 01–37 by number, name, or filename. Gravity, Modal, ESM, MRSM, LTHA and
NLTHA also have direct controls under **Model and results**. **Open this case
in main GUI** preselects the same assembly folder in Module 01. Their inputs and
saved results remain with the numbered thesis workflows. The two Studio
projects are material and geometry review copies. Edits saved in either
external editor are saved to its own project. Gravity, NBC seismic mass,
Kobe excitation and the full NLTHA setup belong to the case-bound thesis
analysis. [Program index](00_PROGRAM_INDEX.md) · [Thesis acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md)

**Linked analysis and results** opens the local companion report on request.
The packaged-executable routes also open it with the model when a source
edition has not been configured. It refreshes while Module 37 stays open and
shows each stage's recorded cases, solver status
and links to the original results, reports and logs. Filtered results use the
assembled-model SHA-256, including when rebuilds share stage folders.
The external Studio project lists are reserved for their native analyses.
**Find saved runs…** opens the same matching runs from the workbench.
**Open latest command log** opens the most recent numbered command log.
Module 35 opens the independent B01–B12 benchmarks.
[Verification Studio](35_VERIFICATION_STUDIO.md)

## Attached source viewport

The optional attached viewport uses a prepared sumonrh-derived source checkout
with `app/main.py` and `app/viewport.py`. Set `OPENSEES_STUDIO_ROOT` and
`OPENSEES_STUDIO_PYTHON` for that checkout. Clear the legacy generic
`OPENSEES_STUDIO_EXE` when configuring source mode. The viewport's
**Numbered workflow operations** action returns to Module 37 with the same
export path and model fingerprint. [Viewport source revision](https://github.com/bikenshrestha2024/OpenSeesStudio/tree/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de#development--packaging) ·
[Case reader](../source/components/ui/opensees_studio_case.py.md)

## Continuing the selected model workflow

**Continue saved workflow** reopens the last compatible operation from the
converter, the linked Studio Analysis case lists, or the shared Studio
workbench. It can also reopen a saved full-record Kobe pilot. The available
numerical restart point depends on the solver and the last verified result.
For the active OpenSeesPy pilot, live pause retains state and completed
case snapshots can be reused. The Windows OpenSeesPy 3.8 package did not
pass fresh-process domain recovery in the recorded test.

[Workflow controls and source identity](../source/components/ui/studio_workflow.py.md) ·
[OpenSees domain restore issue](https://github.com/OpenSees/OpenSees/issues/1719)

## W42 wall-only diagnostic

The converter and both Studio Analysis case lists open the same local W42 coupled-wall time-history controls. Saved metrics and signed histories appear in the standard Results viewers on the matching export. See the [model and source guide](../source/components/nonlinear_time_history/coupled_wall_history.py.md) for geometry, citations and limits.

### Reading a full Kobe batch

Both native companions use the same model-bound batch progress as the converter.
Read the **target** column before comparing attempts. A short diagnostic can
finish while the full 40.94 s orientation remains queued. Times reflect committed
response. Estimates use recent increments and may disappear during a retry.
The 14 full rows cover XY and YX separately for M0 through M6. A memory queue
has no convergence outcome. New attempts retain the previous terminal files.
Check the [accepted histories](../source/components/nonlinear_time_history/pilot_recording.py.md)
and energy evidence in the owning model before comparing cases.
