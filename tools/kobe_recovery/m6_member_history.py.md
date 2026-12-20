# M6 Direct member histories

[DirectGridRecorder](m6_direct_trial.py) constructs `MemberHistory(ops, attempt, mapping)` after gravity in a new Direct job. Construction samples the retained gravity state at time zero. Call `.record(time_s)` once in the existing accepted-step callback, including each successful subdivision. Time must match `ops.getTime()` and increase strictly. The recorder queries the existing domain without advancing it or altering solution settings. No recorder is installed in an existing process.

## Coverage and identity

The gravity receipt, active link assignment, V118 model, frame map and element connectivity belong to the same attempt. The source model digest must agree with both receipts. To bound memory the reader decodes only the compact V118 nodes and frames before the shell array. It requires that prefix within the first 4 MiB. The ETABS frame object resolves to a single solver tag via the assembled frame map. The export connectivity tag cannot substitute for this tag. The recorder checks the native element class, ordered node IDs and coordinates against the source.

| Storey | Retained SHS steel | Core-to-column dampers | RC columns | Rows per accepted time |
|---|---|---|---|---|
| 13 | 36 belt truss (BT) | 20 in outrigger positions (CO) | 18 | 74 |
| 25 | 36 cap truss (CT) | 20 in cap positions (CT) | 18 | 74 |

The [level layout](m6_level_layout.py.md) establishes the grid and [role classification](../../components/sections/brace_lot_plan.py) identifies the original brace family. The recorder checks both brace releases, the 6 m plan span and 3.8 m rise, the column endpoints of retained steel and the single wall and column endpoint of each replacement. The assignment must also agree with the bay, axis, group, source object and solver tag. A CT host can carry either a retained steel diagonal or a damper. Filter on `kind` to distinguish them.

`Member_Index.json` contains the orientation, model digest, evidence labels and a tag-ordered member list. Each item identifies the story, kind, bay or column grid point, solver tag, nodes, source frame, role and both Cartesian coordinates in metres. For FVDs, `core_end` is i or j. Other members have a null core end. The inspected Direct XY and YX inputs each resolve all 148 rows, with ten dampers facing each way per level. That check covers source identities. The original Direct archives lack this new recorder and cannot provide retrospective samples.

## Same-time actions

`Member_History.csv` stores the six identity fields `story,kind,bay,tag,node_i,node_j` after `time_s`, then the following signed channels.

| Field | Native response | Interpretation |
|---|---|---|
| axial_kN | basicForce, first value | Axial basic force in kN. The positive axial convention is tension. |
| extension_m | basicDeformation, first value | Positive extension in m. The truss uses the corotating chord. The link follows its original local axis. The column uses its own transformation. |
| Fx_j_kN, Fy_j_kN, Fz_j_kN | eleForce, entries 6–8 using zero-based indexing | Global resisting force vector at the upper j node in kN. |

These are total native responses including the preload. Subtract each member's own zero-time value for a change from gravity. FVD basic extension represents the whole link. For piston travel, velocity, work and qualification, retain the [existing device history](m6_device_records.py.md) and its gravity-relative definitions. The native damper evidence remains `UNVERIFIED` for sign qualification and `DEMAND_ONLY`.

For an axial FVD, take the recorded j resisting vector at the perimeter if the core is at i. Negate the vector if the core is at j. The force exerted by the element on that joint has the opposite sign. Compare the column, steel and damper actions at the same time and node. A column basic force and an FVD vertical component need not be equal. These channels exclude slab and wall actions, joint moments, inertia, damping outside the member and constraint forces. They cannot close the complete dynamic joint equilibrium or establish capacity. Keep the [joint checks](m6_joint_checks.py) for the wider force balance.

## Reading and replay

`read_members(folder, end)` returns JSON-ready `orientation`, `end_s`, `time_s`, `model_sha256`, evidence labels and `members`. The five response arrays in each member use the shared time vector. The reader checks progress, assembly, the reconstructed index, committed iteration times and complete finite sets of 148 identities. It stops at the requested accepted sample. Earlier archives without these files have no member history. This reader uses the existing device clock and committed row reader only when called. The solver callback uses the Python standard library.

At each sample the writer makes three native queries per member, holds one block, then appends and closes the file. Invalid samples fail before any rows for that time are written. A process interruption can leave a partial block. Select only complete received times. [Cold replay](m6_cold_replay.py.md) checks the original helper and trial hashes, the complete index and all prefix rows.

Run `python -B -m pytest -q -p no:cacheprovider tests/test_m6_member_history.py tests/test_m6_cold_replay.py tests/test_m6_direct_openings.py`. The small native reversal uses elastic test materials with a CorotTruss, TwoNodeLink and ForceBeamColumn3d to check query shape, sign, displacement and applied force. Synthetic frame assignments exercise identity and truncation checks. These tests do not validate a full tower, cyclic material calibration, support equivalence or code acceptance.
