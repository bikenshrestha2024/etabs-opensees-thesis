"""NBC 105:2025 §2, printed pp. 10–16: principles and reference checks.

[REF docs/source/components/nbc105/clause_02_general_principles.py.md]
"""
from __future__ import annotations

import math
from decimal import Decimal
from typing import NamedTuple

__all__ = ["verification_check", "PERFORMANCE_STATES", "RETURN_PERIOD_YEARS",
           "GENERAL_PRINCIPLES", "PERFORMANCE_CHECKS", "RIGID_DIAPHRAGM_TOLERANCE",
           "rigid_diaphragm_check", "diaphragm_connection_demand_kn", "foundation_tie_demand_kn"]
PERFORMANCE_STATES = ("ULS", "SLS")
RETURN_PERIOD_YEARS = {"ULS": 475, "SLS": 20}
RIGID_DIAPHRAGM_TOLERANCE = 0.10
_DIAPHRAGM_CONNECTION_FACTOR = 1.2
_FOUNDATION_TIE_FACTOR = 0.10
_FOUNDATION_IMBALANCE_RATIO = 0.20


class Principle(NamedTuple):
    """A searchable code topic with its printed page. [REF NBC105-2025 §2, pp. 10–16]"""

    clause: str
    topic: str
    summary: str
    page: int


PERFORMANCE_CHECKS = {
    "ULS": (
        "Resistance and energy dissipation",
        "Overall stability against overturning and sliding",
        "Continued gravity load-bearing function",
        "Foundation elements and soil resist action without substantial permanent deformation",
        "Systems essential to safe evacuation remain functional",
        "Nonstructural components pose no safety risk or detrimental effect on the structure",
    ),
    "SLS": (
        "Deformation and associated damage permit intended use",
        "Essential civil-protection services retain sufficient resistance, stiffness and function, where applicable",
    ),
}

GENERAL_PRINCIPLES = (
    Principle("2.1.1", "Life safety",
              "Maintain structural integrity, stability, residual load capacity and safe evacuation. "
              f"The reference return period is {RETURN_PERIOD_YEARS['ULS']} years, with the importance factor.", 10),
    Principle("2.1.2", "Damage limitation",
              "Limit damage and loss of use. Critical facilities should remain operational or recover promptly. "
              f"The reference return period is {RETURN_PERIOD_YEARS['SLS']} years, with the importance factor.", 10),
    Principle("2.1.3", "Verification",
              "Review both ultimate and serviceability limit states. See the Performance review tab for the evidence items.", 10),
    Principle("2.1.3.1", "Ultimate limit state",
              "Review resistance, dissipation, global stability, residual load bearing, foundation performance and "
              "nonstructural safety and function under the design action.", 11),
    Principle("2.1.3.2", "Serviceability limit state",
              "Review deformations and their effect on continued use. Check the ability of civil-protection buildings "
              "to deliver essential services where applicable. This clause continues on printed page 12.", 11),
    Principle("2.2.1", "Structural simplicity",
              "Provide direct, identifiable seismic load paths that can be represented reliably in the model and details.", 12),
    Principle("2.2.2", "Uniformity, symmetry and redundancy",
              "Distribute resistance and stiffness in plan and vertically, consider the distribution of mass, and provide "
              "redundant load paths. Where independent units are used, review seismic joint clearance for pounding.", 12),
    Principle("2.2.3", "Resistance and stiffness",
              "Provide resistance and stiffness for horizontal seismic action in any direction. Review both principal axes "
              "and torsion. Perimeter resistance can help restrain rotation.", 13),
    Principle("2.2.4 A–C", "Diaphragm action and load transfer",
              "Check in-plane stiffness, strength and connections that carry floor and roof inertia into vertical systems. "
              "Review large openings, elongated plans, offsets and changes in stiffness above and below each diaphragm.", 13),
    Principle("2.2.4 D", "Rigid-diaphragm assumption",
              f"At every matched horizontal displacement point, the flexible-model magnitude may exceed the rigid-model "
              f"magnitude by at most {RIGID_DIAPHRAGM_TOLERANCE:.0%} of the rigid-model magnitude. "
              "Use the same seismic action and direction for both models.", 14),
    Principle("2.2.4 E", "Diaphragm-to-vertical-system connections",
              f"For each direction, use {_DIAPHRAGM_CONNECTION_FACTOR:g} times the design inertial force at the level "
              "as the connection demand.", 14),
    Principle("2.2.5 A", "Foundation system",
              "Design the foundations and their connections to the superstructure for uniform seismic excitation of the building.", 14),
    Principle("2.2.5 B", "Individual foundations and ties",
              f"Review ties or a foundation slab between footings or piles in both principal directions. For the axial tie "
              f"demand in tension and compression, use {_FOUNDATION_TIE_FACTOR:.0%} of the higher seismic vertical load. "
              f"Use the average as the basis if the lower load is below {_FOUNDATION_IMBALANCE_RATIO:.0%} of the higher load.", 14),
    Principle("2.3.1", "Earthquake ground motion",
              "Ground motion depends on magnitude, source distance and the travel path. It can be resolved into three "
              "orthogonal components, with the horizontal components generally dominant.", 14),
    Principle("2.3.2", "Structural response",
              "Response depends on both the building system and the excitation. The seismic design force provisions assume "
              "ground that does not settle, liquefy or slide during the earthquake.", 15),
    Principle("2.3.3", "Soil–structure interaction",
              "The analysis may omit soil–structure interaction on hard soils or rock. On soft ground prone to liquefaction "
              "or lateral spreading, account for ground movement in foundation design. Consider deep foundations and "
              "geotechnical input as applicable.", 15),
    Principle("2.4", "Capacity design",
              "Apply capacity design to ductile structures and where the governing material standards require it.", 15),
    Principle("2.4.1", "Potential plastic zones",
              "Identify ductile mechanisms and their potential plastic zones in each seismic direction. Proportion those "
              "locations for design strength greater than design actions.", 15),
    Principle("2.4.2", "Detailing",
              "Determine detailing that sustains the strains in critical plastic zones at design displacement. "
              "The printed reference points to §5.6 (accidental eccentricity). See §5.5.1 for design deflections.", 15),
    Principle("2.4.3", "Overstrength actions",
              "Estimate the maximum likely strength actions at potential plastic zones with applicable overstrength factors.", 15),
    Principle("2.5 (a)", "Concurrent actions",
              "The general assumption excludes simultaneous severe earthquake and strong wind or high flood. Review "
              "earthquake with dead and live loads for the governing effect.", 16),
    Principle("2.5 (b)", "Elastic modulus",
              "Use the static-analysis elastic modulus where required unless better-defined dynamic values are available.", 16),
)

