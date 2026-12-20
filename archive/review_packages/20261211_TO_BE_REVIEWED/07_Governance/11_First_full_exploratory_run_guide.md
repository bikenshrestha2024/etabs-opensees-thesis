# First full NLTHA run with literature values (exploratory route), 2026-12-10

## Why the GUI refused
The "NLTHA blocked" window (screenshot 2026-12-10, 11:13) lists two prerequisites of the **production** gate:
1. `approved_for_nltha` is not True. Approval is a human decision recorded in the readiness manifest. No agent sets it.
2. `project_material_calibration`: the material basis is `USER_DECLARED` (`components/model/readiness.py`, `trial_only_material_basis`). Literature values are, by design, a declared trial transfer, not project calibration.

Using literature values directly is allowed, but it makes the run **exploratory**. It cannot also pass the production gate, and the code was not loosened for it (`engineering/rules/LITERATURE_VALUES_AND_NLTHA.md` section 2).

## Checklist warning (readiness window, same time)
All 16 checks are ticked, with Reviewer = `a` and reference = `a`. Those are placeholders, not source-specific evidence by a named reviewer, which the window itself requires. Do not press "I approve this model for NLTHA" with them. Clear them, or fill real references and your own name, only for checks you actually reviewed.

## Exploratory full-record run (headless, Windows)
Template: `engineering/run_configs/RunConfig_KOBE_FULL_EXPLORATORY_NLWALLS_20261202.json` (PEER 2015/12 single-source literature values, nonlinear walls, XY and YX, Kobe, dt 0.005 s).

1. Copy the template. Set `model_folder` to the verified rebuild and `output_dir` to a new empty folder. For a first full run use `"dt_s": 0.01` (NBC 105:2025 9.3.2.4 allows 0.01 s here; about 16.7 h per orientation against 33 h at 0.005 s, container-measured, your machine will differ).
2. `python tools/run_nltha_headless.py preflight "<model folder>"` (mass gate and config hash).
3. Short trial: copy with `"duration_s": 0.05`, run, read `Run_Manifest.json` for seconds per step.
4. `python tools/run_nltha_headless.py plan "<config>" --seconds-per-step <measured> --gravity-seconds <measured>`
5. `python tools/run_nltha_headless.py run "<config>" --output-root "<export root>" --seconds-per-step <measured> --allow-long`

Open items this run does not close: X-only first-step wall failure (not retested with `diagnostic_excitation X`; unresolved), no real wall boundary reinforcement mapping, FVD/BRB recorder qualification, SeismoMatch scale-log evidence and a named reviewer (see correction below).

## How to word the result
"Exploratory NLTHA, PEER 2015/12 literature values, solver status X, engineering acceptance NOT_VERIFIED." Do not describe it as the thesis NLTHA until G00 to G10 are met.

## Correction 2026-12-10: registered Kobe pair
An earlier note (2026-12-02 runbook, finding 5) said the shipped Kobe files fail the approved-register hash gate. Checked today with `soil_c_nltha_suite.verify_runner_pair`: `Input_Records_V141/RSN1120_KOBE_TAK000/X.txt` (SHA-256 `a27d71b1...3a48d`) and `Y.txt` (`19e92567...89d2`) match the Kobe A and B register entries; the call returns event Kobe, Soil C, dt 0.01 s, 40.94 s. What stays open for the gated (production) template: `seismomatch_source_scaling_logs_verified` is False and no named reviewer is recorded. The hash gate itself is not the blocker.

## Run tab
The nonlinear time-history window has a tab "Exploratory full run (headless)" (`components/nonlinear_time_history/headless_run_tab.py`) with the four steps as buttons. It could not be opened in the container (no tkinter); the command builder and config checks are unit-tested.
