# plot_utilities.py — source documentation

**Python source:** [components/ui/plot_utilities.py](../../../../components/ui/plot_utilities.py)
**Git baseline content SHA:** ece69d0880f43cc38c63af8c5ae87837364938f7
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-12-01 — reuse critical gravity end-action rankings

The critical preview plots and critical PDF formerly performed the same stable sort of the source force rows independently for every action pair. Reuse the first 24 original rows in a report-local cache; retain the exact ranking key, tie order, nonfinite-value behavior and row identities. The full-pages PDF still iterates every original row in the original order, with the original 24-row page size. Source data, force units, signs, plot labels, file names and numerical results are unchanged. This assumes that the source force list remains fixed during synchronous figure creation; cache lifetime is one report.

Local CPython 3.13.5 benchmark of manually transcribed selection/pagination kernels, not full rendering: 14,262 synthetic rows, six force pairs, seven alternating pairs. Critical selection median 35.003 → 17.286 ms (2.025×); full-pages selection 19.093 → 18.876 ms (1.011×, small difference not a robust gain). Exact row identity/order on all runs; 200 additional fixtures checked both modes (400 exact serialized comparisons), including signed zero, ties, NaN, infinity and empty records. Peak traced Python allocation, excluding source fixture: critical 669,336 → 668,120 bytes; full-pages 914,046 → 918,224 bytes. No measured PDF/PNG rendering or native model speedup. Raw timings, fixture and fingerprint: `engineering/agent_edits/2026-12-01/gravity-critical-action-reuse.json`. Production regression: `tests/test_gravity_critical_action_reuse.py`; CI pending at creation.
