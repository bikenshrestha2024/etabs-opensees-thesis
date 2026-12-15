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

__all__ = ["GRAVITY_M_S2", "NBC_NOTATION_GRAVITY_M_S2", "SUPERSEDED_GRAVITY_M_S2",
           "PRINTED_PAGE_OFFSET", "NBC105_2025_SOURCE"]
