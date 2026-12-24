import math
from components.nbc105.clause_05_dynamic_characteristics import (
    RC_DUAL_SHEAR_WALL_LABEL, RC_DUAL_SHEAR_WALL_ROW, drift_limit_ratio,
    table_5_2_system_factors)
from components.nbc105.constants import (
    NBC105_3_6_2_ORTHOGONAL_FRACTION as _ORTHO, NBC105_3_6_LAMBDA as _LAMBDA,
    NBC105_TABLE_3_1_FLEXURAL as _T3_1,
    NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as _T5_1,
    NBC105_3_6_1_COMBINATIONS as _C361, NBC105_3_6_1_S_MULTIPLIERS as _S361)
"""NBC 105:2025 analysis settings V108 used by the ETABS/OpenSeesPy workflow.

Values below are transcribed from NBC 105:2025 §§3.4, 3.6.1 and 3.6.2
(including Table 3-1) and the user's specified earthquake mass source.
Official DUDBC index: https://www.dudbc.gov.np/pages/24231978/
NBC 105:2025 PDF:
https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf

The mass-source coefficients are stored here, but a complete nodal mass model
must also include verified member/slab self-weight and correctly classified
ETABS load patterns. Do not treat load-only audit masses as final analysis mass.
"""

__release__ = '134'

MODULE_VERSION = "V109"
DESIGN_METHOD = "Limit State Method (LSM) only"

# OpenSees solver presets, separate from NBC load factors. Nonlinear defaults
# are chosen for the forceBeamColumn/fiber model; do not use algorithm Linear
# for nonlinear fiber gravity or transient analyses.
OPENSEES_ANALYSIS_STACK = {
    "constraints": "Transformation (rigid-diaphragm multi-point constraints)",
    "numberer": "RCM",
    "system": "SparseGeneral (general sparse direct solver)",
    "optional_systems": {
        "ProfileSPD": "Only for symmetric positive-definite systems; not the nonlinear NLTHA default.",
        "BandGeneral": "Useful baseline for small/moderate bandwidth models; may be inefficient for a large building.",
    },
    "primary_mode": "NONLINEAR_NLTHA",
    "mode_choices": ["LINEAR_ELASTIC_CHECK", "NONLINEAR_STATIC", "NONLINEAR_NLTHA"],
    "nonlinear_algorithm_choices": ["Newton", "KrylovNewton", "NewtonLineSearch"],
    "algorithm_policy": "Start with Newton; test KrylovNewton or NewtonLineSearch as documented convergence alternatives, not as automatic substitutes for model/load review.",
    "nonlinear_static": {
        "test": "NormDispIncr", "tolerance": 1.0e-8, "max_iterations": 50,
        "algorithm": "Newton", "integrator": "LoadControl", "analysis": "Static",
    },
    "nonlinear_transient": {
        "test": "NormDispIncr", "tolerance": 1.0e-7, "max_iterations": 30,
        "algorithm": "Newton (KrylovNewton / NewtonLineSearch are selectable alternatives)", "integrator": "Newmark", "gamma": 0.5,
        "beta": 0.25, "analysis": "Transient",
    },
    "elastic_check_only": {
        "algorithm": "Linear", "integrator": "LoadControl", "analysis": "Static",
    },
    "check_analyze_return_code": True,
    "freeze_gravity_after_convergence": 'ops.loadConst("-time", 0.0)',
}

# Section 3.4/Table 3-1 gives effective *elastic* stiffness where rational
# cracked-section analysis has not been performed. These factors are reference
# settings for elastic stiffness checks/models. Do not multiply forceBeamColumn
# Fiber material stiffness by them: that would also modify material yielding and
# can double-count cracking when nonlinear fiber response is being modeled.
NBC105_NLTHA_STIFFNESS_POLICY = {
    "fiber_model": "Use calibrated nonlinear material response; do not apply Table 3-1 multipliers directly to fiber materials.",
    "elastic_check": "Use Table 3-1 effective stiffness factors where rational cracked-section analysis is absent.",
    "beam_compatibility_torsion_only": 0.10,
    "steel_uses_gross_stiffness": True,
}

