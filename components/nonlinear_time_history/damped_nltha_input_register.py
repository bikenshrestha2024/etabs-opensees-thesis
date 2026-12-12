"""Minimum literature-based input register for the damped (FVD) outrigger NLTHA.

[REF docs/source/components/nonlinear_time_history/damped_nltha_input_register.py.md (software rule; no external source)]
One row per input the damped run needs: value, unit, register keys, status. Values come from ``verified_source_values`` only; a missing
value is reported as NO_REGISTRY_VALUE, never filled in. Rows are research inputs, not project calibration or acceptance.
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as _v

LITERATURE = "LITERATURE_REGISTRY_VALUE"
RANGE = "LITERATURE_RANGE_CHOOSE_AND_DOCUMENT"
MODEL = "MODEL_VALUE_SOURCE_NOT_RECORDED"
GAP = "NO_REGISTRY_VALUE"


def _val(key):
    return _v.value(key)


def _row(group, name, value, unit, keys, status, note=""):
    return dict(group=group, input=name, value=value, unit=unit, register_keys="; ".join(keys), status=status, note=note)


def damper_law_checks(alpha, C_si, C_mm, Fmax_kN):
    """Check Cd units and solve the screening force law for velocity at Fmax.

    [REF OpenSees ViscousDamper material documentation, damper force law]
    """
    converted = C_mm * 1000.0 ** alpha
    v_at_fmax = (Fmax_kN / C_si) ** (1.0 / alpha)
    return dict(C_si_from_mm=converted, C_unit_consistent=math.isclose(converted, C_si, rel_tol=1e-3),
                velocity_at_Fmax_m_s=v_at_fmax)


def lot_capacity_check(lot, fmax_kN):
    """Velocity at which each candidate's Cd*v^alpha reaches the rated force Fmax: a tiny value means the device could not be built as sized.

    [REF components/sections/damped_outrigger_analysis.py fvd_setup_from_literature: capacity and stroke are not checked there]
    """
    rows = {}
    for name, sel in (lot.get("assignments") or {}).items():
        p = sel["parameters"]
        Cd, a = float(p["Cd"]), float(p["alpha"])
        rows[name] = dict(Cd=Cd, alpha=a, K=float(p["K"]), velocity_at_Fmax_m_s=(fmax_kN / Cd) ** (1.0 / a))
    return rows


def build_register(run_config=None, lot=None):
    """Build the damped outrigger register with optional replay inputs.

    [REF LITERATURE/Components/VERIFIED_SOURCE_VALUES.md parameter locators and units]
    """
    cfg = run_config or {}
    rows = []
    # --- damper law (Taylor-type FVD, Maxwell model in OpenSees ViscousDamper)
    a, C, Cmm = _val("ozkaya2026.fvd.alpha"), _val("ozkaya2026.fvd.C_printed_kN_per_mps_alpha"), _val("ozkaya2026.fvd.C")
    chk = damper_law_checks(a, C, Cmm, _val("ozkaya2026.fvd.Fmax"))
    rows += [
        _row("Damper", "alpha (velocity exponent)", a, "-", ["ozkaya2026.fvd.alpha"], LITERATURE,
             "Nonlinear dampers in the register: 0.4 (Ozkaya), 0.3 (Korkmaz nonlinear); linear 1.0; allowed range 0.15-2 (Morales 2018)."),
        _row("Damper", "Cd, kN-m-s basis", C, "kN/(m/s)^alpha", ["ozkaya2026.fvd.C_printed_kN_per_mps_alpha"], LITERATURE,
             "Convert once only: Cd(m) = Cd(mm) x 1000^alpha; consistent with the mm/s value: " + str(chk["C_unit_consistent"])),
        _row("Damper", "Cd, mm basis", Cmm, "kN/(mm/s)^alpha", ["ozkaya2026.fvd.C"], LITERATURE),
        _row("Damper", "Approximate reference force (Table 6)", _val("ozkaya2026.fvd.Fmax"), "kN",
             ["ozkaya2026.fvd.Fmax", "ozkaya2026.fvd.Fmax_kips"], LITERATURE,
             "Table 6 pairs approximately 2 MN with nominal 440 kip. The uncapped curve reaches the rounded force at v = %.3f m/s." % chk["velocity_at_Fmax_m_s"]),
        _row("Damper", "K (damper + extender assembly stiffness)", _val("ozkaya2026.fvd.Keff"), "kN/m", ["ozkaya2026.fvd.Keff"], LITERATURE,
             "Maxwell spring in series with the dashpot; do not derive from Cd/tau."),
        _row("Damper", "Brace E", _val("ozkaya2026.fvd.brace_E"), "MPa", ["ozkaya2026.fvd.brace_E"], LITERATURE),
        _row("Damper", "Brace area", _val("ozkaya2026.fvd.brace_A"), "m2", ["ozkaya2026.fvd.brace_A"], LITERATURE),
        _row("Damper", "Temperature dependence of Cd", None, "-", [], GAP, "No value in the register; needs a cited source before any claim on temperature."),
        _row("Damper", "Fatigue / cumulative-travel limit of the FVD", None, "-", [], GAP, "Register fatigue keys cover BRB and steel, not FVD seals."),
    ]
    # --- structural damping
    rows += [
        _row("Damping", "Inherent (Rayleigh) damping ratio, literature range",
             "%.3f to %.3f" % (_val("malik2023.inherent_damping"), _val("saxena2022.inherent_damping")), "-",
             ["malik2023.inherent_damping", "morales2018.bldg.inherent_damping", "chalarca2022.sdof.inherent_damping",
              "xue2023.bldg.inherent_damping", "saxena2022.inherent_damping", "korkmaz2026.inherent_damping"], RANGE,
             "Studies with supplemental FVD damping mostly use 2 percent so the added damping is not hidden; NBC 105:2025 caps checked modal damping at 5 percent."),
        _row("Damping", "Inherent damping used in the replay", cfg.get("inherent_damping_ratio"), "-", [], MODEL if cfg else GAP,
             "Choose within the literature range and record the reason."),
    ]
    # --- structural materials (single PEER card for walls)
    from components.sections.verified_source_values import peer_b3_wall_cards
    card = peer_b3_wall_cards()
    rows += [
        _row("Walls", "Concrete f'c (PEER web card)", -card["web_concrete"]["fpcc"], "MPa", ["peer_b3.concrete.fpc"], LITERATURE, "PEER specimen card."),
        _row("Walls", "Steel fy (PEER web card)", card["steel_web"]["fyp"], "MPa", ["peer_b3.steel.fyX"], LITERATURE),
        _row("Walls", "Web reinforcement ratio rho (x and y)", card["rho"]["rouXw"], "-", ["peer_b3.rho.rouXw", "peer_b3.rho.rouYw"], LITERATURE,
             "Project bars give about 0.00524; not mixed into the single-source card."),
        _row("Walls", "FSAM nu (friction coefficient)", card["fsam"]["nu"], "-", ["peer_b3.fsam.nu", "peer2015_12.fsam.nu_range_max"], LITERATURE, "The specimen input is 0.8. The report also gives a range of 0 to 1.5."),
        _row("Walls", "FSAM alfadow", card["fsam"]["alpha"], "-", ["peer_b3.fsam.alfadow", "peer2015_12.fsam.alfadow_range_max"], LITERATURE, "The specimen input is 0.01. The report also gives a range of 0 to 0.05."),
        _row("Walls", "Boundary-zone length", None, "m", [], GAP,
             "Research option: outermost K mesh panels from node positions (wall_boundary_mapping --from-node-positions); design length needs drawings."),
        _row("Braces", "Brace steel fy override in the replay", (cfg.get("material_overrides") or {}).get("brace.fy_mpa"), "MPa", [], MODEL,
             "Nominal; grade not in the model."),
        _row("Solver", "Newmark gamma / beta", "0.5 / 0.25", "-", ["l158.newmark.gamma", "l158.newmark.beta"], LITERATURE),
        _row("Solver", "Convergence tolerance used", cfg.get("convergence_tolerance"), "-", ["kolozvari2019.solver.tolerance"], MODEL if cfg else GAP,
             "Literature wall solver tolerance is 1e-5; the replay uses 1e-6."),
    ]
    if lot:
        fmax = _val("ozkaya2026.fvd.Fmax")
        checks = lot_capacity_check(lot, fmax)
        worst = min(c["velocity_at_Fmax_m_s"] for c in checks.values())
        best = max(c["velocity_at_Fmax_m_s"] for c in checks.values())
        c0 = next(iter(checks.values()))
        rows.append(_row("Damper", "Lot-2 candidate: velocity at which Cd v^alpha reaches the rounded 2 MN reference",
                         "%.4f to %.4f" % (worst, best), "m/s", ["ozkaya2026.fvd.Fmax"], MODEL,
                         "Candidate Cd about %.3g kN s/m (alpha %.1f): the rated force is reached at millimetres per second, so the linear Tan screen "
                         "cannot be built as sized. Re-size with a nonlinear alpha (0.3 to 1.0 bracket) and a capacity-limited Cd before a damped run." % (c0["Cd"], c0["alpha"])))
    return rows
