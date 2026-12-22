# runner_and_gui.py — source documentation

**Python source:** [components/linear_time_history/runner_and_gui.py](../../../../components/linear_time_history/runner_and_gui.py)
**Git baseline content SHA:** 53ed247701837cbc823065a7c25d483617022541
**Subsystem:** Linear transient response
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Without arguments, the standalone entry opens the workbench's linear history window. The `--run` configuration route executes the existing batch runner.

Part of the linear_time_history implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

### Saved workbook publication

When the output directory is `02_RESULTS` in a valid LTHA run, the worker saves `NBC105_Linear_Time_History_V115.xlsx` directly to the sibling `03_EXCEL`. Flat outputs use their selected results directory. The publisher checks the full sheet list in read-only mode before replacing the prior file. The summary records `PENDING`, `PUBLISHED` with the new workbook SHA-256, or `FAILED` with an output warning. A failed export preserves the previous workbook and the current accepted CSV histories. The saved-results viewer requires a matching digest for a new summary and explains when publication failed. The GUI skips this workbook during presentation copying. Historical summaries still use the exact-name workbook lookup. [Shared workbook publisher](../gravity/workbook_publishing.py.md) · [Saved-results viewer](../ui/history_results.py.md) · [Folder review](../../../../REVIEW_MAIN/05_LINEAR_TH/REVIEW.md)

### Saved figure publication

The overview PNG and the roof displacement history PNG for X-only runs go
directly to `04_FIGURES` for managed LTHA. Flat outputs use the results
directory. The worker renders the complete set in a temporary directory before
replacing any saved image. Rendering errors preserve earlier figures and are
included in the output warnings. The review ZIP uses the selected run and can
still collect older plots stored in `02_RESULTS`. [Shared output contract](../inputs/output_contract.py.md)

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-22: clear input errors before numeric conversion

The GUI now runs a pure `parse_linear_gui_numeric_inputs` preflight **before constructing a run directory or calling `_read_inputs`**. It validates the current source's ULS/SLS against the user-selected state before parsing any number; the user screenshot selected SLS against a ULS source. Empty `Rayleigh period 1/2`, `T1 X/Y`, `Tn X/Y`, mode count or scale input is reported using the actual UI label instead of exposing `could not convert string to float: ''`. Validations reject NaN, infinities, nonpositive periods, damping above 5%, and identical Rayleigh calibration periods. A purely X-only diagnostic may leave Y T1/Tn blank; paired 3D cannot.

No source-unverified Rayleigh/modal periods are invented. For ULS exported EDB select **ULS**; for SLS select a real SLS export with its own source-matched modal and Rayleigh inputs. A syntactically valid configuration is not evidence that NBC §8.1.1 P-Delta initialization, motions and native stiffness/mass equivalence are accepted.


## 2026-11-23 — policy-bound modal evidence for transient analysis

Saved modal eigenperiods imported by Linear TH must match source model JSON SHA, ULS/SLS, runtime selected support profile (32/76/97), seismic mass policy, and numerical implementation. Missing policy evidence is not trusted. The Linear TH GUI refreshes on support/mass changes; unrelated source periods remain empty. This is software provenance, not native ETABS equivalence. Synthetic regression: `tests/test_modal_history_policy_handoff.py`.


Closing the standalone window requests cancellation and waits for worker finalization. Optional presentation failures are recorded separately from the solver result.

## 2026-11-30 — common post-start numerical history gate
The standard LTHA and NLTHA runners retain their positive-time accepted rows, without fabricating a zero-time response. Before publishing completed metadata or summaries, the shared gate independently checks the actual starting clock, all finite consistent response channels, strictly increasing accepted times, integration step bound (including legitimate adaptive subdivisions and final remainders), and agreement between the last recorded time, solver clock and requested endpoint. Linear steps also check committed clock progression and finite rows before recording. The per-case summary exposes `history_completion_gate`. Failure follows the existing incomplete-case path. This is numerical bookkeeping only: no solver, damping, loads, source models or native engineering acceptance changes.


## 2026-12-01 — exact finite linear-history drift extrema

After the existing accepted-row and post-start finite-history gates, the LTHA summary now precomputes story keys once and scans each drift pair once, rather than performing eight full history traversals. Strict comparisons preserve first-occurrence tie handling, including signed zero; the absolute peak is exactly the larger absolute signed extreme for finite floating-point drift values. Existing limit comparisons, signed roof extrema, edge-drift override, history export, solver clock and load/mass policy remain unchanged. Empty input still raises. This helper is deliberately private and assumes the existing verified finite history contract. It does not replace validation or change any solver setting.

Executed local synthetic kernel benchmark (CPython 3.13.5, seed 1928, 10,000 rows × 25 stories × 2 directions, five alternating pairs): median 219.519 ms before, 25.547 ms after (about 8.59× faster). Exact serialized extrema and screens on all timing pairs and 120 additional synthetic cases with signed zero and ties. Raw timings and output hash: `engineering/agent_edits/2026-12-01/linear-drift-extrema.json`. These measurements are for manually transcribed summary kernels, not the full native solver or complete LTHA workflow. Peak memory not measured. Production regression: `tests/test_linear_drift_extrema.py`; CI pending at commit creation.


## 2026-12-02 — prepare fixed LTHA story channels per case

Prepare immutable channel keys and source story node/height references once per case. Each accepted step still queries native `nodeDisp` then `nodeAccel` for every story in order, computes exactly the same gravity-relative displacement and relative acceleration, retains the rotation fallback, and then inserts X/Y drift in the original order. Base shear, committed clock verification, finite-row checks, streaming and all history channels are unchanged. No cross-case reuse of native state, change to solver settings or reduced precision. Story geometry must remain fixed during the case.

