# NLTHA workflow hub (one page, updated 2026-12-11)

Everything for one full NLTHA run, in order. All runs through the headless route are **exploratory**; the production GUI gate (`approved_for_nltha`, `project_material_calibration`) is unchanged and unmet. Solver PASS is not engineering acceptance.

| Step | What | Where |
|---|---|---|
| 0 | Rules and model contract | [AGENTS.md](../AGENTS.md) · [physical-model contract](../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md) · [literature values and NLTHA](../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md) |
| 1 | Where things stand and the Windows order | [status](validation/20261210_NLTHA_COMPLETION_WORKFLOW_STATUS.md) · [six-stage guide](00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md) |
| 2 | Why the GUI gate refuses; headless route | [first exploratory run](validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md) · tab "Exploratory full run (headless)" ([guide](source/components/nonlinear_time_history/headless_run_tab.py.md)) · `tools/run_nltha_headless.py` |
| 3 | FVD lot 2 (Tan 2014) with braces | [proposal](../engineering/proposals/fvd_tan2014_lot2_storey3/README.md) · [module guide](source/components/sections/fvd_lot2_setup.py.md) |
| 4 | 0.5 s checks, baseline, all events, XY+YX | [smoke results](validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md) · [FVD lot 2 result](validation/20261211_FVD_LOT2_0P5S_KOBE_RESULT.md) · [0 to 10 s FVD failure](validation/20261211_FVD_LOT2_10S_KOBE_FAILURE.md) |
| 5 | Full-record config (Kobe, FVD lot 2) | [RunConfig](../engineering/run_configs/RunConfig_KOBE_FULL_FVD_LOT2_EXPLORATORY_20261211.json) · [2026-12-02 runbook](validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md) |
| 6 | Human review of every item | [2026-12-11 package, archived unreviewed](../archive/review_packages/20261211_TO_BE_REVIEWED/README.md) (docx, json; a new package goes to `TO_BE_REVIEWED/`) · [builder](validation/20261211_REVIEW_PACKAGE.md) |

Full run, short form: copy the model folder, put the signed FVD lot in the copy as `OpenSees_Element_Overrides_V125.json`, fill the two `EDIT_ME` paths of the RunConfig, then `preflight`, `plan`, `run --allow-long`. Run at most two runs at once (about 5 GB each at the modal step).

Open items that need you: wall boundary reinforcement schedule (templates only now), FVD capacity/stroke/fatigue data, named reviewer for the production gate. Edit records: [engineering/agent_edits](../engineering/agent_edits/).

Literature coverage: [code map](validation/LITERATURE_CODE_MAP.md) (what code cites what) and [gap plan](validation/20261211_LITERATURE_GAP_PLAN.md) (what is not cited, and why). Regenerate with `tools/audit_literature_code_map.py` and `tools/build_literature_gap_plan.py`.

Known inconsistencies and their status: [consistency audit](validation/20261211_CONSISTENCY_AUDIT.md).

- [FVD/BRB capacity and qualification screen](validation/20261211_FVD_BRB_CAPACITY_AND_QUALIFICATION_SCREEN.md)
- [Gravity / ESM / MRSM / modal interlink and period explanation](validation/20261211_MODULE_INTERLINK_AND_PERIOD_EXPLANATION.md)
- [Baseline failed-step localisation (outrigger brace zone)](validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md)
