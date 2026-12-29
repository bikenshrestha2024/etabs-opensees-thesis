# Preview50 nonlinear test queue

| Tool | Purpose |
|---|---|
| [stage.py](stage.py) | Build one immutable manifest, verify it against local sources and check each held job without starting a solver. |
| [bind_trial.py](bind_trial.py) | Bind the two XY windows per layout to seven new model and configuration hashes. |
| [joint_review.py](joint_review.py) | Check the seven frame schedules against frozen build identities and list unresolved joint evidence in the preflight. |
| [elastic_trial.py](elastic_trial.py) | Check the next independent elastic job and optionally run at most one eligible layout. |

Use the project Python 3.12 environment at the repository root. The only generated file is `../outputs/Study32/Queue/HeldManifest.json`. Build refuses an existing file. Verify rereads the native evidence. Check does the same and reports current blockers. Exit code 2 means held for a valid job. The manifest records argument lists for checks only. There is no dispatch command, timer or live queue integration.

```powershell
python -B tools/preview50_queue/stage.py build
python -B tools/preview50_queue/stage.py verify
python -B tools/preview50_queue/stage.py check --job M5_Gorkha_XY_ULS_1
python -B tools/preview50_queue/stage.py check
python -B -m pytest -q tests/test_preview50_queue.py
```

## Paired evidence

The first test targets the P36 storey 2 Gorkha XY exceedance at pier `Y12_Z4-8_X6-12` in M5. The 14 distinct Preview50 tests cover M0–M6 for Gorkha and Loma Prieta, XY, ULS, part 1. P36 runs are comparison records only. The original six Loma Prieta XY records for M0–M5 lack five plate channels. Compare only supported channels.

The manifest pins the seven Preview50 build receipts, model and configuration hashes, leg geometry, FVD nominations and original input hashes. Local checks use `Study22/P36/Windows.csv`, the completed runs, the published [intervals](../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json) and the original A/B files. ZIP hashes come from the existing archive inventory. The validator does not fetch releases. Jobs retain the P36 nonlinear settings including 40 damping modes, 2.5% damping, EA factor 0.00001, 0.0025 s steps and tolerance 1e-7. The 96-mode elastic checks are independent.

## Before implementing dispatch

1. The [runner](../../components/nonlinear_time_history/damped_outrigger.py) restricts exact common cages, scheduled wall boundaries and quick FVD nominations to Depth650_4000. Both Preview50 copies contain this runner. Build a separate validated path using Preview50 forces and Fe550 detailing for each hash. Check all 225 piers with net concrete and the assigned 55/55/50/45/40 mm plates, then 36 mm. Verify CHS buckling, inverted V transfer and the nominated replacement devices. Do not relabel a P36 design or use the generic reinforcement fallback.
2. Bind motion links to each new export. Verify its coupling hinge demands, wall boundaries, seismic gravity, P–Δ and 32 supports. Check the seven elastic receipts plus independent frame and connection evidence. Preserve the original M0 retry.
3. At all 375 cuts record the six whole-section and six plate channels concurrently on every accepted step. Check signed concrete, plate and connection transfer separately. The old 0.02 s member samples cannot establish all-step interaction.
4. Before any later launch use an isolated results root, an exclusive attempt reservation and a single dispatcher. Recheck live workers, available RAM, Windows commit and free disk immediately before a launch. The local comparison in `../outputs/Study21/global_pair.py` used three samples 30 seconds apart with 4.25 GiB of RAM and 18 GiB of disk free. The current one-sample check only identifies shortages. Preserve the existing queue, locks, completed and interrupted attempts. Repeat native validation for any changed runtime.

## Review 33

Use `python -B tools/preview50_queue/bind_trial.py build` once after rebuilding all seven cases. Use `verify` for immutable readback or `check` to list nonlinear holds. Each new job preserves both the P36 source record and its Preview50 parent. Neither manifest launches nonlinear tests. Signed sampling, motion links, coupling demands and nonlinear assignments remain open.

`python -B tools/preview50_queue/elastic_trial.py` checks the first pending elastic layout, starting with M5. Exit 2 means held. Use `--one` only for a clear check. An active or pending P36 worker queue, a Preview50 controller, an existing attempt or low resources prevents launch. The runner reserves the isolated folder and validates the exact bound manifest, model, configuration and elastic receipt. It uses one worker and 96 modes. It issues no controls to another study. After any failure inspect the log before considering a fresh case.

## Review 34
The offline Trial F preflight validates the A/B source records and cached samples. It verifies the model, configuration, site, support, mass, geometry and shear envelopes of the ULS coupling receipt. A folder or link alone cannot satisfy these checks. Missing or invalid data leaves the job held. This command never solves for a missing receipt.

The [joint review](joint_review.py) in `bind_trial.py check` verifies the compressed frame schedule against Review 33, its Preview50 parent and its Trial F target. Across the 118 revised beam ends, 176 pairs project to overlaps at 48 nodes. Another check identifies 26 ends without a column below at 18 nodes. Twelve nodes appear in both sets, leaving **54 distinct joints on hold**. These projections assume straight bars under centre and top alignment. Anchorage, bar paths and force transfer still require verification. A missing or changed file keeps the job on hold.

## Review 36 • Motion provenance

`python -B -m tools.preview50_queue.motion_audit` verifies the 14 P36 records against the paired XY inputs and the accepted clocks, including cutbacks. Use `--write` only for a fresh receipt directory. The factor 1.0 acts on the already matched input. It cannot establish the original matching factors or the Trial F spectral scale. This is a readback tool. The active queue and held job identities are unchanged.
