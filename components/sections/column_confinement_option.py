"""Switchable confined-core option for RC column fibre sections (research NLTHA).

[REF L031 Mander, Priestley and Park (1988), "Theoretical stress-strain model for
confined concrete", J. Struct. Eng. 114(8), DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804)]
[REF NBC 105:2025 Cl. 9.3.1.1, printed p. 45 (model includes post-elastic hysteretic behaviour),
Annex A definitions (concrete cover is not confined by transverse reinforcement),
Annex A Cl. 4.2.2, 4.2.3 and 4.3 (column detailing and special confining
reinforcement)]

Why a confined core is justified: NBC 105:2025 does not prescribe a confined
stress-strain law. It requires the model to represent post-elastic behaviour
(Cl. 9.3.1.1) and, through Annex A Cl. 4.3, requires special confining
reinforcement in columns, so a column detailed to that clause has a confined
core. The f'cc, eps_cc and eps_cu relations used here are Mander et al. (1988),
not NBC 105.

Modes
-----
* ``UNCONFINED`` (default): core and cover share the unconfined law. Lower-bound
  sensitivity; ignores the confinement that Annex A Cl. 4.3 detailing creates.
* ``LITERATURE_CODE_MINIMUM``: core values from Mander's model for hoops and
  cross-ties at the Annex A Cl. 4.3 minimum. This is an ASSUMED detailing, not
  project drawings; it is justified for a baseline only if the real columns meet
  Cl. 4.3. Both templates in the repository also fail the Annex A Cl. 4.2.2
  longitudinal-ratio minimum, which the caller can read from
  ``rc_column_confinement_requirement``.

Core material (``OPENSEES_COLUMN_CORE_MODEL``, only with a confined profile)
----------------------------------------------------------------------------------
* ``Concrete01`` (default, previous behaviour): parabolic law. OpenSees fixes its
  initial tangent at 2 f'c / eps_c0, so Mander's larger eps_cc makes the confined
  core SOFTER in the elastic range than the unconfined cover (roughly 0.4 to 0.5 of
  it for the repository column templates, depending on f'co). ``initial_tangent_ratio_concrete01`` reports it.
* ``Concrete04``: Popovics/Mander curve with the elastic modulus given explicitly,
  set equal to the cover's initial tangent 2 f'co / eps_co, so confinement changes
  strength and ductility but not elastic stiffness. Stress drops to zero beyond
  eps_cu (crushing); there is no residual branch.
[REF L065 Popovics 1973, doi:10.1016/0008-8846(73)90096-3 (ascending and descending curve form used by Mander et al. 1988)]
[REF OpenSees documentation: Concrete01, Concrete04]

* UNCONFINED_CONSISTENT: identical cover/core envelope and hoop-centreline partition.
* LITERATURE_CONSISTENT: derive core from final selected cover and steel;
  Concrete04 is also available with an explicit cover-matched initial tangent.

Only columns are affected. Beams, joints and walls are unchanged.
"""
from __future__ import annotations

import math
import os
from typing import Any, Mapping

from components.sections import verified_source_values as _vsv
from components.sections.mander_confinement import column_confinement_from_detailing

__all__ = [
    "MODE_UNCONFINED", "MODE_LITERATURE", "MODE_CONSISTENT", "MODE_UNCONFINED_CONSISTENT", "MODES", "ENV_MODE", "ENV_ECU_COEFFICIENT",
    "CORE_MODEL_CONCRETE01", "CORE_MODEL_CONCRETE04", "CORE_MODELS", "ENV_CORE_MODEL",
    "ASSUMPTIONS", "resolve_mode", "resolve_ecu_coefficient", "resolve_core_model",
    "column_detailing", "literature_core_values", "consistent_core_values",
    "consistent_unconfined_core_values", "is_column_key",
]

MODE_UNCONFINED = "UNCONFINED"
MODE_LITERATURE = "LITERATURE_CODE_MINIMUM"
MODE_CONSISTENT = "LITERATURE_CONSISTENT"
MODE_UNCONFINED_CONSISTENT = "UNCONFINED_CONSISTENT"
MODES = (MODE_UNCONFINED, MODE_LITERATURE, MODE_CONSISTENT, MODE_UNCONFINED_CONSISTENT)
CORE_MODEL_CONCRETE01 = "Concrete01"
CORE_MODEL_CONCRETE04 = "Concrete04"
CORE_MODELS = (CORE_MODEL_CONCRETE01, CORE_MODEL_CONCRETE04)
ENV_CORE_MODEL = "OPENSEES_COLUMN_CORE_MODEL"
ENV_MODE = "OPENSEES_COLUMN_CORE_CONFINEMENT"
ENV_ECU_COEFFICIENT = "OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT"
STATUS_LABEL = "CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED"