Executed local CPython 3.13.5 Linux x86_64 benchmark of transcribed original and proposed sampling kernels with mocked native responses: 25 stories, 5000 steps at 0.005 s, 176 ordered numerical channels including time; five alternating pairs including preparation, median 383.912173 -> 193.205771 ms (1.987x, 49.68% reduction). All 880000 binary double values and key orders matched in separate comparisons; packed reference SHA256 0c536680610c3c45f6c01c1ce16d45da90db901be288e8a16bf5a16f50468bf9. Separate 200-step tracemalloc peak 44440 -> 34520 bytes (not process RSS). Excludes native solve, base shear, history validation and CSV output. Raw timings and fixture in `engineering/agent_edits/2026-12-02/ltha-story-channel-preparation.json`. Added production regression to `tests/test_linear_drift_extrema.py`; CI pending at creation. Native project identity and full-record equivalence remain unverified.


## 2026-12-05 — Module 24 history-channel input integrity

The shared LTHA/NLTHA input reader rejects duplicate normalized storey names or storey numbers, nonfinite elevations and model-base elevation, and nonfinite computed storey heights. Unique master-node and increasing-height rules remain in force. Valid story ordering, height calculation, waveform bytes, time steps, scales, native recorder query order and solver settings are unchanged. Names are used as history dictionary keys; duplicate labels would otherwise overwrite another floor's channels. Regression uses synthetic AT2 and story CSV files. No physical geometry equivalence or native analysis approval is inferred.

## 2026-12-05 — consistent LTHA diagnostic report scope

The existing per-case accepted-history gate and numerical responses remain authoritative. When any case in a batch is truncated, the aggregate record-set/statistic labels, pair summaries, X-only envelope, JSON assessment scope, overview and X-only plots, Excel aggregation and method sheet, and final report log identify the whole batch as diagnostic. A preliminary full-duration subset retains its existing preliminary status. X-only overview labels no longer imply XY/YX or a hard-coded six-record count. No change to aggregation values, drift numerical screens, source inputs, integration, solver, tolerances or engineering acceptance gates. The numeric drift screen is not a code acceptance finding. Local isolated Python replay of the previous display expression and proposed scope logic: 2/4 before, 4/4 after; production callback/label tests added, CI pending at creation. Native ETABS/OpenSees runs not executed.
## Elapsed operation time

The complete linear worker records elapsed analysis time, and the GUI records the native process outcome after checking the case ledger. Per-case profiling retains assembly, damping, transient integration, and response export timings. Batch overview plots, Excel export, and presentation copy have separate elapsed times. A terminated process records cancellation.

## 2026-12-12 — native transient solver selection and initial-state evidence

The linear GUI and saved JSON accept `linear_transient_solver`: `SparseGeneral` (default, SuperLU with `-piv`) or `UmfPack`. The selector is beside the Run button in the current launcher. Previously saved explicit choices are retained when replayed. The case performance JSON records the backend and options. The stack retains Newmark gamma 0.5 and beta 0.25, the integration bounds, and every accepted-step response. Opt-in `-factorOnce` requires a verified constant effective matrix and fixed integration step. Compare the signed histories with reuse off before relying on it, particularly with geometric stiffness and committed-stiffness damping. [OpenSeesPy Linear algorithm](https://openseespydoc.readthedocs.io/en/latest/src/linearAlgo.html). [OpenSees SuperLU solver implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/system_of_eqn/linearSOE/sparseGEN/SuperLU.cpp).

An isolated Case 3 ULS Kobe XY diagnostic used 15 steps at 0.01 s with the same experimental factor-reuse and vector-reaction settings on both backends. Native transient solve took 22.36 s with UmfPack and 9.68 s with SparseGeneral; complete case times were about 155 and 141 s. All 184 recorded channels agreed at every step within `1e-8 + 1e-6 × channel peak magnitude`, using each channel's exported units. The largest signed base shear discrepancy was below `4e-11 kN`. The model used the historical gross shell policy. The timing and numerical comparison cover the 0.15 s interval only.

Each linear and nonlinear case now records when NBC §5.2 gravity was frozen and whether the four signed static IS 16700 §7.2(d) artifacts were reported. Where saved runtime and model inputs are available, the runner recomputes the ULS fingerprint and lists stale signed cases. A matching static fingerprint establishes artifact identity. The signed-state transfer status is explicitly unverified. Linear case results also record the wall stiffness policy used by the builder. When that policy is `LEGACY_GROSS_SHELL`, use the run for numerical diagnostics pending an effective-stiffness model check under NBC §3.4/Table 3-1. Applying the tabulated wall EI factor to the entire shell constitutive matrix would also affect deformation mechanisms beyond the code's flexural quantity. [NBC 105:2025, printed p. 19, PDF p. 39](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39).

## 2026-12-22 — component recorder and the modal route

`component_transfer` in the configuration (`off` or `every_step`; checkbox **Record component demands and load transfer…**, on by
default for a model in kN and m) records every beam, column, pier, coupling beam, brace, diaphragm and support at each step through
[component_history.py](../shared/component_history.py.md). `component_transfer_history_step_s` limits the rows of the binary history;
the peaks always use every step. The files are listed in the recorder index of the case.

The button **All records in minutes…** opens the [modal time history](../ui/modal_history_gui.py.md) (launcher 45), which gives the
same linear response for all eight pairs from a response spectrum run. Direct integration remains the reference for the check and for
a model with elements that are not linear.
