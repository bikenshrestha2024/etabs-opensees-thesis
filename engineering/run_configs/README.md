# Run configs
`RunConfig_CLEARBEAM_relaxed.json`: exploratory XY+YX Kobe run on the VERIFIED_CLEAR_BEAM rebuild, dt 0.005 s, ULS, `convergence_tolerance` 1e-6 (default at every attempt, counted in diagnostics); set `convergence_tolerance` to 1e-7 for strict execution.
Paths are the author's Windows paths (D:\Thesis Opensees..., C:\Users\User\Downloads...); edit `model_folder`, `x_path`, `y_path`, `output_dir` for another machine.
Exploratory run only: not engineering acceptance; no approval flags are set.

## Full-record configs added 2026-12-02
`RunConfig_KOBE_FULL_EXPLORATORY_NLWALLS_20261202.json`: your exploratory settings (nonlinear walls, PEER 2015/12 single-source basis, SteelMPF PEER appendix, 2.5 % inherent damping) for a FULL Kobe record (`duration_s` absent) with both orientations, dt 0.005 s. `model_folder` and `output_dir` are `EDIT_ME_...` on purpose so a run cannot start by accident. Use your own `VERIFIED_CLEAR_BEAM` rebuild as `model_folder`, not a container stand-in.
`RunConfig_KOBE_FULL_SOILC_GATED_UNTESTED_20261202.json`: the same with the Soil C gate flags and your registered matched-file paths. It could NOT be exercised in the container because the registered files are not there; the first gate message on your machine says what is missing.
Both are exploratory: the runner's `THESIS_NLTHA` intent stays fail-closed until qualified materials, an approved reinforcement CSV, a wall-openings manifest and reviewed modal and SeismoMatch evidence exist. Check the cost first: `python tools/run_nltha_headless.py plan <config> --seconds-per-step <your measured s/step> --gravity-seconds <your measured s>`.

## Output and run identity

For `python tools/run_nltha_headless.py run <config>`, set `output_dir` to
a new or empty directory separate from `model_folder`. Use a fresh folder
for each attempt, including short trials and retries. Keep a redirected
console log beside the selected folder so the runner can reserve it.

The wrapper writes `Run_Manifest.json` atomically after the runner returns
or raises. Its config hash comes from the bytes parsed before launch, and
its model-data hash comes from the bytes checked at preflight and passed to
the runner's staging gate. Solver completion statuses retain their existing
scope. [Headless runner guide](../../docs/source/tools/run_nltha_headless.py.md)
