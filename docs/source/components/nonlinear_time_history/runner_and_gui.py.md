# runner_and_gui.py — Production-oriented paired nonlinear history workflow

**Python source:** [components/nonlinear_time_history/runner_and_gui.py](../../../../components/nonlinear_time_history/runner_and_gui.py)
**Current Git blob SHA:** df6a3178f3c1de9e4fe3d35cd6df455e9ddb926f
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Contains a separate, execution-off-by-default nonlinear case runner, input-record audit, readiness gate, adaptive nonlinear interval stepping, per-case output and GUI orchestration.

The [independent research batch](../ui/nltha_batch_gui.py.md) button uses the selected model's folder to own batch output. Both Studio adapters open this panel. Individual jobs keep their saved inputs and the separate exploratory profile.

## Lintel settings

The duration preview and the saved run use the same support case, seismic mass policy, lintel model and demand source. The [Vu analysis](../model/lintel_demand_opensees.py.md) runs in the selected Python interpreter with its own mode count. Its cancel button stops the native process. A shell run ignores optional hinge inputs. For coupling beams, the runner verifies that the builder reports the selected stiffness. The preview uses the selected model folder and demand source. No readiness or material approval follows from an elastic analysis.

## Explicit assumptions and known deficiencies
Unlike exploratory runner, this route requests reviewed nonlinear material and model readiness. It must not be silently replaced with the exploratory model simply because the latter starts or fails differently.

## Required thesis engineering changes
Align typed case status and output schema with performance assessor; validate earthquake pair orientation and scale factors, energy/damping handling, exception capture, subprocess cancellation and output completion. Provide a research-run manifest with model, record and solver hashes.

## Cited scientific context
R01, R02, R05, R10 and documented OpenSees integration algorithms.
References are indexed in [the research source register](../../../00_RESEARCH_REFERENCES.md). Paper citations establish appropriate model context, not code validation.

## Required regression output
Unit/metadata tests, isolated material or wall benchmarks, complete solver log, model+record hashes, type-safe status, full-record duration and independent ETABS/experiment comparison. Avoid marking a case verified if any gate remains unresolved.

## Saved workbook publication

The reviewed runner uses the shared history workbook publisher. A valid NLTHA manifest places the workbook in `03_EXCEL` next to `02_RESULTS`. Flat runs save it in their selected output directory. The publisher checks the workbook's sheet list and replaces the destination only after validation. The summary records `PENDING`, `FAILED`, or `PUBLISHED` with a workbook SHA-256. The GUI excludes this workbook from presentation copying and verifies the recorded digest before opening it. Review ZIPs retain run evidence, including any preceding workbook kept after a failed retry, and include the summary’s current publication status. [Shared output contract](../inputs/output_contract.py.md) · [Saved-results lookup](../ui/history_review_tools.py.md)

The exploratory GUI and direct runner offer `LINE_SEARCH_ON_SUBDIVISION`. The initial interval uses the same Newton, NewtonLineSearch and KrylovNewton sequence as `EARLY_ALTERNATIVES`. On reduced intervals it tries NewtonLineSearch first. The deepest retry still offers the other algorithms. Use identical motion, tolerances and models to compare recovery orders. Compare a transient solver change separately. In the recovery log, `disp_norm` is the last `NormDispIncr` value returned by OpenSees. It measures the displacement increment under this convergence test. A force-equilibrium residual needs its own measurement. An accepted recovery must pass the solver test, the committed-clock check and the finite-response check. [Newton with line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) · [NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html)

`SMART_ANALYZE` applies the SmartAnalyze recovery pattern within the shared runner. It tries Newton, KrylovNewton, NewtonLineSearch and Broyden in that order before bisecting a failed interval. Each accepted half-step retains the shared state and response checks. It uses the selected convergence test and tolerance for every attempt, including at the depth limit. The upstream package remains an independent reference. The `relaxed_steps` counter for `NormDispIncr` counts steps accepted above the repository's stricter `1e-7` benchmark, including regular steps when the base is `1e-6`. The optional energy trial reports `energy_increment` and keeps displacement-based fallback counts separate. [opstool SmartAnalyze source](https://github.com/yexiang92/opstool/blob/master/opstool/anlys/_smart_analyze.py) · [Exploratory convergence trial](building_exploratory.py.md#kobe-convergence-comparison)

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)


## Opt-in sparse tangent equilibration

Programmatic Newmark callers can select an original-equation residual check and
two-sided tangent scaling using the [PythonSparse adapter](equilibrated_sparse.py.md).

## Nonfinite accepted-step safety (2026-11-04)

`record_accepted` calls `full_record_gate.verify_numeric_accepted_row` before `HistoryStream.append`. This guards against generating a supposedly successful history with `NaN`, infinite or missing numeric response channels even when OpenSees returns 0. This is a **recorder** check, not proof that every constitutive integration point is finite or calibrated. CI covers the utility and compiles this module; native transient is still required.


