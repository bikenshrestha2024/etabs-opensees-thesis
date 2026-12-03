# dehghani_tobber_2026.py

[REF L020] Dehghani and Tobber, Structures 83 (2026) 110897. Comparison-only; the 2-4 R_OTG range is a finding for 30 to 70 storey Canadian/US archetypes, not an NBC 105 rule.

## Contents
- `alpha_f` (Eq. 3) and inverse `ko_from_alpha_f`; `outrigger_yield_moment` (Eq. 5), `outrigger_yield_moment_from_damper` / `damper_yield_force` (Eq. 4), `wall_base_yield_moment` (Eq. 6), `effective_wall_r` (Eq. 9), `beta_r` (Eq. 8).
- `table_1(stories)`, `prototypes(stories)`, `prototype_count()` (990), `reported_counts()`, `spectral_matching_range`.

## Notes
- Earlier open item resolved: 990 prototypes follow from Table 1 only if alpha_f = 0 is crossed with every R_OTG (210 + 180 + 210 + 180 + 210). The reported 45,540 analyses equal 2 x 990 x 23; the factor 2 is not explained in the text.
- Not implemented: the story-drift definition (Eq. 7) and the results.
- Tests: `TestDehghaniTobber`.
