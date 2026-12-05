# nonlinear_performance.py — Performance criteria and full-suite acceptance checks

**Python source:** [components/validation/nonlinear_performance.py](../../../../components/validation/nonlinear_performance.py)
**Current Git blob SHA:** 090fb77953dbcadf717e2663338df2a4522c498f
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Defines NBC-based edge drift templates, demands keyed by ground-motion pair/orientation and expected model SHA, reviewer-controlled member/device acceptance limits and suite aggregation.

## Explicit assumptions and known deficiencies
A demand row names a native nonlinear suite summary or its history CSV. The assessment matches the limit state, pair, orientation, model digest and completion, then checks the saved history through the full duration. If a demand CSV contains relative evidence paths, the GUI resolves them from that CSV's directory. Exploratory and truncated histories remain outside this assessment. The supplied NBC 105:2025 code places drift values in clause 5.5.3 while 9.3.3.1 references 5.6.

## Required thesis engineering changes
Keep thresholds, hazard level, positive limiting strength/deformation, acceptance class and citation transparent. Test exact-7-record behavior separately before deciding code interpretation. Reject incomplete histories, missing pair orientations and sources with mismatching SHA/units.

## Cited scientific context
R10; compare ASCE41/LATBSDC member criteria only when actual project acceptance basis is selected.
References are indexed in [the research source register](../../../00_RESEARCH_REFERENCES.md). Paper citations establish appropriate model context, not code validation.

## Required regression output
Unit/metadata tests, isolated material or wall benchmarks, complete solver log, model+record hashes, type-safe status, full-record duration and independent ETABS/experiment comparison. Avoid marking a case verified if any gate remains unresolved.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## 2026-12-05 — independent streaming history verification (Module 32)

The reviewed-model runner already publishes `history_completion_gate`, `analysis_dt_max_s`, and `record_dt_min_s` per case. An endpoint-only history could previously receive a supplied-criteria pass despite missing earlier/intermediate states. Require the existing gate and typed completion flags/count, retain the existing source/state identity and unique-header checks, independently revalidate the CSV using the same `verify_post_start_history` numerical clock/increment rules as the live runner, and reconcile the count, initial/first/achieved/requested/full times and increment extrema with saved evidence. The saved step bound may not exceed its declared record digitization or the existing 0.01 s maximum. Boolean and overflow scalar demands/limits/history numbers fail as invalid numeric evidence; ordinary numeric strings remain compatible. The shared helper now accepts an iterator without retaining response rows, with the same result for existing list callers. This does not independently authenticate the original waveform or recompute imported demand metrics, qualify materials, or approve a building. Legacy summaries missing the new required evidence remain not evaluated. Regressions: `tests/verify_v150.py` and `tests/test_history_run_output_contract.py`.