## 2026-11-22: original RC assessment reference / accepted-step wall safeguards

Original upstream reference: `nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings`, MIT; see the dated `REVIEW_MAIN/04_NONLINEAR/FORK_RC_ASSESSMENT_20261117/SOURCE_REVIEW.md` adoption/exclusion table. This module is the active shared nonlinear interval owner; the exploratory runner imports the same function through its existing compatibility launcher.

`_advance_nonlinear_interval` now obtains solver time before each algorithm attempt, checks the actual successful increment via `verify_committed_transient_increment`, and updates `accepted_steps`, `minimum_accepted_dt_s`, `first_accepted_step` and `last_accepted_time_s` **after** the callback verifies and records finite responses. Failed algorithms preserve the source first-failure evidence and may fall back only if the rejected time state has **not** advanced. The algorithm sequence and Newmark values, gravity/P-Delta source, 32 physical supports, 44 shell-mesh transfer points, NBC mass, damping, scaled input motions and adaptive subdivision depth are unchanged.

When `diagnostic_first_step_wall=true`, `record_accepted` saves the first focused element/node snapshot and chronology report before writing any accepted history row. `require_accepted_focused_step` rejects nonfinite wall responses or missing requested solver tags, rather than recording an apparent success. For diagnostic-only watched tag `110280`, use a **matching live** `OpenSees_Complete_Element_Map_V118.json`; a historical X-wall tag is not assumed valid across versions.

This is a headless software regression and an **incomplete physical verification**. Require native zero, X, Y, XY, YX first-step controls, independent wall material and coupling-beam patch tests, and full-duration XY/YX runs before claiming solved M0–M6 or NBC §9.3 compliance.

## 2026-11-23 — builder-change readiness selection safety

The NLTHA GUI now synchronizes the readiness selection when the selected nonlinear builder changes. It verifies the candidate V134 draft or legacy V116 manifest against the new model path and script SHA, clears the former model's selected file if neither matches and logs the selected source. An unchanged builder does not disturb a manually chosen readiness file. The source-bound readiness gate remains fail-closed; human review flags and the original source model are not changed. Headless synthetic coverage: `tests/test_readiness_model_selection_20261123.py`.

## Full-domain failure screen during retries
Focused diagnostics no longer restrict the shared recovery safety check. The full-domain observed response screen is applied after a failed attempt before retry. No algorithm ordering, tolerance, convergence criterion or physical property is altered by this change.

## 2026-11-25 recovery log resilience
A failed write to stdout in the recovery progress messages increments recovery_log_errors and no longer interrupts recovery. The active tolerance and relaxed flag are printed on recovery attempts; tolerance, solver algorithms and native failure checks otherwise follow the existing configuration. This is not a guarantee of numerical convergence.

## 2026-11-25 default tolerance decision
The shared interval solver defaults to `1e-6` for reviewed and exploratory callers. The reviewed GUI offers **Strict tolerance (1e-7)** under its solver settings. The reviewed CLI accepts `--run CONFIG.json --strict-tolerance`. The selected tolerance applies to the initial Newmark solver setup and every recovery attempt. Per-case diagnostics and the run summary record the effective tolerance and iteration cap. Accepted steps above `1e-7` are counted in `relaxed_tolerance_steps`. Reviewed execution requires a model-bound readiness manifest and rejects a separate final relaxed fallback.

## 2026-11-29 — original upstream comparison and pre-native interval validation

