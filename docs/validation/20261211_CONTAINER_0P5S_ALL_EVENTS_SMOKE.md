# Container 0.5 s smoke runs, all registered events, both directions (2026-12-11)

**Label: EXPLORATORY. Not engineering acceptance. Not native-ETABS equivalence.**

Setup: MESH_04 model (`RUN_20261210_220259_269ca7b3`), **baseline without dampers**,
nonlinear E-SFI-MVLEM-3D walls, PEER 2015/12 literature values (headless exploratory route),
`PHYSICAL_32` support case, orientations XY and YX, `duration_s` 0.5,
`dt_s` 0.01 (0.005 for Kocaeli and Chi-Chi). Container: 4 cores, 2 runs in parallel.
Native equivalence of the 44 wall-mesh points: NOT_VERIFIED.

| Event | XY | YX | Wall time per direction | Result |
|---|---|---|---|---|
| Kobe | 51 states | 51 states | ~540 s | EXIT 0 |
| Northridge | 51 | 51 | ~690 s | EXIT 0 |
| Hector Mine | 51 | 51 | ~525 s | EXIT 0 |
| Kocaeli | 101 | 101 | ~1050 s | EXIT 0 |
| Chi-Chi | 101 | 101 | ~1050 s | EXIT 0 |
| Landers | - | - | - | NOT FINISHED: process lost when the container restarted (log stops at the modal step) |
| Gorkha | - | - | - | NOT FINISHED: process lost (gravity ~75%). Also needs explicit processing review |
| Loma Prieta | - | - | - | NOT RUNNABLE: `Paired records have different sample counts or time increments` |

Every finished case: `completion_gate.status = TRUNCATED_DIAGNOSTIC` (0.5 s of the full record),
`failed attempts` 0, no step subdivision (attempts = accepted steps), `accepted_channels_finite` true,
`full_record_completed` false, `model_verification_complete` false,
`device_qualification_verified` false, `experimental_materials_validated` false.

## What this does and does not show
- Shows: the nonlinear-wall model builds, passes gravity, the modal step and 0.5 s of transient
  analysis in both directions for 5 of 8 events, with no convergence rejections.
- Does not show: any full-record response, any FVD behaviour (no dampers were in these runs),
  design acceptance, or agreement with ETABS.
- The earlier X-only first-step wall failure was **not retested**. The first attempt died on a missing `threadpoolctl`; the rerun used `orientations [XY]` with `diagnostic_excitation XY`, which applies BOTH components, so it is not an X-only excitation test (corrected 2026-12-11). A true test needs `diagnostic_excitation X`.

## Still open
- FVD 0.5 s run: needs the user to sign `engineering/proposals/fvd_tan2014_lot2_storey3/` with their own name.
- Wall boundary reinforcement: needs the real wall schedule.
- FVD/BRB fatigue and experimental qualification: needs measured data.
- Landers and Gorkha: rerun (fresh output dirs, at most 2 concurrent runs, ~5 GB each at the modal step).
- Production gate (`approved_for_nltha`, `project_material_calibration`) is unchanged and unmet.
