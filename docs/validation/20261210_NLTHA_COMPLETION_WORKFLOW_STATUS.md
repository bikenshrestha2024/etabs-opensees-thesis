# NLTHA completion workflow: status and run order (2026-12-10)

Extends [the 12-step register](20261202_NLTHA_VV_REGISTER.md) and [the run runbook](20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md). It does not replace them. Every item below is read from files in this repository or from logs you uploaded; nothing was run in ETABS or OpenSeesPy by Claude.

## 1. The "ETABS_DATA_NOT_LOADED" screen is a missing-evidence state, not a code fault

The comparison window (screenshot 2026-12-10, "ETABS comparison - verified source / cases") shows OpenSees values (MRSM base shear 29,849.6 kN, 29,757.6 kN and so on) with blank ETABS columns. The banner says ETABS read the source `ULTIMATE LOAD - NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS - Copy.EDB`, but none of its 42 load cases has saved finished results.

- Cause: `connect_and_extract` / `discover_native_base_reactions` (`components/validation/etabs_direct_api.py`) refuse to read when no case has status 4 (finished). The refusal is deliberate and fail-closed; values are never zero-filled.
- Fix is on your side: open the same EDB in ETABS, run the reviewed cases (`Dead`, `Live`, the modal case, the ESM and response-spectrum cases and the combinations used in the mapping), save, then press `Auto compare with source ETABS` again. Do not analyse a different copy; the source identity must match.
- Code fix made: the status columns were cut off at 150 px (`ETABS_DATA_NOT_LOADE`, `SOURCE_IDENTIFIED_NOT_`). Widths are now set per column (`_COLUMN_WIDTHS`, test `tests/test_comparison_missing_native_status.py`). Presentation only; no value or status logic changed.
- The foundation case in the window, `PHYSICAL_32`, and the operator `SOURCE_DISTRIBUTED` are the intended ones. The orange note about older 76-restraint JSON stays correct.

## 2. Where each stage stands

| Stage | Evidence in hand | Gate reached | Blocks the next stage |
|---|---|---|---|
| Gravity 1.0D+1.0L | Windows run: 32 supports, total balance PASS, pointwise max 768.0 kN | Solver PASS only | Per-joint ETABS match not reached. Preset `ETABS_ELASTIC_GRAVITY_COMPARISON` reduces the max to 911 kN at best in the recorded ablation; gap not closed. Native evidence for the 44 wall-mesh points still missing. |
| Seismic weight (NBC 105:2025 Table 5-1) | Story ledger 284,691.56 kN; matches ESM W | Software check | None |
| Modal (ULS) | OpenSees Y1 2.4012 s, X 1.7049 s; ETABS 2.427 s and 1.763 s; UX 91.7 %, UY 91.3 % | Periods within 3.3 % | ETABS native modal table must be saved to compare mass participation |
| ESM | X V = 29,849.6 kN; Y V = 26,450.7 kN | Comparison only (H = 95 m, NBC 105 3.2.1) | Soil class and Vs,30 not verified. Aw flag stays False until `ESM_Aw_Review.json` is written by the named reviewer. |
| MRSM | Scaled to ESM shear, drift 0.51 % X, 0.74 % Y against 2.5 % | Software PASS | No ETABS response to compare (this screen) |
| FVD study | R1 Tan 2014 (storey 3) then R2 Malik and Kolay 2023; `check-lot`, `check-order` enforced; damper values literature only. Lot 2 candidate built ([proposal](../../engineering/proposals/fvd_tan2014_lot2_storey3/README.md)) | Tooling, tests, 0.5 s exploratory run with the lot assumed verified | Capacity/stroke unchecked; independent sign-off pending. |
| NLTHA | Container 0.5 s smoke, 5 of 8 events, XY+YX ([results](20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md)); an XY-orientation 0.5 s run with both components active completed (this is NOT the X-only excitation case) | TRUNCATED_DIAGNOSTIC only | Full Kobe XY and YX on Windows; first-step failure not reproduced |

## 3. Run order on your Windows machine

1. ETABS: run and save all cases in the source EDB (section 1), then `Auto compare with source ETABS`.
2. Gravity: rebuild with `--comparison-preset ETABS_ELASTIC_GRAVITY_COMPARISON`, then `python tools\etabs_comparison_ablation.py`. Judge by the maximum nodal residual, not the total.
3. `python -m components.gravity.native_reference_select --project "D:\Thesis Opensees\ETABS 12-10-2026"` (may refuse a working-copy identity; the refusal is informative).
4. (Or use the tab "Exploratory full run (headless)".) `python tools/run_nltha_headless.py preflight <model folder>`, then a 0.05 s trial, then `plan`, then `run` (see the 2026-12-02 runbook, steps 1 to 5).
5. Linear alpha = 1 run to fix Cd, then R1, `fvd_study.py record`, then R2.
6. M0 to M6 comparison with `33_COMPARE_OUTRIGGERS.py` once full-record summaries exist; G00 to G10 review before any acceptance wording.

## 4. What stays open and who must act

- Needs ETABS results saved: sections 1 and step 1.
- Needs a Windows OpenSeesPy run: steps 2, 4, 5, 6.
- Needs a named human: `ESM_Aw_Review.json`, `weight_reviewed`, soil class Vs,30.
- No acceptance is claimed for any item. Solver PASS is not engineering acceptance.

## Update 2026-12-11 (later)
- **Full-run blocker:** the no-damper baseline also stalls at about 2.5 s (Newton), so the 0-10 s FVD failure is not the lot. The unbalanced load sits on the outrigger and cap-truss brace nodes (z 7.6, 11.4, 91.2 m): [localisation](20261211_BASELINE_FAILED_STEP_LOCALISATION.md). A brace-elastic discriminating test is running.
- **Modules agree:** modal, MRSM, ESM and gravity share model hash, support case and mass policy; MRSM scaled shear equals the ESM reference: [matrix](20261211_MODULE_CONSISTENCY_MATRIX.md), [interlink and period explanation](20261211_MODULE_INTERLINK_AND_PERIOD_EXPLANATION.md).
- **FVD:** run-period lot signed for the test run on the user's instruction (not an independent review); [capacity screen](20261211_FVD_BRB_CAPACITY_AND_QUALIFICATION_SCREEN.md) shows Cd needs 20-98 catalogue 750 kN devices per diagonal; temperature and fatigue data missing.
- **Run configs:** NBC Rayleigh + D25@200 wall fallback config ([note](20261211_NBC105_RAYLEIGH_PERIODS_WALL_FALLBACK_FVD_TESTRUN_SIGN.md), 2.5 % damping), reviewed Loma Prieta and Gorkha configs.
- **Studio:** FVD overrides shown and checked in the read-only Studio viewport (`opensees_studio_fvd.py`).
