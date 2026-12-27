# Run all checks

## Direct linear workflow

Use [Direct_OpenSees.cmd](../../../../tools/Direct_OpenSees.cmd) on Windows. Preview checks the study selected in **Saved layouts** without launching a solver or refreshing code. Run executes the linear stages for all seven layouts in sequence with one worker. It archives outdated bundled code before refreshing it. The launcher prefers the thesis Conda environment if available. Set OPENSEES_PYTHON to an interpreter path to override it.

From a checkout with OpenSeesPy installed, supply the parent containing M0 through M6 to run independently of the GUI, either Studio and ETABS. No private study is distributed with the source code. The commands below preview all seven, run the full linear workflow and repeat just the sizing checks for M3 and M5, respectively.

```text
python -m components.model.run_all_checks "D:\Study" --linear-layouts --update-case-code --dry-run
python -m components.model.run_all_checks "D:\Study" --linear-layouts --update-case-code --workers 1
python -m components.model.run_all_checks "D:\Study" --linear-layouts --only M3 M5 --stages GRAVITY COMBINATIONS DESIGN --workers 1
```

Omit the parent to reuse the local GUI study and its pinned source and load hashes. An explicit parent selects a study for this invocation. It leaves the saved preference alone. Check its identity before use. Each study must contain the seven sibling layouts even with `--only`. The selected models must share site values. Use a reviewed `--site` file for a common override. Setup checks include the saved model, load audit, active run status, site, applicable wall areas, damper host review for core trials and bundled runtime. An outdated runtime requires `--update-case-code`. Stop and review an interrupted batch marked RUNNING before retrying.

The full preset uses both states and excludes histories. Design requires ULS combinations in this batch. See the stage table below for the individual checks. The 1D + 1L gravity benchmark is independent of seismic weight. These runs give no linear viscous credit or design approval. A passing plan establishes input readiness only. Verify OpenSeesPy and disk space separately.

Find Summary.csv and individual logs under each layout's `09_SOFTWARE_DIAGNOSTICS/Run_All_Checks` timestamp. The first layout also receives All_Layouts_Summary.csv for a multi-layout batch. Review all stage statuses before interpreting the results. [Linear reports and member checks](linear_layout_matrix.py.md) use the same saved outputs.

## Archived X wall area

The common-size study uses two physical 12 m X lines. Reject the superseded 6 m X factor on model-bound runs even if supplied through saved site values or a command-line override. Retain historical files for review. Rebuild the study in a new folder to change its area basis and configuration hash. See [wall area](outrigger_storey_sweep.py.md).

On Windows, after a successful linear-only layout run, the CLI and GUI request reversible [NTFS compression](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_set_compression) of new result text files of at least 64 KiB under the linear result folders. Compression.csv records SHA-256 before and after each operation. Paths and logical sizes remain unchanged. Active and failed campaigns, linked files, solver inputs and history jobs are excluded. Use `--no-compression` to leave files uncompressed. A storage warning does not change the reported solution.

Use `--independent-axes` to repeat the direct spectrum analysis with two independent assemblies per state. Guided shell cases otherwise reuse one elastic gravity state and mode set for X and Y in the same worker. No modal data cross from ULS to SLS, between layouts, or from a prior run.

The gravity stage also runs the [load path check](../gravity/load_path.py.md): every gravity load must reach the 32 supports, and the beams must bring it there.

The optional `IS_INITIAL` stage uses ULS and is included in the [seven-layout linear preset](linear_layout_matrix.py.md). A linear-only request ignores unused history-state controls. The CLI accepts `--stages GRAVITY COMBINATIONS DRIFT MODAL MRSM IS_INITIAL CHECK --states ULS SLS --workers 1`.

[Source](../../../../components/model/run_all_checks.py) · [Window](../ui/opensees_studio_run_all.py.md) · [Stage runner](headless_stage_runs.py.md)

Runs the whole analysis of one saved export in order, with one table and one log per stage.

