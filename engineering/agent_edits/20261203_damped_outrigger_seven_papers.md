# 2026-12-03 seven damped-outrigger / damper / BRB papers

Model label: UNKNOWN (not observed).
Changed: verified_source_values.py (+120 keys: L033 Chen, L001 Smith, L017 Malik, L056 Lin, L058 Saxena, L010 Korkmaz, L012 Guerrero; new units kN, m, mm, cm); new components/sections/damped_outrigger_literature.py (formulas, no model edits); MASTER_LITERATURE_INDEX.csv (seven rows marked read in full, DOIs matched on Crossref); regenerated value register and remaining-verification list; sections README link; docs guide; tests/test_damped_outrigger_literature_20261203.py.
Not changed: building model, source EDB, any default, any card, source_purity ledger.
Not implemented (stated in the docs guide): Chen exact Eq. 18 and Taylor Eqs. 44-49; Lin spectral-analysis iteration with SRSS; Smith two-regime damper with force limiter; Saxena cost rates.
Paper-internal inconsistency kept as printed: Lin Ny 12368 kN vs kd x ud_y 12636 kN vs 345 MPa x 48576 mm2 = 16759 kN.
Evidence: unit tests on limiting cases and printed numbers (Korkmaz Fig. 7, Saxena Appendix B, Lin Table 3 example, Chen Fig. 11 peak). Not engineering acceptance, not native building evidence.
