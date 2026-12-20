# Locate retained corrections near shared headers

[m6_header_corrections.py](m6_header_corrections.py) associates the two spring-end UZ entries in a rejected Newton solution vector with nearby slab RY entries from the same scan. It reads existing evidence and reconstructs the staged header plan without launching a solver. It only writes reports under the private `Load_Path/Reversals` directory.

## Generate and check the report

From the repository root use the project environment and set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` directory.

```powershell
python -B tools/kobe_recovery/m6_header_corrections.py "$env:M6_OPENING_ROOT/Load_Path"
python -B -m pytest -p no:cacheprovider -q tests/test_m6_header_corrections.py
```

The command follows the active `SharedPair/Pair.json` entries. Append `--axis XY` or `--axis YX` to select one orientation. Each successful refresh replaces `Rejected_XY.csv` and `Rejected_XY.json`, or their YX counterparts. An unstarted attempt or missing scan leaves the previous report untouched. The JSON identifies its actual attempt directory and coverage. Check these before comparing attempts.

## Reconstruct the two spring ends

The staged model, native assembly and modal demand hashes must agree for the shared-node M6 attempt. The script rebuilds the TBI plan with ULS, PHYSICAL_32 supports and SOURCE_DISTRIBUTED mass. The [header builder](../../components/model/lintel_beam_hinge.py) creates a vertical zero-length shear spring at the middle station. The original middle centre node is i. The additional coincident node is j. Its tag is one greater than the largest original node or diaphragm master tag for the first header. Subsequent headers each add one in native plan order.

The reporter verifies all native hinge element IDs using the staged element map and checks both end tags and the hinge tag of header 474 against `Failure_Window_Gauges.json`. The upper and lower arm nodes appear as separate columns. They never replace a missing spring end. The reference `sy_m` is the first positive displacement of the staged research backbone. When the isolated `SharedModal/All_Cyclic_Checks.json` receipt exists, the reporter checks the demand and summary hashes and compares every reconstructed sy with the cyclic summary.

## Read the columns

- `committed_s` marks the start of the rejected attempt. `attempted_s` adds the attempted increment. Multiple algorithms or time subdivisions can start at the same committed state. Use the attempt number to keep them separate.
- `i_UZ_m` and `j_UZ_m` are signed corrections in metres. `correction_j_minus_i_m` equals j minus i, with positive global Z upward. `correction_over_sy` divides that signed increment by the positive model reference displacement. The absolute ratio is separate. A missing end leaves all three derived quantities blank.
- `adjacent_node` has the greatest absolute retained RY among other corners of floor panels sharing the header's upper midpoint. `adjacent_RY_rad` retains the sign. `adjacent_floor_elements` lists the native panels that establish this incidence. Rows can contain only a rotation or an arm correction. The `both_ends` flag identifies full spring pairs.
- The rank columns refer to the [retained solution vector](../../components/nonlinear_time_history/failure_evidence.py). Only the twelve largest absolute nonzero entries are normally available. Entries without a unique equation owner are excluded. A blank provides no evidence that the component was zero.

The reader matches the complete rejection-journal lines to complete gzip members. A trailing incomplete member, including one missing its checksum, waits until the next run. A malformed complete record, changed checksum or mismatched journal entry fails the check. The JSON records file digests, all reconstructed headers, events with no matched entries, processed and pending scan counts, and the CSV digest.

These numbers describe the last retained solver correction during an unsuccessful step. They cannot establish physical spring deformation, yielding, force demand, cyclic damage, convergence cause or the result of a later retry. Matching a rotation and a spring pair in the same rejected vector establishes proximity and timing only.


## Lower jambs

The inventory retains both sets of jamb stations, depth and optional spandrel labels. Pair the shear faces using station indices and native response. Lower-jamb corrections use a separate check in [the retry audit](m6_retry_audit.py.md). The S labels are for cross-checks only.
