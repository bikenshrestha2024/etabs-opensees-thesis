"""Linear FVD screening of the CO diagonals from the exported model data of the supplied ETABS file (no native run); the outrigger storey is read from the input, never fixed in code.

[REF L116 Tan et al. 2014 Eq. 11, 12, 29 (through damped_outrigger_analysis.tan2014_tune_cd)]
[REF L158 series damper-brace rule (through modelling_validation_literature.l158_rho)]
[REF L172 Morales-Beltran et al. 2018 Sect. 3.1: exponent 1 and optimum position 0.7-0.8 H]
[REF docs/source/components/sections/fvd_screening_from_model.py.md]

Everything is read from OpenSees_Complete_Model_Data_V118.json: height, wall plan and thickness, column area and E, brace area, E and length,
and the load patterns. No source value is added. Geometry derivations (not source values): the core EI is the plan second moment of the shell wall
segments about their centroid times the ULS 0.5 flexural factor of the V138 exploratory model; a vertical damper of coefficient Cv acting between
outrigger tip and column is replaced by diagonal dashpots of coefficient Cd with Cv = sum(Cd sin^2 theta) (statics for exponent 1).
Only the LINEAR case (alpha = 1) is sized here because it needs no device amplitude; alpha < 1 needs the stroke of a native run.
Mass is the NBC 105:2025 Table 5-1 seismic mass (dead patterns x 1.0 plus the 'Live' pattern x 0.3, assumed 'other live'), not the full
1.0D+1.0L gravity mass. The first period is the exploratory V138 value (assumed materials, elastic walls); it is not design acceptance.
"""
from __future__ import annotations

import math

from components.nbc105.constants import GRAVITY_M_S2
from .brace_lot_plan import classify_model_brace_roles
from .damped_outrigger_analysis import tan2014_tune_cd
from .modelling_validation_literature import l158_rho

G = GRAVITY_M_S2   # repo single definition of g (components/nbc105/constants.py)
ULS_WALL_FLEXURAL_FACTOR = 0.5   # V138 ASSUMPTIONS_NOT_DESIGN: wall flexural factor ULS 0.5
C_SEARCH_MAX = 10.0              # non-dimensional c search bound; the default of 1.0 clips this building's optimum
LIVE_PATTERN_FACTOR = 0.3        # Table 5-1 'other live'; roof live and storage classification not separated in the export
DEAD_PATTERNS_NOTE = "every pattern except 'Live' at 1.0"


def table51_seismic_mass(model: dict) -> dict:
    """Seismic mass in kN*s^2/m from the pattern split: dead patterns x 1.0, 'Live' x 0.3. [REF NBC 105:2025 5.2 Table 5-1, printed p. 30]"""
    pat = model["gravity_by_pattern_kN"]
    live = float(pat.get("Live", 0.0))
    dead = float(sum(v for k, v in pat.items() if k != "Live"))
    w = dead + LIVE_PATTERN_FACTOR * live
    return {"dead_kN": dead, "live_kN": live, "seismic_weight_kN": w, "mass": w / G,
            "gravity_mass_for_comparison": (dead + live) / G, "live_factor": LIVE_PATTERN_FACTOR}


def core_plan_properties(model: dict) -> dict:
    """Centroid and storey-averaged second moments of the SHEAR WALL shells about the centroid (gross, E from the shells).

    [REF L116 Tan 2014 uniform-core cantilever model, core stiffness EI]
    """
    nodes = {int(k): v for k, v in model["nodes"].items()}
    bands = {}
    for s in model["shells"]:
        if s["category"] != "SHEAR WALL":
            continue
        pts = sorted((nodes[n] for n in s["nodes"]), key=lambda p: p[2])
        a, b = pts[0], pts[1]
        if abs(pts[0][2] - pts[1][2]) > 1e-6 or abs(pts[2][2] - pts[0][2]) < 1e-6:
            continue                                   # not a vertical wall quad
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < 1e-9:
            continue
        t, e = s["properties"]["thickness"], s["properties"]["E"]
        bands.setdefault(round(a[2], 4), []).append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, l, t, e, (b[0] - a[0]) / l, (b[1] - a[1]) / l))
    if not bands:
        raise ValueError("no vertical wall shells found")
    allseg = [x for seg in bands.values() for x in seg]
    area = sum(t * l for _, _, l, t, _, _, _ in allseg)
    xbar = sum(t * l * x for x, _, l, t, _, _, _ in allseg) / area
    ybar = sum(t * l * y for _, y, l, t, _, _, _ in allseg) / area
    ix, iy = [], []
    for seg in bands.values():
        ix.append(sum(t * (l * (x - xbar) ** 2 + l ** 3 * cx ** 2 / 12.0) for x, _, l, t, _, cx, _ in seg))
        iy.append(sum(t * (l * (y - ybar) ** 2 + l ** 3 * cy ** 2 / 12.0) for _, y, l, t, _, _, cy in seg))
    e = allseg[0][4]
    return {"xbar_m": xbar, "ybar_m": ybar, "E_kN_m2": e, "I_for_X_displacement_m4": sum(ix) / len(ix),
            "I_for_Y_displacement_m4": sum(iy) / len(iy), "storey_bands": len(bands)}


