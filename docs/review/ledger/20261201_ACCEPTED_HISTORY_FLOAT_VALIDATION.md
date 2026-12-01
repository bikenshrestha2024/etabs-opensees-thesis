# Accepted history float validation review — 2026-12-01

Base main: `45c0396f454c4d949e5acba29fd3e123ef254c4b`. Reviewed source blob `14edbfbb70199262cb8e6afc270cd21ccc7a6c2e`; proposed exact blob `2eafe598fc9eba058476b890cdb155d658f420fd`. Inspected the full gate module, focused tests and call sites (linear, nonlinear and exploratory history runners, shared transient runtime, saved nonlinear performance reader). The two previously attested function bodies `verify_accepted_history` and `compare_time_step_results` retain their original executable statements; the former calls the changed row validator. The exact built-in-float path preserves the prior `float(value)` result and checks `math.isfinite` for every value. All other input types retain the original checks and exception cause. No engineering or duration acceptance rule changes.

Actual executed evidence: local CPython 3.13.5 copied-body old/new comparison on 10,000 rows, 151 values each, nine alternating repetitions, exact returned identities, 25 matching additional valid/malformed outcomes. See source guide and agent-edit evidence for raw times and fixture. Existing focused tests inspected, new differential test added. Production CI on this proposed blob remains a required integration gate; no claim that pending CI has passed. Renew only the two prior function attestations for the exact new blob, preserving previous limited AI-assisted source-review scope. No new independent semantic, physical or experimental validation.

32 physical supports, 44 mesh points; full 1D+1L including roof live separate from NBC Table 5-1 seismic weight. No source EDB/workbook available. Native Windows solver time, actual building convergence and engineering acceptance NOT_VERIFIED.

## Superseded exact-source rows (verbatim)

```csv
components/nonlinear_time_history/full_record_gate.py,verify_accepted_history,14edbfbb70199262cb8e6afc270cd21ccc7a6c2e,OpenAI_ChatGPT_GPT6_2_20261129,docs/review/ledger/20261129_FULL_RECORD_GATE_CI_REVALIDATION.md,tests/verify_full_record_gate.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
components/nonlinear_time_history/full_record_gate.py,compare_time_step_results,14edbfbb70199262cb8e6afc270cd21ccc7a6c2e,OpenAI_ChatGPT_GPT6_2_20261129,docs/review/ledger/20261129_FULL_RECORD_GATE_CI_REVALIDATION.md,tests/verify_full_record_gate.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```
