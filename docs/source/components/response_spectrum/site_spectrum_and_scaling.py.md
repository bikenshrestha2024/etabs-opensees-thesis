# site_spectrum_and_scaling.py — source documentation

**Python source:** [components/response_spectrum/site_spectrum_and_scaling.py](../../../../components/response_spectrum/site_spectrum_and_scaling.py)
**Git baseline content SHA:** bcdbcf14c5dc7e6a7c8c6164df105f92c32e9724
**Subsystem:** Modal response spectrum and NBC scaling
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the response_spectrum implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-23 — selected-source NBC adopted period synchronization

The standalone site-spectrum GUI previously called generic populate_site without an export folder, so it could load a legacy default or leave NBC-adopted T1 X/Y blank even when MRSM had the right source-matched values.

launch_spectrum_gui(parent, folder) now accepts the active export folder. The main ETABS→OpenSees workflow passes its current selected export, and the site-spectrum tool provides a source path, Browse, and Refresh periods. A standalone launch does not import a guessed default folder. populate_site() calls the same mrsm_period_defaults() used by Model MRSM.

Period semantics remain distinct:
- T1_X/T1_Y: NBC §5.1.3 adopted design periods; min(Rayleigh, 1.25 × empirical) or explicitly attributed source/state-matched workbook references (research comparison only when fresh Rayleigh evidence is unavailable).
- Tn_X/Tn_Y: periods of first modes reaching 90% directional cumulative modal mass, drawn only from a model-SHA/state-matching saved modal result.
- No eigenperiod is substituted for adopted T1. Missing evidence leaves fields blank with diagnostic explanation; neither a successful modal run nor a ZIP proves ETABS physical equivalence.

No building solver is run by this UI. Regression: tests/test_site_spectrum_period_autofill_20261123.py.

## 2026-12-01 — period-batched Newmark oscillator diagnostic

The independent linear SDOF periods can be advanced in parallel with NumPy array operations, without changing chronological integration, Newmark beta/gamma, damping, initial state, common free-vibration tail, force arithmetic or output period order. The ordinary one-dimensional path with at least 32 periods uses batching; original scalar recurrence remains for small sets, nonfinite or exceptional numerical ranges and custom NumPy error modes. Guards are implementation performance choices, not additional NBC eligibility limits. No new dependency. No change to candidate factor or source accelerograms. The calculation is not an MRSM building solver or a native validation.

Executed local benchmark of the manually transcribed original and batched recurrence (CPython 3.13.5, NumPy 2.3.5, random default_rng(1928) normal acceleration, standard deviation 0.15 g, 3000 samples, dt=0.01 s, 100 periods from 0.36 to 6 s, damping 5%, gravity 9.81 m/s², same tail). Three timing pairs gave median 668.378 ms → 73.771 ms (9.06x). All ordinates were bitwise equal; 60 additional seeded differential cases (30 small sets and 30 batched-size sets) also matched. These are synthetic recurrence timings, not the full public function, native solver or GUI. Peak memory not measured. Production differential tests exercise the dispatcher, original fallback, invalid-input checks, order and duplicates. See the agent edit record for raw timings and digest. CI pending.

## 2026-12-02 — reuse invariant Newmark time-step coefficients

The existing batched SDOF diagnostic computes four time-invariant predictor/corrector factors once per call, preserving their original left-to-right multiplication order, float64 state arrays, sample chronology, denominator, damping, period order, free-vibration tail and peak reduction. The scalar fallback, public API, NBC 105:2025 R10 target and scale-factor logic are unchanged. No new dependency or building solver modification.

A manually transcribed A/B recurrence benchmark in CPython 3.13.5 / NumPy 2.3.5 used 3000 seeded normal samples (default_rng(1928), 0.15 g), 3000 zero tail samples, 100 periods 0.36–6 s, dt=0.01 s, damping 0.05, g=9.81 m/s². Fifteen alternating timings: median 49.911 ms before and 49.134 ms after (~1.016x, 1.56% lower). The effect is small and may vary by machine. The output bytes matched (SHA-256 054635210933b41d7cbc3c2f52dea2e4e51099c0c808df54d1c5dbc7f5c784a0). Sixty additional seeded differential workloads matched bit-for-bit. No reliable memory improvement claimed. A more complex in-place scratch-buffer alternative was rejected because peak traced allocations increased. These are transcribed synthetic kernel results, not production-import or native Windows benchmarks. Existing regression tests are extended with long-record and zero-record exact comparisons; CI and native execution remain pending.

## 2026-12-04 — Stage 32

Direct shared record parser avoids the unrelated linear-runner import. Guard nonfinite/invalid dt, periods, acceleration and target/candidate values, and refuse excessive free-vibration tail allocation (1,000,000 samples, software guard only). Newmark recurrence, damping and default grid unchanged. GUI delegates two-component calculation to paired audit and clears stale output on exceptions. Synthetic AT2 and mocked GUI regression; native GUI and model evidence remain open. No new performance measurement.

Owner clarification: GUI pair audit automatically recognizes registered Soil C matched sources; shows deviation statistics rather than candidate scale factors. Single matched export is rejected by the original-factor calculation. Original unscaled-record diagnostic remains separate. No new recurrence or native modification.


### 2026-12-05 — Module 20 GUI source protection

The GUI CSV export now uses the same `refuse_source_overwrite` guard as the paired JSON report, before timing/calculation and again before opening the destination. Selected X/Y input paths and existing aliases (including hard links) cannot be chosen as derived CSV output. CSV schema, UTF-8 BOM, 9,608 rows, spectrum arithmetic and candidate factors are unchanged. The check does not provide a filesystem lock or protect arbitrary unselected files; concurrent path replacement is not fully excluded. Regression exercises the actual GUI callback with simulated dialogs and synthetic files. The isolated transcribed-method reproduction failed before the guard and passed afterward (two tests); full candidate CI and native GUI execution are separate. No measured performance improvement or project spectrum/record approval is asserted.
