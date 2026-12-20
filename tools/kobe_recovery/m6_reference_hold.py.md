# Temporarily pause the two earlier M6 histories

This optional Windows monitor **suspends the two older solver processes in memory** while the matching [direct trials](m6_direct_trial.py.md) run. Use it only when a pause is intended. The [queue](m6_direct_queue.py.md) does not start the monitor. A hold retains the process state and memory allocation. It creates no restart file.

Use the same Python interpreter, working directory and user session as the four live workers. Stage the script in StepDriver under One_Metre with `psutil` available. Supply four distinct verified process numbers in the order below. The PowerShell variables stand for current workers.

```powershell
D:\condaenvs\etabs_env312\python.exe -B -u StepDriver/m6_reference_hold.py $sharedXY $originalYX $trialXY $trialYX
```

The monitor checks both pairs before suspension. It verifies the process executable, working directory, command, active state and receipt against the expected M6 orientation and 40.94 s target. The older pair must be shared-joint XY and original YX. The two direct workers must have started with `--alongside` and report a 10⁻⁷ tolerance. An existing `Reference_Hold.json` in the private Direct directory prevents a second hold.

The monitor checks each pair every ten seconds. When a trial exits for any reason, its reference is resumed independently. The hold file records process identities, creation times, status and updates. The [response monitor](m6_response_watch.py.md) displays the hold and hides the affected finish estimate.

Keep this process alive during the hold. On ordinary unwinding it attempts to resume all remaining references. Forced termination can leave a reference suspended. After an interruption, check the live process identity, creation time and actual suspension state against the hold record before taking action. A stale hold record cannot confirm a pause or a successful release. Preserve it for review.
