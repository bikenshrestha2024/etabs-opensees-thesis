# P0 FVD reference binding — 2026-12-10

Editor: ChatGPT (GPT-6.2); baseline 4cf298f39527c2915782976456adca4fa47fb3b0. Scope: existing lot planner, existing Storey 3 FVD candidate, tests and guide only. Source EDB and native model not changed; 32 physical supports and 44 wall-mesh points retained; full gravity and NBC seismic mass remain distinct. Private current export and Windows environment unavailable.

Ruling: choose the L011 single published tuple for an inactive reference candidate rather than mixed analytical sizing — preserves source provenance and no automatic parameter transfer. Ruling: use the same production validator in readiness — closes the false-ready condition without changing activation policy. Cost if wrong: candidate regenerated after reviewed sizing, no active change. Source evidence: five PDFs opened; L011 Table 6 matched canonical registry. L001 vertical discontinuity; L125 support-stiffness and amplification; L058 separate layouts; L172 energy and hybrid layout. No new literature registry constants.

Verification: isolated copy of original readiness function failed the reference-only false-ready regression (1 failed); isolated amended function with the relevant FVD validation branch passed (1 passed). This is not a full repository test or native solver execution. Added four repository regression tests; CI pending. No subagent execution available in this session. No project-calibrated parameters, physical-weight approval, actual source hash, gravity stability or full-record results inferred. No BRB changes.


Reconciliation 2026-12-10: preserve subsequent Claude linear screening and periphery work on main; write L011 as `lot2_fvd_l011_reference.json` instead of overwriting the current candidate. Prior isolated test and PR CI evidence applies only to original revision; fresh integration CI required. No new native execution.