NBC105_CLAUSE_REFERENCES = {
    "cracked_stiffness": "NBC 105:2025 §3.4, Table 3-1",
    "load_combinations": "NBC 105:2025 §3.6.1 and §3.6.2",
    "earthquake_live_load_fraction": "NBC 105:2025 §3.6.1, definition of lambda",
}

# NBC 105:2025 §3.6 load-combination forms. Shared formulas are displayed for both ULS and SLS;
# use the state-appropriate seismic action (ULS or SLS coefficient) when evaluating E terms.
# S = 1.2*S0 (snow), 1.2*Slp (static liquid pressure), or 1.5*Sep (earth pressure).
# lambda = 0.6 for storage occupancy and 0.3 for other occupancy.
# This project uses the NBC Limit State Method only. §3.7 Working Stress Method
# combinations are deliberately excluded. SLS checks remain part of the LSM
# workflow; Table 3-1 serviceability stiffness values are retained below.
# Keep source load patterns unfactored and apply factors to response combinations.
PARALLEL_SYSTEM_COMBINATIONS = [
    {"name": "LSM-01", "expression": "1.2 DL + 1.5 LL"},
    {"name": "LSM-02", "expression": "1.2 DL + 0.5 LL + S"},
    {"name": "LSM-03X+", "expression": "DL + λ LL + Ex"},
    {"name": "LSM-03X-", "expression": "DL + λ LL - Ex"},
    {"name": "LSM-03Y+", "expression": "DL + λ LL + Ey"},
    {"name": "LSM-03Y-", "expression": "DL + λ LL - Ey"},
    {"name": "LSM-04X+", "expression": "0.9 DL + Ex"},
    {"name": "LSM-04X-", "expression": "0.9 DL - Ex"},
    {"name": "LSM-04Y+", "expression": "0.9 DL + Ey"},
    {"name": "LSM-04Y-", "expression": "0.9 DL - Ey"},
]

NONPARALLEL_SYSTEM_COMBINATIONS = [
    {"name": "LSM-NP-01X", "expression": "DL + λ LL ± (Ex ± 0.3 Ey)"},
    {"name": "LSM-NP-01Y", "expression": "DL + λ LL ± (Ey ± 0.3 Ex)"},
    {"name": "LSM-NP-02X", "expression": "0.9 DL ± (Ex ± 0.3 Ey)"},
    {"name": "LSM-NP-02Y", "expression": "0.9 DL ± (Ey ± 0.3 Ex)"},
]

NBC105_LOAD_FACTORS = {
    # §3.6.1, printed pp. 19-20 (single source: components.nbc105.constants).
    "strength_gravity": dict(_C361["gravity"]),
    "displayed_for_uls_and_sls": True,
    "strength_with_S": {"DL": _C361["gravity_with_S"]["DL"], "LL": _C361["gravity_with_S"]["LL"]},
    "seismic": {"DL": _C361["seismic"]["DL"], "LL": "lambda", "E": _C361["seismic"]["E"]},
    "seismic_overturning": dict(_C361["overturning"]),
    "nonparallel_orthogonal_factor": _ORTHO,  # §3.6.2, printed p. 20
    "lambda_storage": _LAMBDA["storage"],  # §3.6 lambda, printed p. 20
    "lambda_other": _LAMBDA["other"],
    "S_snow_or_static_liquid": _S361["snow"],  # equals _S361["static_liquid"] (both 1.2)
    "S_earth_pressure": _S361["earth_pressure"],
}

UNFACTORED_LOAD_POLICY = {
    "patterns": "Import reference DL, LL, and other load patterns without design factors.",
    "gravity_preload": "Use reviewed service-level DL plus sustained LL; converge before loadConst.",
    "strength_combinations": "Apply NBC §3.6 factors to response combinations, not source pattern values.",
    "NLTHA": "Do not scale ground-motion acceleration by gravity ULS factors.",
    "self_weight": "Count each component once; never add it again when included in imported ETABS DL.",
}

