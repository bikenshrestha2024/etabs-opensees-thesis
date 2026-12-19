"""Shared NBC 105:2025 constants. [REF NBC105-2025 notation list, printed p. 7]

GRAVITY_M_S2 is the single definition of g used by the Rayleigh period
(Eq. 5.1(1)), the weight-to-mass conversion in the model assembly, the
Acc(g) to m/s^2 record conversion and the clause modules. The NBC 105:2025
notation list (printed p. 7) says "g: acceleration due to gravity, to be taken
as 9.81 m/s^2", so g = 9.81 (USER_DECLARED 2026-11-21, decision reversed the
same day: the earlier choice of the standard gravity 9.80665 is superseded and
kept only as SUPERSEDED_GRAVITY_M_S2 so that results saved with it can be
recognised and rejected on import).
"""
from __future__ import annotations

NBC105_2025_SOURCE = (
    "https://giwmscdnone.gov.np/media/files/"
    "NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf"
)
GRAVITY_M_S2: float = 9.81
NBC_NOTATION_GRAVITY_M_S2: float = 9.81  # printed p. 7; equals GRAVITY_M_S2 (the project value follows the printed value)
SUPERSEDED_GRAVITY_M_S2: float = 9.80665  # superseded 2026-11-21; never used in calculations
# PDF page = printed page + 21 up to printed p. 26; + 23 from printed p. 27 on
# (the Figure 4-3 page and a duplicate page numbered 26 shift it). Verify the
# foot number of every page read. The constant is the offset for p. <= 26 only.
PRINTED_PAGE_OFFSET: int = 21

# ---------------------------------------------------------------------------
# Printed NBC 105:2025 factors: the single definition each module derives from.
# Every value is located line by line in engineering/registry/CODE_VALUE_LOCATORS.csv
# (value_id in the comment); tests/test_nbc105_factor_single_source.py checks the
# two agree. Keys are lower-case; modules re-key them, never re-type the numbers.
# ---------------------------------------------------------------------------

# §5.2 Table 5-1, printed p. 30 (PDF p. 53): seismic-weight factors.
# NBC-5.2-DEAD, NBC-5.2-T5.1-STORAGE, NBC-5.2-T5.1-OTHER, NBC-5.2-T5.1-ROOF ("Nil").
# SEISMIC WEIGHT ONLY: never apply these to the full-gravity 1.0D + 1.0L case.
NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS: dict = {
    "dead": 1.0,
    "storage_live": 0.6,
    "other_live": 0.3,
    "roof_live": 0.0,
}

# §3.6 lambda (definition after §3.6.1), printed p. 20 (PDF p. 41).
# NBC-3.6-LAMBDA-STORAGE, NBC-3.6-LAMBDA-OTHER. The code gives no roof category.
NBC105_3_6_LAMBDA: dict = {"storage": 0.6, "other": 0.3}

# §3.6.2, printed p. 20 (PDF p. 41): ±(Ex ± 0.3 Ey). NBC-3.6.2-ORTHO-FRACTION.
NBC105_3_6_2_ORTHOGONAL_FRACTION: float = 0.3

# §3.6.1 Eq. 3.6(1), printed p. 19 (PDF p. 40); §3.6.2 Eq. 3.6(2), printed p. 20,
# repeats the same coefficients. NBC-3.6.1-C1-* .. C4-*. In "seismic" the LL
# coefficient is lambda (NBC105_3_6_LAMBDA), so it has no number here.
NBC105_3_6_1_COMBINATIONS: dict = {
    "gravity": {"DL": 1.2, "LL": 1.5},                 # 1.2 DL + 1.5 LL
    "gravity_with_S": {"DL": 1.2, "LL": 0.5, "S": 1.0},  # 1.2 DL + 0.5 LL + S
    "seismic": {"DL": 1.0, "E": 1.0},                  # DL + lambda LL +/- E
    "overturning": {"DL": 0.9, "E": 1.0},              # 0.9 DL +/- E
}

# Where-block of Eq. 3.6(1): S = 1.2 S_so for snow load (printed p. 19), 1.2 S_lp
# for static liquid pressure and 1.5 S_ep for earth pressure (printed p. 20).
# NBC-3.6.1-S-SNOW, NBC-3.6.1-S-LIQUID, NBC-3.6.1-S-EARTH.
NBC105_3_6_1_S_MULTIPLIERS: dict = {"snow": 1.2, "static_liquid": 1.2, "earth_pressure": 1.5}

# §3.4 Table 3-1, printed p. 19 (PDF p. 40): flexural EI multipliers as
# (ultimate, serviceability). NBC-T3.1-<COMPONENT>-ULT / -SERV.
NBC105_TABLE_3_1_FLEXURAL: dict = {
    "beam": (0.35, 0.70),
    "column": (0.70, 0.90),
    "wall_cracked": (0.50, 0.70),
    "wall_uncracked": (0.80, 0.90),
    "masonry_wall": (0.45, 0.60),
    "flat_slab": (0.25, 0.50),
}

__all__ = ["GRAVITY_M_S2", "NBC_NOTATION_GRAVITY_M_S2", "SUPERSEDED_GRAVITY_M_S2",
           "PRINTED_PAGE_OFFSET", "NBC105_2025_SOURCE",
           "NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS", "NBC105_3_6_LAMBDA",
           "NBC105_3_6_2_ORTHOGONAL_FRACTION", "NBC105_TABLE_3_1_FLEXURAL",
           "NBC105_3_6_1_COMBINATIONS", "NBC105_3_6_1_S_MULTIPLIERS"]
