# Full NLTHA run: container evidence and your runbook (2026-12-02)

**Bottom line.** A full Kobe record cannot finish in the analysis container, so the full run has to happen on your Windows machine. One orientation of one record costs about 33.2 h at dt 0.005 s (lower bound, 14.55 s per step measured here), and the bridge to your computer was not connected. What I did instead: ran the real pipeline in the container on a rebuilt model, fixed the workflow problems it exposed, and wrote the exact steps and configs for your machine. Every run here is `TRUNCATED_DIAGNOSTIC` with literature-assumed materials. Nothing here is a result, an ETABS match or a code acceptance.

## What ran in the container

| Run | Walls | Excitation | Steps (dt 0.005 s) | Failed attempts | Transient wall time |
|---|---|---|---|---|---|
| XY_0p05s | elastic | XY | 10 | 0 | 127.9 s |
| X_only_0p02s | elastic | X | 4 | 0 | 52.0 s |
| X_only_0p01s_nonlinear_walls | nonlinear E-SFI-MVLEM-3D | X | 2 | 0 | 29.1 s |

Gravity preload on the rebuilt model: `PASS`, 20 steps, 286447.788933 kN applied, reactions 286447.788933 kN, equilibrium error 5.79135e-12 %, max downward Uz -19.10 mm, about 382 s. Limit: total reaction balance only; the per-joint comparison at the 32 supports was not done and this is not native acceptance.
Native initial modal: T1 = 2.5299 s, Tn90 = 0.1706 s (X) and 0.2492 s (Y), 90 % mass reached in both directions. No ETABS period comparison was done.

## Findings that change how you run it

1. **The saved export was stale.** `Saved_Project_V156` was assembled with the superseded g = 9.80665 (implied g = W/m is 9.80665 at all 11072 nodes to 1e-16), so the project's mass gate refuses it. Its stored config hash also no longer matches the config file. The fix is the project's own rebuild, now available as `python tools/run_nltha_headless.py rebuild SOURCE NEW`. The rebuild is deterministic (two rebuilds were byte-identical).
2. **A rebuild is a different model unless the policies are confirmed.** The current assembler fills in `GROSS_SECTION_LENGTH`, `AUDIT_ONLY` and `SOURCE_ONLY` as defaults. That gives 76 mapped support IDs (32 physical supports plus 44 shear-wall mesh points) where the old saved export had 97, and 502 of 11072 node coordinates differ. Total load is identical (286447.78893335 kN). **Your own exploratory runs used a `VERIFIED_CLEAR_BEAM` rebuild; use that as `model_folder`.** The container rebuild is a stand-in.
3. **Time step.** NBC 105:2025 §9.3.2.4 allows dt up to min(record dt 0.01, T1/100 = 0.0253, Tn90 = 0.1706, 0.01 s) = 0.01 s for this Kobe record, so 0.01 s halves the cost (16.7 h versus 33.2 h per orientation here). A larger step may behave differently in the nonlinear walls, so it needs its own convergence check (`compare_time_step_results`).
4. **The X-only first-step failure did not reproduce, and is not resolved.** With the nonlinear E-SFI-MVLEM-3D walls and X-only excitation, steps at t = 0.005 s and 0.010 s were accepted with zero failed attempts and finite tracked wall output. The model here is not your verified rebuild, the earlier failure's exact export and state are not recorded in the repository, and only two steps were run. The earlier test with elastic walls (four steps) says nothing about it.
5. **[CORRECTED 2026-12-11: `soil_c_nltha_suite.verify_runner_pair` accepts the shipped Kobe X/Y files (SHA-256 a27d71b1... and 19e92567...); the statement below is stale.]** **The shipped Kobe files are not the registered pair.** They fail the approved-register hash gate. Your earlier exploratory configs use the same packaged files, which is fine for exploratory runs; the gated config uses your registered D: files instead.
6. **Thesis intent stays closed.** `THESIS_NLTHA` needs qualified materials, an approved reinforcement CSV, a wall-openings manifest, XY and YX, and independently reviewed modal and SeismoMatch evidence. No amount of compute opens it; those are your data items (see the V&V register S04, S05, S08).