Original reference pinned at [987f35687fb38e900e4121004fdf774cd64ab509](https://github.com/nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings/tree/987f35687fb38e900e4121004fdf774cd64ab509), MIT. Inspected README, NBC_105_2020 standalone Gravity_Analysis.py (75950dcdb55828c938dee62d17ce13b1bb9c6a59), Unidirectional_Multiple_Eq.py (4b22c231c04d97794fb52ac1c5157cf7417da755) and relevant solver lines in Final_Codes/NBC_105_2020/NBC_105_2020_parallel_runs.py (0a0c14b9bfcade47a20b0fce18e4210cfd00b517). No upstream code copied.

The upstream method uses gravity freeze, Newmark 0.5/0.25, Rayleigh at modes 1 and 3, and a Newton/ModifiedNewton/Broyden/LineSearch/Krylov recovery sequence. Its standalone gravity ignores the analyze return value and its fixed retry step is 0.002 s (parallel 0.001 s). The existing thesis shared solver already uses bounded bisection, actual clock increments, finite-response gates and independent XY/YX input; retain those and the project-specific damping, mass, materials, 32 foundations and NBC 105:2025 limits. Broyden remains deferred until a native benchmark, as previously documented. The existing batch scheduler uses isolated subprocesses rather than importing the upstream multiprocessing architecture.

One new concrete gap: the shared _advance_nonlinear_interval calls the native solver before validating the requested increment. It now rejects boolean, nonpositive, nonfinite or unparseable seconds before any native call, counters or retry. No valid time-step, algorithm, tolerance or physical parameter changes. Local extracted-prefix replay (through first native clock access) failed all nine invalid-input assertions before, passed nine after; valid 0.005 still reached the same first solver access path. Full shared-module regression submitted to CI, existing clock and nonfinite acceptance tests retained. No native building convergence, workbook or GUI verification claimed.


Each batch starts with fresh cancellation state. Optional presentation copy and result-window errors warn without changing the recorded solver status.

The shared interval runner archives the first rejected transient attempt separately for each reviewed or research orientation. The archive includes the pre-attempt time, attempted increment, retry depth, algorithm, tolerance and observed post-failure responses. Recovered steps still clear the rolling failure snapshot under the existing policy. The first rejection remains available after recovery or a later failure, and saved diagnostics identify its file. The snapshot may contain reverted responses, so it can locate an attempt without establishing the initiating material or element.

## 2026-11-30 — common post-start numerical history gate
The standard LTHA and NLTHA runners retain their positive-time accepted rows, without fabricating a zero-time response. Before publishing completed metadata or summaries, the shared gate independently checks the actual starting clock, all finite consistent response channels, strictly increasing accepted times, integration step bound (including legitimate adaptive subdivisions and final remainders), and agreement between the last recorded time, solver clock and requested endpoint. Linear steps also check committed clock progression and finite rows before recording. The per-case summary exposes `history_completion_gate`. Failure follows the existing incomplete-case path. This is numerical bookkeeping only: no solver, damping, loads, source models or native engineering acceptance changes.


## 2026-12-01 — prepare fixed device axes once per nonlinear case

The accepted-step callback now invokes the case-local samplers prepared after the same verified device tag membership check and gravity-state projection. Source coordinates are loaded once per case; the sampler retains only initial axis, mapping and baseline, not current displacement/velocity/force/time. Every accepted step still queries the same device responses, checks scalar/finite channels and appends all device records in original order. See [device recorder source guide](device_recording.py.md) for mock-solver benchmark and verification limits. No change to reaction recovery, accepted-clock checks, integration, source model or completion gates. Native full-duration convergence and performance remain NOT_VERIFIED.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L035: Anil K. Chopra et al., *Modeling viscous damping in nonlinear response history analysis of buildings for earthquake excitation*, doi:10.1002/eqe.2622. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.

## 2026-12-05 — trial duration input integrity

Reject JSON Boolean durations in both the reviewed output-scope selector and the analyzed-duration calculator; normalize oversized-integer conversion errors to ValueError. Retain numeric-string compatibility, zero as full record, positive trial capping, and the existing scope-only blank/None convention. The duration equations, full-record classification tolerance, motion handling and readiness requirements are unchanged. This is software validation, not a native convergence result. Regression: `tests/verify_v134.py` and `tests/test_nltha_readiness_dialog_and_scope_20261122.py`.
## Elapsed operation time

The GUI records the native process duration and its outcome from the case ledger, including cancellation. Per-case profiling retains assembly, damping, transient integration, and response export timings. Batch overview plots, Excel export, and presentation copy have separate elapsed times. These records describe software operations and preserve the numerical case status.

## KRYLOV_ONLY solver sequence

`recovery_strategy: KRYLOV_ONLY` starts each step with Krylov–Newton on the current stiffness and halves the step if that needs more than 45 iterations (`KRYLOV_LIMITS`). The smallest step also tries Krylov–Newton on the initial stiffness, NewtonLineSearch and Newton, with the longer limits of 100 and 300. Accepted building steps had needed at most 32 iterations. Until 24 December the initial stiffness was also tried before halving. In the first 3.4 s of six building runs it rescued 7 of 19 full steps and 2 of 12 smaller ones, and cost 60 iterations each time it failed. The current stiffness then solved 15 of 22 half steps ([speed and accuracy study](../../../validation/20261223_NLTHA_SPEED/README.md)). The tolerance is the same for every attempt. The [wall tangent study](../../../validation/20261223_WALL_TANGENT/README.md) gives the reason and the panel results.

## 2026-12-12 KRYLOV_FIRST recovery option (default unchanged)
`recovery_strategy: KRYLOV_FIRST` tries Newton, then KrylovNewton, then NewtonLineSearch at the original dt, before the usual Newton bisection. The default `EARLY_ALTERNATIVES` order (Newton, NewtonLineSearch, KrylovNewton) is unchanged. Basis: the isolated-panel coupon (docs/validation/20261212_ISOLATED_PANEL_COUPON.md), where KrylovNewton at 1e-6 completed the most cases. Tolerance, iteration cap, subdivision depth and every model property are unchanged. This is a solver-order experiment, not a model validation; it needs a building run before any claim.

## Solver, partial results and FVD handoff

The numbered NLTHA starts with SparseGeneral with partial pivoting. Select the alternative solver explicitly for comparisons. Each accepted orientation publishes its own summary JSON before the next orientation starts. Nonlinear Newton recovery, substepping, gravity and damping controls still apply. [OpenSees SparseGeneral SOE](https://opensees.berkeley.edu/OpenSees/manuals/usermanual/376.htm).

Use **Stage independent Storey 13 FVD sizing** to create a separate inactive case from the source-bound elastic sizing evidence. The optional **Require an active 20-link Storey 13 FVD layout** checks the reviewed assignments and connected storey band before launching. It checks the instantiated axial links in the native domain before starting the transient. The readiness dialog can select a calibrated builder, open model-bound human sign-off, or open a separate exploratory setup. Candidate sizing leaves production approval pending. See [FVD sizing and handoff](../sections/fvd_nonlinear_resize.py.md) and [readiness workflow](../../../NLTHA_READINESS_WORKFLOW.md).

## Taylor scenarios and model review

The shared Taylor dialog stages candidates from a clean model and selects only a reviewed model. The solver checks live links after gravity. Each case records an Annex A audit and Taylor force and travel review when applicable. See the [workflow](../nonlinear_time_history/taylor_case.py.md).

## W42 sensitivity control in the shared stepper

The exploratory runner alone supplies `newmark_reference_dt_s`. For displacement-based [Newmark](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html) with β = 1/4, a translation correction Δu implies Δa = 4Δu/h². On a reduced trial step h, scale the base [NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) tolerance by min(1, h/h₀)². Each recursive retry uses its actual step and the original reference h₀. This restricts the scale of the final correction only. The displacement test includes rotational DOFs and cannot establish equilibrium, accuracy of a peak or convergence under grid refinement. Keep the time-history production defaults unchanged.

[Headless W42 controls](building_exploratory.py.md)

The accepted-state history includes the applied X/Y UniformExcitation
acceleration and both relative and absolute horizontal acceleration for
each recorded floor. The absolute result adds the signed ground acceleration
from the native pattern at that committed time. The unexcited axis has zero
ground contribution. Accelerations are written in m/s².

## Kobe study

The optional bisect_after_line_search setting shortens recovery only after Newton and NewtonLineSearch exhaust the displacement test on a top-level step. The original sequence is still the default. Rollback checks, the displacement tolerance and the subdivision limit remain in force. See the [study workflow](../../../../tools/kobe_recovery/README.md).

The [M6 reversal diagnostic](../../../../tools/kobe_recovery/history.py.md#optional-reversal-diagnostic) can request `ops.algorithm("Newton", "-initialThenCurrent")`. [OpenSees Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) uses the initial tangent for the first iteration only. Receipts identify this choice as `NewtonInitialThenCurrent`. The two private options default to false and are mutually exclusive.

| Option | Sequence through line search at every depth | Remaining choices at depth limit |
| --- | --- | --- |
| `m6_reversal_fallback=True` | Newton → NewtonInitialThenCurrent → NewtonLineSearch | KrylovNewton → ModifiedNewton |
| `m6_initial_then_current=True` | NewtonInitialThenCurrent → NewtonLineSearch | Newton → KrylovNewton → ModifiedNewton |

At the top level, KrylovNewton follows line search unless all attempts through line search exhausted 48 iterations with code −3 on a full 10 ms interval. That case cuts back immediately. In fallback mode, the table describes full increments. Subdivisions keep line search first and the existing final-depth recovery sequence. The first positive substep after Maxwell rollback prepends NewtonInitialThenCurrent only when a different method failed and the largest correction belongs to a unique rotation about Y at a re-entrant slab node. The M6 coordinates in metres are X = 9.5 or 15.5, Y = 6.5 or 11.5 and Z = 3.8 times the storey number. This is a solver selection rule and cannot establish actual hinge yielding. The depth limit remains seven for a 10 ms interval and five for other intervals. A verified Maxwell rollback still takes priority over a same-step retry when subdivision is available. The strict 1e-8 displacement test, committed-clock checks, failure evidence, rebuild callback and post-rollback finite-response checks remain in force. This research control leaves GUI and production settings unchanged.

## Research runs from the blocked form

The history form and its blocker dialog open the [damped NLTHA form](../ui/studio_damped_nltha.py.md) for the selected case. The production readiness gate is unchanged.

## Damper rollback with `KRYLOV_ONLY`

A rejected step of a model with dampers is rolled back, the analysis is rebuilt and the step is halved, as in every other sequence. The recovered response equals that of a run with the same two half steps and no rejection (`tests/test_damper_rejected_step.py`). The tolerance and the finite-response checks are the same.
