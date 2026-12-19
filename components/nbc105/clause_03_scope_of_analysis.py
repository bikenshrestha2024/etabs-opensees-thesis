"""NBC 105:2025 §3, printed pp.17–21: method eligibility & cracked stiffness.

The original code references irregularity §5.5 in §3.2.1 although the
irregularities are described in §5.4; no silent cross-reference correction.
"""
from __future__ import annotations

import math

from components.nbc105.constants import (NBC105_3_6_1_COMBINATIONS as _C361,
                                         NBC105_3_6_1_S_MULTIPLIERS as _S361,
                                         NBC105_3_6_2_ORTHOGONAL_FRACTION, NBC105_3_6_LAMBDA,
                                         NBC105_TABLE_3_1_FLEXURAL)

__all__=["esm_applicability","analysis_method_eligibility","cracked_flexural_factor","bearing_pressure_limit",
         "CRACKED_FLEXURAL_FACTORS","LIVE_COMBINATION_FACTORS"]

_HEIGHT_LIMIT_M = 15
_PERIOD_LIMIT_S = 0.5
_REGULAR_HEIGHT_LIMIT_M = 40
ESM_CRITERIA = {
    "H_LE_15M": f"Height ≤ {_HEIGHT_LIMIT_M:g} m",
    "T_LT_0_5S": f"Natural period < {_PERIOD_LIMIT_S:g} s",
    "REGULAR_H_LT_40M": f"Regular configuration and height < {_REGULAR_HEIGHT_LIMIT_M:g} m",
}

SCOPE_TOPICS = (
    ("3.1", "Structural analysis methods",
     "The code provides equivalent static, linear dynamic and nonlinear methods for seismic analysis. "
     "Review their applicability under §3.2.", 17),
    ("3.2.1", "Equivalent Static Method",
     "ESM applies to all SLS calculations. At ULS, at least one of the three criteria in the Eligibility tab must be met. "
     "The printed regularity reference is §5.5. The irregularity provisions are in §5.4.", 17),
    ("3.2.2", "Modal Response Spectrum Method",
     "MRSM may be used for all structures. Torsionally sensitive structures require three-dimensional analysis. "
     "See §7 for the method requirements.", 17),
    ("3.2.3", "Elastic time history",
     "Elastic time history may be used for all structures to verify response parameters against design limits. "
     "Torsionally sensitive structures require three-dimensional analysis. See §8 for the method requirements.", 18),
    ("3.2.4", "Nonlinear methods",
     "Pushover and nonlinear time history are alternatives to linear analysis for performance and response verification. "
     "Use the applicable requirements in §9.", 18),
    ("3.3", "Application of seismic forces",
     "Consider seismic effects in both principal directions. With lateral systems aligned to orthogonal axes, consider "
     "one direction at a time under this provision. See §3.6.2 for nonparallel systems and the method-specific rules.", 18),
    ("3.4", "Effective stiffness of cracked sections",
     "Use rational cracked-section stiffness for concrete and masonry or use Table 3-1 where it is applicable. "
     "Table 3-1 and the provisions on torsion and steel are on printed page 19.", 18),
    ("3.5", "Design method",
     "Use the limit state method for earthquake design.", 19),
    ("3.6", "Limit state load combinations",
     "Review the parallel, nonparallel and vertical seismic combinations separately. The clause spans printed pages 19–21.", 19),
    ("3.7", "Working stress load combinations",
     "This clause gives combinations for the working stress method. See §3.5 for the earthquake design method provision.", 21),
    ("3.8", "Allowable soil bearing pressure",
     "When earthquake forces are combined with other design forces, the allowable pressure may be increased "
     "by up to 50%. Establish the applicable geotechnical basis for the project.", 21),
)

# Table 3-1 (printed p. 19) and §3.6 lambda (printed p. 20); single source:
# components.nbc105.constants. Display keys keep this module's spelling.
_T3_1_DISPLAY_KEYS={"beam":"beam","column":"column","wall_cracked":"cracked wall",
 "wall_uncracked":"uncracked wall","masonry_wall":"masonry wall","flat_slab":"flat slab"}
