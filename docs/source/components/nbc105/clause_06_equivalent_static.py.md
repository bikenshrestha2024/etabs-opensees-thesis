# NBC 105:2025 §6 — equivalent static

**Source:** The user's NBC 105:2025 second revision PDF, **printed pp. 38–39** (PDF page = printed page +23 in this range).

**Canonical module:** `components/nbc105/clause_06_equivalent_static.py` — source-grounded numerical reference layer, not automatic proof of project compliance.

**Implemented operations:** §6.1 ULS/SLS coefficient, §6.2 V=CdW, §6.3 Fi distribution and k exponent, §6.4 signed floor moment for transverse eccentricity, and §6.5 six-row deflection factor Table 6-1.

The production ESM runner and [shared desktop review](../ui/nbc105_section6.py.md) use the same Clause 6 calculation functions. The §6.4 moment calculation takes the Z component of the cross product of offset and horizontal force. The project still needs evidence for its centres of mass, transverse widths, modeled load application, and ETABS parity.

**Example:** `distribute_forces(100,[100,200],[3,6],1)`

**Tests:** Clause values and rejections are covered in `tests/test_nbc105_clauses_02_03_06_10.py`, production calculation parity in `tests/test_nbc105_clause6_production_parity.py`, and desktop routing and review arithmetic in `tests/test_nbc105_gui_clause_routing.py`.
