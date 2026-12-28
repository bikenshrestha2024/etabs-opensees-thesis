# Run all checks window

For current R90 models see the [beam workflow](studio_line_beams.py.md). Earlier shell counts and linked design reports apply to the shell reference.

## Load M0–M6 directly

Use **Saved layouts** on the main screen or in Module 37. Choose the parent folder containing M0 through M6 once. The local preference stores the parent, source hashes and seven load audit digests. Choosing another study opens M0. Replacing a load audit requires reselecting and reviewing the study. The main GUI retains the EDB and storey filters on the ETABS tab only.

- **M0** opens **Direct OpenSeesPy · M0 only**. Each of the seven buttons opens its own controls and raises the existing window on repeat clicks. Verify the model identifier, site values, stages and limit states before choosing **Start M0 only**.
- **M0–M6 ESM / MRSM** opens a separate batch window. Its status line summarizes all seven layouts. The table shows the named layout only. **Start M0–M6** runs the selected stages across the study. Both direct routes exclude time histories.
- **Saved results** are from a previous run. Opening a layout never runs calculations. Select a row for detail or double-click to open its results. **More tools** exposes additional checks and reports. A completed run still needs review of design flags, steel slenderness, adjacent members and wall and coupling checks. Proposed FVD pins have no viscous credit in these linear calculations.
- **Studio · Py** and **Studio · Tcl** open the named model’s 3D review through its verified receipt. If the model has no generated project pair the launcher creates one. Save manual edits separately before regenerating the linked pair. Inside a linked Studio, choose a sibling in **Layout study** and click **Open selected layout**. A new window preserves the original review.

### Direct window tabs

The main GUI and both Studio launchers share this window. Start, Stop, the next run's stage count, limit states and parallel jobs stay in the footer. The 3D shortcuts stay at the top. **Member groups** is available for the retained study.

| Tab | What to do |
| --- | --- |
| Results | Read saved or live stages for the named layout. A preview ending in (+2) has two more messages. Select the row to read or copy all lines and the original stage title. Open the log or folders here. |
| Run setup | Select stages, ULS and SLS, check site inputs and choose parallel jobs. Check the run order before starting. The separate-axis verification option appears for supported trials. |
| Model & sizes | Check the model ID, mesh counts, sections and retained FVD sizing. Open the available design reports, scripts, separate history controls or save Studio projects here. |
| More tools | Compare layouts, review members, inspect forces and generate reports. The available groups depend on the saved model. |

An empty case opens Run setup. A case with saved data opens Results. Starting a run shows Results. Automatic status updates keep your selected tab. When the window is narrow, buttons wrap and the tab scrolls independently.

Open a 1.5 m case and choose **Compare 1.5 m with 2 m · Excel + Word**. Select the 2 m parent containing M0 through M6 and its finished recorder report. Use the new row of buttons for members, brace joints, drift, combinations and FVD hosts. [Build matching inputs](../model/core_trial.py.md).

Show the steel orientation and model-bound 12 m X wall area basis in both linked workflows. Archived sites remain readable for comparison. The current study requires a new model instead of editing saved 6 m results.

Open the saved layout in the GUI or a generated Studio companion. Choose **Run all checks** and the M0–M6 recorder dashboard. **Steel legs §6.1**, **Adjoining members §6.2**, **Trial bars** and **Axial and moment demands** open the matching model review. [Build a fresh study](../model/core_trial.py.md).

In either Studio's Direct OpenSeesPy dock choose **Run all checks**. After both linear states finish, choose **M0–M6 recorder dashboard · Excel + Word**, then **Storey sizes**. For the source-width model, choose **M3 transfer study** and select each pilot parent. Include the matched column control. Use MemberChecks and SteelBraces in the dashboard for the [check scope](../model/core_review.py.md). Successful linear-only jobs use [automatic text compression](../model/run_all_checks.py.md) on Windows.

In the GUI or either Studio's **Direct OpenSeesPy** dock, choose **Run all checks**. Choose **Check OpenSees mesh · M0–M6** for a [live domain check](../model/linear_domain.py.md). Choose **Select M0–M6 linear stages**, review the site and both states, and press **Start**. This selection excludes time histories. On completion, use **M0–M6 recorder dashboard · Excel + Word**, **Section forces**, **FVD pins** and **Save all 14 Studio projects**. Each pair has a layout, model fingerprint and time stamp. Use the matching .cmd file on Windows. Opening just the native project shows a review model.

From a terminal after a complete linear run, substitute the seven-layout parent for STUDY.

```powershell
python -m components.model.linear_domain STUDY
python -m components.model.linear_layout_matrix STUDY --core --reports
python -m components.ui.opensees_studio_run_all STUDY --open
```

The last command expects a matched 28-row direct results register and the recorder files. It saves project copies without running a solver. If the review belongs to another layout, regenerate it from the selected case.

