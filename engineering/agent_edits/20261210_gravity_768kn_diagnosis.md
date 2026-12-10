# Edit evidence
Model: Claude Sonnet 5.5 (session label). Date 2026-12-10. Mode SOFTWARE_ONLY.
Preflight: AGENTS.md, CLAUDE.md, physical-model contract (32 supports + 44 wall mesh points; full gravity 1.0D+1.0L differs from NBC 105 Table 5-1 seismic weight).
Changed: new components/gravity/native_reference_select.py (+tests, doc stub, README link); new docs/review/20261210_GRAVITY_768KN_NODAL_RESIDUAL_DIAGNOSIS.md.
Not changed: beam policy code (clear-length rebuild already exists); no ETABS value created; the 768 kN residual is localized, not resolved.