CRACKED_FLEXURAL_FACTORS={_T3_1_DISPLAY_KEYS[k]:v for k,v in NBC105_TABLE_3_1_FLEXURAL.items()}
LIVE_COMBINATION_FACTORS=dict(NBC105_3_6_LAMBDA)

def _positive(v,name):
    if isinstance(v,bool):
        raise ValueError(name+" must be finite and positive")
    try: z=float(v)
    except (ValueError,TypeError) as exc: raise ValueError(name+" must be numeric") from exc
    if not math.isfinite(z) or z<=0:raise ValueError(name+" must be finite and positive")
    return z


def _esm_criteria(height_m, period_s, irregular):
    if irregular is True or (height_m is not None and height_m >= _REGULAR_HEIGHT_LIMIT_M):
        regular_under_limit = False
    elif height_m is None or irregular is None:
        regular_under_limit = None
    else:
        regular_under_limit = True
    return {
        "H_LE_15M": None if height_m is None else height_m <= _HEIGHT_LIMIT_M,
        "T_LT_0_5S": None if period_s is None else period_s < _PERIOD_LIMIT_S,
        "REGULAR_H_LT_40M": regular_under_limit,
    }


def esm_applicability(*,height_m,period_s,irregular,limit_state):
    """[REF NBC105-2025 §3, printed pp. 17–21]
§3.2.1 p.17: ESM all SLS, ULS if H<=15, T<0.5 or regular H<40."""
    h=_positive(height_m,"height_m"); t=_positive(period_s,"period_s")
    if type(irregular) is not bool:raise ValueError("irregular must be bool")
    state=str(limit_state).upper()
    if state not in ("ULS","SLS"):raise ValueError("limit_state must be ULS/SLS")
    reasons = (["SLS_ALL_BUILDINGS"] if state == "SLS" else
               [key for key, met in _esm_criteria(h, t, irregular).items() if met])
    return {"permitted":bool(reasons),"basis":reasons,
            "scope":"ESM_METHOD_ELIGIBILITY_NOT_DESIGN_COMPLIANCE"}


