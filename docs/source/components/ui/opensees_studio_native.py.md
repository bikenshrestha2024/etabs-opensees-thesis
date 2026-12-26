# Native Studio Analysis and Results controls

For current R90 models see the [beam workflow](studio_line_beams.py.md). Earlier shell counts and linked design reports apply to the shell reference.

In either linked review [select a sibling layout](opensees_studio_run_all.py.md#load-m0m6-directly) in Direct OpenSeesPy. The two native formats retain separate project files. The M0–M6 button starts the shared linear settings window and preserves the model and configuration binding.

The linked launchers load a separate source copy for each edition. The verified upgrades are [ogunc v0.0.94](https://github.com/ogunc/opensees-studio/releases/tag/v0.0.94) at 33b7afa and [sumonrh v1.0.36-alpha](https://github.com/sumonrh/OpenSeesStudio/releases/tag/v1.0.36-alpha) at b0a39ec. The previous 0.0.93 and 1.0.34-alpha adapters remain available. Initialize wheel accumulation on the portable canvas if absent before the first zoom.

Open the linked Windows launcher beside the saved project. Under **Direct OpenSeesPy** choose **Run all checks**. Confirm the layout, steel orientation, first-storey areas, ULS and SLS and use the linear stages. The project tree provides the model view. A standalone executable opening the bare project does not inject the thesis controls or reproduce the direct solver.

See [shared FVD and motion controls](studio_device_workflow.py.md) for selection persistence, study provenance and solver comparison.

The Direct OpenSeesPy dock routes analysis and results through the bound project. The linked Tcl model check accounts for retained diaphragm nodes after checking their coordinates, restraints, connected slaves and complete membership. Other findings stay visible.

[Source](../../../../components/ui/opensees_studio_native.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

The source launcher opens the upstream desktop window in a separate process.
The adapter adds saved GUI runs to ogunc's Analysis Cases and Results case
selectors and to sumonrh's Analysis Results dialogs. The
tested source versions are ogunc v0.0.93 and v0.0.94, and sumonrh v1.0.34-alpha and v1.0.36-alpha.

On a linked review, the ordinary **Run** and **Run Selected Cases** controls
open the shared stage picker. **Run All Cases** opens the source-bound analysis
sequence, where each stage has its saved inputs and prerequisites. The Tcl
edition's **Run Analysis** and direct **Modal** action use the same workflow.
These routes avoid solving the visualization mesh with missing preview shell
sections or changing the retained diaphragm nodes. Standalone Studio projects
retain their original run controls.

Choose **Live nonlinear progress** in either linked analysis case selector
to see accepted time, target, current status and estimated finish in Studio.
The panel refreshes from the same assembly-bound receipt as the converter's
linked results page. It follows the selected source assembly and closes with
its Studio window.

Open a **GUI controls** row to launch the original analysis form on the linked
assembly. A previously saved run opens its output through the same case picker.
Choose **Outrigger layouts M0–M6** from the linked cases in either edition to
open the [shared truss layout controls](opensees_studio_outrigger.py.md).
The Tcl model tree shows the linked time series and excitation patterns under
Loads and its native Ground Motion Catalog opens the shared samples.

On a linked Tcl project, **Dynamic → TH Case** opens the linear or nonlinear
thesis analysis form for the selected converted model. **Time History** also
offers [a direct Taylor FVD research solve](opensees_studio_direct_history.py.md).
In ogunc, open **Analyze → Cases…** from the menus or press **Ctrl+Shift+A**.
**TH Results** opens the latest saved linked history in the built-in Results
viewer. A standalone Tcl project uses its native time-history controls.
The linked review project leaves the thesis seismic mass, gravity initialization
and analysis configuration with the original solver workflow. The model keeps
its retained diaphragm nodes. [Uniform excitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html) ·
[Rigid diaphragms](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html)

**NBC 105:2025 load cases and combinations** is available in Module 37 and
both Studios' main **Run** picker. The table
shows the signed ESM and directional MRSM load combinations and the
source bindings. On a runnable linked Tcl project, **Dynamic → RS Case**
and **Response Spectrum** use the thesis MRSM form. **RS Results** opens
the latest linked MRSM run when one exists.

**NBC 105:2025 Part 1 · Scope and Definitions** opens the same searchable scope, glossary, notation and units view as the converter. Select it from **Analyze → Cases…** in OpenSeesPy Studio or **Run Analysis → Linked analysis case** in the Tcl-capable edition. [Part 1 desktop reference](nbc105_part1.py.md)

**Diaphragm and slab load transfer** in those same case selectors opens the thesis GUI's review against the linked assembly hash. It shows slab-to-frame/wall connections, in-plane diaphragm membership, and the signed vertical slab load ledger by floor and source pattern. Use the saved solver case for reactions and displacements. [Load audit](../model/load_audit_review.py.md)

The adapter verifies the exact review project bytes and assembly fingerprint
before opening it. The viewer follows the six thesis stage folders with a
background manifest reader. Local results are checked again when selected.
Opening an unrelated model clears the linked run list. A linked model edit
publishes a revision. Run outputs displays
solver statuses, bounded CSV and JSON/text previews, and links to the full
recorders, reports, logs and workbooks.

GUI case rows are read-only and open the recorded results in their original
fields and units. Native model edits publish independent review revisions.
Earlier [exchange results](opensees_studio_exchange.py.md) remain linked to
their original edition and revision.

In the Tcl-capable edition, **Materials → FVD · ViscousDamper** displays the
element's Maxwell definitions. Each entry uses the linked bay label when
available and reports the saved device parameters in kN and mm. Its material
properties are displayed for inspection. Use the device controls to edit a
damper.

## Dampers and combinations in the model trees

The linked OpenSeesPy window adds a read-only **Combinations** branch to the model tree, because Studio 0.0.93 lists combinations only under **Define**. The linked Tcl-capable window lists the dampers under **Materials**. A layout without dampers shows the reference size there, marked as not used. [Earthquake cases and dampers](opensees_studio_cases.py.md)

## W42 wall-only diagnostic

The converter and both Studio Analysis case lists open the same local W42 coupled-wall time-history controls. Saved metrics and signed histories appear in the standard Results viewers on the matching export. See the [model and source guide](../nonlinear_time_history/coupled_wall_history.py.md) for geometry, citations and limits.


## Diagrams

The Run outputs tab shows **Diagrams…** for member-action tables and for the component tables of gravity, ESM and MRSM
([component transfer](../shared/component_transfer.py.md)).

**Run damped NLTHA** opens the shared [run form](studio_damped_nltha.py.md) through `DAMPED_NLTHA`.

**Run all checks** (`RUN_ALL_CHECKS`) opens the [combined run window](opensees_studio_run_all.py.md) for the linked export. The combinations dialog runs the export's own limit state with its matched workbook and offers the same window for entered site values.


The Direct OpenSeesPy heading identifies the layout and linear section trial. Choose Run all checks to see active neighbouring layouts and review published pier and coupling demands.

## Size480 independent frame check

Use **25% independent frame** in the linear window or either linked Studio dock. The [independent ULS check](../nbc105/frame_quarter.py.md) runs all seven layouts in a separate OpenSeesPy process. Review the member ratios even when all applied loads balance. Annex B sensitivity remains separate.

## Size480 reinforcement proposal

Use **Size480 beam redesign** in either linked Studio dock or the main M0-M6 linear window. The [combined verification](../nbc105/size480_beams.py.md) adds signed second-order frame cases and checks a proposed schedule. **25% independent frame** continues to check the original saved cages. Both run in separate processes.

## Size480 detail and stability

Use **Size480 detail & stability** beside the original beam review for proposed wall cages, anchor lanes, symmetric corner column trials and independent frame sway checks. See the [method and limitations](../nbc105/size480_detail.py.md).

## Joint routing proposal

[Size480 bars & anchorage](../nbc105/size480_cages.py.md) opens the saved column replay, separate Annex B trials, nonlinear input comparison and exterior stub loading. The independent bar proposal follows. An explicit column interaction curve can represent redistributed bar groups. Original layouts and the earlier report command are preserved.

Use Linear for drift and scaling, JointPaths for independent hook projections, and SourceAnchorage for the proposed additional loads.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.

See [exact member selection](studio_member_groups.py.md) and the [fixed-size follow-up](../nbc105/r90_followup.py.md).

## R90 member sizes and wall mesh

Open **Wall and coupling mesh** in the Direct OpenSeesPy dock. Use **Only** on either column size to isolate its elements. See the [mesh guide](../model/r90_wall_mesh.py.md).

[CHS457 detail trials](../../../validation/CHS457_DETAIL.md) share the seven-layout dashboard and optional foundation overlay. Select the trial separately from the active R84 history. The trial leaves the solver and the saved load cases unchanged.

[CHS457 reruns](../../../validation/CHS457_RECHECK.md) distinguish M45 and the net M60 wall trial. The domain card applies only to plated walls. The review geometry and the solver receipts are checked separately.

Added model and project hash checks before either linked Studio opens a CHS406 view. See [CHS406](../../../validation/CHS406.md).

## Current M45 comparison

[Connection and pilot review](../../../../docs/validation/20261227_JOINTS_AND_PILOT/README.md) checks the seven saved models, configurations and bar schedules before displaying the shared trial page. A newer reinforcement design invalidates the link. The P36 study defaults to Northridge in the damped form. Explicit event selection and archived runs remain available. Trial bars are never installed by the review.
