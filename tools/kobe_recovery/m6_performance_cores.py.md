# Windows performance cores for a new M6 pair

Stage [the helper](m6_performance_cores.py), [queue](m6_direct_queue.py) and [trial](m6_direct_trial.py) together. Keep the [queue prerequisites](m6_direct_queue.py.md), including single-thread computation, resource checks and unused output directories. Add `--performance-cores` to the **queue** for a new pair. It is independent of the integration policy. For example, combining `--guarded-cutback --carry-halves --performance-cores` selects the separate `CarryHalves` directory and requests performance cores. Only the first two switches go to the trial. The queue requires guarded cutback for carry and excludes reuse of prior grids in this mode.

From the repository root, inspect the proposed pools without launching trials or changing affinity.

```powershell
python -B -c "from tools.kobe_recovery.m6_performance_cores import plan; print(plan())"
```

## Selection and evidence

The helper reads [GetSystemCpuSetInformation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getsystemcpusetinformation) using each [record's size and processor indices](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-system_cpu_set_information). It requires group zero, distinct efficiency classes and at least eight physical cores in the highest class. It splits sorted physical core indices in half, skips the first in each half and takes the next three. Each chosen core contributes its lowest eligible logical processor within the existing process mask. The helper excludes allocated and real-time entries. Transient parking stays under Windows control.

On the inspected hybrid laptop, class 1 had physical indices 0, 2, 4, 6, 8, 10, 12, 14. The read-only result was XY **2, 4, 6** and YX **10, 12, 14**. A pool allows the operating system to schedule a worker across those processors. It does not reserve hardware or establish a speedup.

`Start.json` records the requested `affinity` and `affinity_helper_sha256`. The live note shows the requested pools. Before invoking the sibling trial in the same process, each new worker rechecks the plan, [sets its own process mask](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setprocessaffinitymask) using the current-process handle and verifies the readback. Look for `Verified Windows P-core pool` in each orientation's `.out` log. No PID lookup is used to set affinity. The controller and existing workers keep their settings.

## Unavailable topology or failed verification

An unsupported system, ambiguous topology or unusable mask stops preflight before the new directory is reserved. Omit `--performance-cores` to use the normal scheduler. A child that cannot verify the recorded pools or read back its mask exits before the trial. Preserve that attempt and inspect its `.err` and `Exit.json`. Never reuse the reserved directory.

The [topology tests](../../tests/test_m6_performance_cores.py) and [queue tests](../../tests/test_m6_direct_queue.py) simulate affinity changes and launches. The laptop check reads topology only. Neither exercise establishes runtime improvement, convergence or response equivalence.
