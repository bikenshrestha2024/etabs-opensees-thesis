"""Shear-wall effective flexural stiffness factor for the elastic OpenSees model.

NBC 105:2025 §3.4 Table 3-1 (printed p. 19) gives wall EI as a fraction of gross:
cracked 0.50 (ULS) / 0.70 (SLS), uncracked 0.80 / 0.90. Values come from the single
source components.nbc105.constants.NBC105_TABLE_3_1_FLEXURAL; no number is typed here.

The builder multiplies the wall shell E by this factor, so in-plane and out-of-plane
stiffness both take it; thickness, mass and self-weight stay physical. Basis "GROSS"
(factor 1.0) keeps the earlier behaviour of saved exports that have no setting.

[REF docs/source/components/model/wall_effective_stiffness.py.md]
"""
from __future__ import annotations

from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL

BASES = {
    "GROSS": None,
    "NBC_TABLE_3_1_CRACKED": "wall_cracked",
    "NBC_TABLE_3_1_UNCRACKED": "wall_uncracked",
}
DEFAULT_NEW_EXPORT_BASIS = "NBC_TABLE_3_1_CRACKED"  # user decision 2026-12-21


def wall_stiffness_factor(basis, limit_state):
    """Return the wall E multiplier for basis ("GROSS", cracked or uncracked) and ULS/SLS.

    [REF NBC105-2025 §3.4 Table 3-1] [REF docs/source/components/model/wall_effective_stiffness.py.md]
    """
    if basis not in BASES:
        raise ValueError(f"wall_flexural_stiffness_basis must be one of {sorted(BASES)}")
    state = str(limit_state).upper()
    if state not in ("ULS", "SLS"):
        raise ValueError("limit_state must be ULS or SLS")
    key = BASES[basis]
    if key is None:
        return 1.0
    uls, sls = NBC105_TABLE_3_1_FLEXURAL[key]
    return float(uls if state == "ULS" else sls)