ASSUMPTIONS = {
    "fck_cube_mpa": 30.0,
    "fco_cylinder_mpa": 24.0,
    "fco_basis": "repo research baseline: M30 cube label x 0.8 (ASSUMED conversion, Material_Catalog/M30_Fe500_Concrete01.json)",
    "fyh_mpa": 500.0,
    "fyh_basis": "Fe500 nominal (repo research baseline)",
    "eps_co": _vsv.value("scott1982.peak_strain_coeff"),  # [REF L074 Scott et al. 1982: peak strain 0.002 K, K = 1 unconfined]
    "hoop_ultimate_strain": 0.06,
    "hoop_ultimate_strain_basis": ("0.06 is the ultimate-limit-state design value used by Niroomandi et al. 2016 (L072) citing Kowalsky 2000 and NZSEE 2006; "
                                   "IS 1786:2008 introduced a minimum 'total elongation at maximum force' (uniform elongation, the quantity eps_su stands for) of roughly "
                                   "5 percent for the ductile Fe grades (L077, secondary and not resolved per grade). A WCEE-14 paper uses 0.10 (L071); "
                                   "that is the high sensitivity case. Not a coupon value for the project steel; eps_cu is linear in it"),
    "hoop_ultimate_strain_sensitivity": [0.05, 0.06, 0.10],
    "expected_strength_factor_peer_tbi": 1.3,
    "expected_strength_basis": ("PEER TBI 2017 Table 4-2 expected concrete strength 1.3 f'c (L046); NOT applied to the nominal baseline, which is the project's "
                                "design-level choice. tools/compute_concrete_parameter_sensitivities.py quantifies its effect"),
    "ecu_coefficients": [1.4, 0.6],
    "ecu_coefficient_basis": "1.4 is the coefficient printed in the Priestley et al. 1996/2007 form of the Mander energy-balance estimate (read in the CUMBIA guide, Niroomandi et al. 2016 L072 and a WCEE-14 paper); 0.6 is the NZ Assessment Guideline (NZSEE 2017) strain-limit coefficient with a 0.05 cap, tabulated in Shegay et al. 2019 (L073), a conservative assessment value rather than the energy-balance ultimate estimate; the adopted one is a project decision; label results with k",
    "storey_height_m": 3.8,
    "clear_length_mm": 3000.0,
    "clear_length_basis": "95 m / 25 storeys = 3.8 m less an assumed 0.8 m beam depth; lo = max(Dc, lcl/6, 450) is insensitive to this here",
    "cover_basis": "template cover_mm taken as CLEAR cover to the outer face of the hoop (ASSUMED)",
    "bar_engagement": "every longitudinal bar assumed engaged by a hoop leg or cross-tie",
    "hoop_spacing": "NBC Annex A 4.3(b) special-confinement limit min(Bc/4, 8 db, 100 mm)",
    "legs": "smallest leg count per direction with leg spacing <= 300 mm (Annex A 4.2.3(d))",
}


def is_column_key(section_key: str) -> bool:
    """True for column templates only.

    [REF components/sections/definitions.py RC_SECTION_CONFIG] column templates are keyed RC_COLUMN_*; the switch never touches beams or walls.
    """
    return str(section_key).startswith("RC_COLUMN")


def resolve_mode(value: str | None = None) -> str:
    """Return a valid mode; ``None`` reads the environment and defaults to UNCONFINED.

    [REF NBC105-2025 §9.3.1.1, printed p. 45 (repo citation)] a confined core is an explicit choice, never the silent default.
    """
    raw = os.environ.get(ENV_MODE, MODE_UNCONFINED) if value is None else value
    mode = str(raw).strip().upper() or MODE_UNCONFINED
    if mode not in MODES:
        raise ValueError(f"Unknown column core confinement mode {raw!r}; use one of {MODES}.")
    return mode


def resolve_core_model(value: str | None = None, *, mode: str | None = None) -> str:
    """Return the confined-core material, ``Concrete01`` by default.

    [REF OpenSees documentation: Concrete01, Concrete04] ``Concrete04`` needs the confined
    mode; asking for it with ``UNCONFINED`` raises instead of being silently ignored.
    """
    raw = os.environ.get(ENV_CORE_MODEL, CORE_MODEL_CONCRETE01) if value is None else value
    text = str(raw).strip()
    match = [m for m in CORE_MODELS if m.lower() == text.lower()] if text else [CORE_MODEL_CONCRETE01]
    if not match:
        raise ValueError(f"Unknown column core model {raw!r}; use one of {CORE_MODELS}.")
    if match[0] == CORE_MODEL_CONCRETE04 and mode is not None and mode not in (MODE_LITERATURE, MODE_CONSISTENT):
        raise ValueError(f"{CORE_MODEL_CONCRETE04} core needs column core confinement mode {MODE_LITERATURE} or {MODE_CONSISTENT}.")
    return match[0]