def co_diagonal_geometry(model: dict) -> list:
    """One record per CO diagonal: direction (X or Y by the larger horizontal projection), arm, sin(theta), axial stiffness, column A and E.

    [REF L116 Tan 2014 outrigger arm and column terms; L172 Morales-Beltran 2018 CO diagonal role]
    """
    nodes = {int(k): v for k, v in model["nodes"].items()}
    core = core_plan_properties(model)
    roles = classify_model_brace_roles(model)
    col_of = {}
    for f in model["frames"]:
        if f["category"] == "COLUMN":
            for n in f["nodes"]:
                col_of.setdefault(n, f)
    wall_nodes = {n for s in model["shells"] if s["category"] == "SHEAR WALL" for n in s["nodes"]}
    out = []
    for f in model["frames"]:
        r = roles.get(f["object"])
        if not r or r["role"] != "CO":
            continue
        i, j = f["nodes"]
        far = j if i in wall_nodes else i
        pi, pj, pf = nodes[i], nodes[j], nodes[far]
        dx, dy, dz = abs(pj[0] - pi[0]), abs(pj[1] - pi[1]), abs(pj[2] - pi[2])
        length = f["length"]
        col = col_of.get(far)
        direction = "X" if dx >= dy else "Y"
        arm = abs(pf[0] - core["xbar_m"]) if direction == "X" else abs(pf[1] - core["ybar_m"])
        out.append({"object": f["object"], "direction": direction, "arm_m": arm, "sin_theta": dz / length, "length_m": length,
                    "kb_kN_m": f["properties"]["E"] * f["properties"]["A"] / length, "z_mid_m": r["z_mid_m"],
                    "column_A_m2": col["properties"]["A"] if col else None, "column_E_kN_m2": col["properties"]["E"] if col else None})
    return out