LOAD_ACCOUNTING_COVERAGE = {
    "beam_column_brace_frame_load_assignments": "Reviewed ETABS distributed assignments are currently imported only for exported horizontal beams.",
    "beam_column_self_weight": "Not auto-added; requires verified unit weight/section area and confirmation ETABS DL excludes self-weight.",
    "slab_wall_area_loads": "Audited but not transferred into the forceBeamColumn model; requires validated shell/wall elements or explicit supporting-member tributaries.",
    "slab_wall_self_weight": "Not applied; requires verified thickness, unit weight, mesh/tributary transfer, and duplicate-load check.",
    "FVD_BRB_weight": "Not inferred from damping coefficient or steel strength; require explicit device weight/mass and load path.",
    "earthquake_mass": "Mass factors are defined here; the forceBeamColumn exporter does not assign complete nodal masses.",
}

# §3.6 lambda, printed p. 20 (single source: components.nbc105.constants).
LIVE_LOAD_FACTORS = {"storage_facilities": _LAMBDA["storage"], "other_occupancy": _LAMBDA["other"]}

# Factors are for flexural stiffness EI. All other section components remain
# gross unless a separate documented analysis says otherwise. Steel stays gross.
# Table 3-1, printed p. 19 (single source: components.nbc105.constants).
CRACKED_STIFFNESS_MODIFIERS = {
    **{_k: {"ultimate": _u, "serviceability": _s} for _k, (_u, _s) in _T3_1.items()},
    "steel": {"ultimate": 1.00, "serviceability": 1.00},
    "beam_compatibility_torsion": 0.10,
}

# User-specified earthquake mass source. Pattern names are configurable because
# ETABS load-pattern labels vary by model. Roof live has factor zero by design.
EARTHQUAKE_MASS_SOURCE = {
    # Table 5-1, printed p. 30 (single source: components.nbc105.constants).
    "dead_load_factor": _T5_1["dead"],
    "storage_live_factor": _T5_1["storage_live"],
    "other_live_factor": _T5_1["other_live"],
    "roof_live_factor": _T5_1["roof_live"],
    "include_roof_live": False,
    "dead_pattern_names": ["DL", "Dead", "Floor Finish", "Partition"],
    "storage_pattern_names": ["Storage", "Storage Facility", "Storage Live"],
    "other_live_pattern_names": ["Live", "LL", "Live Load"],
    "roof_live_pattern_names": ["Roof Live", "Roof Live Load", "Roof LL"],
}


def live_load_factor(occupancy):
    """Return the seismic live-load factor for storage or other occupancy. [REF NBC105-2025 §5.2 Table 5-1, printed p. 30]"""
    key = str(occupancy).strip().lower()
    if key in {"storage", "storage facility", "storage facilities"}:
        return LIVE_LOAD_FACTORS["storage_facilities"]
    return LIVE_LOAD_FACTORS["other_occupancy"]


def flexural_stiffness_modifier(component, stage="ultimate"):
    """Legacy compatible Table 3-1 adapter; Clause 3 owns coefficients. [REF NBC105-2025 §3.4 Table 3-1, printed pp. 18–19]"""
    from components.nbc105.clause_03_scope_of_analysis import cracked_flexural_factor
    key = str(component).strip().lower().replace(" ", "_")
    st = str(stage).strip().lower()
    if st not in ("ultimate","serviceability"):
        raise ValueError("stage must be 'ultimate' or 'serviceability'")
    canonical = {
        "beam":"beam","rc_beam":"beam","column":"column",
        "rc_column":"column","wall":"cracked wall","wall_cracked":"cracked wall",
        "cracked_wall":"cracked wall","wall_uncracked":"uncracked wall",
        "uncracked_wall":"uncracked wall","masonry":"masonry wall",
        "masonry_wall":"masonry wall","flat_slab":"flat slab"}
    if key in {"slab", "conventional_slab", "floor_slab"}:
        raise ValueError("NBC 105:2025 Table 3-1 has a tabulated stiffness factor only for flat slabs. For a conventional slab, provide documented rational cracked stiffness or verified ETABS effective stiffness.")
    if key in canonical:
        return cracked_flexural_factor(canonical[key], "ULS" if st=="ultimate" else "SLS")
    return 1.0  # Steel/unknown: existing gross stiffness fallback; review separately.

