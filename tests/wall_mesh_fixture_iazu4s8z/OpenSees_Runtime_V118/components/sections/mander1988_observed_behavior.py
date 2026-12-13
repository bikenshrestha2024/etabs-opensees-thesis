"""Measured confined-concrete behaviour of Mander, Priestley and Park (1988b, L032), for comparison only.

Loads the per-specimen tables (circular spiral columns, rectangular walls) transcribed from the paper into LITERATURE/Components and exposes the
experimental-over-theoretical ratios the paper reports, the reinforcement of every specimen from Figs. 1 and 9 (register keys mander1988b.fig1.*,
mander1988b.fig9.*) and the plain-concrete reference data of Fig. 10. The paper contains no new equation; its theory is the companion paper (L031),
implemented in mander_confinement (ke Eqs. 14-15, f'l Eq. 19, f'cc Eq. 29, eps_cc Eq. 5, energy balance Eq. 64) and cross-checked against these
tables in tests/test_mander1988_observed_complete_20261204.py. Nothing here is applied to the building model.
[REF L032 Mander et al. 1988b, J. Struct. Eng. 114(8):1827-1849]
"""
from __future__ import annotations

import csv
import math
import os
from statistics import mean

from . import mander_confinement as _mc

from . import verified_source_values as _v

_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "LITERATURE", "Components")


def _num(v: str):
    try:
        return float(v)
    except ValueError:
        return v


def _load(name: str) -> list:
    with open(os.path.join(_DIR, name), newline="") as fh:
        return [{k: (v if k in ("unit", "wall") else _num(v)) for k, v in r.items()} for r in csv.DictReader(fh)]


def load_circular_columns() -> list:
    """Per-specimen table of the spiral columns and plain cylinders. [REF L032 Table 2]"""
    return _load("mander1988b_circular_columns.csv")


def load_rectangular_walls() -> list:
    """Per-specimen table of the rectangular walls; confinement and results are blank for the plain walls 7, 8, 15, 16 (their f'co, eps_co, Ec are from Fig. 10). Wall 2 rate corrected to 0.0133 on 2026-12-04. [REF L032 Tables 3, 4, Fig. 10]"""
    return _load("mander1988b_rectangular_walls.csv")


def mean_ratios(rows: list) -> dict:
    """Mean experimental/theoretical f'cc, eps_cc and eps_cu over the rows. [REF L032 Table 2, 3]"""
    return {k: mean(r[k] for r in rows if isinstance(r[k], float)) for k in ("fcc_ratio", "ecc_ratio", "ecu_ratio")}


def reported_circular_means() -> dict:
    """The averages the paper states for the spiral columns. [REF L032 Comparison of Theory and Experiment]"""
    return {"fcc_ratio": _v.value("mander1988b.agreement.fcc_exp_over_theory"),
            "ecc_ratio": _v.value("mander1988b.agreement.ecc_exp_over_theory"),
            "ecu_ratio": _v.value("mander1988b.agreement.ecu_exp_over_theory")}


def ke_in_reported_range(ke: float, circular: bool) -> bool:
    """Whether ke lies in the range stated in the conclusions. [REF L032 Conclusions 2]"""
    lo, hi = (("circular_min", "circular_max") if circular else ("rect_wall_min", "rect_wall_max"))
    return _v.value("mander1988b.ke." + lo) <= ke <= _v.value("mander1988b.ke." + hi)