## Run it on your machine

The current [headless run configurations](../../engineering/run_configs/README.md) include a portable exploratory record selection and the optional managed `--output-root` destination.

Use the current `main` checkout. Steps 1 to 4 take minutes; step 5 takes hours.

1. **Preflight your model folder** (both source gates, before any solve):
   `python tools/run_nltha_headless.py preflight "<your VERIFIED_CLEAR_BEAM rebuild folder>"`
   Exit code 0 means the mass gate and the config-hash gate pass. If it fails, the message names the gate; the fix is a rebuild from the saved export (the GUI action, or `python tools/run_nltha_headless.py rebuild SOURCE NEW`, which keeps policies already present in the folder's config).
2. **Edit the config.** Copy the exploratory template, select the model folder and check the X/Y record paths. For the Soil C gated template, supply both registered record paths. For managed output, pass `--output-root` at execution. For a standalone run, fill `output_dir` in the copy.
3. **Measure your speed with a short trial.** Set `duration_s` to 0.05, run step 5, and read `Run_Manifest.json` and the progress lines.
4. **Plan the full run.** `python tools/run_nltha_headless.py plan <config> --seconds-per-step <measured> --gravity-seconds <measured>`. It prints steps and hours and refuses to start jobs over 6 h unless you pass `--allow-long`.
5. **Run.** `python tools/run_nltha_headless.py run <config>` (add `--allow-long` after you have read the plan). It repeats the preflight, writes `Run_Manifest.json` (commit, versions, hashes, plan, status), and keeps the runner's own completion status. Run one process at a time; the model is large.

## How to read the result

`TRUNCATED_DIAGNOSTIC` is a short numerical probe. `COMPLETED_EXPLORATORY_RECORD` means the exploratory runtime reached the record end; it is not validation. `COMPLETED_FULL_RECORD` still needs accepted states, step refinement and the G07 checks. None of them is `CODE_ACCEPTED`. See `docs/00_THESIS_ACCEPTANCE_GATES.md`.

## Cost table (this container, 2 cores, lower bound)

| Case | Steps per orientation | Hours per orientation |
|---|---|---|
| dt 0.005 s | 8188 | 33.2 |
| dt 0.01 s | 4094 | 16.7 |

XY and YX double each figure. Your machine will differ; step 3 measures it.

## Speed and precision measurements

Source: `docs/validation/20261202_NLTHA_SOLVER_BENCHMARK.json` (4 steps, same container model, X-only, nonlinear walls).

| Setting | Seconds per step | Output versus default |
|---|---|---|
| UmfPack, tolerance 1e-6 (default) | 13.45 | reference |
| SparseGeneral | 18.85 | differs by at most 6.8e-9 (roundoff) |
| Mumps | 13.97 | identical |
| UmfPack, tolerance 1e-7 | 14.17 | identical |

- The default solver is already the fastest of the options measured, so it was not changed. Recording costs about 1 percent of step time; the solver is the cost.
- Limit: these steps are in the quiet start of the record (roof displacement about 7e-6 m), so they say nothing about tolerance or solver effects once walls and frames yield. Measure that on your machine with a long enough window.
- `relaxed_steps` in the progress line counts every step accepted above the strict tolerance 1e-7. At the default 1e-6 it equals the step count; it is not a convergence warning. `THESIS_NLTHA` forces 1e-7.
- The real speed levers are the time step (NBC 105:2025 §9.3.2.4 allows 0.01 s for Kobe, which halves the steps) and a faster machine. Thread scaling was not measured here, so more cores are not promised to help.

## Deviations and limits

- tkinter stub (headless)
- model rebuilt from the saved export, with unconfirmed default policies
- records not the registered Soil C pair (the same packaged files your earlier exploratory configs use)
- exploratory intent (not THESIS_NLTHA)
- runs 1 and 2: elastic walls
- literature-assumed materials, nominal frame reinforcement template, unconfined column cores (default)

Source of every number above: `docs/validation/20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json` (generated from the run logs and output files of 2026-12-02).