| Stage | Program | Needs |
|---|---|---|
| Gravity 1.0D + 1.0L | [direct gravity](../gravity/direct_opensees.py.md) | |
| Rayleigh period by floor, ULS and SLS | [Rayleigh check](../nbc105/rayleigh_check.py.md) | Waits for the combinations of the same run |
| NBC load combinations, ULS and SLS | [combinations](../nbc105/linear_foundation_combinations.py.md) | |
| Reinforcement design | [design](../nbc105/reinforcement_design.py.md) | ULS combinations, or the newest saved ones |
| ESM drift and P-Delta, ULS and SLS | [drift check](../nbc105/esm_drift_pdelta.py.md) | |
| Modal, ULS and SLS | [stage runner](headless_stage_runs.py.md) | |
| Response spectrum, ULS and SLS | [stage runner](headless_stage_runs.py.md) | ESM periods |
| Linear time history | [stage runner](headless_stage_runs.py.md) | ESM periods, modal |
| NLTHA, elastic tower or nonlinear RC, with dampers | [damped runner](../nonlinear_time_history/damped_outrigger.py.md) | Nonlinear RC: the design |
| NBC 105 result check | [check table](../nbc105/case_check.py.md) | Runs last, also after a failure |

```powershell
python -m components.model.run_all_checks "<export>" --duration 2
```

- Results go to `09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/<time>` in the export: `Status.json`, `Summary.csv`, the logs and the drift tables. Each stage also saves its own run folder.
- `--duration 0` runs full records. Try 2 s first. `--stages`, `--states`, `--event`, `--orientation` and `--history-state` limit the work. `--dry-run` lists the jobs.
- `--workers` sets how many stages may run together. A stage waits when memory is short. Gravity, modal, MRSM and LTHA write inside the export and never overlap. The first of them runs alone, because it creates the element map that the other stages copy.
- `--site` gives the site values. Without it the last entered values are used, then the values of the storey study for M0 to M6, then the matched workbook.
- Give several exports to run them one after another, for example M0 to M6. `All_Layouts_Summary.csv` in the first run folder then lists every stage of every layout. A layout that cannot start is reported and the next one runs.
- An empty file named `STOP` in the run folder ends the run, including layouts that have not started. A failed stage blocks only the stages that need it.
- Older analysis code inside an export stops the run until `--update-case-code` replaces it. See [case code updates](case_runtime.py.md).

The ground motions were matched to the ULS target, so histories default to ULS. Vertical earthquake combinations stay marked for review. `DONE` means that the solver finished. It is not design acceptance, and production NLTHA keeps its own gate.

## Native check on M2, 23 December 2026

All 13 stages finished with 2 s histories, three workers and two other solvers running.

| Stage | Result |
|---|---|
| Gravity 1.0D + 1.0L | 310,315 kN, residual 0.000 kN |
| Modal ULS | T1 2.903 s, mass X 94.5 %, Y 93.5 % in 40 modes |
| Modal SLS | T1 2.331 s, mass X 94.5 %, Y 93.6 % in 40 modes |
| ESM drift ULS, limit 2.5 % | X 0.888 %, Y 1.773 % |
| ESM drift SLS, limit 0.6 % | X 0.152 %, Y 0.267 % |
| MRSM drift ULS, limit 2.5 % | X 0.627 % at storey 14, Y 0.864 % at storey 13 |
| MRSM drift SLS, limit 0.6 % | X 0.116 %, Y 0.161 %, both at storey 13 |
| Load combinations | ULS and SLS sets solved and saved for ESM and MRSM |
| LTHA and damped tower, Kobe XY and YX | First 2 s completed. Not a full-record demand |

LTHA was repeated for 0.5 s with the UmfPack solver. All 184 channels matched the earlier SuperLU run within 4.4e-11 of their peak.


## Linear core trials

The linear preset also runs the ULS reinforcement screen. Isolated core trials require the saved grouped wall areas. Only linear stages are supported on these section copies.

Before launching a damped core trial the runner requires a matching sizing review and checks the number of distinct host frames. Rebuild it after changing the model or configuration. Retained-steel controls cannot represent these layouts.

## Fixed core and initial analysis