Guided-header cases use one modal solve per limit state for the six direct spectrum cases. Select **MRSM verification run** to restore separate X and Y model builds. This option leaves the 48-mode combination run and time histories unchanged.

For a guided shell case choose **Compare guided shells with NBC beam trial** and select the seven-layout parent of the earlier beam trial. The comparison rejects changes in the physical model and load settings. **Shear by layout** in either Studio companion opens the paired counts. Review **Before and after shear** for changes in individual governing cases.

With a fixed header trial loaded, choose **Compare header shear with original M0–M6** and select the original seven-layout parent. Open **ShearChanges** and filter for **NEW EXCESS**, **STILL OVER** or a member name. The [trial procedure](../model/core_trial.py.md) keeps the two sets separate. Use the companion controls in either Studio to run OpenSeesPy. Native Studio files are review models and do not reproduce the shell sensitivity with their own Run command.
**Save both Studio projects** publishes a time-stamped pair for the current layout, even when the batch includes other layouts. Run both ESM drift stages first to include the signed earthquake loads for both states. Reopen with the matching .cmd files in OpenSees_Studio. Use the linked checks to retrieve the audited solver results. The Studio spectrum tree shows centred review cases only.


**Select M0–M6 linear stages** selects both states, preserves the selected worker count and enables the [linear stages and comparison](../model/linear_layout_matrix.py.md). Neither LTHA nor NLTHA starts with this preset. Use the linked Studio dock to share the same conda runner and project files.

[Source](../../../../components/ui/opensees_studio_run_all.py) · [Queue](../model/run_all_checks.py.md)

The same window opens from the main GUI, Module 37 and both Studios through `RUN_ALL_CHECKS`. Tick the stages and limit states, check the site values, pick the earthquake pairs and press **Start**.

The run is a separate process. Closing the window does not stop it, and reopening the window shows the latest run. **Stop** ends the active solvers of that run only. Double-click a stage to open its result folder. Leave every site field empty to use the matched workbook.

**Nonlinear M0–M6** opens the [damped NLTHA form](studio_damped_nltha.py.md), which runs several layouts side by side.

In OpenSeesPy Studio the **Run All** button opens this window when the review is linked to a saved export.

**Then run the same stages for M0…M6** adds the other layouts beside the open export. They run one after another with the same choices. The table follows the open export, and each layout keeps its own run folder.


## Linear core trials

Choose **Piers, loads & recorders** to inspect the [core review](../model/core_review.py.md) during reruns. Active neighbouring layouts appear in the run status line. Open the trial projects through their launchers to use the shared OpenSeesPy controls in both editions.

## Fixed core and initial analysis

Select the seven-layout linear preset for section trials. Run IS initial and ULS drift in the same batch and save both Studio files. Choose Piers, loads & recorders to check support projections and additional IS flags. Open history model switches to a separate export for LTHA or NLTHA, keeping trial history controls disabled and retaining the usual readiness checks.

Use **Piers, loads & recorders** and open the Storeys or Recorders table. Filter by layout, state, axis and channel. Use **Last saved review** to reopen a snapshot. The same controls are available through both linked Studio docks. The default of two workers remains subject to memory and output writer limits.

## Recorder audit and stiffness review

For the full suite select **M0–M6 recorder dashboard · Excel + Word**. **Include a separate history** also reads a selected checkpoint folder. Both launch independent workers. For a torsion trial choose **Compare 10% J with NBC beam trial** and select the matching reference folder.

## Section sizing and source wall

In a section study choose **Compare sections with Fixed G · Excel + Word**. Select the parent folder of the seven original Fixed G layouts. The controls identify the 600 mm source width and separate 2 m pier classification issue.

Select the M5 pilot option after choosing Fixed G and add each pilot parent once.

