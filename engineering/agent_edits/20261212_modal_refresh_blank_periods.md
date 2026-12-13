# Edit record: Refresh known project / modal parameters left Rayleigh periods blank

- Date: 2026-12-12
- Model: Claude Sonnet 5.5 (session label)
- Cause: populate_linear clears auto-filled periods, then refills only from a saved modal result whose model SHA, config SHA, stiffness basis AND modal numerical-source digest match. The digest covers assembly.py, solver_stack.py, definitions.py, modal/analysis.py, analysis_basis.py. My edits to assembly.py (2026-12-11, default-off elastic lintel candidate, nonlinear mode only) and definitions.py (2026-12-12, SteelMPF cR1, benchmark wall path only) changed the digest, so older saved modal results were rejected and the fields stayed blank. No fresh modal run exists for the new code state.
- Fix: registered the digests (LF and CRLF) of the two earlier code states in NUMERICAL_INPUT_COMPATIBILITY_V132.json (release 135) with a scope statement; neither edit touches elastic eigen inputs. Added a visible "PERIODS BLANK because ..." note naming the rejecting check (components/inputs/analysis_autofill.py).
- Not changed: matching rules, model/config SHA checks. Digests of older states (before 2026-12-11) are not registered because compatibility there is not shown.
- Pre-existing: tests/test_linear_th_directional_autofill.py::test_refresh_preserves_manual_period_and_invalidates_only_automatic_periods fails in isolation with and without this change.
