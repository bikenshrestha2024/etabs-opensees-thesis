# NLTHA run plan: FVD at storey-3 outrigger and storey-25 cap truss (Malik and Kolay 2023 sizing)

Status: PREPARED, NOT RUN. Nothing here was executed in ETABS or OpenSees; solver PASS would not be engineering acceptance.
Flags below were read from `components/nonlinear_time_history/direct_existing_model.py` and `docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md` on 2026-12-10 (earlier "unverified" notes are superseded).

## Scope of this first step
16 FVD diagonals: 8 at storey 3 (ETABS 1368,1369,1374-1377,1382,1383) and 8 at the storey-25 cap (1308,1309,1314-1317,1322,1323). All other braces stay braces.
Parameters: alpha 0.5, chi1 0.2, Kd = 10 Kc, K per diagonal 6.22e7 (storey 3) / 7.46e6 kN/m (cap). Cd per diagonal: TBD from a linear run.

## Checked here (software only)
* `brace_lot_plan.readiness` reports no missing device keys for the proposal.
* `mapping_audit.validate_device` refuses it as shipped (weight_reviewed false) and ACCEPTS it under OPENSEES_REQUIRE_SINGLE_SOURCE=1 once Cd and weight_reviewed=true are set: status SINGLE_DECLARED_SETUP, one L017 group.

## Steps on your machine (PowerShell; repo root; `$exportRoot`, `$sourceVariant`, `$envPrefix` as in docs/programs/38)
1. Pull branch `claude/dreamy-cerf-urbr4i` (or main once merged). Needs openseespy in the conda env.
2. Linear alpha = 1 pass to get the damper velocity amplitude omega*u0 (paper Eq. 5). Use an alpha = 1 copy of the proposal with a trial Cd, take the peak relative axial velocity of the diagonals, convert to the vertical-equivalent velocity (divide by cos phi = 0.535). Iterate once if it differs much from the trial.
3. Re-size: `python components/sections/fvd_outrigger_integration.py --repo-root . --export-folder "$exportRoot" --out-dir <NEW folder> --damper-velocity-m-s <v>`
4. Review the new `OpenSees_Element_Overrides_V125_PROPOSED_FVD.json`; only you set `"weight_reviewed": true` (do not script it) and cite the review.
5. Copy it over `OpenSees_Element_Overrides_V125.json` in a COPY of the run folder (never the original). Use `OpenSees_Brace_Role_Review_PROPOSED.csv` as `--brace-role-candidates` only after checking its columns against the transferred-model candidate CSV; it is a proposal.
6. Preflight, no solver: add `--check-only --require-single-source` to the Stage 38 command below.
7. 1 s trial: `--trial-duration-s 1`.
8. Full Kobe ULS:
```powershell
conda run --no-capture-output -p $envPrefix python tools/run_existing_nltha.py `
  --model-folder "$exportRoot" --output-dir "$exportRoot" `
  --x-path 'Input_Records_V141/RSN1120_KOBE_TAK000/X.txt' `
  --y-path 'Input_Records_V141/RSN1120_KOBE_TAK000/Y.txt' `
  --event Kobe --variant-id "$sourceVariant" --limit-state ULS --dt-s 0.005 `
  --require-single-source --component-history all `
  --response-lot fvd --response-package auto --include-wall-base-cut
```
Use only the registered SHA256-matched A/B pair. Report solver convergence, ETABS equivalence and code acceptance separately.

## Open items
* The lot map `brace_lot_plan` already has its own FVD lot (20 CO diagonals, Tan 2014 sizing). This proposal is a second, Malik-sized variant; do not mix sources inside one run (one source per component).
* alpha range 0.4-0.6 is not in `verified_source_values` yet; storeys 3 and 25 are outside the paper's eta 0.6-0.9; rigid-outrigger assumption; rho_c reading unverified.
