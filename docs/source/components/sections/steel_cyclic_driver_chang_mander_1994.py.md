# steel_cyclic_driver_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Sec. 2.4, Eqs. 2-45 to 2-85, Fig. 2-16. Comparison-only module.

## Contents
`SteelCyclicModel.set_strain(eps)` selects among Rules 1 to 10 and returns the stress; `rule`, `rule_log`, `scale`, `fallbacks` expose the state. `rule_1` and `rule_2` are the explicit tension and compression envelopes. Built from the stateless helpers in `steel_cyclic_chang_mander_1994.py`; strength degradation scale is updated at reversals (Eqs. 2-81 to 2-85).

## Interpretations (not page-confirmed)
Target compressive excursion is the larger of the previous extreme and the reversal excursion (Eq. 2-53 reading); transition targets use the start strain of the branch being reversed; 5 to 7 keeps the original target. The module docstring lists all of them.

## Verified
Monotonic loading matches the envelope; rule flow [1,3,5,7,9,7,3,5] for the tested history; full cycles [1,3,2,4,1,3,2,4,1]; mirror symmetry; stress continuity; envelope rejoin; elastic cycles keep scale; monotone degradation. Tests: `tests/test_steel_cyclic_driver_chang_mander_1994_20261203.py`.

## Not done
Native or experimental validation against the report figures was not performed; this is a rule-flow implementation.
