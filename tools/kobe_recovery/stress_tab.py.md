# Live stress checks in the current desktop monitor

Select **4860 and stiffness** to open [the interface review](interface_review.py.md).
MotionRepeat reproduces MotionBoth with the published driver. Both move the storey boundaries, leaving the apex free vertically.
Corrected is the fixed-base control. The tower table reads independent
native pilot progress. Type 4860, 1204 or 1208 to identify the two legs.

The live comparison uses the Adaptive_700 pilot and the matching model
and schedule. It checks the signed vertical force against both leg forces,
then shows the direct and local results at the latest common 10 ms knot.
Uncommitted trailing rows never advance this clock. Each axis advances
independently. The two tower columns for scans and stress jump include
gravity. They do not certify the motion history.

The monitor displays the coefficient when the pilot has a recorded value. It marks preceding coefficients as Earlier. Once Corrected is present, use that group for the seven-second opening checks. All older cuts have been superseded. See [the preload correction](m6_joint_trial.py.md).

From the private One_Metre directory with the checkout on PYTHONPATH, run `python -B -m tools.kobe_recovery.m6_direct_view`. [Live stress checks](stress_tab.py) opens first when the research build receipt and layout study exist. All three tables refresh every five seconds. A dash marks absent evidence.

**FVD sizing and joints** opens the [selected schedules](inverted_review.py.md) when available. Its preload summary covers the current M6 opening, wall and building checks and the separate three-step tower pilots. **Nodes + FVDs** (renamed **Earlier trials** when the selected report is available) opens `Joint_Review/Consistency/NodePhases/Review.html` once a nonempty local page exists. The monitor checks the original Audit and the Selected device schedule separately. Until each final report appears, it counts the ordered phase receipts for openings, walls and the building. The three node sets overlap. The building count includes the other two sets. A flagged node or a capture failure prompts review. A malformed file in either study leaves the other study visible. The summary reads only the small JSON files and reports the recorded preload status. It does not repeat the equilibrium or time integration checks.

The first table reads `Joint_Review/Consistency/KobeReversal/<group>/<axis>_<n>`. Choose **All groups** or filter to one group such as Series90, Smooth90 or its separate replay. Newer groups appear first. The four visible rows prioritize the finest XY and YX pairs. Scroll for coarser cases. The maximum step is 10 ms divided by the suffix n, a power of two from 1 through 64. For example, XY_8 shows 1.25 ms and XY_4 shows 2.5 ms. Adaptive retries may take shorter steps.

TowerRegions, TowerSeries and TowerSelected use the same local-case table and filter. Their names refer to settings brought into the storey 13 cut. Keep these separate from the earlier full-building pilot table. See the [Maxwell checks](force_replay.py.md) and [tangent diagnostic](joint_condition.py.md).

These [local tests](kobe_joint_motion.py) prescribe both components of screened M6 storey 13 deformation at the wall cut. Peak drift is the largest simultaneous resultant of the two imposed deformations divided by storey height, in percent.

* Before a final report, the clock takes the later of the progress receipt and the last complete row in `Wall_Scan.csv`. A scan can precede the final equilibrium check. **Scan only** means no progress receipt exists. Drift, retries and elapsed seconds come from the receipt and can lag the scan. A saved phase cannot prove a worker is running. After two minutes without a new progress or wall scan timestamp the row shows **No update >2 min**. This warning leaves the worker and evidence untouched.
* `Report.json` takes precedence over `Progress.json`. **Local complete** means the receipt records completion and balance at the target time with no reported failure. It does not verify time-step convergence, independent model accuracy or a full earthquake history. **Review** and **Check files** flag failed checks or unreadable evidence.
* **Replay stopped** means a replay ended short or reported a failure. On complete balanced replays, **Hash matches** and **Hash differs** compare the reported CSV hashes. Even a difference in the last decimal place can change a hash. Compare each response at matching accepted times before drawing conclusions about accuracy.
* **Opening 462** opens the same [reversal review](reversal_review.py.md) offered in the shared Studio results when a nonempty report exists at the expected local path.

The second table shows bounded tower pilots, newest first. M2, M4 and M6 [inverted V pilots](layout_native.py.md) use the separate Fitted_Kobe/Inverted/Verification directory. Cases marked M2, M4 or M6 show their assignment and step plan. Plain XY or YX rows belong to the earlier M6 study. Each live worker must match the model, orientation, step count, half-step and layout flags. A mismatch between the study directory and the trial receipt displays **Check files**. A complete record is outside this pilot table. The third shows 16 isolated-core checks. Both use the solver identity in `PatchedQuad.json`. A failed run with `Runtime_Stop.json` stays stopped. A PID without matching analysis arguments cannot establish activity.

The M6 midpoint cases use **ReleasedUpperArm** or **UpperArmControl** from their run plan. The monitor matches those labels to the receipt and to the terminal audit and release flags in the native process. For committed wall and opening evidence during the 3.50 s release tests, use the [paired snapshot](interface_review.py.md). For attached stresses across the entire building, open each completed terminal audit.

Double-click a case to inspect its files. The node search reads the Kobe XY core inventory. Enter 3967 to see the four adjacent panel IDs. The shared [stress report](stress_review.py.md) contains the original failure, reversal comparison and links to per-case evidence. Both Studio editions reach this page through their linked results. They are model viewers. Python runs and checks the analyses.
