# 2026-12-03 seven damped-outrigger / damper / BRB papers

Model label: UNKNOWN (not observed).
Changed: verified_source_values.py (+120 keys: L033 Chen, L001 Smith, L017 Malik, L056 Lin, L058 Saxena, L010 Korkmaz, L012 Guerrero; new units kN, m, mm, cm); new components/sections/damped_outrigger_literature.py (formulas, no model edits); MASTER_LITERATURE_INDEX.csv (seven rows marked read in full, DOIs matched on Crossref); regenerated value register and remaining-verification list; sections README link; docs guide; tests/test_damped_outrigger_literature_20261203.py.
Not changed: building model, source EDB, any default, any card, source_purity ledger.
Second pass (same day): new components/sections/damped_outrigger_analysis.py (Chen exact Eq. 18 and Taylor Eqs. 44-49; Lin UM modal model and spectral analysis; Smith two-regime damper and SRSS) with tests; +26 register keys. Not reproduced: Lin Table 6 modes 3-4 yield drifts and theta_max (design spectrum not printed). Saxena cost rates coded as register values with saxena2022_cost (2022 prices).
Paper-internal inconsistency kept as printed: Lin Ny 12368 kN vs kd x ud_y 12636 kN vs 345 MPa x 48576 mm2 = 16759 kN.
Evidence: unit tests on limiting cases and printed numbers (Korkmaz Fig. 7, Saxena Appendix B, Lin Table 3 example, Chen Fig. 11 peak). Not engineering acceptance, not native building evidence.

Third pass: devices.fvd_card_from_literature (opt-in, Saxena only, TRANSFERRED_NOT_CALIBRATED). Model defaults deliberately NOT changed: AGENTS.md forbids inventing damper parameters and mixing sources in one component. Model label UNKNOWN.
