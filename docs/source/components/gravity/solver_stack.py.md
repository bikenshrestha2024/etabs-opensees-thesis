# solver_stack.py — source documentation

**Python source:** [components/gravity/solver_stack.py](../../../../components/gravity/solver_stack.py)

The verified static wall-edge caller may pass constraint handler arguments and a per-node reaction callback. The same callback supplies the gravity equilibrium check and gravity response records. The caller checks interpolation compatibility before freezing gravity. [Native gravity workflow](native_edges.py.md)
**Git baseline content SHA:** 0e62584ef3dfa1847c399e042b0ad51313e9ba5b
**Subsystem:** Gravity-load and support equilibration
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the gravity implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-15 numerical-input safety review

`run_gravity_stage` now rejects non-finite applied vertical loads and non-finite equilibrium tolerances *before any solver call*. Previously `float("nan")` bypassed comparisons such as `<= 0` and `error_percent > tolerance`, which could let an invalid gravity-equilibrium result appear successful and freeze gravity loads. No acceptance is now possible with a NaN/Inf source magnitude or tolerance. The source must still carry independent gravity load and reaction provenance; a finite value is not evidence of correctness.

`run_static_analysis`, `configure_nonlinear_static`, `run_gravity_stage` and `run_transient_analysis` share exact-positive-step-count validation instead of silent `int(nsteps)` truncation. Integral `int`, ASCII decimal text (such as `"20"`) and integral floats are retained for compatibility. Booleans, negative/fractional/nonfinite values are rejected before solver setup. `run_transient_analysis` additionally refuses non-finite or nonpositive `dt`.

Regression `tests/test_solver_numeric_input_contract.py` uses a call-recording fake solver to ensure failed inputs generate **zero solver calls**, and verifies accepted transient call signatures. These checks do not repair the first-step 3D wall nonfinite response or validate native nonlinear convergence; native full-case time history remains `NOT_VERIFIED`.

Independent *output* acceptance now also refuses non-finite **summed support reaction**, non-finite resulting equilibrium percentage, and non-finite vertical displacement sampled from requested model nodes before calling `loadConst`. Previously, `error_percent=NaN` made the `error_percent > limit` failure condition false and could mark physically undefined gravity as passed. This safeguard is separate from input validation. Regression tests inject NaN into `nodeReaction` or `nodeDisp` while making the fake solver report convergence, then assert that the gravity load case cannot be frozen. Actual 32/76/97 foundation reactions and OpenSees shell load transfer are still not verified.


## 2026-12-01 — solver routing and load-purpose wording in the docstrings

`configure_analysis_mode(ops, mode, stage=...)` routes `LINEAR_ELASTIC_CHECK` to `configure_linear_static` (stage `static`) or to `configure_nonlinear_transient` with algorithm `Linear` (stage `transient`), `NONLINEAR_STATIC` to `configure_nonlinear_static`, and `NONLINEAR_NLTHA` to `configure_nonlinear_transient`; a mode and stage that do not match raise `ValueError`. With `adaptive=True`, `run_gravity_stage` halves the LoadControl increment after a failed step until it would fall below 1/128 of the initial increment, then raises.

`run_gravity_stage` chooses no combination factors: the applied load level comes from the caller's load patterns. The primary full-gravity comparison case is 1.0 D + 1.0 L including assigned roof live (`GRAVITY_1.0D_1.0L`); NBC 105:2025 §5.2 Table 5-1 seismic weight is a separate accounting purpose and never a gravity factor. The `[GRAVITY] PASS` line means only that the summed support Fz matches the applied total within the tolerance. For the seismic cases ESM, MRSM, LTHA and NLTHA the seismic weight and mass follow NBC 105:2025 §5.2 Table 5-1 (dead 1.00; storage live 0.60; other live 0.30; roof live 0.00 where that Table 5-1 classification applies). That Table 5-1 seismic-case load is a different declared purpose from `GRAVITY_1.0D_1.0L` (contract B1, B2, B3): label it separately, never as `GRAVITY_1.0D_1.0L`, and never apply the 1.0 D + 1.0 L benchmark or the seismic weight fractions interchangeably. See [the physical-model contract](../../../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md). Documentation only; behaviour unchanged.


## 2026-12-22 — one factorisation for elastic models

`ELASTIC_SOLVER` (SparseGeneral with partial pivoting, ModifiedNewton `-factoronce`) and `ELASTIC_STEPS` (5) are the
settings for models with elastic elements and P-Delta frame transformations. Only the small geometric term changes between
load steps, so the first tangent is kept; the `NormDispIncr` 1e-8 test is unchanged. `run_static_analysis` accepts an
algorithm with options, and repeats a step with Newton when such an algorithm does not converge. Do not use the preset for
fibre, hinge or damper models. Evidence: [speed and tolerance](../../../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md);
test: `tests/test_elastic_solver_preset.py`.