def screen_linear_fvd(model: dict, *, period_s: float, matched_periods_s: dict | None = None) -> dict:
    """Linear (alpha = 1) FVD candidate Cd and K per CO diagonal and direction. period_s is the first period of the exploratory V138 modal run.

    [REF L116 Tan 2014 optimum Cd; L158 K = rho Cd series damper-brace rule; L172 Morales-Beltran 2018 linear damper exponent 1]

    Status LITERATURE_PROCEDURE_SCREEN: the stiffness of the core is an exported-geometry estimate and the position is that of the supplied ETABS file's outrigger storey (see brace_lot_plan.outrigger_level_summary), so the
    resulting damping ratio zeta_max is what that position can give, not a target met by the building.

    matched_periods_s (optional, e.g. {"X": 1.4453, "Y": 2.0388}): ANALYST SENSITIVITY, not a published step. The core EI of that direction is scaled by
    (T_cantilever / T_target)^2 so the analytic Tan cantilever (w1 = 3.516 sqrt(EI / (m L^4))) has the building's period. Default None keeps the
    as-published screen. The scale and the analytic period are returned per direction.
    """
    if not (math.isfinite(period_s) and period_s > 0):
        raise ValueError("period_s must be positive")
    L = max(v[2] for v in model["nodes"].values()) - model["base_z_m"]
    mass = table51_seismic_mass(model)
    core = core_plan_properties(model)
    diag = co_diagonal_geometry(model)
    omega = 2 * math.pi / period_s
    result = {"height_m": L, "seismic_mass": mass, "core": core, "period_s": period_s, "omega_rad_s": omega, "directions": {}}
    for d, key in (("X", "I_for_X_displacement_m4"), ("Y", "I_for_Y_displacement_m4")):
        ds = [x for x in diag if x["direction"] == d]
        if not ds:
            continue
        if any(x["column_A_m2"] is None for x in ds):
            raise ValueError(f"CO diagonal in direction {d} ends on a joint that belongs to no column")
        ei = ULS_WALL_FLEXURAL_FACTOR * core["E_kN_m2"] * core[key]
        t_tan = 2 * math.pi / (3.5160 * math.sqrt(ei / ((mass["mass"] / L) * L ** 4)))
        ei_scale = 1.0
        if matched_periods_s and d in matched_periods_s:
            t_target = float(matched_periods_s[d])
            if not (math.isfinite(t_target) and t_target > 0):
                raise ValueError(f"matched period for {d} must be positive")
            ei_scale = (t_tan / t_target) ** 2
            ei *= ei_scale
        r = sum(x["arm_m"] for x in ds) / len(ds)
        ac = sum(x["column_A_m2"] for x in ds) / len(ds)
        ec = sum(x["column_E_kN_m2"] for x in ds) / len(ds)
        zpos = sum(x["z_mid_m"] for x in ds) / len(ds) / L
        tan = tan2014_tune_cd(L=L, m=mass["mass"] / L, EI=ei, Ec=ec, Ac=ac, r=r, alpha_pos=zpos, c_max=C_SEARCH_MAX)
        if tan["c_opt"] >= C_SEARCH_MAX - 1e-9:
            raise ValueError(f"Tan optimum in direction {d} lies at the search bound")
        s2 = sum(x["sin_theta"] ** 2 for x in ds)
        cd = 2.0 * tan["Cd_opt"] / s2                  # two outrigger tips per direction, diagonals in parallel
        kb = sum(x["kb_kN_m"] for x in ds) / len(ds)
        rho = l158_rho(cd=cd, alpha=1.0, kb=kb, omega=omega, delta_d0=0.01, u_tot=0.01)   # amplitude drops out for alpha = 1
        result["directions"][d] = {"n_diagonals": len(ds), "EI_kN_m2": ei, "arm_m": r, "column_A_m2": ac, "column_E_kN_m2": ec, "alpha_pos": zpos,
                                   "p": tan["p"], "zeta_max_first_mode": tan["zeta_max"], "Cd_vertical_per_tip_kN_s_m": tan["Cd_opt"],
                                   "ei_scale": ei_scale, "analytic_cantilever_T1_s": t_tan, "matched_period_s": (matched_periods_s or {}).get(d),
                                   "sum_sin2": s2, "Cd_per_diagonal_kN_s_m": cd, "kb_kN_m": kb, "rho": rho, "K_kN_m": rho * cd, "alpha": 1.0}
    result["status"] = ("LITERATURE_PROCEDURE_SCREEN; linear case only; exploratory V138 period, ULS 0.5 core factor, Table 5-1 mass with 'Live' as other live; "
                        "native modal and nonlinear confirmation, capacity and weight review pending")
    return result


def apply_screening_to_lot2(lot2: dict, model: dict, screening: dict) -> dict:
    """Return a copy of the FVD lot scenario with the screened K, Cd and alpha on every CO assignment. The lot stays inactive and unreviewed.

    [REF L172 Morales-Beltran 2018 and L116 Tan 2014: candidates only, not a calibrated device]

    The activation gate in the override loader still needs weight_reviewed True and a citation, so a screened candidate cannot run by itself.
    """
    import copy
    out = copy.deepcopy(lot2)
    if out.get("active"):
        raise ValueError("lot scenario must be inactive")
    direction = {x["object"]: x["direction"] for x in co_diagonal_geometry(model)}
    for key, a in out["assignments"].items():
        obj = key.split(":", 1)[1]
        d = screening["directions"].get(direction.get(obj))
        if d is None:
            raise ValueError(f"no screened direction for {key}")
        a["parameters"].update({"K": d["K_kN_m"], "Cd": d["Cd_per_diagonal_kN_s_m"], "alpha": 1.0, "weight_reviewed": False})
        a["status"] = ("CANDIDATE; LITERATURE_PROCEDURE_SCREEN, linear alpha 1; not calibrated; weight review, native modal check and "
                       "nonlinear confirmation pending")
        a["screen_direction"] = direction[obj]
    out["note"] = (str(out.get("note", "")) + " Screened linear candidates added 2026-12-10 from the exported model geometry of the supplied ETABS file (fvd_screening_from_model); "
                   "still inactive.").strip()
    return out


