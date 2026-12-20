# Read-only M6 rejection audit

Use `audit(folder, axis, index=None, *, headers=None)` from the checkout root. The case folder contains the CSV and compressed scan journals. Its parent holds `XY.err` and `YX.err`. The reader performs no domain queries, model changes or file writes.

```python
from pathlib import Path
from tools.kobe_recovery import m6_header_corrections as hinge
from tools.kobe_recovery import m6_locations as locations
from tools.kobe_recovery.m6_retry_audit import audit

case = Path("M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY")
index = locations.source_index(case, "XY")
headers, hashes = hinge.inventory(case)
report = audit(case, "XY", index, headers=headers)
print(report["pending"], len(report["events"]))
```

Omit `headers` to skip the optional shared-header lookup. Without `index` the first matching rejection triggers [source indexing](m6_locations.py.md). Monitors can cache both inventories for an unchanged assembly. Check the model, input, mapping and header attachment before sharing caches between orientations. The tuple contains the model digest and active device tags but has no demand fingerprint. In a local Windows run, building the index and header inventory sequentially took about 1.8 s and peaked near 411 MiB of process working set. Repeated reads stream scans one compressed member at a time and retain the committed clock and returned events.

## Reading a result

* `events` is an ordered list of matched attempts. Rejections at the same target remain separate. The reader matches the ordinal, native attempt ID, preceding commit count, start time, interval, algorithm, error code, iteration counts and leading equation owner. Full-precision times use a 1 ns tolerance. Native stderr prints six significant digits, so its target allows half of the last printed place plus the clock tolerance.
* `pending` indicates an incomplete tail or an unmatched stream at the snapshot. The reader stops at the last complete match and waits for a later poll. Contradictions in complete records raise an exception. The monitor must keep those errors visible. A complete rejected attempt can still await its next successful step.
* `iterations`, `norm`, `limit` and `norm_deltaR` come from the native displacement-test warning. On this build the Direct warning reports 24 iterations and the post-failure counter `scan_iterations` reads 25. The original shared XY run reports 48 and 49. `exhausted` requires the configured iteration count and a reported norm above the test tolerance. The deltaR norm mixes equation types. For accepted residuals, use the separate force and moment gauges.
* `test_norms` holds the optional [recorded test history](../../docs/source/components/nonlinear_time_history/failure_evidence.py.md) for future captures. The audit retains at most the native warning's iteration count to exclude a possible padded tail. Missing or empty histories yield `null`. The list length gives the retained count. Short lists remain short and the warning supplies the terminal `norm`. Repeated magnitudes alone cannot establish a two-cycle or identify the responsible element.
* `node`, `dof`, `xyz`, `members`, `equation`, `correction` and `unit` describe the leading retained trial correction. Its owner must be unique and free. The [native evidence recorder](../../components/nonlinear_time_history/failure_evidence.py) maps transformed equations and returns the last retained linear solution. Its leading magnitude may be a rotation in radians or translation in metres. It cannot establish which member caused a rejection.
* `header` appears only when [header localization](m6_header_corrections.py.md) identifies a single header with both spring-end vertical corrections and the rank-one adjacent floor rotation. The signed correction difference divided by the reference slip measures a trial update. It does not measure committed slip or demonstrate yielding.
* `rollback40` requires the native Maxwell rollback signature and the exact set of 40 active FVD tags. It describes the zero-time failed trial. Inspect subsequent positive-time device records separately. `next_s` and `next_dt_s` identify the first later accepted increment. `recovered` indicates whether the receipt-bounded committed clock has reached the original target. A successful smaller increment may leave that target outstanding.

These are numerical diagnostics. They cannot establish collapse, device damage or engineering acceptance. Run `python -B -m pytest -q -p no:cacheprovider tests/test_m6_retry_audit.py` for synthetic coverage without a solver.

## Interval and location evidence

One original failed step can produce several smaller failed attempts. The `intervals` list groups those attempts until the clock reaches that first target. For each group it preserves the rejection numbers, every accepted duration, end time and iteration count. A smaller target can recover while its parent is still open. Contradictory clocks leave the individual warnings readable and suppress the interval claim. If `pending` is true, wait for aligned journal, progress and scan tails before interpreting a group.

Each `regions` entry corresponds to the same index in `events`. It lists the signed correction scan's wall memberships by rank, walls attached to every unambiguous correction, spring IDs with both end translations, and incomplete evidence next to the leading slab rotation. A rank belongs to one equation, so several ranks can come from one node. Radians and metres are mixed in this ordering. None of these counts indicates a damage state or a load share.

## Work per attempt

When committed iteration counts are available and the journals agree, `cost` gives totals since zero and in the interval from 2.45 s inclusive to 3.45 s exclusive. Both use attempt start time. The denominator is the sum of successful iterations from Committed_Iterations and exhausted iterations printed by the native test. The scan counter on exhaustion includes one extra count. Using it directly would overstate the rejected work. Ratios exclude unreported in-flight attempts. They are fractions of outer iterations, with no adjustment for internal line searches or recorder time.

The audit recognizes eight iterations at 10 ms only when the dedicated setting is present and requires the ordinary 24 for smaller increments. The maximum accepted counts for full and subdivided steps are shown separately. Missing counts in older histories leave the comparison unavailable.

A native UmfPack numeric status of 1 or an explicit linear equation solve failure stops the iteration-cost calculation. The display reports the linear solve separately and hides its estimate. A return code of −3 alone cannot identify which of these mechanisms occurred.


## Jamb evidence and iteration limits

Identify a lower jamb only where the leader belongs to both a wall and one matching opening with the correct station. At an X-oriented jamb, compare −depth × RY with the same iterate’s UX. This ratio can include translation. It cannot measure spring slip, capacity or damage. Keep it separate from the slab rotation and two-face UZ check. The 10/24 log must identify GuardedCutback, CarryHalves or GuardedPlan. The carry flag must match the folder. Match each exhausted warning against its own budget.

GuardedPlan also requires a same-axis Direct plan declaration, a matching adapter digest and the recorded reference, grid and journal fingerprints. The audit checks these receipt fields. The [matched comparison](m6_step_compare.py.md) independently regenerates the schedule from Direct. A preselected subdivision is an attempted physical increment. Count only actual failed attempts in the new run as rejections.

## SevenCutback accounting

For a [SevenCutback pair](m6_direct_queue.py.md), read `audit(folder, axis)` with the orientation directory and the adjacent `XY.err` or `YX.err` in the pair root. The folder and explicit 7/24 profile must agree. Carry and preselected grids are excluded. A full 10 ms exhaustion prints seven iterations while the retained solver counter reads eight. A smaller exhaustion prints 24 and the counter reads 25. A same-size full retry uses the full-size allowance. The audit matches each warning against its own attempted duration and checks committed counts before assigning cost. Count the printed iterations once. Rebuilds and inner line-search evaluations have separate cost. See [historical counts and limitations](m6_direct_trial.py.md#reason-for-selecting-seven).
