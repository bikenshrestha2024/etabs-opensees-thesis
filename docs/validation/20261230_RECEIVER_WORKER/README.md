# M5 receiver trials A and B · isolated worker

**Held.** This is an offline implementation and input check for the [38 short windows](../20261230_REVIEW47/README.md). No A or B nonlinear history has been generated. Both independent unloaded TBI receipts, a successful inspection at the native solver boundary and an available protected slot are still required. The original L5R40 batch, the paused P36 and Trial F queues and Claude's T1 are separate.

## What was checked

The preflight matched the [registered assignments](../20261230_REVIEW47/Adapter/README.md) and all 19 motion hashes per arm. Each variant has 32 physical supports, 3,750 frame segments, 112 CHS braces, 100 coupling beams and 3,200 plated wall panels. M5 has no dampers. Two representative jobs also exercised the native load and motion routines without importing OpenSeesPy.

| Job | X, Y components | Seismic weight including fixed nodes (kN) | Status |
| --- | --- | ---: | --- |
| R46A_M5_Kocaeli_YX_ULS_1 | B, A | 327780.52539 | Input check only |
| R46B_M5_Gorkha_XY_ULS_1 | A, B | 327923.71351 | Input check only |

Both retain the same enlarged receiver layout and bar schedules. A uses CHS 406.4 × 20 mm, B uses CHS 508 × 18 mm. Keep the Review 47 wall reinforcement and brace flags visible. No member qualification follows from the preflight. [Claude's T1 study](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_NBC/README.md) has a different beam and wall assignment.

The existing L5R40 M5 Kocaeli XY diagnostic independently reproduced the clock checks at 3,161 accepted states and both edge assignments for all 3,200 panels, including 1,150 panels with a boundary map. This exercises the readback logic on the completed control only. The native assembly appends edge material tags after section installation. The inspection now also derives those tags in the original local shell order before comparing the completed records.

## Reproduce offline

These are source copies for the original Windows study tree. Use a separate process per model from the project root. The worker reads the immutable Study42, Study46 and Study47 files in the sibling outputs directory. The tests use the same directory structure. The default job command performs input checks only.

```powershell
$python = 'D:/condaenvs/etabs_env312/python.exe'
$worker = '../outputs/Study48/Worker'
& $python -u -B -X utf8 "$worker/test_worker48.py"
& $python -u -B -X utf8 "$worker/test_runtime48.py"
& $python -u -B -X utf8 "$worker/worker48.py" R46A_M5_Kocaeli_YX_ULS_1
& $python -u -B -X utf8 "$worker/worker48.py" R46B_M5_Gorkha_XY_ULS_1
```

Five admission tests and six runtime tests exercise the locks' prerequisites, selection of blocked processes, storage and memory limits, pinned job sets, hinge declarations, local wall edges, relocated paths and strict time checks. The measured elastic weight is a seismic load quantity. It is separate from the full dead plus live gravity benchmark.

## Later validation

1. After the independent trials release the resources, follow the [unloaded TBI procedure](../20261230_REVIEW47/Proxy/README.md). Validate the model and configuration, 96 modes, 100 openings and raw receipt for each arm. The committed worker deliberately contains no approved receipt hashes. Pin reviewed digests in a new revision before inspection. Do not substitute the preloaded MRSM forces.
2. An inspection stops before solving. It writes its own identity under Inspection. The run must reproduce that identity including the job, model, reinforcement, hinge commands, selected motion, adapter and scripts. An existing reservation or incomplete directory needs review. The worker has no scheduler and cannot resume an earlier job.
3. The resource check uses Study42's Windows ownership and memory checks, the shared locks, three samples 30 seconds apart, an additional storage allowance and the 18 GiB reserve. An independent trial or another batch blocks admission. No operation here authorizes another solve or a change to the existing queues.
4. During a future isolated run, the native pier sampler populates the cache first. The wall and column recorders reuse that state. The final readback requires the accepted clock, all 375 signed cut peaks, both ends of 450 columns, complete native channels, unchanged 1e-7 tolerance and an energy balance check. Retain the separate column interaction screen and the member reviews. A finished window only proves coverage for that short interval.

The actual proxy-bound configuration, installation callbacks and solver path remain untested until these independent inputs and resource checks are available. No final sizing has been adopted.