The full linear preset requires successful completion of the gravity benchmark, then the selected IS 16700:2023 §7.2(d) initial seismic check (printed p. 7), before NBC combinations, Rayleigh, drift and modal jobs. MRSM waits for the corresponding drift calculation. The same dependency applies to GUI and linked Studio runs with these stages selected. A failed prerequisite blocks its dependants. The diagnostic summary still runs. This ordering is the project workflow. A standalone run that omits IS_INITIAL gives no evidence of completing this check. This is a separate elastic initial check with NBC ULS E. It leaves NBC gravity factors, modal mass, signed combinations and serviceability spectra unchanged. Include IS_INITIAL and DRIFT together to expose the eight matched cases to Studio.

## Nonlinear jobs

NLTHA stages run on the fast processor cores where the processor has two core types. `NLTHA_RC` takes its hinge start stiffness, tolerance and time step from the defaults of the [damped-outrigger runner](../nonlinear_time_history/damped_outrigger.py.md).

## Design inputs and file size

The reinforcement design waits for the load combinations of every ticked limit state. After each layout the result files are [compressed in place](../shared/disk_space.py.md). The folder of the nonlinear runs is left to the nonlinear runner.

## Wall areas

For a section trial the wall areas are measured again from the model with `trial_wall_areas`. If the saved values differ, the run stops and asks for the trial to be rebuilt. For the M0 to M6 layouts a saved Aw X of 1.9583 m² (four separate 6 m bays) is replaced by 2.0732 m² (two connected 12 m walls). A different value typed by the user is kept.

### What to verify before relying on a linear result

| Reference (printed pages) | Implementation and evidence |
| --- | --- |
| IS 16700:2023 §7.2(d), p. 7 | In `esm_drift_pdelta.initial_rows`, verify 1.2 dead + 0.5 imposed with both signs of 1.5 times the NBC ULS action, X or Y and both eccentricities. Inspect `IS_INITIAL/Initial.json` and `Initial.csv`. This route does not calculate wind, import this state as a modal preload or certify IS §7.3.10. |
| NBC 105:2025 §§1.3, 3.2–3.4, pp. 3, 17–19 | Verify the independent frame share for a dual system, method eligibility, orthogonal directions and the actual state-specific section modifiers. ULS ESM is a comparison when §3.2.1 is unmet. |
| §§3.6, 4.1–4.3, pp. 19–27 | Inspect the signed schedule, load categories, exclusions, site and system evidence. Keep the IS check out of NBC load factors. |
| §§5.1–5.4, pp. 28–35 | Check the seismic weight ledger, effective wall lines, amplified empirical cap, independent Rayleigh report and irregularities in each direction. |
| §§5.5–5.6, 6, pp. 36–39 | Inspect edge drift, ±5% torsion, base shear and storey distribution. The project uses the optional ESM displacement factor only on ESM. |
| §7, pp. 40–41 | Verify directional mass, cutoff and missing mass, modal combination, and upward force scaling. Never apply §7.5 force scaling to drift. Review the gravity-preloaded spectrum and the first-order design combinations separately. Their modal counts and residual response treatment can differ. Matching scaled base shears alone cannot demonstrate equivalent local actions. |

A completed job records solver execution. Verify applicability, stiffness, member and connection design, and separate site evidence before making a compliance claim.

`--peak-window` runs the `NLTHA_RC` stage only over [the seconds with the largest member demands](../nonlinear_time_history/peak_window.py.md) of each pair and order. Such a run is a sizing trial and not one of the full records of NBC 105:2025 §9.3 (printed pp. 45–48).

## Inverted-V centre wall study

Before solving a centre-Y trial, the runner checks every source object against its intended thickness and recalculates the grouped first-storey wall areas. An upper-storey mismatch blocks execution even if the base areas still match. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Elastic check of every member

The stage `LTHA_MEMBERS` runs the [elastic member check](../linear_time_history/member_check.py.md) after the bar design. It needs the linked records. It is part of the default stages and not of `--linear-layouts`, which works without records. After a study of M0 to M6, run the [common design](../nbc105/common_design.py.md), so that all layouts have the same bars.
