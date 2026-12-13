# NBC 105:2025 Rayleigh set-up, one period register, wall fallback, FVD test-run sign-off (2026-12-11)

All of this is exploratory. Nothing here is design acceptance or calibration.

## 1. Rayleigh damping as NBC 105:2025 asks (corrected)
The NBC 105:2025 PDF you supplied was read directly in an earlier session; its clauses are recorded in [`docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md`](../../docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md). That map says: **8.1.1.5** for the elastic case linear viscous damping is not above 5 %; **9.3.1.5** hysteretic energy dissipation of the elements is part of the damping treatment; **9.3.2.4** time step no larger than the record step and the smallest of T1/100, Tn and 0.01 s. I could not open the PDF in this container, so the clause text below is the earlier session's reading.

**Correction.** My first version of the config used 5 % inherent damping and called it the NBC reading. That was wrong: 5 % is the *cap for the elastic case*, and in a nonlinear analysis the elements already dissipate hysteretically (9.3.1.5), so a full 5 % Rayleigh adds to that. The config now uses **2.5 %** (PEER TBI / LATBSDC practice, inside the 5 % cap), the repo default, without the five-percent opt-in.

| Point | Previous run | NBC-aligned config |
|---|---|---|
| Reference modes | mode 1 and mode 20 chosen silently, status "EXPLORATORY_UNREVIEWED_FIRST_LAST_MODE_DAMPING" | explicit `damping_reference_modes [1, 20]`: T = 2.0055 s and 0.1400 s; mode 20 sits inside the Tn90 range (X 0.1683 s at mode 9, Y 0.1362 s at mode 63) and the choice is written to an audit file |
| Damping ratio | 2.5 % | 2.5 % (at or below the 5 % cap of 8.1.1.5; hysteresis counted per 9.3.1.5) |
| Hysteretic dissipation, no double count (9.3.1.5) | structural-only Rayleigh, 112 braces incl. the 20 FVD excluded | unchanged |
| Time step (9.3.2.4) | 0.01 s | 0.01 s; audit: within the code bound |
| Record fitting window (9.3.2.2) | not audited | X 0.168-2.673 s, Y 0.136-3.752 s |
| T1, Tn90 evidence | none | `nbc105_2025_design_evidence`: T1x 1.4289, T1y 2.0055, Tn90x 0.1683, Tn90y 0.1362 s |

Config: [`RunConfig_KOBE_FULL_NBC105_RAYLEIGH_D25_WALL_20261211.json`](../../engineering/run_configs/RunConfig_KOBE_FULL_NBC105_RAYLEIGH_D25_WALL_20261211.json). `plan` accepts it; not run. The THESIS_NLTHA gates (SeismoMatch evidence, reviewed device exclusion) are still not met. Because the ratio equals the earlier runs (2.5 %), results stay comparable with them apart from the wall rho change.

## 2. One period register (fix of the period inconsistency)
The three periods are different quantities of different model states. Adopted convention, used everywhere from now on:

| Name | Value | Model state | Used for |
|---|---|---|---|
| T1 linear ULS | 2.4012 s | linear elastic OpenSees, ULS stiffness | superseded for sizing; kept as history |
| T1 ETABS | 2.427 s | source ETABS | cross-check only |
| **T1 run (adopted)** | **2.0388 s** (2.0055 s without dampers) | initial modal of the nonlinear model that is actually run | FVD K, Rayleigh reference, thesis quote |

The FVD lot is regenerated with the run period, so the lot and the run model now use the same T1. Cd is unchanged (734,889 / 658,870 kN s/m, it does not use the period); K changes by +3.8 % (X 467,993 to 485,838 kN/m). The old lot stays in the repo as superseded. Added damping is quoted as 2-4 %, not 7.6 / 8.8 %.

## 3. Wall reinforcement fallback
No project schedule exists, so as instructed: 25 mm bars at 200 mm centres, both directions, two curtains. For the only wall property (Wall 600, t = 600 mm) rho = 2 x 490.87 / (200 x 600) = **0.008181** in both directions, applied through the existing `wall.rho_x` / `wall.rho_y` overrides in the new config (the web currently uses the PEER web value 0.0074). Layout constant `WALL_FALLBACK_D25_S200_LAYOUT` with test. Boundary-zone **lengths** are not defined by this instruction and the repo refuses to infer them, so no boundary map is built; the fallback applies to the whole wall web.

## 4. FVD lot signed for the test run
[`lot2_fvd_runperiod_SIGNED_TESTRUN_ONLY.json`](../../engineering/proposals/fvd_tan2014_lot2_storey3_runperiod_SIGNED_TESTRUN/lot2_fvd_runperiod_SIGNED_TESTRUN_ONLY.json): `weight_reviewed` true and active, reviewer text records that it was signed on your instruction as the literature test lot, not as an independent review. Capacity caution: [screen](../../docs/validation/20261211_FVD_BRB_CAPACITY_AND_QUALIFICATION_SCREEN.md). A copy goes to `TO_BE_REVIEWED` for your later check.
