# NBC wall rule and mapping regressions

[REF R10 NBC 105:2025 Annex A §§5.1–5.4 and 5.6–5.9, printed pp.76–80]

Piers beside a door count as one wall for the length rule (Annex A §5.1(3), printed p. 76; §5.6(1), printed p. 79). Without the part above the door they are separate walls, and the short one is refused.

Run `python -m pytest tests/test_nbc105_wall_model.py`. The tests use synthetic demands and an ordered two-pier mesh with reversed local axes. They check shear unit conversion, minimum steel, maximum-strength limits, construction-joint axial sign, continuation thresholds, upper-pier coverage and exclusion of the lintel. They also reject stale evidence and distinguish missing evidence from model ratio and detailing discrepancies. They establish no native solver or project acceptance.