Choose **Code clauses and papers** to open the [citation index](../model/linear_layout_matrix.py.md#finding-a-source) for the current review. For a selected M0–M6 export, both this button and **Last saved review** check the current model, configuration and ESM folder. If the index is missing, regenerate the review with **Compare M0–M6** or use the Excel and Word comparison control to include Office reports.

## Sizes and load combinations

**Sizes and load combinations · Excel + Word** checks every NBC 105:2025 combination of the seven layouts with their newest design and writes the [sizing schedule](../nbc105/sizing_schedule.py.md). The folder opens when it is ready.

The complete seven-layout linear preset uses the [direct study command](../model/run_all_checks.py.md#direct-linear-workflow) in the main GUI and both linked Studios. It keeps the selected model first and shares the site settings across the batch. The direct command also reads the saved selection without starting a window.

Tick **Quick check: nonlinear building only around its largest demands** for short sizing trials of the selected pairs, see [peak window](../nonlinear_time_history/peak_window.py.md). It changes the nonlinear building stage only. The linear history and the elastic tower keep the Seconds box.

## Inverted-V centre wall study

Open the direct linear controls for a saved layout and choose More tools, then Fe500 / Fe550 + SHS trials. Both linked Studio launchers use the same workflow. The generated project index links to the review directory when available. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Exported-size control and coupling check

In More tools use Fe500 / Fe550 + SHS trials to generate the Excel and Word comparison. Coupling cages · CSV selects the latest seven-layout report matching the active model and configuration. Verify the other six models and the date of the run before use.

## Size480 independent frame check

Use **25% independent frame** in the linear window or either linked Studio dock. The [independent ULS check](../nbc105/frame_quarter.py.md) runs all seven layouts in a separate OpenSeesPy process. Review the member ratios even when all applied loads balance. Annex B sensitivity remains separate.

## Size480 reinforcement proposal

Use **Size480 beam redesign** in either linked Studio dock or the main M0-M6 linear window. The [combined verification](../nbc105/size480_beams.py.md) adds signed second-order frame cases and checks a proposed schedule. **25% independent frame** continues to check the original saved cages. Both run in separate processes.

## Size480 detail and stability

Use **Size480 detail & stability** beside the original beam review for proposed wall cages, anchor lanes, symmetric corner column trials and independent frame sway checks. See the [method and limitations](../nbc105/size480_detail.py.md).

## Joint routing proposal

[Size480 bars & anchorage](../nbc105/size480_cages.py.md) opens the saved column replay, separate Annex B trials, nonlinear input comparison and exterior stub loading. The independent bar proposal follows. An explicit column interaction curve can represent redistributed bar groups. Original layouts and the earlier report command are preserved.

Use Linear for drift and scaling, JointPaths for independent hook projections, and SourceAnchorage for the proposed additional loads.

## Common sections

The gravity, ESM and MRSM batch of the shared study starts only for the [current building](../model/common_sections.py.md). Another study is refused, with the difference and the name of the current study in the message. An older study still opens for reading, and its first difference stands beside its name.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.

## Main launcher

The main launcher places the study selector and layout buttons on two rows on the Direct tab. Module 37 retains its compact selector. Loading is asynchronous. A result arriving after the user switches to ETABS updates only the saved Direct selection. Studio links do not repin the study on startup.

The retained R90 form offers **Python / Tcl models** and **Write beam scripts + Studios**. Both use the [native export](../model/linear_domain.py.md) and run outside the GUI. The folder shortcut checks both hashes before opening.

**Run beam model…** launches a verified single layout or a sequential M0–M6 queue in Python or native Tcl. Export first if the scripts predate the solver or the source model has changed. Closing the parent cancels this local queue. The main workflow has its own job controls. See the [solver guide](../model/portable_linear.py.md).

In the retained R90 checks form, **More tools → M0–M6 member checks** reads the current signed combinations and common reinforcement. It opens a new folder under REPORTS/ALL_LAYOUTS/Member_review. Start with Members.html. Both Studio companion launchers use the same controls. See [scope and assumptions](../../../validation/R90_FIXED_SECTIONS.md#recheck-the-common-r90-bars-from-the-gui).

## Common R90 bars

Run **More tools → M0–M6 member checks** and **Open bar schedule and flags** in the direct controls. Save both Studio projects again to include the matching report paths in the materials files and the project index. See [opening reinforcement and separate sensitivities](../nbc105/r90_fixed_detail.py.md). Proposed bars stay outside the active solver models.

See [exact member selection](studio_member_groups.py.md) and the [fixed-size follow-up](../nbc105/r90_followup.py.md).

## R90 member sizes and wall mesh

In **Model & sizes**, choose **Wall and coupling mesh** for a side-by-side elevation and node and panel tables. **Member groups** distinguishes both column sizes. See the [mesh guide](../model/r90_wall_mesh.py.md).

The Direct OpenSeesPy tabs defer wrapping until mapped. Wrapped labels may shrink with the panel so geometry requests cannot oscillate while switching tabs. The P28 panel links to [CHS457](../../../validation/CHS457.md).

Added the Net M45 study shortcut to the stacked Direct OpenSeesPy layout bar. See [CHS406](../../../validation/CHS406.md).

## Current M45 comparison

[Connection and pilot review](../../../../docs/validation/20261227_JOINTS_AND_PILOT/README.md) checks the seven saved models, configurations and bar schedules before displaying the shared trial page. A newer reinforcement design invalidates the link. The P36 study defaults to Northridge in the damped form. Explicit event selection and archived runs remain available. Trial bars are never installed by the review.

## Current floor schedule

The Saved results button validates all 28 response rows, the seven models and the plan digest. It opens a local file without invoking a solver. Run all checks remains an explicit analysis action.
