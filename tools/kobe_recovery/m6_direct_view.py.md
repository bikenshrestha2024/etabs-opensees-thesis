# Direct NLTHA viewer and Studio links

For the current study, use the updated checkout from One_Metre. The **M0–M6 comparison**, **Mesh check** and **Material register** buttons are at the top of the desktop window. The M6 nonlinear pilot below carries separate status and recorder rows. Set `THESIS_CHECKOUT` to the reviewed checkout root and run

```powershell
$env:PYTHONPATH = $env:THESIS_CHECKOUT
D:\condaenvs\etabs_env312\pythonw.exe -B -m tools.kobe_recovery.m6_direct_view
```

The desktop table reads the same `Evidence.json` snapshot as both project pages. **Retry history** opens the complete attempt list and accepted residual owners. The norm ratio compares the native warning with the test limit. A joint label locates a correction without assigning member damage. Recheck the [links](m6_response_watch.py.md) after regenerating a project page.

The installed project uses OpenSeesStudio.exe in the user's LocalAppData/Programs/OpenSees Studio folder. For the portable edition in D:\IDM Downloads\Compressed\OpenSeesStudio-0.0.93-windows\OpenSeesStudio, the viewer copies the verified project path. Use Ctrl+O, Ctrl+V and Enter in that edition. Both review the same progress page. One OpenSeesPy process solves each orientation. Closing the viewer leaves both the controller and solver workers alone.

## Power and recovery

For the held four-worker session, use the [M6 power guide](m6_power.py.md). The expanded viewer includes a confirmed Windows Hibernate control and isolated rebuild controls for interrupted optimized jobs. Studio pages display results. Only the local desktop controls can request a power action.

## Verified peaks and held references

Start the [response monitor](m6_response_watch.py.md) before opening the viewer for the verified display. The viewer selects `Evidence.json` at startup if present and opens `Evidence.html` for **Pilot details**. Otherwise it uses `Live.json` and `Progress.html`. Reopen the viewer after the first evidence publication to switch sources. Use the monitor's `--link-studios` option to embed the same progress, response and retry views. The viewer preserves a recognized evidence link.

The upper table shows accepted progress and the latest residual. The middle table shows peaks through the last verified interval. With a [reference hold](m6_reference_hold.py.md), the evidence monitor suppresses finish estimates for paused histories. The viewer also suppresses estimates if the selected source is over 90 seconds old while the queue has no exit record.

The retry table shows the latest failed attempt starting within 2.45–3.45 s. The notes beneath it show progress on the original increment. A smaller attempt may read Reached while the larger interval is still open. Retry history lists the subdivision times, iteration counts and associated locations. Recovery indicates that the accepted clock advanced. Local equilibrium still needs separate review.


## Native layout

The 13 / 25 layout button opens the native [level comparison](m6_level_layout.py.md) if available. The same evidence pages are reachable from the installed and portable Studio linked results. Existing solver controls and project files are preserved.

## Windows file access

In the prepared SharedPair workspace Chrome reported ERR_FILE_NOT_FOUND for the 276-character Linked_Analysis_Results.html path even though Python could read it. The GUI now opens verified review copies when the registered path reaches 260 UTF-16 code units on Windows. In this workspace the new page path is 189 characters. To prepare the links explicitly from One_Metre with the checkout on PYTHONPATH, run

```powershell
python -B -m tools.kobe_recovery.m6_direct_view --short-links
```

The command verifies the registered projects and their material records. It creates a versioned StudioLinks folder under SharedPair, resolves the relative evidence link and iframe against their original locations, and substitutes the shorter page URI in both project copies. The material records receive that URI and the corresponding new project checksum. Registered projects, original records, page and solver data stay in place. The version key depends on the source page and the project pair. An edited copy fails verification. Open the current project through the GUI and use Save As for edits. Previously opened tabs or separately saved projects can retain the earlier long address.

When the [recorder writer](m6_recorder_view.py.md) has published Recorders.html,
the desktop view includes **Recorders** beside Pilot details.

The two timing lines in the desktop display give historical and recent seconds per 10 ms and hours remaining at those rates. The 60/40 finish projection blends both costs. Closing the view has no effect on solver or controller state. Retry history tracks both the fixed review window and later rejections. Thesis review opens the local Solver_Review.html when present. The [timing study](m6_retry_timing.py.md) documents the data and limitations.

## Material register in both Studio editions

The desktop **Material register** button opens the local `Step_Trials/Direct/Materials.html` in the default browser. It becomes available at the next five-second display refresh after the register appears. Its Excel and Word links belong to the register. The separate **Step trials Excel** and **Step trials Word** buttons still open the earlier timestep reports.