_CIRCULAR_UNITS = ("a", "b", "c", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12")
_REINFORCED_WALLS = (1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14)


def circular_unit_reinforcement(unit: str) -> dict:
    """Longitudinal bars and spiral of one circular column from Fig. 1 (mm). [REF L032 Fig. 1 table]"""
    if unit not in _CIRCULAR_UNITS:
        raise KeyError(unit)
    g = lambda k: _v.value(f"mander1988b.fig1.unit{unit}.{k}", "mm" if k != "n_long_bars" else None)
    return {"n_long_bars": int(g("n_long_bars")), "long_bar_diameter_mm": g("long_bar_diameter"),
            "spiral_bar_diameter_mm": g("spiral_bar_diameter"), "spiral_pitch_mm": g("spiral_pitch")}


def circular_unit_from_detailing(unit: str, row: dict | None = None) -> dict:
    """Recompute ke, rho_s, rho_cc and f'l of a Table 1 spiral column from its Fig. 1 detailing and core diameter, with the L031 equations.

    ke = (1 - s'/(2 ds))/(1 - rho_cc) (Eq. 15, s' = pitch - spiral bar diameter), rho_s = 4 Asp/(ds s) (Eq. 17), f'l = 0.5 ke rho_s fyh (Eq. 19).
    ds, rho_cc and fyh are taken from the Table 1 row (rho_cc is the printed value). [REF L032 Table 1, Fig. 1; L031 Eqs. 15, 17, 19]
    """
    if row is None:
        row = next(r for r in load_circular_columns() if r["unit"] == unit)
    d = circular_unit_reinforcement(unit)
    ds = row["core_diameter_mm"]
    a_sp = math.pi * d["spiral_bar_diameter_mm"] ** 2 / 4.0
    rho_s = 4.0 * a_sp / (ds * d["spiral_pitch_mm"])
    clear = d["spiral_pitch_mm"] - d["spiral_bar_diameter_mm"]
    ke = _mc.confinement_effectiveness_circular(ds, clear, row["rho_cc"], spiral=True)
    fl = _mc.effective_lateral_pressure_circular(ke, rho_s, row["fyh_MPa"])
    rho_cc_geo = d["n_long_bars"] * math.pi * d["long_bar_diameter_mm"] ** 2 / 4.0 / (math.pi * ds ** 2 / 4.0)
    return {"ke": ke, "rho_s": rho_s, "fl_MPa": fl, "rho_cc_from_bars": rho_cc_geo}


def wall_reinforcement_ratios(wall: int) -> dict:
    """rho_l (gross 150 x 700) and rho_cc (core to hoop centreline) of a reinforced wall from its Fig. 9 detailing. [REF L032 Fig. 9, Table 3]"""
    if wall not in _REINFORCED_WALLS:
        raise KeyError(wall)
    g = lambda k, u="mm": _v.value(f"mander1988b.fig9.wall{wall}.{k}", u)
    n, db, dh = int(g("n_long_bars", None)), g("long_bar_diameter"), g("hoop_bar_diameter")
    b, t, c = (_v.value(f"mander1988b.wall.{k}", "mm") for k in ("width", "thickness", "cover_to_hoop"))
    ast = n * math.pi * db * db / 4.0
    bc, dc = b - 2.0 * c - dh, t - 2.0 * c - dh
    return {"rho_l_gross": ast / (b * t), "rho_cc": ast / (bc * dc), "core_width_mm": bc, "core_depth_mm": dc}


def plain_wall_data(wall: int) -> dict:
    """f'co, eps_co, eps_cu (MPa, 1) and Ec (MPa) of plain wall 7, 8, 15 or 16. [REF L032 Fig. 10]"""
    if wall not in (7, 8, 15, 16):
        raise KeyError(wall)
    k = lambda n: _v.value(f"mander1988b.plainwall{wall}.{n}")
    return {"fco_MPa": k("fco"), "eco": k("eco"), "ecu": k("ecu"), "Ec_MPa": k("Ec")}


def plain_wall_for_table4(wall: int) -> int:
    """Plain wall whose Fig. 10 data are the f'co, eps_co, Ec of Table 4 for the given reinforced wall (same batch and strain rate). [REF L032 Table 4 note a, Fig. 10]"""
    if wall == 2:
        return 7
    if wall in (1, 3, 4, 5, 6):
        return 8
    if wall in (9, 10, 11, 12, 13, 14):
        return 15
    raise KeyError(wall)


def printed_ratio_mismatches(rows: list, *, tol_fcc: float = 0.012, tol_strain: float = 0.05) -> list:
    """Rows whose printed experimental/theoretical ratio differs from the quotient of the printed values by more than the rounding tolerance.

    Returns (id, quantity, quotient, printed). Rounding of three-digit table entries explains up to about 1 percent for f'cc and 5 percent for strains;
    anything larger is a printed inconsistency (found: Table 4 wall 14 eps_cc, 1.70 printed vs 0.0046/0.0043 = 1.07). [REF L032 Tables 2, 4]
    """
    out = []
    for r in rows:
        ident = r.get("unit", r.get("wall"))
        for exp, theo, ratio, tol in (("fcc_exp_MPa", "fcc_theo_MPa", "fcc_ratio", tol_fcc), ("ecc_exp", "ecc_theo", "ecc_ratio", tol_strain),
                                      ("ecu_exp", "ecu_theo", "ecu_ratio", tol_strain)):
            if not isinstance(r[ratio], float):
                continue
            q = r[exp] / r[theo]
            if abs(q - r[ratio]) > tol * max(1.0, r[ratio]):
                out.append((ident, ratio, q, r[ratio]))
    return out


def strain_rate_magnification(fco_fast: float, fco_slow: float) -> float:
    """Measured dynamic magnification of the unconfined strength, f'co(fast)/f'co(slow) (plain walls 7/8: 29/26, 15/16: 43/38). [REF L032 Fig. 10]"""
    return fco_fast / fco_slow


def hoop_grade_ecu_ratio(fyh_reference: float = 275.0, fyh_new: float = 380.0) -> float:
    """eps_cu scale when rho_s is reduced inversely to fyh: fyh_reference/fyh_new (printed 275/380 = 0.72 for grade 380 against grade 275 hoops).

    The paper's argument: the strain energy of the hoops at fracture per unit steel volume is about the same for both grades (Usf), so a reduced hoop
    volume has proportionally less energy. A scaling statement for design comparison, not a model of a given section. [REF L032 Effect of Grade of Transverse Reinforcement]
    """
    return fyh_reference / fyh_new


def energy_balance_ecu_from_row(row: dict, rho_s_scale: float = 1.0) -> float | None:
    """Eq. 64 solved with a table row's printed theoretical f'cc and eps_cc, plain-concrete f'co, Ec and longitudinal steel; ``rho_s_scale`` multiplies rho_s.

    Circular rows use rho_s as printed (scale 1; result 1.01-1.15 x the printed theoretical eps_cu). Wall rows reproduce the printed values only with
    scale 0.5 (see ``mander_confinement.ultimate_strain_numerical_energy_balance``). [REF L032 Tables 2, 4; L031 Eq. 64]
    """
    return _mc.ultimate_strain_numerical_energy_balance(
        rho_s_scale * row["rho_s"], row["fco_MPa"], row["fcc_theo_MPa"], row["ecc_theo"], row["Ec_GPa"] * 1000.0, row["rho_cc"], row["fy_MPa"])
