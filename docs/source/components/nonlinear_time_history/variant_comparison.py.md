# variant_comparison.py — implementation guide

**Source:** [components/nonlinear_time_history/variant_comparison.py](../../../../components/nonlinear_time_history/variant_comparison.py)
**Source blob SHA:** cf469f3355b250b6f7df1233145ccd227ea6108b
**Workstream:** 06 M0–M6 source-matched comparison.

## Input contract and failure gate

Use the module's exact function docstrings and the corresponding stage guide under docs/programs. All data are kN-m-s model units unless source quantities explicitly say mm, MPa or g. Nonfinite, missing, mismatched or unapproved inputs must block the relevant analysis rather than be interpreted as zero.

## Provenance and cited method

NBC 105:2025 is governing seismic basis (DUDBC). Wall model formulation: Kolozvari et al. (2023), https://doi.org/10.1016/j.engstruct.2023.116700. Research device context: Korkmaz & Kircil (2026), https://doi.org/10.3390/buildings16040711. Only cite the relevant physical domain: these papers do not validate this specific building.

## Verification

Unit test: tests/verify_variant_comparison.py. This is a solver-free input/response behavior check. A successful test cannot establish true nonlinear wall convergence, experimental calibration, structural performance or device approval. Native OpenSeesPy and source ETABS comparisons must still be run.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../00_THESIS_ACCEPTANCE_GATES.md)


## 2026-11-04 eight-pair NBC response aggregation addition

The ULS and SLS outputs now retain both `maximum` of all orientation-cases AND a separate `nbc105_aggregate`, which for **8 complete pairs** is an **AVERAGE of each event's governing XY/YX demand**. `response_per_pair_governing` uses the larger of XY/YX for each event as a documented conservative engineering orientation rule; review this interpretation separately from literal NBC §9.3.3 wording. All eight pairs and all sixteen orientation records (8 pairs × XY/YX) per state and variant must be complete, source-hash matched and finite. Exactly-seven suite remains interpretation-required; do not call a mixture of failed runs a full suite. Review the complete JSON schema [Stage 37](../../../programs/37_SOIL_C_NLTHA_JSON_SCHEMA.md).

## V24 — no forged full-duration variant aggregation (2026-11-15)

`compare_completed_cases()` now applies the duration and provenance checks already used by the 224-case completion scanner: each input completion gate must have a finite positive source/requested/achieved duration matching within 1e-7 seconds and an integer accepted-state count of at least 2. Every model-export and paired-ground-motion SHA256 must be 64 hexadecimal characters; invalid or missing/nonfinite metrics raise a deliberate `ValueError`. A `full_record_completed=true` flag alone is no longer sufficient to qualify a case for M0–M6 comparative metrics. This is a solver-free evidence contract, **not** verification that the raw accepted-history CSV or source-record SHA actually matches the claimed values. Independent native verification remains mandatory. Regression: `tests/verify_variant_comparison.py`.

Comparisons normalize validated numeric metrics once without changing the input summaries. Matched variant cases must also agree on source duration within 1e-7 s.

## 2026-11-29 — orientation duration identity

The same paired motion within one limit state must have matching full-record duration for XY and YX, in addition to matching source hash. Cross-variant duration equality by itself could accept a consistently shortened YX history across all seven variants. The comparison gate now rejects orientation duration differences using its existing 1e-7 s tolerance, after each case's source/requested/achieved duration validation. ULS and SLS remain independent; no change to aggregation, spectra, integration time step, gravity, or solver tolerances. Solver-free tests do not establish raw history authenticity or native completion.


## 2026-12-01 — reuse validated M0 aggregation reference

After all existing manifest, case-set, provenance, duration, finite-channel and metric checks, compute fixed reference maxima and paired M0 aggregation once per limit state and metric. Reuse the sorted pair IDs, since exact case-set equality has already been checked, and compute pooled M0 maxima once. Original per-variant order, max tie handling, sorted pair summation, percentage arithmetic, output schema and separate ULS/SLS rules remain unchanged. No native case, duration, acceptance gate or source evidence is modified. Exactly seven pairs remains interpretation-required.

Executed local CPython 3.13.5 isolated transcribed aggregation benchmark: 7 variants × 2 states × 8 pairs × 2 orientations × 7 metrics; seven alternating timing pairs, 100 evaluations per timed run, medians 1.119109 ms to 0.593107 ms (1.887×). Exact serialized output on all runs and 100 additional seeded cases spanning 3, 6, 7, 8, 16 and 32 pairs with randomized insertion order and signed zeros. Peak traced allocations 68,400 to 66,928 bytes (separate tracemalloc runs, prebuilt fixture excluded). The benchmark does not include input validation, JSON IO, native analysis or total workflow time. Raw measurements: `engineering/agent_edits/2026-12-01/variant-baseline-aggregation.json`. Additional production regression checks full public comparison output; CI pending at creation.

## 2026-12-04 — protect model export destinations
The report path is checked against referenced model exports, including manifest-relative and legacy working-directory-relative paths, before reading summaries. Existing manifest and case-summary protection is retained. This is not independent validation of model bytes or hashes. Aggregation unchanged. Regression: `tests/verify_variant_comparison.py`.

## 2026-12-06 — completed-case and excitation consistency (Module 33)

Require the existing exploratory writer's outer `status=COMPLETED_EXPLORATORY_RECORD`, `diagnostic_excitation=XY` (simultaneous two-component input, independent of XY/YX orientation), and completion gate's Boolean `time_monotonic=true` before aggregation. Contradictory, missing or malformed declarations fail closed even when the other nested completion flags look valid. Older incomplete summaries remain historical evidence and are not automatically upgraded. All duration, source SHA, case matching, metric, aggregation, and research-only approval checks remain unchanged. This verifies declared summary consistency only, not raw recorder contents, actual applied commands, model bytes or native convergence. Regression: `tests/verify_variant_comparison.py`.
