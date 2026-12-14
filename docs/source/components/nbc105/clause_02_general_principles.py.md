# NBC 105:2025 §2 — general principles

**Source** The user's NBC 105:2025 Second Revision PDF, **printed pp. 10–16** (PDF pp. 31–37). SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`. [DUDBC publication](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=31)

**Canonical module:** `components/nbc105/clause_02_general_principles.py` — source-grounded numerical reference layer, not automatic proof of project compliance.

The canonical module supplies the searchable §2.1–§2.5 entries, the evidence checklist and reference operations for [the shared converter and Studio notebook](../ui/nbc105_part2.py.md). The existing `verification_check` interface continues to evaluate explicit §2.1 declarations.

- `rigid_diaphragm_check(flexible_displacements_m, rigid_displacements_m)` applies the §2.2.4 D rule on paired signed displacements. Exactly 10% excess is within the limit. If the rigid-model displacement is zero, any nonzero flexible-model displacement exceeds the limit.
- `diaphragm_connection_demand_kn(design_inertial_force_kn)` calculates the §2.2.4 E demand in one direction.
- `foundation_tie_demand_kn(vertical_load_a_kn, vertical_load_b_kn)` applies §2.2.5 B to nonnegative load magnitudes under the same seismic conditions. The average-load branch applies strictly below the 20% ratio.

The operations use supplied evidence and do not assemble a model, solve cases or assess structural capacity. Numerical and desktop routing regressions are covered by `tests/test_nbc105_clauses_02_03_06_10.py`, `tests/test_nbc105_followup_rigid_diaphragm.py` and `tests/test_nbc105_gui_clause_routing.py`.