After the register and the Direct evidence page are published, run this once from One_Metre with the reviewed checkout on `PYTHONPATH`.

```powershell
python -B -m tools.kobe_recovery.m6_direct_view --material-links --short-links
```

This command runs without a GUI or a second watcher. It checks both project digests and the Direct evidence frame, backs up the registered page to `Direct/Before_Material_Link.html` once, and adds a direct shortcut to the shared linked results page. Both the original installed and portable project files keep their existing URLs. The second option prepares new, verified short-path copies and preserves prior versions. A conflicting shortcut or a changed backup stops the update. The register must be a nonempty local file. Checking link availability does not verify its engineering content.

Reopen a previously loaded desktop view to load updated Python code. Select **Linked results**, **Installed Studio**, or **Portable Studio (copy path)** to resolve the current review copy. For Portable Studio use Ctrl+O, Ctrl+V and Enter. Existing tabs and separately saved project copies can retain a previous address. If Windows redirects the configured installed location, the launcher also checks the default per-user installation. An unavailable application leaves **Linked results** usable. No project regeneration or analysis restart is required.

## M0–M6 comparison

The desktop **M0–M6 comparison** button checks for `One_Metre/Layouts_Study/Comparison.html` on each five-second refresh and opens the offline page. The two Studio editions label the same link **M0–M6 screening**. Use the report’s individual case status and method when interpreting coverage. The link checks file availability only.

After the study is published, run `python -B -m tools.kobe_recovery.m6_direct_view --material-links --short-links` from One_Metre. The command handles the available reports independently. It preserves an existing material link and saves the page before the comparison addition as `Direct/Before_Comparison_Link.html`. Repeating it leaves matching links in place. A different backup or unexpected link requires review. The short-path publisher accepts only the exact local comparison and mesh files outside its usual Load_Path directory. It keeps older pages and project copies intact. Reopen projects through the latest desktop view to pick up the new address.

## Mesh check

**Mesh check** resolves `One_Metre/Layouts_Study/Mesh.html` from the current Direct root and rechecks it when clicked. A missing, empty or redirected file disables the button at the next refresh. The display never starts mesh generation or a solver. Use the published mesh report for its model identity, test scope and limits.

After publishing the reports, use the same `--material-links --short-links` command above. Both Studio projects point to a verified shared review page. The first addition of the mesh link preserves the previous page as `Direct/Before_Mesh_Link.html`. A matching repeat leaves the reports intact.

A stale dashboard, a stale controller flagged by the publisher, or a recorded queue exit marks the desktop snapshot historical. The display hides estimated finish times and prior machine memory readings. A time gap by itself cannot establish whether an operating system process has ended. Use the [response publisher](m6_response_watch.py.md) for a new snapshot.

When a complete local summary and comparison are present, the first tab opens the latest seven-layout table. Change the earthquake selector to inspect all 14 assignments. The status and recovery controls stay on their own pilot tab. A missing assignment, nonfinite peak or duplicate row blocks that table. The viewer never starts a model on selection.

## Cube-grade trials

The [fitted tab](m6_fitted_tab.py.md) opens first when local fitted runs are available. The browser button prefers [Cube.html](m6_fitted_review.py.md) and both Studio project copies link the new cube review separately from the archived 45 MPa sensitivity. The short routes include both reports and retain the existing safeguards against changed projects. The displayed results remain partial until the accepted analysis clock reaches the full target.

The M0–M6 nonlinear Kobe button opens the [native batch dashboard](layout_batch_view.py.md). Publishing with `--material-links --short-links` also links it to both Studio projects if available. The earlier comparison remains the elastic screening study. Opening a report never starts a worker.

## Stress checks

The **Stress checks** button opens `One_Metre/Joint_Review/Consistency/Review.html`. Check the model scope and time span for each test before comparing local and whole-tower results. The viewer enables this button only for a nonempty report at the expected path. The five-second refresh also handles a report published after startup. A click never starts a new analysis.

After publishing the report, run the same `--material-links --short-links` command from One_Metre. The first addition saves the previously registered page in `Direct/Before_Stress_Link.html`. Open **Linked results** to inspect the current page. Both the installed and portable projects link this same offline report. Reopen older desktop windows and project copies through the updated viewer to pick up new controls and short paths.

On the verified research dataset the first tab shows [live stress checks](stress_tab.py.md), including bounded tower receipts, an isolated core table and search by node ID. It has a direct link to the same [report](stress_review.py.md) as both Studio review files.
