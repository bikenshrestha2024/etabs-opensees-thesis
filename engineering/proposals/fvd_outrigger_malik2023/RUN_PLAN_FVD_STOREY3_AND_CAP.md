# NLTHA run plan: FVD at storey-3 outrigger and storey-25 cap truss (Malik and Kolay 2023 sizing)

Status: PREPARED, NOT RUN. Nothing here was executed in ETABS or OpenSees; solver PASS would not be engineering acceptance.
Flags below were read from `components/nonlinear_time_history/direct_existing_model.py` and `docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md` on 2026-12-10 (earlier "unverified" notes are superseded).

## Study order (enforced by `components/sections/fvd_study.py`; study file `engineering/proposals/fvd_optimization_study/FVD_STUDY_STOREY3_FIRST.json`)
This is an optimization study, so it starts at the storey-3 outrigger as the baseline.
1. **R1_TAN_STOREY3** (primary): FVD lot 2, Tan 2014 sizing, 20 CO diagonals at storey 3; cap truss elastic. Run this first, separately.
2. `fvd_study.py record --study S.json --ledger L.json --run R1_TAN_STOREY3 --response-zip <R1 package>` after R1 completes. This stores the package SHA256.
3. **R2_MALIK_STOREY3_AND_CAP** (sensitivity): this proposal, 16 diagonals, storey 3 + cap truss, alpha 0.5. `fvd_study.py check-order --run R2_MALIK_STOREY3_AND_CAP --ledger L.json` refuses to pass until R1 is recorded and its package is unchanged.
4. In each run's own COPY of the run folder: `fvd_study.py check-lot --study S.json --run <id> --run-overrides <folder>/OpenSees_Element_Overrides_V125.json` (one lot per run, expected device count 20 and 16).
5. Compare: export each run's single-lot table with `lot_comparison.py --lot fvd <RESULTS> --table <name> --output <new file>`, then `fvd_study.py diff --a R1.csv --b R2.csv --key <key columns> --out ratios.json` (ratio B/A, a comparison of numbers, not a verdict).
6. Later (placement scan): storeys 15-22 lie inside Malik's eta 0.6-0.9 (`fvd_study.eta_levels`). Add one run per level only after R1 and R2 are recorded; each requires R2.
Confounders (also in the study file): R1 and R2 differ in sizing method, alpha (1.0 vs 0.5), directions (X+Y vs X plane) and the cap truss. Regenerate the Malik proposal with `--levels 3` or `--levels 25` to isolate one factor.

## Scope of the Malik variant (R2)
16 FVD diagonals: 8 at storey 3 (ETABS 1368,1369,1374-1377,1382,1383) and 8 at the storey-25 cap (1308,1309,1314-1317,1322,1323). All other braces stay braces.
Parameters: alpha 0.5, chi1 0.2, Kd = 10 Kc, K per diagonal 6.22e7 (storey 3) / 7.46e6 kN/m (cap). Cd per diagonal: TBD from a linear run.

## Checked here (software only)
* `brace_lot_plan.readiness` reports no missing device keys for the proposal.
* `mapping_audit.validate_device` refuses it as shipped (weight_reviewed false) and ACCEPTS it under OPENSEES_REQUIRE_SINGLE_SOURCE=1 once Cd and weight_reviewed=true are set: status SINGLE_DECLARED_SETUP, one L017 group.

## Tooling added: `components/sections/fvd_run_setup.py` (tests: `tests/test_fvd_run_setup.py`)
* `velocity --history-csv H.csv --cos-phi 0.535` -> omega*u0 from one column of diagonal axial velocities (m/s) of the linear alpha=1 run.
* `check-lot --proposal P.json --run-overrides RUN/OpenSees_Element_Overrides_V125.json` -> refuses if the run already holds another device lot (e.g. the Tan 2014 CO lot).
* `check-roles --proposal P.json --candidates-csv $roleCandidates` -> confirms the 16 frames are CO in the repo's own candidate CSV.
* `finalize --proposal P.json --cd <Cd> --reviewer "<name>" --review-note "<text>" --reviewed-on <date> --out NEW.json` -> records YOUR sign-off, fills Cd, runs the activation gate under strict single-source; writes a new file only. Never run it before you have reviewed the sizing report.

## Steps on your machine (PowerShell; repo root; `$exportRoot`, `$sourceVariant`, `$envPrefix` as in docs/programs/38)
1. Pull branch `claude/dreamy-cerf-urbr4i` (or main once merged). Needs openseespy in the conda env.
2. Linear alpha = 1 pass to get the damper velocity amplitude omega*u0 (paper Eq. 5). Use an alpha = 1 copy of the proposal with a trial Cd, take the peak relative axial velocity of the diagonals, convert to the vertical-equivalent velocity (divide by cos phi = 0.535). Iterate once if it differs much from the trial.
3. Re-size: `python components/sections/fvd_outrigger_integration.py --repo-root . --export-folder "$exportRoot" --out-dir <NEW folder> --damper-velocity-m-s <v>`
4. Review the sizing report and the new proposal, then run `fvd_run_setup.py finalize` yourself with your name and note (this is the sign-off; Claude does not run it).
5. In a COPY of the run folder: `check-lot`, then copy the finalized file over `OpenSees_Element_Overrides_V125.json`. For roles use the repo's own `$roleCandidates` CSV (20 CO, 36 BT, 56 CT) and run `check-roles`. `OpenSees_Brace_Role_Review_PROPOSED.csv` is a human review sheet only: its columns do NOT match `--brace-role-candidates` (needs source_etabs_object, section, node_i, node_j, source_category, proposed_role, status = TOPOLOGY_CANDIDATE_REVIEW_REQUIRED, assembled_model_sha256, connectivity_sha256 for every brace, roles CO/BT/CT only) nor `--study-role-review` (JSON).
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
* `brace_lot_plan` already has its own FVD lot (20 CO diagonals, Tan 2014 sizing). This proposal is a separate Malik-sized variant on 16 of them; never mix both in one run (`check-lot` enforces it). Run them as two separate runs and compare.
* alpha range 0.4-0.6 is not in `verified_source_values` yet; storeys 3 and 25 are outside the paper's eta 0.6-0.9; rigid-outrigger assumption; rho_c reading unverified.

## Damper values: literature only (user decision 2026-12-10)
The ETABS model's own damper definitions (`FVD`: KE 0 / NL 533000 kN/m, C 2800, exponent 0.3; `FVD1 Single Vane 1.8 * 2.1`: 23500 kN/m, 800, 0.5) are NOT a source for these runs. Run R1 uses the Tan 2014 lot (L116, `brace_lot_plan`), R2 the Malik and Kolay 2023 variant; Cd, K and alpha come from the cited papers and the damper-velocity step, never from the ETABS table. The ETABS values may be cited only as a model-description note.
