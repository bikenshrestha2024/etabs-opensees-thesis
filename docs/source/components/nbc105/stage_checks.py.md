# NBC 105:2025 stage checks

[Source](../../../../components/nbc105/stage_checks.py)

Per-stage clause map and receipt screens for the analysis sequence form
([sequence form](../ui/opensees_studio_sequence.py.md), [sequence](../model/analysis_sequence.py.md)).

- **Clause map** (`STAGE_CLAUSES`): register ids for gravity (§5.2, Table 5-1, §8.1.1.2, §9.3.1.2), modal
  (§5.1.1, §7.2, §7.3, §5.4.2.1), ESM (§6.1–6.4, §5.5.3), MRSM (§7.1, §7.4, §7.5), linear time history
  (§8.1.1, §8.1.1.3, §8.1.3) and nonlinear time history (§9.3.1–§9.3.3.1). Title, printed page, approval and
  test reference are read live from the source register ([compliance_coverage.py](compliance_coverage.py.md)).
- **Modal screen** (§7.3): reads the newest `NBC105_Modal_V111.json` and compares the cumulative UX/UY mass with the
  receipt's own 90 % target. Modes at or above 33 Hz stay `NOT_CHECKED`.
- **Time-step screen** (§9.3.2.4): compares each `Progress.json` `motion.runtime_dt_s` with
  `nbc105_time_step_limit`. T1 is the period of the mode with the largest participation in the axis (a heuristic;
  mode shapes still need review) and Tn90 the period of the first mode reaching 90 %. The record digitisation
  step is not stored in the receipt, so the runtime step stands in for it.
- **Drift screen** (§9.3.3.1, limits §5.5.3): per run, `peak_drift` (X, Y) from `Progress.json` against the ULS or SLS
  limit through `history_drift_check`. It is one run's floor-master drift. The record-set rule of §9.3.3 (maximum
  below seven records, average above seven) is not applied, and runs that have not reached results show `NO_RECEIPT`.
- **Record-set drift screen** (§9.3.3, §9.3.3.1): groups runs with status `COMPLETE_FULL_RECORD` by variant and
  orientation, keeps the newest run per `motion.pair_id`, and applies the shared Clause 8 rule through
  `project_response_aggregation`: maximum below seven records, average above seven, exactly seven blocked. The
  declared set is eight records, so a smaller set shows `SCREEN_NOT_MET` with "declared record count not met".
  Five-second diagnostics and unfinished runs are not counted. Combining XY and YX of one pair is not done.
- **Scaling screen** (§9.3.2.2): reads `NBC105_2025_NLTHA_Input_Screen.json` (written by `write_preflight` after
  `validate_nbc105_design_metadata` accepted the reviewer-supplied inputs). It re-checks that the shared pair scale
  lies in 0.33-3 and that each matching period window is ordered, and prints the windows. The independent X and Y
  factors are not in that receipt, and the target spectrum fit is never reproduced.
- **Record-count screen** (§9.3.2.1, §9.3.2.3): counts distinct `motion.pair_id` values with a `COMPLETE_FULL_RECORD`
  run in at least one direction, per variant. At least three are required; the declared set of eight is reported separately.
  One direction is a project check, because each run is long. A second row (§9.3.2.3(c)) counts the pairs with both XY and YX
  and shows `NOT_CHECKED` while one direction is missing.
  Magnitude, distance and mechanism selection is not screened.
- **Selection screen** (§9.3.2.1): reads each `Soil_C_Matched_Source_Gate.json`. A record passes the screen when the
  target is Soil C, no second spectral factor was applied, a Gorkha record has reviewed provenance and a Loma Prieta
  zero-end extension names a reviewer. A last row, hazard compatibility (magnitude, distance, mechanism, Vs30), is
  always `NOT_CHECKED`: that metadata is in no receipt, so it lists the events found for the reviewer.
- **Spectrum-fit screen** (§9.3.2.2): needs the saved input screen, `NBC105_2025_RC_DUAL_C_D_Target_Metadata.json` and its
  Soil C target CSV (SHA-256 must equal the metadata digest). For each pair named in a run's `motion` it computes the
  5 % damped spectrum of both component files over the saved matching window (100 periods, union of the X and Y windows)
  and shows mean target / mean record, the factor definition of `candidate_scale_factor`. The lower factor must lie in
  0.33-3. NBC prints no fit tolerance, so none is applied; matched records should sit near 1. Record files are read
  where the run recorded them, so on another machine the row shows `NOT_CHECKED`. The Soil C target is used, since the
  existing suite is Soil C only. The fit is not independently approved.
- **P-Delta screen** (§9.3.1.3): reports the receipt's `signed_initial_earthquake_pdelta`. `NOT_RUN` shows
  `SCREEN_NOT_MET`; any other value is shown but stays `NOT_CHECKED`, because the receipt is not independently verified.
- States: `SCREEN_MET`, `SCREEN_NOT_MET`, `NO_RECEIPT`, `NOT_CHECKED`. Gravity, ESM, MRSM and linear history have
  clause lists only. No hazard-compatibility screen exists.

A screen is not code compliance, not certification and not engineering acceptance. Every register clause stays `OPEN`
and the status stays `NOT_CERTIFIED_SOURCE_AND_NATIVE_EVIDENCE_OPEN`. Linear time history never blocks the nonlinear run.
