# Cold rerun of an interrupted optimized M6 Direct orientation

[`m6_cold_replay.py`](m6_cold_replay.py) creates a new full solver run from gravity and zero
earthquake time. It must repeat all work up to the comparison point. The original Direct
outputs remain read-only. Time stamps, solver statistics and the energy and gauge summaries
in `Kobe_Checkpoints.json` cannot reconstruct material, damper, integration or recorder state.
The reference workers held in memory do not survive a true reboot.

## Before launch

Use the same pinned Windows interpreter, native dependencies and single-thread environment
as the existing Direct jobs. Run from the private `One_Metre` directory. Place this script
beside the unchanged `m6_direct_trial.py`, `m6_committed_summary.py` and `m6_step_compare.py`
in `StepDriverConcurrent`. If the original trial captured all 100 hinges, stage its matching
[`m6_opening_history.py`](m6_opening_history.py.md) in that same directory. Preserve the
exact Direct script associated with each archive. Keep the original Direct tree, both receipts, original solver
dependencies, selected device sizing, approved demand, project inputs and SharedPair evidence.
The GUI sets `KOBE_REVIEW_WORKER=1` and the absolute `KOBE_WORKER_REPO` to the pinned
`m6-clock-reference` checkout. The default checkout has different runtime hashes.

```powershell
python -B -u StepDriverConcurrent/m6_cold_replay.py XY --check
python -B -u StepDriverConcurrent/m6_cold_replay.py XY
```

Substitute YX for the other orientation. Run one at a time. The optional check reads the
evidence and checks resource and inactivity requirements without creating an attempt or
loading the solver. It does not check every native dependency. Actual launch repeats the
checks and invokes the original Direct runtime validation. Any nonzero exit warrants review.

- The launcher checks current worker and controller commands, outstanding Windows write
  handles for both Direct clocks and logs, and the last original activity. A same-boot or
  Fast Startup launch requires at least 120 quiet seconds. A reused PID alone proves nothing.
  An OS byte lock excludes another cold run and releases on process exit.
- The launch requires 10 GiB available RAM, 10.5 GiB free commit and 24 GiB free disk.
- Only an interrupted optimized Direct orientation with a DYNAMIC receipt and a complete
  positive 10 ms interval qualifies. Completed results, explicit solver failures and other
  integration policies do not qualify. No command stops, resumes or reprioritizes a worker.

## What a prefix match establishes

The [committed summary](m6_committed_summary.py) checks synchronized records, including
accepted subdivisions, through the last complete 10 ms source time covered by the receipt.
The launcher fingerprints all rows from the beginning through that time in nine common CSV files.
They cover committed iterations, ground acceleration, building history, all 40 devices,
wall and equilibrium gauges, energy, 32 support reactions, 25 storeys and joint actions.
A partial tail beyond the comparison time is ignored. Missing data at that time can prevent
launch. The buffered compressed panel file is excluded.

Trials that recorded all hinges have a tenth file, `Opening_Shears.csv`. The source receipts
must agree on `opening_history_file` and `opening_recorder_sha256`. The launcher checks the
helper against that digest and verifies the recorded columns and 100 distinct springs at
gravity and every accepted time, including subdivisions. The spring order and end nodes
must stay unchanged. The replay uses the same Direct recorder and compares all ten
prefixes byte for byte, including slip, shear, signed work, reversal flags and tangent.
An incomplete hinge batch within the selected interval blocks replay.

When a trial declares [member histories](m6_member_history.py.md), stage its matching
`m6_member_history.py` beside the pinned Direct script. The source must retain
`Member_Index.json`, `Member_History.csv`, the V118 model and frame map, element
connectivity and device assignment. The member module loads only for archives that
declare this recorder. Undeclared member artifacts or partial metadata block replay.
The launcher checks the recorder and trial digests, reconstructs the 148 member
identities, then validates a finite block at gravity and every accepted subdivision
through the comparison time. It fingerprints the complete index and the CSV prefix
separately. The rerun rechecks the pinned metadata before the driver, then requires
both byte comparisons at the same gate as the other histories. An original archive
with neither the files nor the member declaration retains its previous checks.

Earlier archives without either recorder field or a hinge history retain the original grid
recorder and nine-file comparison. A missing helper, a partial declaration or an unidentified
hinge history cannot silently downgrade a recorded trial to that older path. This comparison
cannot recover material states from rejected iterations.

The fresh process repeats gravity, damping, the entire source history and the original
[Direct policy](m6_direct_trial.py.md), including rejected attempts and rollback checks.
The progress callback compares the accepted count and exact CSV bytes at the frozen clock
before returning control to the integration loop. A mismatch stops the new attempt. A change
in floating-point behavior, ordering or formatting can also cause a mismatch. A match
establishes reproducibility of the recorded responses over that prefix only. It cannot verify
every hidden material state. The same process then continues to the ordinary 40.94 s gates.
Full solver completion remains research evidence with separate engineering review.

## GUI and attempt records

Call `latest_attempt("XY", here)` with the absolute `One_Metre` path, or omit `here` from
that directory. It returns `None` before the first reservation. Otherwise `path` names the
absolute result folder and `status`, `prefix_s`, `accepted_s`, `verified` and `failure`
describe the latest attempt. `verified` refers only to the prefix. A recorded running
process must still match its creation time, command and working directory. An early refusal
before reservation is reported on stderr.

The new result directory is `M6_Edge_Kobe/Load_Path/Step_Trials/ColdReplay/XY_000001/XY`
or its YX counterpart. Each reservation increments the sequence and records `Cold.json`
beside the result folder. A further interruption requires another fresh run from zero.
Do not append results to either the old or new attempt.

Run `python -m pytest -q tests/test_m6_cold_replay.py` from the repository root. Tests use
temporary records and an in-process fake driver. No physical rerun is included.