def series_optimum_cd(*, kb: float, omega: float) -> float:
    """Cd that maximises the energy a linear dashpot dissipates per cycle when it sits in series with a spring kb at circular frequency omega.

    [REF derivation: W = pi omega Cd u^2 / (1 + (omega Cd / kb)^2) peaks at Cd = kb / omega; mathematical identity, no source value]
    """
    if not (math.isfinite(kb) and math.isfinite(omega) and kb > 0 and omega > 0):
        raise ValueError("kb and omega must be positive finite numbers")
    return kb / omega


def screen_bt_periphery(model: dict, *, period_s: float) -> dict:
    """Linear (alpha = 1) FVD candidate Cd and K for every BT belt-truss periphery brace, from the brace's own axial stiffness.

    [REF L158 Eq. 15 series damper-brace K = rho Cd; series_optimum_cd identity; L172 Morales-Beltran 2018 placement caution]

    No registered paper sizes a belt-truss damper (Tan 2014 needs the core-outrigger arm), so this is a local screen: each brace is
    treated as dashpot in series with its own axial stiffness against rigid supports. That makes Cd an upper bound on the useful
    value, because the real belt truss and columns are flexible; the native modal and nonlinear runs must set the final value.
    """
    if not (math.isfinite(period_s) and period_s > 0):
        raise ValueError("period_s must be positive")
    omega = 2 * math.pi / period_s
    roles = classify_model_brace_roles(model)
    out = {"period_s": period_s, "omega_rad_s": omega, "braces": {}}
    for f in model["frames"]:
        r = roles.get(f["object"])
        if f["category"] != "BRACE" or not r or r["role"] != "BT":
            continue
        kb = f["properties"]["E"] * f["properties"]["A"] / f["length"]
        cd = series_optimum_cd(kb=kb, omega=omega)
        rho = l158_rho(cd=cd, alpha=1.0, kb=kb, omega=omega, delta_d0=0.01, u_tot=0.01)   # amplitude drops out for alpha = 1
        out["braces"][f["object"]] = {"kb_kN_m": kb, "Cd_kN_s_m": cd, "rho": rho, "K_kN_m": rho * cd, "alpha": 1.0, "z_mid_m": r["z_mid_m"]}
    out["status"] = ("LOCAL_SERIES_SCREEN; linear case only; rigid supports assumed, so Cd is an upper bound on the useful value; no registered "
                     "belt-truss damper procedure; exploratory V138 period; native modal and nonlinear confirmation and weight review pending")
    return out


def apply_screening_to_periphery_lot(lot4: dict, model: dict, co_screening: dict, bt_screening: dict) -> dict:
    """Copy of the periphery lot with CO values from the lot 2 screen and BT values from the local screen. Stays inactive and unreviewed.

    [REF L116 Tan 2014 (CO); L158 Eq. 15 (K); series_optimum_cd (BT)]
    """
    import copy
    out = copy.deepcopy(lot4)
    if out.get("active"):
        raise ValueError("lot scenario must be inactive")
    direction = {x["object"]: x["direction"] for x in co_diagonal_geometry(model)}
    for key, a in out["assignments"].items():
        obj = key.split(":", 1)[1]
        if a["study_role"] == "CO":
            d = co_screening["directions"].get(direction.get(obj))
            if d is None:
                raise ValueError(f"no screened direction for {key}")
            vals = {"K": d["K_kN_m"], "Cd": d["Cd_per_diagonal_kN_s_m"], "alpha": 1.0}
            a["screen_direction"] = direction[obj]
            basis = "L116 Tan 2014 screen"
        else:
            b = bt_screening["braces"].get(obj)
            if b is None:
                raise ValueError(f"no screened BT brace for {key}")
            vals = {"K": b["K_kN_m"], "Cd": b["Cd_kN_s_m"], "alpha": 1.0}
            basis = "local series screen, rigid supports (upper bound)"
        a["parameters"].update(vals, weight_reviewed=False)
        a["status"] = f"CANDIDATE; {basis}, linear alpha 1; not calibrated; weight review, native modal check and nonlinear confirmation pending"
    out["note"] = (str(out.get("note", "")) + " Screened candidates added 2026-12-10 (apply_screening_to_periphery_lot); still inactive.").strip()
    return out
