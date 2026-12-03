# concrete_cyclic_driver_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Sec. 3.9, Eqs. 3-124 to 3-201, Figs. 3-31 to 3-33. Comparison-only module.

## Contents
`ConcreteCyclicModel.set_strain(eps)` (compression positive) selects among Rules 1 to 15 and returns the stress. `rule_1`, `rule_2`, `rule_5`, `rule_6` are the explicit envelope and spalled/cracked functions. Geometry comes from `concrete_cyclic_rules_chang_mander_1994.py`, unloading regressions from `concrete_chang_mander_1994.py`.

## Flow
1-3-9-8-2, 2-4-10-7-1, partial reversals 3-7*-1 and 4-8*-2, 9-11/12 with point B of Eq. 3-196, cracked 6-13-7-1 with 13-14-15, spalling 1-5, cracking 2-6.

## Interpretations and refusals
Tension memory and origin shift per Eqs. 3-170 to 3-174; spalled compression has no memory; rule 15 return resumes rule 13. Reversals the report does not define (from 5, on 7*, 8*, 10, 7, 8, and 9/11/12 without compression memory) raise NotImplementedError.

## Verified
Envelope match, rule-flow lists, stress continuity (< 1.5 Ec per step), return to the envelope, rules 11, 13 to 15 entered, explicit rule functions. Tests: `tests/test_concrete_cyclic_driver_chang_mander_1994_20261203.py`. Unit-validated only on synthetic parameters (Ec 27 GPa, f'c 30 MPa), not against report figures.