def analysis_method_eligibility(*, limit_state, height_m=None, period_s=None, irregular=None,
                                torsionally_sensitive=None, model_dimensions=None):
    """Screen the five §3.1 methods against §3.2 from declared project inputs.

    [REF NBC105-2025 §§3.1–3.2, printed pp. 17–18]
    Missing values stay unknown. Model dimensions describe the proposed analysis.
    """
    state = str(limit_state).strip().upper()
    if state not in ("ULS", "SLS"):
        raise ValueError("Select ULS or SLS.")
    height = None if height_m is None else _positive(height_m, "Height in metres")
    period = None if period_s is None else _positive(period_s, "Natural period in seconds")
    if irregular is not None and type(irregular) is not bool:
        raise ValueError("Regularity must be explicitly classified or left unknown.")
    if torsionally_sensitive is not None and type(torsionally_sensitive) is not bool:
        raise ValueError("Torsional sensitivity must be explicitly classified or left unknown.")
    if model_dimensions is not None and (type(model_dimensions) is not int or model_dimensions not in (2, 3)):
        raise ValueError("Select 2D, 3D or an unspecified analysis model.")

    checks = _esm_criteria(height, period, irregular) if state == "ULS" else {}
    if state == "SLS":
        esm_status, esm_note = "PERMITTED", "§3.2.1 permits ESM for all SLS calculations."
    elif any(checks.values()):
        esm_status, esm_note = "PERMITTED", "At least one ULS ESM criterion is met."
    elif None in checks.values():
        esm_status, esm_note = "NEEDS_INPUT", "Complete the unresolved criteria before using ESM for ULS design."
    else:
        esm_status, esm_note = "COMPARISON_ONLY", "The ULS design case falls outside the ESM criteria."

    if model_dimensions == 3:
        dynamic_status, dynamic_note = "PERMITTED", "A 3D model is selected, satisfying the dimensional requirement where applicable."
    elif torsionally_sensitive is True:
        dynamic_status, dynamic_note = "REQUIRES_3D", "A torsionally sensitive structure requires a 3D analysis."
    elif torsionally_sensitive is None:
        dynamic_status, dynamic_note = "NEEDS_INPUT", "Classify torsional sensitivity or select a 3D analysis model."
    else:
        dynamic_status, dynamic_note = "PERMITTED", "The declared torsional classification does not trigger the §3.2 requirement for 3D."

    methods = (
        ("ESM", "Equivalent Static Method (ESM)", "3.2.1", 17, esm_status, esm_note),
        ("MRSM", "Modal Response Spectrum Method (MRSM)", "3.2.2", 17, dynamic_status,
         f"{dynamic_note} See §7 for the method requirements."),
        ("LTHA", "Elastic time-history analysis", "3.2.3", 18, dynamic_status,
         f"{dynamic_note} See §8 for the method requirements."),
        ("PUSHOVER", "Nonlinear static analysis (pushover)", "3.2.4", 18, "ALTERNATIVE",
         "§3.2.4 permits this alternative for performance verification. Apply the requirements in §9.2."),
        ("NLTHA", "Nonlinear time-history analysis", "3.2.4", 18, "ALTERNATIVE",
         "§3.2.4 permits this alternative for performance verification. Check the nonlinear 3D model, records and response under §9.3."),
    )
    return {
        "limit_state": state,
        "esm_criteria": checks,
        "methods": [dict(method=method, name=name, clause=clause, page=page, status=status, note=note)
                    for method, name, clause, page, status, note in methods],
        "scope": "SECTION_3_METHOD_ELIGIBILITY_ONLY",
    }


def cracked_flexural_factor(component,limit_state):
    """§3.4 Table 3-1 p.19, absence of rational cracked-section assessment.
[REF NBC105-2025 §3, printed pp. 17–21]"""
    state=str(limit_state).upper()
    if state not in ("ULS","SLS"):raise ValueError("limit state must be ULS or SLS")
    key=str(component).strip().lower()
    if key not in CRACKED_FLEXURAL_FACTORS:raise ValueError("unknown Table 3-1 component")
    return CRACKED_FLEXURAL_FACTORS[key][0 if state=="ULS" else 1]

def bearing_pressure_limit(allowable_pressure,*,earthquake):
    """§3.8 p.21: upper permissible 50% increase, not automatic approval.
[REF NBC105-2025 §3, printed pp. 17–21]"""
    p=_positive(allowable_pressure,"allowable_pressure")
    if type(earthquake) is not bool:raise ValueError("earthquake must be bool")
    return p*(1.5 if earthquake else 1.0)

# [REF NBC105-2025 §§3.6–3.7, printed pp.19–21]
def _load_combination_row(name,DL=0.,LL=0.,Ex=0.,Ey=0.,S=0.):
    return dict(name=name,DL=float(DL),LL=float(LL),Ex=float(Ex),Ey=float(Ey),S=float(S))

def _additional_load_factor(kind,method):
    if kind in (None,"","none"):return 0.
    source={"snow":_S361["snow"],"static liquid":_S361["static_liquid"],"earth pressure":_S361["earth_pressure"]}
    if str(kind).lower() not in source:raise ValueError("unknown additional load source")
    return 1. if method=="WSM" else source[str(kind).lower()]

