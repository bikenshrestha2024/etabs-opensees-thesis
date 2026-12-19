# Scheduled end-action checks for shared M6

[m6_end_watch.py](m6_end_watch.py) reads the active XY and YX attempts under `Load_Path/SharedPair`. It never starts, restarts or writes to a solver, worker input or active recorder. Its outputs are new [end-transfer receipts](m6_end_transfer.py.md), the updated [offline corner viewer](m6_corner_view.py.md) and console logs.

## Run from the repository root

Set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` case directory. The first command checks both active orientations once. The second checks a specific committed prefix. The third starts the optional loop with a 30-second wall-clock interval and sends output and tracebacks to a private log. Only one loop is needed for both orientations and the viewer.

```powershell
$load = "$env:M6_OPENING_ROOT/Load_Path"
python -B -u tools/kobe_recovery/m6_end_watch.py "$load"
python -B -u tools/kobe_recovery/m6_end_watch.py "$load" --axis XY --through 1.40
python -B -u tools/kobe_recovery/m6_end_watch.py "$load" --watch --interval 30 *>> "$load/End_Watch.log"
python -B -m pytest -p no:cacheprovider -q tests/test_m6_end_watch.py
```

## Evidence and scheduling

- The scheduled times in simulated seconds are 2.00, 2.50, 2.75, 2.80, 2.88, 3.00, 3.31 and every 5 seconds from 5.00 through 40.00. After either attempt reaches `FAILED` or `FULL SOLVER COMPLETE`, its final positive accepted time is also due. This includes a failed run that stopped between normal sample times. No zero-step end-action receipt exists.
- Each poll reads `Pair.json` and the corresponding `Progress.json`. An unstarted orientation stays pending. The committed ledger must contain the exact requested time within 10⁻⁹ s, consistent positive intervals, and the advertised number of accepted states including the initial state. A refined step adds to the snapshot count, so the folder suffix need not equal time multiplied by 100. The watcher never interpolates.
- For each due time the watcher calls [audit](m6_end_transfer.py) only when the destination directory is absent. That audit claims a new directory exclusively and writes `Summary.json` last. If another publisher wins the same directory, the watcher waits up to 30 seconds for a readable receipt. It validates the attempt, observed time, coverage, six input hashes, seven CSV prefix hashes and three output hashes. Later recorder appends leave existing prefixes unchanged.
- After verification the watcher refreshes `Load_Path/Corner_2434.html` using the latest audited prefixes for the active attempts. Reload the local page to see a new export. The loop remembers completed targets in memory. A restart rechecks existing receipts and preserves their contents. An incomplete or damaged destination is left for inspection.
- Errors go to standard error. A failed poll retries on the next interval while the other orientation can advance. Once both attempts are terminal the loop exits successfully after all due checks and viewer updates succeed. Three consecutive failed terminal polls cause a nonzero exit. Ctrl+C stops just this watcher.

End-action coverage verifies the recorded forces and their projection. It does not grant a full-history acceptance, design approval or calibration. The separate motion, energy and terminal checks retain their original scope.