def mass_source_factor(pattern_name, is_roof_live=False):
    """Return seismic mass factor; roof-live assignments always receive zero.

    Where roof and floor live loads share one ETABS pattern, the caller must
    identify individual roof assignments with ``is_roof_live=True`` or split
    the patterns before applying mass. Pattern-name matching alone cannot
    distinguish roof from floor assignments in a shared pattern.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30]
    """
    name = str(pattern_name).strip().casefold()
    spec = EARTHQUAKE_MASS_SOURCE
    if is_roof_live or any(name == x.casefold() for x in spec["roof_live_pattern_names"]):
        return 0.0
    if any(name == x.casefold() for x in spec["dead_pattern_names"]):
        return spec["dead_load_factor"]
    if any(name == x.casefold() for x in spec["storage_pattern_names"]):
        return spec["storage_live_factor"]
    if any(name == x.casefold() for x in spec["other_live_pattern_names"]):
        return spec["other_live_factor"]
    return 0.0


# =============================================================================
# NBC 105:2025 EQUIVALENT STATIC METHOD (ESM) — calculation helpers
# Source clauses: §§3.2.1, 4.1.1-4.1.5, 4.2, 5.1-5.2, 6.1-6.4.
# This module computes seismic weights and equivalent-static floor forces from
# user-verified ETABS story totals. It does not infer missing dead load or certify
# model completeness. See NBC105_Equivalent_Static_Gui_V108.py for the workflow.
# =============================================================================
NBC105_DOCUMENTATION_URL = (
    "https://giwmscdnone.gov.np/media/files/"
    "NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf"
)
NBC105_ESM_SOIL_PARAMETERS = {
    # NBC 105:2025 Table 4-1. For ESM, Ta = 0 (Table 4-1 footnote).
    # Stored Tc, Td and alpha define the Figure 4-1(a) ESM spectrum.
    "A": {"Ta_s": 0.0, "Tc_s": 0.5, "Td_s": 4.0, "alpha": 2.50},
    "B": {"Ta_s": 0.0, "Tc_s": 0.7, "Td_s": 4.0, "alpha": 2.50},
    "C": {"Ta_s": 0.0, "Tc_s": 1.0, "Td_s": 4.0, "alpha": 2.50},
    "D": {"Ta_s": 0.0, "Tc_s": 2.0, "Td_s": 5.0, "alpha": 2.25},
}
# Table 5-1, printed p. 30 (single source: components.nbc105.constants).
NBC105_ESM_TABLE5_1_FACTORS = dict(_T5_1)
_DUAL_WALL_FACTORS = table_5_2_system_factors(RC_DUAL_SHEAR_WALL_ROW)
NBC105_ESM_SYSTEM_FACTORS = {
    # NBC 105:2025 Table 5-2: (R_mu, Omega_u, Omega_s)
    "RC moment resisting frame": (4.0, 1.5, 1.25),
    "Steel moment resisting frame": (4.0, 1.5, 1.25),
    "RC shear wall": (3.0, 1.3, 1.15),
    RC_DUAL_SHEAR_WALL_LABEL: tuple(_DUAL_WALL_FACTORS[key] for key in ("Rmu", "Omega_u", "Omega_s")),
    "Steel buckling restrained braces": (4.0, 1.5, 1.25),
}


def esm_spectral_shape_factor(period_s, soil_type):
    """NBC 105 Figure 4-1(a) / Table 4-1 ESM shape factor Ch(T).

    With Ta=0 for ESM: Ch=alpha through Tc; alpha*Tc/T through Td;
    alpha*Tc*Td/T**2 at and beyond Td.

    [REF NBC105-2025 §4.1.2 Eq. 4.1(2), Table 4-1, Figure 4-1(a), printed p. 23]
    """
    T = float(period_s)
    soil = str(soil_type).strip().upper()
    if not math.isfinite(T) or T < 0.0:
        raise ValueError("Period T1 must be finite and nonnegative.")
    if T > 6.0:
        # [REF NBC105-2025 §4.1.2, printed p. 23] Eq. 4.1(2) is defined for T <= 6 s.
        raise ValueError("NBC 105:2025 Eq. 4.1(2) is defined only for T <= 6 s; no extrapolation.")
    if soil not in NBC105_ESM_SOIL_PARAMETERS:
        raise ValueError("soil_type must be A, B, C, or D.")
    p = NBC105_ESM_SOIL_PARAMETERS[soil]
    alpha, Tc, Td = p["alpha"], p["Tc_s"], p["Td_s"]
    if T <= Tc:
        return alpha
    if T <= Td:
        return alpha * Tc / T
    return alpha * Tc * Td / (T * T)


