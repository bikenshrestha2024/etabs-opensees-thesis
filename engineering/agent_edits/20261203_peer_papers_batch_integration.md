# 2026-12-03 integration of the second batch of supplied PDFs

Model: UNKNOWN (not observed). Task: "additional pdf provided .. properly integrate all to related modules".

## Added
- Register keys (components/sections/verified_source_values.py): fib2010.* (Table 5.1-8 for C12-C120, Eqs. 5.1-3a/b, 5.1-20 to 5.1-22, Table 5.1-6), murugesan2009.*, dehghani2026.*, naseri2024.*, nist2254.*, kolozvari2021.*, kolozvari2023.*, charney2008.*.
- Modules: fib_mc2010_concrete, concrete_murugesan2009, dehghani_tobber_2026, naseri_amini_2024_pnvd, kolozvari_validation_specimens, sensitivity_nist2254, rayleigh_damping_charney2008 (all components/sections, comparison-only), with docs pages, README entries and tests/test_literature_batch_peer_papers_20261203.py.
- Index rows L099 (Murugesan), L100 (NIST TN 2254), L101 (fib Bulletin 65), L102 (MC2020 contents), L103 (MC2020 Bigaj slides); rows L007, L020, L029, L045, L047, L066, L067, L084 updated.

## Changed
- concrete_grade.MC2010_EPS_C1_PER_MILLE now derives from the register (values unchanged; C50 = 2.6 per mille confirmed by the final text); stale comments corrected.

## Resolved / open
- Resolved: the 990 prototypes of L020 follow from Table 1 (alpha_f = 0 crossed with every R_OTG); the MC2010 C50 eps_c1 draft discrepancy (final text 2.6).
- Kept open, documented: L029 abstract vs body-text percentages; unit of K in L029 Table 7; Murugesan Sec. 2.3 closed forms not compared (integrals re-derived); NIST Haselton/Segura COVs secondary and not registered; L045 results for yielding frames not reproduced; MC2020 contents/slides give no clause values.
- Not done: no source EDB touched, no solver or ETABS run, no building-model value changed. No native/Windows acceptance claim is made.
