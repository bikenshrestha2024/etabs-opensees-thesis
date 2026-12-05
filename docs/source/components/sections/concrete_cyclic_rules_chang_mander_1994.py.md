# concrete_cyclic_rules_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Sec. 3.9: cyclic concrete rules. Comparison-only; no ETABS/OpenSees model value is changed.

## Contents

- Tsai non-dimensional functions `tsai_D`, `tsai_y`, `tsai_z` (Eqs. 3-124 to 3-128) and `spalling_strain_ratio` (3-129, 3-138).
- Envelopes: `compression_envelope`, `tension_envelope`, `tension_ductility`, `tension_origin_shift` (Eqs. 3-130 to 3-144).
- Connecting curves as `Segment` objects: `rule_3`, `rule_9`, `rule_8` (compression reversal), `rule_4`, `rule_10`, `rule_7` (tension reversal), `rule_13`, `rule_14`, `rule_15` (post-cracking), the modified `rule_7_star` with `modified_rule_new_point` (3-182 to 3-195) and `rule_11_target` (3-196).

## Notes

- Each segment is verified in the tests to hit its end points and to join the next rule (for example Rule 3 end equals Rule 9 start).
- `concrete_chang_mander_1994.transition_curve_stress` returns the start stress when strain equals the start strain (guard added).
- Not reproduced: Rules 1, 2, 5, 6 (monotonic and elastic branches, covered by the envelopes) and a stateful driver that chooses rules from the strain history.
- Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py` (ChangManderConcreteRules, TsaiRegression).

## Critical strain from a spalling strain (2026-12-05)
`critical_strain_roots_from_spalling(x_sp, n, r)` inverts Eq. 3-129 (and Eq. 3-138 for cracking). For r > 1, x_sp(x_cr) falls from +inf just past the peak to a minimum and rises again (about x_cr r/(r - 1) for large x_cr). A given spalling strain therefore has no, one or two critical strains. The function returns all of them, sorted, and chooses none. For the Aycardi concrete of Table 4-2 the two roots are about 1.15 and 4.86. Test: `tests/test_l060_remaining_read_20261205.py`.