def resolve_ecu_coefficient(value: float | str | None = None) -> float:
    """eps_cu energy-balance coefficient: 0.6 (conservative default) or 1.4.

    [REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804)] the coefficient is a project decision.
    """
    raw = os.environ.get(ENV_ECU_COEFFICIENT, "0.6") if value is None else value
    coefficient = float(raw)
    if not any(math.isclose(coefficient, c) for c in ASSUMPTIONS["ecu_coefficients"]):
        raise ValueError(f"eps_cu coefficient must be one of {ASSUMPTIONS['ecu_coefficients']}, got {raw!r}.")
    return coefficient


def column_detailing(cfg: Mapping[str, Any], *, engage_perimeter_bars: bool = False) -> dict:
    """Annex A Cl. 4.3 minimum hoop spacing and leg counts for a column template.

    [REF NBC105-2025 Annex A §§4.2.3(d), 4.3(b), printed pp. 65–70] Hoop pitch along the column is min(Bc/4, 8 db, 100 mm).
    Parallel legs are at most 300 mm apart across the perpendicular core dimension.
    """
    b, d = float(cfg["width_mm"]), float(cfg["depth_mm"])
    cover, dh, db = float(cfg["cover_mm"]), float(cfg["tie_diameter_mm"]), float(cfg["bar_diameter_mm"])
    spacing = min(min(b, d) / 4.0, 8.0 * db, 100.0)
    core_cl_x = b - 2.0 * cover - dh
    core_cl_y = d - 2.0 * cover - dh
    # [REF L031 Eqs. 23–24] The x-directed steel is distributed across dc (y), and vice versa.
    if engage_perimeter_bars:
        # [REF L031 Eq. 22] Use a crosstie at each interior bar position and the two outer hoop legs.
        legs = int(cfg["bars_per_side"])
        if legs < 2 or core_cl_x <= dh + db or core_cl_y <= dh + db:
            raise ValueError("The proposed column cage cannot engage the perimeter bars.")
        offset = (dh + db) / 2.0
        if legs == 2:
            leg_spacing = max(core_cl_x, core_cl_y)
        else:
            leg_spacing = (max(core_cl_x, core_cl_y) - 2.0 * offset) / (legs - 1) + offset
        if leg_spacing > 300.0:
            raise ValueError("The proposed column cage exceeds 300 mm between hoop legs.")
        return {"hoop_spacing_mm": spacing, "legs_x": legs, "legs_y": legs,
                "max_leg_spacing_mm": leg_spacing, "engage_perimeter_bars": True}
    legs_x = math.ceil(core_cl_y / 300.0) + 1
    legs_y = math.ceil(core_cl_x / 300.0) + 1
    leg_spacing = max(core_cl_y / (legs_x - 1), core_cl_x / (legs_y - 1))
    return {"hoop_spacing_mm": spacing, "legs_x": legs_x, "legs_y": legs_y, "max_leg_spacing_mm": leg_spacing}