def verification_check(*,uls:bool,sls:bool,overturning:bool,sliding:bool,
                       foundation:bool,evacuation_components:bool)->dict:
    """§2.1.1–2.1.3, printed pp.10–11: mandatory verification declarations.
[REF NBC105-2025 §2, printed pp. 10–16]"""
    flags=locals()
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("NBC §2 inputs must be explicit boolean declarations")
    missing=[k for k,v in flags.items() if not v]
    return {"status":"PASS_INPUT_DECLARATIONS_ONLY" if not missing
            else "MISSING_REQUIRED_DECLARATIONS","missing":missing,
            "acceptance":"DOCUMENT_CHECK_ONLY_NOT_PHYSICAL_VERIFICATION"}


def rigid_diaphragm_check(flexible_displacements_m,rigid_displacements_m):
    """§2.2.4 D, printed p.14: may a diaphragm be taken as rigid?

    [REF NBC105-2025 §2.2.4 D, printed p. 14]
    Printed: "The diaphragm may be taken as being rigid, if, when it is modeled
    with its actual in-plane flexibility, its horizontal displacements nowhere
    exceed those resulting from the rigid diaphragm assumption by more than 10%
    of the corresponding absolute horizontal displacements under seismic
    forces." Inputs are the horizontal displacements (same points, same
    direction and seismic load case) of the model with actual in-plane
    flexibility and of the rigid-diaphragm model. At each point the excess is
    |u_flex| - |u_rigid| (a flexible displacement below the rigid one is not an
    exceedance) and must not be more than 0.10 |u_rigid| (strict "more than":
    exactly 10 percent passes). Where the rigid displacement is zero, any
    nonzero flexible displacement is an exceedance. Returns a per-point list
    and ``rigid_assumption_supported`` (False = FLAG: model the diaphragm as
    flexible). Both models are analysis outputs the caller must supply; this is
    an arithmetic check, not a diaphragm design.
    """
    f=[float(v) for v in flexible_displacements_m]
    r=[float(v) for v in rigid_displacements_m]
    if not f or len(f)!=len(r) or any(not math.isfinite(v) for v in f+r):
        raise ValueError("flexible and rigid displacements must be equal-length, non-empty and finite")
    points=[]
    relative_ceiling = 1 + Decimal(str(RIGID_DIAPHRAGM_TOLERANCE))
    for i,(uf,ur) in enumerate(zip(f,r)):
        excess=abs(uf)-abs(ur)
        limit=RIGID_DIAPHRAGM_TOLERANCE*abs(ur)
        # Keep equality at the code boundary for reported decimal displacements.
        exceeds = Decimal(str(abs(uf))) > relative_ceiling * Decimal(str(abs(ur)))
        points.append({"point":i,"flexible":uf,"rigid":ur,"excess":excess,"limit":limit,
                       "excess_over_rigid":(excess/abs(ur) if ur!=0 else (math.inf if excess>0 else 0.0)),
                       "exceeds":exceeds})
    flagged=[p["point"] for p in points if p["exceeds"]]
    return {"rigid_assumption_supported":not flagged,"flagged_points":flagged,"points":points,
            "tolerance":RIGID_DIAPHRAGM_TOLERANCE,
            "status":"RIGID_ASSUMPTION_SUPPORTED" if not flagged else "FLAG_DIAPHRAGM_NOT_RIGID_MODEL_AS_FLEXIBLE",
            "basis":"NBC105_2025_2.2.4_D_P14_ARITHMETIC_ONLY_NEEDS_TWO_MODEL_RUNS"}


def _nonnegative_load_kn(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("Enter a finite nonnegative load magnitude in kN.")
    return value


def diaphragm_connection_demand_kn(design_inertial_force_kn: float) -> float:
    """Return the directional connection demand in kN. [REF NBC105-2025 §2.2.4 E, p. 14]"""
    demand = _DIAPHRAGM_CONNECTION_FACTOR * _nonnegative_load_kn(design_inertial_force_kn)
    if not math.isfinite(demand):
        raise ValueError("Connection demand exceeds the numeric range.")
    return demand


def foundation_tie_demand_kn(vertical_load_a_kn: float, vertical_load_b_kn: float) -> float:
    """Return the axial tie demand magnitude in kN. [REF NBC105-2025 §2.2.5 B, p. 14]"""
    lower, higher = sorted((_nonnegative_load_kn(vertical_load_a_kn), _nonnegative_load_kn(vertical_load_b_kn)))
    if Decimal(str(lower)) < Decimal(str(_FOUNDATION_IMBALANCE_RATIO)) * Decimal(str(higher)):
        return (_FOUNDATION_TIE_FACTOR * lower + _FOUNDATION_TIE_FACTOR * higher) / 2
    return _FOUNDATION_TIE_FACTOR * higher