def load_combination_coefficients(*,system,method,occupancy,additional_kind=None):
    """Return exact source coefficient combinations, not ETABS action results.

    [REF NBC105-2025 §§3.6.1–3.6.2 and §3.7, printed pp.19–21]
    Ex,Ey denote *seismic effects*, not acceleration or spectral ordinates.
    S refers to the selected additional source load with source-specific
    design multiplier (1.2 snow/liquid, 1.5 earth in LSM; 1.0 in WSM).
    """
    orientation=str(system).lower();stage=str(method).upper();occ=str(occupancy).lower()
    if orientation not in ("parallel","nonparallel"):
        raise ValueError("system must be parallel or nonparallel")
    if stage not in ("LSM","WSM"):raise ValueError("method must be LSM/WSM")
    if occ not in ("storage","other"):raise ValueError("occupancy must be storage/other")
    lam=NBC105_3_6_LAMBDA[occ]  # §3.6 lambda, printed p. 20
    rows=[]
    factor=_additional_load_factor(additional_kind,stage)
    if stage=="LSM":
        g,gs,se,ot=(_C361[k] for k in ("gravity","gravity_with_S","seismic","overturning"))  # §3.6.1, p. 19
        rows.append(_load_combination_row("ULS_GRAVITY",DL=g["DL"],LL=g["LL"]))
        if factor:rows.append(_load_combination_row("ULS_GRAVITY_ADDITIONAL",DL=gs["DL"],LL=gs["LL"],S=gs["S"]*factor))
        for lead in ("X","Y"):
            for sign in (+1,-1):
                if orientation=="parallel":
                    values={("Ex" if lead=="X" else "Ey"):sign}
                    rows.append(_load_combination_row(f"ULS_E_{lead}_{'POS' if sign>0 else 'NEG'}",
                                     DL=se["DL"],LL=lam,**values))
                    rows.append(_load_combination_row(f"ULS_STABILITY_{lead}_{'POS' if sign>0 else 'NEG'}",
                                     DL=ot["DL"],**values))
                else:
                    for sign_other in (+1,-1):
                        other="Y" if lead=="X" else "X"
                        signed=("POS" if sign>0 else "NEG")
                        secondary=("POS" if sign_other>0 else "NEG")
                        values={("Ex" if lead=="X" else "Ey"):sign,
                                ("Ey" if lead=="X" else "Ex"):NBC105_3_6_2_ORTHOGONAL_FRACTION*sign_other}
                        rows.append(_load_combination_row(f"ULS_E_{lead}{signed}_{other}{secondary}",
                                       DL=se["DL"],LL=lam,**values))
                        rows.append(_load_combination_row(f"ULS_STABILITY_{lead}{signed}_{other}{secondary}",
                                       DL=ot["DL"],**values))
    else:
        rows.append(_load_combination_row("WSM_GRAVITY",DL=1.,LL=1.))
        if factor:rows.append(_load_combination_row("WSM_GRAVITY_ADDITIONAL",DL=1.,LL=1.,S=factor))
        for lead in ("X","Y"):
            for sign in (+1,-1):
                k=("Ex" if lead=="X" else "Ey")
                rows.append(_load_combination_row(f"WSM_E_{lead}_{'POS' if sign>0 else 'NEG'}",
                                     DL=1.,LL=lam,**{k:.7*sign}))
                rows.append(_load_combination_row(f"WSM_STABILITY_{lead}_{'POS' if sign>0 else 'NEG'}",
                                     DL=.7,**{k:.7*sign}))
    return rows

def vertical_seismic_combination(*,z,occupancy,earthquake_sign):
    """§3.6.3 Eq.3.6(3), printed p.21: (1.1+2Z/3)DL+λLL±E.

    [REF NBC105-2025 §3.6.3, printed p.21]
    Caller must establish applicability of vertical seismic effect §4.3.
    """
    zone=_positive(z,"z")
    occ=str(occupancy).lower()
    if occ not in ("storage","other"):raise ValueError("unknown occupancy")
    if earthquake_sign not in (-1,1) or isinstance(earthquake_sign,bool):
        raise ValueError("earthquake_sign must be ±1")
    return {"DL":1.1+(2./3.)*zone,"LL":NBC105_3_6_LAMBDA[occ],
            "E":float(earthquake_sign),"scope":"VERTICAL_SEISMIC_COMBINATION_ONLY"}

__all__ += ["load_combination_coefficients","vertical_seismic_combination"]