def literature_core_values(cfg: Mapping[str, Any], *, fco_mpa: float, fyh_mpa: float,
                           ecu_coefficient: float | str | None = None,
                           eps_co: float | None = None,
                           hoop_ultimate_strain: float | None = None,
                           engage_perimeter_bars: bool = False) -> dict:
    """Confined-core ``Concrete01``/``Concrete04`` inputs for one column template (MPa, strains negative).

    [REF L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804)] f'cc, eps_cc and eps_cu.
    [REF NBC105-2025 §9.3.1.1; Annex A §4.3, printed pp. 45, 67–70 (repo citation)] why a confined core is justified.

    ``fco_mpa`` is the unconfined cylinder strength the caller already uses for the
    section. Returns the four frame core keys plus the Mander results and a status
    label. Raises ValueError for geometry the Mander composer rejects.
    """
    coefficient = resolve_ecu_coefficient(ecu_coefficient)
    det = column_detailing(cfg, engage_perimeter_bars=engage_perimeter_bars)
    mander = column_confinement_from_detailing(
        width_mm=float(cfg["width_mm"]), depth_mm=float(cfg["depth_mm"]), cover_mm=float(cfg["cover_mm"]),
        hoop_diameter_mm=float(cfg["tie_diameter_mm"]), hoop_spacing_mm=det["hoop_spacing_mm"],
        longitudinal_bar_diameter_mm=float(cfg["bar_diameter_mm"]), bars_per_side=int(cfg["bars_per_side"]),
        legs_x=det["legs_x"], legs_y=det["legs_y"], fco_mpa=float(fco_mpa), fyh_mpa=float(fyh_mpa),
        eps_co=ASSUMPTIONS["eps_co"] if eps_co is None else eps_co, hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"] if hoop_ultimate_strain is None else float(hoop_ultimate_strain),
        ecu_coefficients=ASSUMPTIONS["ecu_coefficients"])
    fcc = mander["fcc_mpa"]
    eps_cu = mander["eps_cu_by_coefficient"][_coefficient_key(coefficient)]
    # [REF OpenSees documentation: Concrete01] initial tangent = 2 f'c / eps_c0 for both laws.
    eps_co_used = ASSUMPTIONS["eps_co"] if eps_co is None else abs(float(eps_co))
    cover_tangent = 2.0 * float(fco_mpa) / eps_co_used
    return {
        "core_Ec_mpa": cover_tangent,
        "initial_tangent_ratio_concrete01": (2.0 * fcc / mander["eps_cc"]) / cover_tangent,
        "core_fcc_mpa": fcc,
        "core_epsc0": -mander["eps_cc"],
        # [REF L074 Scott, Park & Priestley 1982 (modified Kent-Park): descending branch floored at 0.2 f'cc, as tabulated
        #  in ACI Struct. J. 121(2) 2024 Table 1 (L076, secondary); L075 Saatcioglu & Razvi: constant residual at 20 percent.
        #  Applies to the confined core of rectangular-hoop columns; not a Mander (1988) quantity.]
        "core_fpcu_mpa": _vsv.value("scott1982.residual_over_Kfc") * fcc,
        "core_epsU": -eps_cu,
        "mander": mander,
        "detailing": det,
        "ecu_coefficient": coefficient,
        "status": STATUS_LABEL,
    }


def _coefficient_key(coefficient: float) -> str:
    for c in ASSUMPTIONS["ecu_coefficients"]:
        if math.isclose(coefficient, c):
            return str(c)
    raise ValueError(f"Unsupported eps_cu coefficient {coefficient!r}.")


def consistent_core_values(cfg: Mapping[str, Any], *, ecu_coefficient=None,
                           engage_perimeter_bars: bool = False) -> dict:
    """Resolve a core from the selected cover law and assumed hoop detailing.

    [REF docs/source/components/sections/column_confinement_option.py.md]
    Legacy literature_core_values retains its historic peak strain default.
    Here cover strength and strain are the final selected values, while
    hoop yield stress uses the selected rebar yield as an explicit assumption.
    Concrete01 uses a piecewise envelope, not the exact Mander curve.
    """
    lit = literature_core_values(cfg, fco_mpa=cfg["cover_fc_mpa"],
        fyh_mpa=cfg["fy_rebar_mpa"], ecu_coefficient=ecu_coefficient,
        eps_co=abs(cfg["cover_epsc0"]), engage_perimeter_bars=engage_perimeter_bars)
    return {**lit, "core_patch_boundary": "HOOP_CENTRELINE",
            "unconfined_peak_strain_magnitude": abs(cfg["cover_epsc0"]),
            "assumed_hoop_yield_mpa": cfg["fy_rebar_mpa"],
            "hoop_yield_basis": "ASSUMED_EQUAL_TO_SELECTED_LONGITUDINAL_STEEL",
            "residual_strength_basis": "ASSUMED_0.2_FCC_CONCRETE01_ENVELOPE",
            "concrete_law": "Concrete01"}


def consistent_unconfined_core_values(cfg: Mapping[str, Any]) -> dict:
    """Match cover and core material exactly for a controlled reference case.

    [REF docs/source/components/sections/column_confinement_option.py.md]
    Same hoop-centreline partition as the consistent confined case, with
    no confinement strength/strain gain. Explicit core overrides belong
    to a separate sensitivity and are rejected for this reference case.
    """
    return dict(core_fcc_mpa=cfg["cover_fc_mpa"],
                core_epsc0=cfg["cover_epsc0"],
                core_fpcu_mpa=cfg["cover_fcu_mpa"],
                core_epsU=cfg["cover_epsU"],
                core_patch_boundary="HOOP_CENTRELINE",
                concrete_law="Concrete01",
                status="UNCONFINED_MATCHED_REFERENCE")
