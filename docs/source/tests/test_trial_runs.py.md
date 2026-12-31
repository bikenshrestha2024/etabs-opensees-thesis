# Tests of the trial runs

The isolated Trial 3 tests cover all seven layouts using temporary run folders and mock processes. They check that only the matching queue and worker permit **Background**, prepared cases stay out of running counts, old holds stay unchanged, and M5 Gorkha XY never falls back to an unrelated comparison. A separate test distinguishes diagonal schedules with equal beam sizes.

The [live comparison](../components/ui/trial_comparison.py.md) tests verify automatic selection of live runs, grouping of identical storeys, distinct columns for two Gorkha runs, handling of missing inputs, and bar differences between equal-size members.

The [M5 comparison](../components/ui/trial_gorkha.py.md) tests cover the separate B21 path and status, partial file writes, matching by elapsed time, independently progressing clocks, missing completion receipts, different motion hashes, and closing the reader without changing worker state.

The **Assigned sizes** test uses a temporary output folder to check that the L5R40 hold appears and clears on refresh while the column list stays unchanged and the separate Trial 1 hold remains in place.

The [trial sizes](../components/ui/trial_sizes.py.md) tests check unique member counts, zone-specific reinforcement changes, replaced brace hosts, same-name run folders, incomplete inputs and changed file digests. The monitor may close while its size table is empty.

[Test](../../../tests/test_trial_runs.py) · [Trial runs](../components/ui/trial_runs.py.md) · [Bar pack](../components/nonlinear_time_history/bar_pack.py.md)

- Trials are found at their places below the outputs folder, the newest first. A run without an identity file is left out.
- A trial counts as alive only while its worker holds the lock, whatever its progress file says. Other runs keep their own check.
- The form row shows the reached second and the live drift, stays under its layout in the filter, shows a requested pause, and says **Ended early** when the worker is gone.
- A layout without dampers shows no damper force.
- A terminal warning applies to the original live worker and clears on completion. The monitor can close independently.
- The hidden-window state requires the same run, worker creation time, terminal identity and title. Restored windows and stale or malformed local receipts retain the warning.
- Changed receipts, a reused job name, a mismatched direction or an incomplete review cannot populate the member window. The YX fixture separates 18 numerical screens, 9 references above 1 and the sampled column interaction.
- The report of a bar pack works with and without the linear results. A usual bar design is not changed.
- The line of the queue counts finished, published, running and waiting runs, names the next one, and offers the button that fits: hold, continue or start. The button changes only the file `PAUSE_STARTS`.
- The lock of a dead queue does not count as a working queue. A run of the queue needs no terminal, also before its first step.
- The command line prints the same rows.
- The background label for B21 requires a matching job, supervisor, worker, run folder and both command lines.
- M2, M4 and M6 critical tests keep their own rows even when a common job shares its identifier. Simulated workers check the launch time, process ID, layout, absolute paths and worker arguments before and after gravity.
- Common queue actions remain on hold during critical admission and after a critical job folder appears. The test checks both live and stopped queue controllers in a temporary folder.
- The M5 detail view groups segment ratios by storey, member and check. Reference exceedances remain separate from capacity screens.
- Live monitoring distinguishes the first and common reinforcement sets, checks the process identity and leaves worker control untouched when closed. External trials cannot enter the ordinary queue through a mixed selection.
- Every wall panel is checked with the steel plate on its own nodes, so 545 mm of concrete fits a 55 mm plate and 564 mm does not.

## Review 50

Offline tests check that the paired report buttons open only the bound original Trial 1 and L5R40 comparison. Unavailable or modified files must leave the report closed.

## Review 62

The monitor-close fixture now identifies the independent Review 62 matrix. It verifies the original solver control file and timer assertions after closure.
