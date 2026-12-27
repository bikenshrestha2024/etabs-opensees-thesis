# model_analysis.py — source documentation

## Reusing the elastic modal basis

On explicit `share_modal_basis: true`, one call to run_model_spectrum retains the X elastic domain, verified supports, gravity preload, full eigensolution and initial reaction reference for Y. It checks the model and configuration hashes again before Y. The Y modal folder identifies X as the source. The second direction still starts with a zero spectrum and computes its own participation, accidental torque, modal response, CQC, drift, base shear scaling and recorders. The initial reaction vector must be preserved because OpenSees keeps the previously computed reactions until the next reactions call.

This relies on an unchanged elastic system in one worker. No cross-worker reuse, file-based mode restoration, history reuse or reduction in the requested mode count is involved. Confirm against independent X and Y solves by comparing all six sets of CSVs in both limit states. See [stage selection](../model/headless_stage_runs.py.md).

**Python source:** [components/response_spectrum/model_analysis.py](../../../../components/response_spectrum/model_analysis.py)
**Git baseline content SHA:** 03da0dd6173126200f166bfaf2d7023a25bd556f
**Subsystem:** Modal response spectrum and NBC scaling
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the response_spectrum implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

When the current assembly manifest marks the export blocked, a new MRSM run stops before loading OpenSees, opening the storey CSV, or creating its result directory. Review the assembly failure in `OpenSees_Complete_Export_Report_V118.json`. [Assembly publication and retry](../model/assembly.py.md#publishing-model-data-and-storey-files)

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-12 visible run and export workflow

The existing per-case `CaseLedger` remains authoritative. A top-level status field and indeterminate bar now report **READY / RUNNING / EXPORTING / EXPORTED / COMPLETED / FAILED / REVIEW REQUIRED** and on reopen show the stored `MRSM_Batch_Status_V151.json` completion count. Each stage status is written through the Tk UI thread. Numerical completion is not NBC design acceptance. Preserve model source state, six-case X/Y E0/Eplus/Eminus output, 76-source-supported production baseline pending original six-DOF restraint review, and full selected-model hash in ZIP.



## 2026-11-15 MRSM root-source consistency

`OpenSees_Model_Response_Spectrum_V132.py` is an exec-loaded compatibility facade. When this module computed `Path(__file__).parents[2]`, it could point outside the active checkout or exported runtime instead of the folder containing the authoritative project-input code. `_runtime_repo_root()` now derives the project root from `_component_source` under the facade, or from this component source's own `__file__` when imported normally. The existing current-EDB/workbook, ULS/SLS and spectrum checks remain in force; this patch changes only folder context, not seismic coefficients, modes or solver loads. Native UI/ETABS equivalence remains unverified.

## 2026-11-22 — MRSM source foundation and seismic mass case selection

The MRSM GUI now offers `PHYSICAL_32` primary and explicitly diagnostic `SOURCE_76` / `WALL_BASE_97`, as well as `SOURCE_DISTRIBUTED` (default) / `STORY_LUMPED_NBC` (opt-in dynamic mass modification). Both choices are recorded in case configuration, passed to the **same shared** `components/model/assembly.py::build_complete_model` owner, and the returned actual source support tags and profile are independently checked with `components.model.support_case_contract.require_runtime_support_case` before modes and response spectra. Native EDB, source analytical MPC mapping, ETABS elastic stiffness and original end-zone equivalence remain independently NOT_VERIFIED; a high-rise MRSM code-design PASS additionally needs §7.4 CQC/SRSS combination, §7.5 scaling and accepted geology/site evidence.

## 2026-11-22: executed MRSM support/mass identity attached to results

Each new MRSM case result now records actual `support_case`, `seismic_mass_policy`, and `support_case_evidence` obtained after the model builder's runtime verification. The assembled *geometry* model SHA alone does not encode the selected 32-versus-76-versus-97 physical restraints or modified dynamic mass operator. Existing six-case ULS review packages created before the change are preserved, but marked incomplete execution provenance when compared with the primary 32-support reference. Reanalyze from the refreshed exact same source EDB/runtime to obtain genuinely identical model-basis ETABS/OpenSees comparisons.


## 2026-11-23 — MRSM reopen identity and numerical-evidence gate

The original `launch()` counted `COMPLETED` rows in
`05_MRSM/MRSM_Batch_Status_V151.json` on reopening without matching
the current `OpenSees_Complete_Model_Data_V118.json`, selected ULS/SLS,
32/76/97 support profile, source-distributed/floor-lumped mass, periods,
hazard configuration or stored per-run numeric outputs.

New `mrsm_input_signature(fields)` hashes the exact UI input selection,
including selected gravity profile, seismic mass/support policy, ULS/SLS,
soil, hazard, spectral/period parameters and modes. It is **not** an EDB
or workbook fingerprint. `review_saved_mrsm_batch(...)` checks the
latest stage ledger's model SHA, state and input digest, requires an exact
canonical `05_MRSM/RUNS/<state>/<case>/<run-id>` directory and valid
`CASE_MANIFEST.json` with `COMPLETED_SOLVER_ONLY`, then reopens the
six X/Y E0/Eplus/Eminus actual `MRSM_Results_V132.json` cases using
the existing `validate_mrsm_case_output()`. Missing or mismatched
evidence reports `LEGACY_UNVERIFIED`, `SOURCE_OR_INPUT_MISMATCH`
or `NUMERIC_EVIDENCE_INCOMPLETE`, with zero verified saved numeric
cases; the older process-row count remains visible.

The GUI saves provenance into its stage ledger and copies a snapshot to the
unique run's `06_REVIEW` folder. The worker captures source SHA before
launch and rejects a model JSON changed during processing. A runtime
model/SHA/period/analysis result match is still **not** native ETABS
equivalence, actual Vs30 geotechnical verification or NBC design approval.

**Remaining:** exact EDB and workbook source hashes, original mass,
constraints and wall-edge force transfer; independent 32-support cut
comparison, modal CQC/scaling/drift and nonlinearity. This software
change does not alter spectrum equations, stiffening, damping, mass,
support selection, gravity/P-Delta preload or calculated responses.


### Nonblocking saved-run readback

`launch()` now performs only an inexpensive existence check before showing
the MRSM window. It reviews large saved JSON response files on a background
thread and schedules the status label update through `win.after` on the
Tk UI thread. The initial label is `CHECKING SAVED RUN`. If an analysis
input changes while this runs, or a new analysis starts, the earlier
saved numeric-review message cannot overwrite the new state. Any later
edit to a currently displayed saved-review selection invalidates that
label. Synthetic AST regression:
`tests/test_mrsm_reopen_source_gate.py::test_saved_numeric_readback_does_not_block_tk_launch_thread`.
The user does not need to wait for a large historical result to open the GUI.


### Saved numerical support/mass operator identity

The optional `validate_mrsm_case_output(..., expected_support_case=...,
expected_mass_policy=...)` contract now checks **every** X/Y E0/Eplus/Eminus
saved result for the executed `support_case`,
`support_case_evidence.selected_profile`, and
`seismic_mass_policy`. A matching `model_sha256` is not sufficient
to establish identical 32/76/97 runtime restraints or distributed versus
floor-lumped dynamic mass. The saved-run reopen gate and new-run
completion checkpoint pass both selected values to the same validator;
older unrelated callers may omit them for historical comparison.

This is a source-identity check only. The native wall mesh-edge MPC,
generalized mass, six-component foundation cuts, stiffness, ETABS
modal participation, CQC combination and code acceptance still require
independent numerical validation. Red regression at `24498fe9`: one
new test failed on a tampered support case while 1,781 prior tests passed.


## 2026-11-23 — MRSM support-reaction recorder consistency

After building its active model, MRSM previously verified the selected
32/76/97 solver support profile, but **reselected reaction nodes from the
raw `data['supports']` export**. That source dictionary may contain
76 mixed physical-foundation and shear-wall mesh point IDs while
`PHYSICAL_32` is the live solver model. `run_model_spectrum` now
reuses the centralized `components.model.support_case_contract.
solver_reaction_support_tags(built, selected_support)` for the
`nodeReaction` modal baseline, incremental reaction envelopes and
CSV output node labels. The exported original source mapping remains
untouched and is not used to decide supported solver nodes.

The correction **does not imply** that OpenSees and ETABS reactions match:
the 32 real foundation pointwise gravity residual, wall shell
edge/MPC transfer, omitted/verified rigid offsets and independent
six-component common-cut comparisons remain open. See
`docs/validation/20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md`.
Generalized MRSM inertia terms still read the serialized source
`nodal_mass`; if `STORY_LUMPED_NBC` changes the executed mass operator,
a source-matched native/generalized-mass audit is required before
using those responses for engineering decisions.

Synthetic regression: `tests/test_shared_solver_support_recovery_20261123.py`.

### Declared structural systems by axis

NBC 105:2025 §5.3.4 requires the factors appropriate to each resisting system
when the systems differ by axis. Stage 13 still uses one scalar `rmu`, `omegau`
and `omegas` set for the modal ordinates, ESM reference shear and ULS drift
amplification. The current GUI and workbook input each supply a shared set.
[Issued NBC 105:2025, printed pp. 31–32](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=54)

Programmatic callers can declare exact Table 5-2 row numbers through
`structural_system_rows`, for example `{"X": 19, "Y": 19}`. The runner stops
before solver startup if the declared rows differ or the scalar factors do not
match the shared row. A valid declaration is included in the input fingerprint
and every case result. When reopening with a declaration, saved numeric cases
must carry the same rows. Existing inputs without a declaration retain their
scalar fingerprints. Per-axis factor propagation and a GUI system declaration
are outstanding. This software check does not establish an actual building's
system classification or qualification for the selected factors.

## 2026-11-30 — case-bound nodal envelopes
Each newly saved MRSM case includes the SHA256 of its actual deformation JSON and the envelope records the assembled model SHA. The existing six-case numerical output gate checks any declared envelope digest with the shared report reader. Older numerical-only results are not retroactively rewritten or certified; their unbound deformation evidence is separately labeled by the report. No numerical solver or seismic load policy changes.


## 2026-12-01 — reuse source floor membership across MRSM modes and eccentricities

The assembled source coordinates and sorted diaphragm elevations are unchanged during one axis run. Previously the centered and signed eccentricity cases repeatedly scanned every source node for each floor and mode, separately for modal inertia forces and eccentric torque. The new private helper computes the exact original lower-floor selection and two-sided 1e-7 m predicate once per axis, returning ordered immutable tag tuples; both existing force and torque loops reuse those memberships. No node mass, native eigenvector query, numerical summation order, torque formula, CQC expression, mode count, force scale, drift or response output schema is changed. The generalized-mass loop continues to read all source nodal masses for every mode. The force loop only reads mass for selected members after that full-mass pass, rather than rereading nonmembers. Empty and overlapping floor groups retain the original behavior. No cross-case/disk cache, no change to source-distributed versus story-lumped mass policy, and no new claim of correct native mass operator. This is an exact reuse of the existing geometric membership, not a new NBC mass allocation method.

Executed local isolated benchmark (Python 3.13.5 Linux): 11,097 sorted node tags, 25 floors at 3.8 m, z elevations sampled with random.Random(7821).choice([.95*i for i in range(101)]) per node, base 0. Original membership predicate copied verbatim from the torque loop, versus proposed tuple preparation and reuse. Simulate 120 membership passes (40 modes times three eccentricity cases) for one axis; original creates the full lists each pass, optimized builds once and iterates the prepared lists per pass. Three alternating repetitions; median 4.152696394 s original, 0.036012609 s prepared including setup, 115.312x isolated membership operation. All ordered memberships matched exactly (10,997 member entries; base-excluded nodes unchanged). Input setup excluded from timing; peak memory not measured. Does not benchmark native queries, force arithmetic, CQC, model building or complete MRSM. Raw timings recorded in agent edit ledger. Do not apply this ratio to total runtime. Actual native source EDB/workbook unavailable.

Regression in tests/test_mrsm_canonical_output_v4.py covers exact boundary/tolerance predicate, duplicate-elevation groups, empty and changed geometry, signed modal force sum and eigenvector query order on mock data. Normalize the four public docstrings for the affected runner and shared spectrum wrappers; no changes to their CQC or spectral expressions. Native modal/mass equivalence, full-run Windows performance and engineering acceptance remain NOT_VERIFIED.


## 2026-12-01 — invariant MRSM eccentricity properties

Within an assembled axis run, lazily prepare source floor breadth and the original ordered mass sum when the first nonzero accidental-eccentricity case reaches its first mode. Reuse these immutable per-floor properties across that axis's signed eccentric cases; centered cases do not prepare them. Keep the original membership, coordinate filtering, breadth expression, sum, sign and multiplication order, native eigenvector call order and torque accumulation. No solver, modal frequency, CQC, force scaling, drift, load/mass policy or support change. Malformed later-floor geometry can fail before earlier-floor eigenvector queries in the first eccentric mode. No persistent or cross-axis cache.

Executed local CPython 3.13.5 benchmark of manually transcribed torque kernels using fixed synthetic source data (25 floors, 160 nodes/floor, 40 modes, X/Y, +/− eccentricity). Five alternating timing pairs include property setup; median 220.097 → 3.220 ms (68.34×), all 160 outputs matched exactly using float.hex(). Mock eigenvectors were dictionary lookups; this is not native query timing, full MRSM speed or engineering acceptance. Peak memory not measured. Raw measurements and fixture specification: `engineering/agent_edits/2026-12-01/mrsm-eccentricity-properties.json`. Production differential tests in `tests/test_mrsm_eccentricity_properties.py` cover exact results, query order, fresh source state and empty geometry; CI pending at commit creation.


## 2026-12-02 — invariant MRSM floor-edge geometry

Prepare ordered source edge offsets and storey heights lazily at the first modal edge evaluation per assembled axis. Reuse only immutable geometry across modes and centered/signed eccentricity cases. Preserve the source node filtering, min/max edge order, upper/lower displacement query sequence, rotation signs, subtraction, division, response sign and base zero. No modal response caching, CQC, scaling, stiffness, mass, support, tolerance or acceptance changes. Malformed later-floor geometry may fail before earlier-floor displacement queries in the first evaluation; no persistent cross-axis cache.

Executed CPython 3.13.5 Linux transcribed edge-kernel benchmark: 25 floors × 160 source nodes, 40 modes, X/Y, three eccentricity cases, 240 evaluations of 50 edges. Five alternating timing pairs including geometry setup: median 192.541 → 6.498 ms (29.63×). Exact serialized outputs for all pairs, plus 1,200 differential comparisons across 100 random geometries with exact float.hex and mock displacement query sequence. Peak traced allocation 404,677 → 407,248 bytes (+2,571 bytes, excluding prepared inputs). Mock displacement calls are dictionary lookups; no native solver/full MRSM speed claim. Raw measurements and fixture: `engineering/agent_edits/2026-12-02/mrsm-edge-geometry.json`. Production regression: `tests/test_mrsm_edge_geometry.py`; CI pending at creation.


## 2026-12-02 — reuse fixed source floor-shear masses

Prepare the ordered source node/mass pairs lazily at the first modal floor-shear evaluation in each assembled axis. Reuse only the source float conversion, retaining original membership, missing-mass zero default, all native eigenvector queries and their order (including zero-mass nodes), multiplication sequence, sequential additions and cumulative-shear operation. No change to generalized mass, eccentricity torque, modal combination, scaling, solver or physical acceptance. Source mass mapping must remain stable within the axis; malformed mass values may fail before earlier-floor eigenvector queries. No cross-axis cache.

Executed local CPython 3.13.5 transcribed kernel benchmark: 25 floors × 160 nodes, 40 modes × 3 cases for one axis, 480,000 node evaluations. Five alternating timing pairs including preparation: median 212.590 → 70.952 ms (2.996×). Exact serialized results on all pairs; 200 additional fixtures, 1,600 exact float.hex and query-order comparisons. Separate traced peak allocations 109,541 → 343,520 bytes (+233,979 bytes), excluding inputs. Benchmark uses synthetic string masses and mock eigenvector dictionary lookup, not native solver or full MRSM timing; speed depends on source mass types and native query cost. Raw samples and reproducible fixture: `engineering/agent_edits/2026-12-02/mrsm-floor-shear-masses.json`. Production regression: `tests/test_mrsm_floor_shear_masses.py`; CI pending at creation.

## 2026-12-03 — canonical bounded-memory file fingerprints

The changed file digest call sites delegate to `components.shared.file_hashing.sha256_file`. Exact SHA-256 of raw file bytes, path guards, comparison order, checks before and after execution and existing failure handling are retained. In-memory encoded-input hashing and reads needed for JSON parsing remain distinct. No cross-case fingerprint cache, stale-source reuse, solver or engineering calculation change. The canonical helper's transcribed body was timed locally on a deterministic 44,724,480-byte synthetic file (not a project model): median 39.857 to 29.891 ms, peak Python allocations 44,729,018 to 275,872 bytes, exact digest equality on every trial. This measures standalone hashing, not full-module or native analysis execution. Evidence: `engineering/agent_edits/2026-12-03/mrsm-gravity-input-fingerprints.json`. Existing provenance and regression tests must pass fresh CI before integration.


## 2026-12-05 — Module 23 saved response integrity

The six-case saved-output gate now recomputes the required force scale from its stored ESM reference and raw MRSM base shear through the existing Clause 7 owner, and checks it against the recorded scale (relative tolerance 1e-6, absolute tolerance 1e-9; software consistency tolerances, not NBC acceptance limits). The independent raw-times-scale check remains. A required story identifier, shear, displacement or drift cannot be null or Boolean. Valid results, legacy optional fields, source SHA checks, runtime mass/support selection and six-case requirements remain unchanged. No change to the numerical solution, missing-mass gate, modal ordinates, damping, force combination, ULS drift amplification or displacement scaling. A saved-file consistency pass does not establish physical validity or code acceptance.

## 2026-12-05 — explicit adopted-period evidence refresh

The MRSM window displays the last source lookup note through a Tk StringVar and provides a period-only refresh action. Both state changes and explicit refresh use the existing source-state guard, import and `mrsm_period_defaults` owner. Explicit refresh retains other manual inputs; a failed lookup clears the stale T1 fields and reports the cause. The lookup label does not certify manual period edits. No change to the NBC period equation, source eligibility, allowable fallback reference, solver or mass/support settings. Native GUI interaction remains unverified. Local Python 3.13 isolated replay of the transcribed exact callback: baseline four tests, one pass, one failure, two errors; proposed four passed. The production tests extract the actual callback and add a source-state mismatch check. CI pending at creation.
## Elapsed operation time

The MRSM log reports model assembly with gravity preload, per-case modal force recovery, CQC combination with case exports, batch plots, and review ZIP publication. The existing modal solver and Excel report timing records remain available. These durations describe software operations.

## 2026-12-21 — frame member actions per case

`run_model_spectrum` captures each frame's `localForce` at the zero-ordinate and modal states of every mode, keeps the
signed difference as internal N, Vy, Vz, T, My, Mz at five stations, and writes the CQC envelope times the §7.5 force
scale through `components/shared/member_actions.py`. The recorder index lists the two CSV files and the case result
names the JSON index (`member_actions_index`). The largest modal end-equilibrium residual of each member is reported.
[Member actions guide](../shared/member_actions.py.md)

## 2026-12-21 — shell resultants per case and the wall stiffness basis

`run_model_spectrum` captures every shell's eight resultants per mode (`components/shared/shell_actions.py`), combines
them by CQC with the same correlation matrix as the member actions, applies the §7.5 scale and writes
`<prefix>_Shell_Actions.csv` / `_Index.json` (listed in the recorder index). The result records the model's
`wall_flexural_stiffness_basis` and `wall_stiffness_factor`.


## 2026-12-22 — one recovery per mode, component transfer per case

The response of a mode is proportional to its participation, so `run_model_spectrum` recovers each mode once per direction
(at its largest participation) and scales it for E0, E+ and E−. `record_modal` of
[component_transfer.py](../shared/component_transfer.py.md) writes the CQC envelope of every component channel and an
archive of the signed modal values. Results against the previous version:
[speed and tolerance](../../../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md).

## Support recovery for P-Delta

Capture signed axial force before the first zero spectrum and retain it with the shared basis. In each mode, replace the geometric transverse term for the active elastic frames before participation and CQC. Only explicitly replaced damper hosts may be absent. Preserve raw signed support totals and end-pair corrections. The [M0–M6 check](../../../validation/20261227_HIERARCHY/SpectrumReview/README.md) reproduces the modal balance and independently combines support sums. Changed geometry, gravity, constraints or actuator assignments require a fresh solve.
