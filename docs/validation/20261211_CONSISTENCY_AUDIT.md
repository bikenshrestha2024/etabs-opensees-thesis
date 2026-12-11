# Consistency audit of the NLTHA setup (2026-12-11)

Inconsistencies that stop a proper full run or make results hard to compare. Each has a status. Nothing here changes a value.

| # | Inconsistency | Evidence | Effect | Status |
|---|---|---|---|---|
| 1 | The "X-only re-test" was not X-only. | The rerun used `orientations [XY]` with `diagnostic_excitation XY`, which applies both components (`building_exploratory.diagnostic_record_inputs`). | The reported X-only first-step wall failure was never retested. | **Corrected in all notes**; a run with `diagnostic_excitation X` is still needed. |
| 2 | Three first-mode periods in use. | Linear OpenSees ULS 2.4012 s (sizes the FVD Cd); ETABS 2.427 s; nonlinear initial modal of the run model 2.0055 s baseline, 2.0388 s with the FVD lot; 2.5299 s in the 2026-12-02 runbook (older stale-g export). | Cd/K were sized for 2.4012 s; the nonlinear model is about 15 % stiffer. The predicted zeta_max (0.076 X, 0.088 Y) does not apply to the nonlinear model. | **Checked against literature** ([note](20261211_PERIOD_AND_BRACE_STEEL_LITERATURE_CHECK.md)): Cd does not depend on the period (identical at 2.4012, 2.0388, 2.0055 s) and is robust (-9 % to +18 %) to the stiffness basis; K +3.8 %. The damping benefit is overstated 2.5 to 3 times (zeta_max 2.2 to 3.7 %, not 7.6 to 8.8 %). Report the lower range. |
| 3 | Three seismic/gravity totals. | 284,691.56 kN (Table 5-1 ledger, equals source mass x g); 286,419.76 kN (MESH_04 incl. fixed-node weight, +1,728 kN, +0.6 %); 286,447.79 kN (older rebuilt model, 2026-12-02). | Explained by fixed-node weight and a different model. Not a defect, but the totals must not be compared as one number. | Documented here. |
| 4 | Runbook claim that the shipped Kobe files fail the registered-pair gate. | `verify_runner_pair` accepts them. | Misleads the run plan. | **Corrected** with a note in the runbook. |
| 5 | Rayleigh coefficients differ between baseline and FVD runs. | alphaM 0.1464 / betaK 0.001041 (baseline) against 0.1442 / 0.001042 (FVD). | The two cases are not damped identically; compare with care. The 112 brace elements, including the 20 FVD tags 103809 to 103862, are excluded from Rayleigh, so there is no double counting. | Documented. |
| 6 | Brace steel: `fy 345 MPa`, `b 0.01` is a USER_OVERRIDE. | `SOURCE PURITY` line of the run log. | Breaks "one source per component" for braces. | Partly checked ([note](20261211_PERIOD_AND_BRACE_STEEL_LITERATURE_CHECK.md)): 345 MPa is the ASTM A500 Grade C rectangular nominal minimum, but not an IS 4923 grade (310 or 355); b 0.01 has no source. Confirm the project grade. |
| 7 | FVD lot "assumed verified" in the run, unsigned in the repo. | Scratch copy of the lot; repo file `weight_reviewed` false. | Results are exploratory and not reviewable as signed. | Open: your sign-off. |
| 8 | Seismic preload (live 0.3) in the run against full gravity (1.0D + 1.0L). | Run log `GRAVITY PROFILE SEISMIC_SOURCE`. | By design: Table 5-1 seismic weight is a different case from full gravity. | Consistent with the contract. |
| 9 | 0-10 s FVD runs failed at about 2.5 s. | [failure note](20261211_FVD_LOT2_10S_KOBE_FAILURE.md). | No strong-motion damper result. | Open: no-damper baseline to 3 s is running. |
| 10 | Production gate unmet. | `approved_for_nltha` not True; `project_material_calibration` trial-only. | GUI run stays blocked; headless runs are exploratory. | Open: human decision. |

Next: [hub](../00_NLTHA_WORKFLOW_HUB.md).
