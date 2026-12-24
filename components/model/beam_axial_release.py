"""Let RC fibre beams lengthen under a rigid floor.

[REF docs/source/components/model/beam_axial_release.py.md]
[REF Barbagallo, Bosco, Marino and Rossi (2020), Bulletin of Earthquake Engineering 18:189-210, doi 10.1007/s10518-019-00723-z]

A cracked concrete beam grows longer. A rigid floor keeps its two ends the same distance apart, so the fibre
model answers with a compression that the real beam does not have, and that compression raises its bending
strength. The published remedy is a soft axial element at one end of the beam. Here the same softness is one more
integration point inside the force-based beam. It needs no extra node. The two are the same in series, because a
force-based beam adds the flexibility of its points.
"""
from __future__ import annotations

import os

SETTING = "OPENSEES_BEAM_AXIAL_STIFFNESS"
HELD = 1.0                              # beams keep their full axial stiffness, as in runs before 24 December 2026
START = 1e-5                            # nearly free: under 0.5 % of the beam strength is left as an error
RATIOS = (START, 1e-3, 1e-2, HELD)      # multiples of the axial stiffness E A / L of the uncracked beam
RELEASE_POINT = 6                       # points 1 and 5 stay the two beam ends for all recorders
WEIGHT = 1e-3                           # share of the beam length given to the extra point
STIFF = 1e6                             # its bending and torsion stiffness per share of length, so only the axial part is soft
_R = (3 / 7) ** .5
POINTS = (0., (1 - _R) / 2, .5, (1 + _R) / 2, 1.)
WEIGHTS = (1 / 20, 49 / 180, 16 / 45, 49 / 180, 1 / 20)      # five-point Gauss-Lobatto rule on a unit length


def checked(ratio):
    """Return an accepted axial stiffness ratio. [REF docs/source/components/model/beam_axial_release.py.md]"""
    if float(ratio) not in RATIOS:
        raise ValueError("Choose a beam axial stiffness of " + " or ".join(f"{v:g}" for v in RATIOS) + ".")
    return float(ratio)


def axial_ratio():
    """Axial stiffness ratio of the RC beams in this run. Without a setting the beams stay as they were.

    [REF docs/source/components/model/beam_axial_release.py.md]
    """
    return checked(os.environ.get(SETTING, "").strip() or HELD)


def integrate(ops, tag, section, ratio, *, modulus, area):
    """Define the integration of one beam: five Lobatto points, and the soft point when ``ratio`` is below 1.

    [REF docs/source/components/model/beam_axial_release.py.md]
    [REF https://github.com/OpenSees/OpenSees/blob/master/SRC/element/forceBeamColumn/UserDefinedBeamIntegration.cpp]
    """
    if checked(ratio) == HELD:
        ops.beamIntegration("Lobatto", tag, section, 5)
        return
    axial = modulus * area
    bending = axial * STIFF * WEIGHT        # E A in kN times 1 m2, far above the E I of any building beam
    ops.section("Elastic", tag, modulus, area * ratio * WEIGHT, bending / modulus, bending / modulus, modulus, bending / modulus)
    ops.beamIntegration("UserDefined", tag, RELEASE_POINT, *[section] * 5, tag, *POINTS, .5, *WEIGHTS, WEIGHT)


def lengthening(ops, tag, length):
    """How much longer a released beam has become, in m, or None when the beam has no release.

    [REF docs/source/components/model/beam_axial_release.py.md]
    """
    strain = ops.eleResponse(tag, "section", RELEASE_POINT, "deformation")
    return strain[0] * lengthening_factor(length) if strain else None


def lengthening_factor(length):
    """Multiply the axial strain of the soft point by this to get the lengthening in m. The soft point shortens by as much.

    [REF docs/source/components/model/beam_axial_release.py.md]
    """
    return -WEIGHT * length