def esm_period_exponent(period_s):
    """Compatibility shim: single NBC §6.3 owner is Clause 6. [REF NBC105-2025 §6.3, printed p. 39]"""
    from components.nbc105.clause_06_equivalent_static import distribution_exponent
    return distribution_exponent(period_s)


def soil_type_from_vs30(vs30_m_s):
    """Classify a site by NBC 105:2025 Table 4-2 Vs,30 thresholds. [REF NBC105-2025 Table 4-2, printed p. 25 (Vs,30 thresholds)]"""
    value = float(vs30_m_s)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Vs,30 must be a finite positive value in m/s.")
    if value > 800.0:
        return "A"
    if value > 350.0:
        return "B"
    if value > 150.0:
        return "C"
    return "D"


def soil_type_from_n_spt(n_spt_blow_30cm):
    """Classify a non-rock site by NBC 105:2025 Table 4-2 N-SPT ranges. [REF NBC105-2025 Table 4-2, printed p. 25 (N-SPT ranges)]"""
    value = float(n_spt_blow_30cm)
    if not math.isfinite(value) or value < 0:
        raise ValueError("N-SPT must be a finite nonnegative blow count per 30 cm.")
    if value > 50.0:
        return "B"
    if value >= 10.0:
        return "C"
    return "D"


def esm_eligibility(height_m, period_s, limit_state, irregular=None):
    """§3.2.1 compatibility tuple; method eligibility owned by Clause 3. [REF NBC105-2025 §3.2.1, printed p. 17]"""
    from components.nbc105.clause_03_scope_of_analysis import esm_applicability
    H, T = float(height_m), float(period_s)
    state = str(limit_state).strip().upper()
    # Unknown irregularity can never satisfy the regular H<40 branch.
    result=esm_applicability(height_m=H,period_s=T,
            irregular=(irregular is not False),limit_state=state)
    if state=="SLS":
        return True, "NBC 105:2025 §3.2.1 permits ESM for all SLS calculations."
    details=[]
    if "H_LE_15M" in result["basis"]:details.append("height <= 15 m")
    if "T_LT_0_5S" in result["basis"]:details.append("fundamental period < 0.5 s")
    if "REGULAR_H_LT_40M" in result["basis"]:details.append("regular configuration and height < 40 m")
    if details:
        return True, "ULS ESM criterion satisfied: " + "; ".join(details) + "."
    if irregular is None and H < 40:
        return False, "ULS ESM eligibility needs explicit regularity confirmation under §5.4; otherwise use MRSM."
    return False, (
        "ULS ESM is not permitted by the supplied data under §3.2.1: requires "
        "H<=15 m, or T1<0.5 s, or a regular structure with H<40 m. "
        "Use MRSM or nonlinear analysis as applicable."
    )

def _importance_record(occupancy_basis, importance_factor_i):
    """Optional Table 4-4 cross-check of the supplied I (clause_04.classify_importance)."""
    if not occupancy_basis:
        return {}
    from components.nbc105.clause_04_seismic_hazard import classify_importance
    result = classify_importance(
        occupancy_basis["categories"], occupant_count=occupancy_basis.get("occupant_count"),
        declared_class=occupancy_basis.get("declared_class"),
        disaster_shelter=bool(occupancy_basis.get("disaster_shelter", False)))
    return {"importance_classification": result,
            "importance_factor_matches_table_4_4": float(importance_factor_i) >= result["importance_factor"] - 1e-9}


