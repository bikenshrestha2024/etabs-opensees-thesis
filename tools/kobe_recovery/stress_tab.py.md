# Live stress checks in the current desktop monitor

From the private One_Metre directory with the checkout on PYTHONPATH, run `python -B -m tools.kobe_recovery.m6_direct_view`. [Live stress checks](stress_tab.py) opens first when the research build receipt and layout study exist. All three tables refresh every five seconds. A dash marks absent evidence.

The first table reads `Joint_Review/Consistency/KobeReversal/<group>/<axis>_<n>`. Choose **All groups** or filter to one group such as Series90, Smooth90 or its separate replay. Newer groups appear first. The four visible rows prioritize the finest XY and YX pairs. Scroll for coarser cases. The maximum step is 10 ms divided by the suffix n, a power of two from 1 through 64. For example, XY_8 shows 1.25 ms and XY_4 shows 2.5 ms. Adaptive retries may take shorter steps.

These [local tests](kobe_joint_motion.py) prescribe both components of screened M6 storey 13 deformation at the wall cut. Peak drift is the largest simultaneous resultant of the two imposed deformations divided by storey height, in percent.

* Before a final report, the clock takes the later of the progress receipt and the last complete row in `Wall_Scan.csv`. A scan can precede the final equilibrium check. **Scan only** means no progress receipt exists. Drift, retries and elapsed seconds come from the receipt and can lag the scan. A saved phase cannot prove a worker is running. After two minutes without a new progress or wall scan timestamp the row shows **No update >2 min**. This warning leaves the worker and evidence untouched.
* `Report.json` takes precedence over `Progress.json`. **Local complete** means the receipt records completion and balance at the target time with no reported failure. It does not verify time-step convergence, independent model accuracy or a full earthquake history. **Review** and **Check files** flag failed checks or unreadable evidence.
* **Replay stopped** means a replay ended short or reported a failure. On complete balanced replays, **Hash matches** and **Hash differs** compare the reported CSV hashes. Even a difference in the last decimal place can change a hash. Compare each response at matching accepted times before drawing conclusions about accuracy.
* **Opening 462** opens the same [reversal review](reversal_review.py.md) offered in the shared Studio results when a nonempty report exists at the expected local path.

The second table shows earlier bounded tower pilots. The third shows 16 isolated-core checks. Both use the solver identity in `PatchedQuad.json`. A failed run with `Runtime_Stop.json` stays stopped. A PID without matching analysis arguments cannot establish activity.

Double-click a case to inspect its files. The node search reads the Kobe XY core inventory. Enter 3967 to see the four adjacent panel IDs. The shared [stress report](stress_review.py.md) contains the original failure, reversal comparison and links to per-case evidence. Both Studio editions reach this page through their linked results. They are model viewers. Python runs and checks the analyses.
