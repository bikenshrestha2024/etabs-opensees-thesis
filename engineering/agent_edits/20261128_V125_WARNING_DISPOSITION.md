# V125 assembly-warning disposition register, 2026-11-28

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Files: added `docs/validation/20261128_V125_ASSEMBLY_WARNING_DISPOSITION.md` (documentation only). No code, solver, support, gravity-factor, g (9.81) or NBC ledger change. Context only: the analysis-Excel picker became lot-wise in commit 77b5589c; not touched here.

Actually inspected: the Task 3 brief and addendum; `AGENTS.md`; the physical-model contract (32 physical supports, 44 inert mesh points, 1.0D+1.0L separate from NBC 105:2025 Table 5-1); the V125 references literature note (only rows marked verified were cited, paraphrased, no quotations); the committed Task 2 reconciliation JSON; the existing lot-consistency audit for style. Recomputed from the JSON: ledger total 286,419.758 kN; dead plus 48,000 = 320,019.758 kN; gap to ETABS `1. DL + LL` 8,652.444 kN equal to the beam end-offset weight; 311,367.3139 minus 311,367.3136 = 0.0003 kN; gross minus clear beam 8,652.444 kN; potential overlap 19,358.527 kN; 768.045 / 11,988.873 = 6.41 percent. The later-run figures (clear-beam rebuild, per-support deltas, wall-mesh audit, diaphragm counts) come from the task addendum, not from a file inspected here.

Result: 11 warnings dispositioned. RESOLVED_WITH_EVIDENCE: rows 4 (aggregate only) and 9 (Dead gap reproduces). REFERENCE_CHECKED: rows 7 and 8. OPEN_NEEDS_NATIVE_INPUT: rows 1, 2, 3, 5, 6, 10, 11. Two newly visible items (per-support redistribution, native Self Weight Option versus CSI Rev. 15) listed as open.

Not established: native ETABS or OpenSees acceptance; per-support equivalence; NBC certification; nonlinear brace qualification; cause of the 768.045 kN redistribution.

Gates run: `tools/audit_documentation_coverage.py` (status COMPONENT_GUIDE_PATHS_COMPLETE, no mention of these files); `tests/verify_ref_tags.py` (4 tests OK); `tools/audit_public_model_disclosure.py` (0 forbidden paths; 8 older model candidates and the history review flag are pre-existing, untouched). No unit tests apply to a documentation-only change.

## Final-review fix wave (same day)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). Whole-branch review found no Critical items; fixed: analysis/assignment role match accepts underscore file names; zero-weight beam sections no longer fall back to 25 kN/m3; zero or missing ETABS Live total now fails as NOT_COMPUTABLE instead of writing NaN; the CLI exits with an error when Dead or Live matched no rows; finding and register wording no longer asserts ETABS behaviour beyond the numerical match; gamma used and fallback count recorded in new optional keys. Gates after the wave: full suite 2090 passed, 85 skipped, 0 failed; documentation coverage, REF tags, disclosure and JSON-documentation gates clean. The committed evidence JSON was not regenerated (needs the private workbooks). No native acceptance is claimed.