def calculate_esm(stories, *, period_s, soil_type, zoning_factor_z,
                  importance_factor_i, limit_state="ULS", r_mu=4.0,
                  omega_u=1.5, omega_s=1.25, irregular=None,
                  location_name="", zoning_source="Annex C municipality table",
                  vs30_m_s=None, n_spt_blow_30cm=None, diagnostic_reference=False,
                  occupancy_basis=None):
    """Calculate NBC 105 story seismic weights, base shear and floor forces.

    Each story record requires ``height_m``, ``dead_load_kN``,
    ``storage_live_load_kN`` and ``other_live_load_kN``. Roof live is forced
    to zero by Table 5-1. The returned records contain Wi and Fi in kN.

    ``occupancy_basis`` (optional dict: ``categories`` plus optional
    ``occupant_count``, ``declared_class``, ``disaster_shelter``) adds an
    ``importance_classification`` record from NBC 105 Table 4-4. It never
    changes the supplied I; ``importance_factor_matches_table_4_4`` is False when
    the supplied I is below the table factor.

    [REF NBC105-2025 §§3.2.1, 4.1.1-4.1.5, 4.2, 5.1-5.2, 6.1-6.4, printed pp. 17, 21–30, 38–39 (repo citation)]
    """
    if not stories:
        raise ValueError("At least one story row is required.")
    T = float(period_s); Z = float(zoning_factor_z); I = float(importance_factor_i)
    state = str(limit_state).strip().upper()
    if state not in ('ULS','SLS'):raise ValueError('Limit state must be ULS or SLS')
    if not all(math.isfinite(v) for v in (T,Z,I)):raise ValueError('T1, Z and I must be finite')
    if T <= 0 or Z <= 0 or I <= 0:
        raise ValueError("T1, Z and I must be positive.")
    if not all(math.isfinite(float(v)) and float(v)>0 for v in (r_mu,omega_u,omega_s)):raise ValueError('System factors must be finite and positive')
    normalized=[]
    for row in stories:
        h=float(row["height_m"])
        if not math.isfinite(h) or h <= 0: raise ValueError(f"Invalid story height: {row}")
        dl=float(row["dead_load_kN"])
        storage=float(row.get("storage_live_load_kN",0.0) or 0.0)
        other=float(row.get("other_live_load_kN",0.0) or 0.0)
        if not all(math.isfinite(v) for v in (dl,storage,other)) or min(dl,storage,other) < 0:
            raise ValueError("Story load inputs must be nonnegative magnitudes in kN.")
        wi=dl + _T5_1["storage_live"]*storage + _T5_1["other_live"]*other
        if wi <= 0: raise ValueError(f"Story seismic weight must be positive: {row}")
        normalized.append({**row,"height_m":h,"dead_load_kN":dl,
            "storage_live_load_kN":storage,"other_live_load_kN":other,
            "roof_live_factor":_T5_1["roof_live"],"seismic_weight_kN":wi})
    normalized.sort(key=lambda r: float(r["height_m"]))
    heights=[r["height_m"] for r in normalized]
    if any(b<=a for a,b in zip(heights,heights[1:])):
        raise ValueError("Story heights must be unique and strictly increasing.")
    H=max(heights)
    if n_spt_blow_30cm is None or str(n_spt_blow_30cm).strip()=="":
        n_spt_value=None
        site_class_from_n_spt=None
    else:
        n_spt_value=float(n_spt_blow_30cm)
        site_class_from_n_spt=soil_type_from_n_spt(n_spt_value)
    if vs30_m_s is None or str(vs30_m_s).strip()=="":
        vs30_value=None
        site_class_from_vs30=None
        if H>40.0:
            site_subsoil_status="NOT VERIFIED: NBC §4.1.3.1 requires Vs,30 for buildings higher than 40 m."
        elif site_class_from_n_spt is not None:
            site_subsoil_status=(
                "VERIFIED: N-SPT class matches selected soil type."
                if site_class_from_n_spt==str(soil_type).strip().upper() else
                f"MISMATCH: N-SPT indicates Soil Type {site_class_from_n_spt}, not selected Soil Type {str(soil_type).strip().upper()}."
            )
        else:
            site_subsoil_status="NOT VERIFIED: record the Table 4-2 geotechnical classification basis."
    else:
        vs30_value=float(vs30_m_s)
        site_class_from_vs30=soil_type_from_vs30(vs30_value)
        site_subsoil_status=(
            "VERIFIED: measured Vs,30 class matches selected soil type."
            if site_class_from_vs30==str(soil_type).strip().upper() else
            f"MISMATCH: Vs,30 indicates Soil Type {site_class_from_vs30}, not selected Soil Type {str(soil_type).strip().upper()}."
        )
    site_subsoil_verified=site_subsoil_status.startswith("VERIFIED:")
    permitted,eligibility_note=esm_eligibility(H,T,state,irregular)
    if not permitted and not diagnostic_reference:
        raise ValueError(eligibility_note)
    Ch=esm_spectral_shape_factor(T,soil_type)
    elastic_spectrum=Ch*Z*I
    # Clauses 6.1–6.3 are owned by one source-verified implementation.
    # This keeps the established ESM results/report fields intact.
    from components.nbc105.clause_06_equivalent_static import (
        base_shear_coefficient, base_shear, distribute_forces, esm_deflection_factor)
    if state == "ULS":
        Cd=base_shear_coefficient(elastic_spectrum,overstrength=omega_u,
                                  ductility=r_mu,limit_state="ULS")
        divisor=f"R_mu*Omega_u={float(r_mu):g}*{float(omega_u):g}"
    else:
        # NBC §4.2: Cs(T)=0.20*C(T); §6.1.2: Cd=Cs/Omega_s.
        Cd=base_shear_coefficient(.20*elastic_spectrum,overstrength=omega_s,
                                  limit_state="SLS")
        divisor=f"Omega_s={float(omega_s):g}; SLS spectrum=0.20*C(T)"
    W=sum(r["seismic_weight_kN"] for r in normalized)
    V=base_shear(Cd,W)
    k=esm_period_exponent(T)
    forces=distribute_forces(V,[r["seismic_weight_kN"] for r in normalized],
                            [r["height_m"] for r in normalized],k)
    for row,force in zip(normalized,forces):
        row["distribution_exponent_k"]=k
        row["lateral_force_kN"]=force
    return {
        "standard":"NBC 105:2025", "clauses":"§§3.2.1, 4.1.1-4.1.5, 4.2, 5.1-5.2, 6.1-6.4",
        "limit_state":state,"soil_type":str(soil_type).upper(),"period_s":T,
        "vs30_m_s":vs30_value,"soil_type_from_vs30":site_class_from_vs30,
        "n_spt_blow_30cm":n_spt_value,"soil_type_from_n_spt":site_class_from_n_spt,
        "site_subsoil_status":site_subsoil_status,
        "site_subsoil_verified":site_subsoil_verified,
        "location_name":str(location_name).strip(),
        "zoning_factor_source":str(zoning_source).strip(),
        "zoning_factor_Z":Z,"importance_factor_I":I,"spectral_shape_Ch":Ch,
        **_importance_record(occupancy_basis, I),
        "elastic_spectrum_C_k":elastic_spectrum,"design_coefficient_Cd":Cd,
        "coefficient_divisor":divisor,"period_exponent_k":k,
        "ductility_factor_R_mu":float(r_mu),"overstrength_factor_Omega_u":float(omega_u),
        "overstrength_factor_Omega_s":float(omega_s),
        "deflection_scale_factor_kd":esm_deflection_factor(len(normalized)),
        # NBC 105:2025 §5.5.3: design inter-storey drift limits.
        "drift_limit_ratio":drift_limit_ratio(state),
        "uls_drift_amplification":(float(r_mu) if state=="ULS" else 1.0),
        "total_seismic_weight_kN":W,"base_shear_kN":V,
        "total_floor_force_kN":sum(r["lateral_force_kN"] for r in normalized),
        "height_m":H,"esm_eligibility":eligibility_note,"code_eligible":permitted,"diagnostic_reference_only":bool(not permitted),
        "live_load_factors":dict(NBC105_ESM_TABLE5_1_FACTORS),"stories":normalized,
        "source_pdf":NBC105_DOCUMENTATION_URL,
    }

