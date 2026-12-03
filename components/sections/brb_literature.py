"""BRB relations and data from Cao et al. (2024) and Aguaguina et al. (2020). Units: kN, mm, MPa unless stated.

[REF L013 Cao, Zhou, Takagi, Jiang, Deng, Fang (2024), Earthq. Eng. Eng. Vib. 23, 957-971, DOI 10.1007/s11803-024-2282-4, Eqs. 1-9, Tables 1-3, 5]
[REF L055 Aguaguina, Zhou, Zhou (2020), Data in Brief 28, 104803, DOI 10.1016/j.dib.2019.104803, Tables 1-4]
Guide: docs/source/components/sections/brb_literature.py.md. The numbers are papers' case-study values, not calibration of this project's braces.
"""
from __future__ import annotations

import math
from typing import Sequence

from components.sections.verified_source_values import value


def cao2024_initial_stiffness(Ky: float, Kt: float, Kc: float) -> float:
    """Eq. 1: K = 1 / (1/Ky + 2/Kt + 2/Kc) (yield segment once, two transition and two connection segments). Any consistent unit. [REF L013 Cao 2024]"""
    if min(Ky, Kt, Kc) <= 0:
        raise ValueError("segment stiffnesses must be positive")
    return 1.0 / (1.0 / Ky + 2.0 / Kt + 2.0 / Kc)


def cao2024_segment_stiffness(E: float, A: float, L: float) -> float:
    """Eq. 2: K = E A / L. [REF L013 Cao 2024]"""
    if min(E, A, L) <= 0:
        raise ValueError("E, A and L must be positive")
    return E * A / L


def cao2024_transition_area(Ac: float, Ay: float) -> float:
    """Eq. 3: At = (Ac - Ay) / (ln Ac - ln Ay), the equivalent area of the tapered transition segment. [REF L013 Cao 2024]"""
    if Ac <= 0 or Ay <= 0:
        raise ValueError("areas must be positive")
    return Ac if math.isclose(Ac, Ay) else (Ac - Ay) / (math.log(Ac) - math.log(Ay))


def cao2024_yield_force(Ay: float, sigma_y: float) -> float:
    """Eq. 4: Fy = Ay sigma_y. [REF L013 Cao 2024]"""
    return Ay * sigma_y


def cao2024_yield_displacement(Fy: float, K: float) -> float:
    """Eq. 5: dy = Fy / K. [REF L013 Cao 2024]"""
    if K <= 0:
        raise ValueError("K must be positive")
    return Fy / K


def cao2024_restrainer_buckling_load(E: float, Ir: float, L: float) -> float:
    """Eq. 7: PE = pi^2 E Ir / L^2 (Ir out-of-plane inertia of the restrainer, L total BRB length). Eq. 6: restraining ratio = PE / Fy. [REF L013 Cao 2024]"""
    if min(E, Ir, L) <= 0:
        raise ValueError("E, Ir and L must be positive")
    return math.pi ** 2 * E * Ir / L ** 2


def cao2024_cpd(cycles: Sequence[tuple], dy: float) -> float:
    """Eq. 8: CPD = sum_i [ 2 (|dt_i| + |dc_i|) / dy - 4 ] over cycles given as (max tensile, max compressive) deformations. [REF L013 Cao 2024]"""
    if dy <= 0:
        raise ValueError("dy must be positive")
    return sum(2.0 * (abs(t) + abs(c)) / dy - 4.0 for t, c in cycles)


def cao2024_equivalent_damping(loop_area: float, strain_energy_area: float) -> float:
    """Eq. 9: zeta = (1 / 2 pi) area(ABC + CDA) / area(OBE + ODF); areas read from the loop as in the paper's Fig. 13. [REF L013 Cao 2024]"""
    if strain_energy_area <= 0:
        raise ValueError("strain-energy area must be positive")
    return loop_area / (2.0 * math.pi * strain_energy_area)


# ----------------------------------------------------------------------------- Aguaguina 2020 Tables 3 and 4
# (cycles, strain amplitude); amplitude is a strain in percent, or ("eps_y", k) for k times the first-yield strain
_PROTOCOLS = {
    ("US", 0.50): [(2, "y"), (2, 1.0), (2, 2.0), (2, 3.0), (2, 4.0)],
    ("US", 0.60): [(2, "y"), (2, 0.83), (2, 1.65), (2, 2.48), (2, 3.3)],
    ("EU", 0.50): [(5, 0.5), (5, 1.0), (10, 2.0)],
    ("EU", 0.60): [(5, 0.41), (5, 0.83), (10, 1.65)],
    ("CN", 0.50): [(3, "y"), (3, 0.67), (3, 1.0), (3, 1.33), (3, 2.0), (3, 2.4)],
    ("CN", 0.60): [(3, "y"), (3, 0.55), (3, 0.83), (3, 1.1), (3, 1.65), (3, 1.98)],
    ("JP", None): [(3, "y"), (3, 0.5), (3, 1.0), (3, 2.0), (3, 3.0)],
    ("CA", None): [(8, ("eps_y", 1.0)), (6, ("eps_y", 1.5)), (4, ("eps_y", 2.5)), (3, ("eps_y", 3.5)), (2, ("eps_y", 4.5)), (2, ("eps_y", 5.5))],
    ("GLP-1", 0.50): [(3, "y"), (3, 1.0), (2, 1.8), (2, 2.4), (2, 3.0), (2, 4.0)],
    ("GLP-2", 0.60): [(3, "y"), (3, 0.8), (2, 1.5), (2, 2.0), (2, 2.5), (2, 3.3)],
}


def aguaguina2020_protocol(name: str, ylr: float | None, eps_y_percent: float) -> list:
    """Loading history of Tables 3 and 4 as (cycles, amplitude in units of the first-yield strain), for a specimen with first-yield strain ``eps_y_percent``. [REF L055 Aguaguina 2020]

    ``name`` in US, EU, CN, JP, CA, GLP-1, GLP-2; ``ylr`` 0.50 or 0.60 where the paper gives it (None for JP and CA).
    Amplitudes are as printed (rounded), so the peak ductility can differ slightly from the paper's mu_max.
    """
    key = (name, None if name in ("JP", "CA") else (None if ylr is None else round(float(ylr), 2)))
    try:
        steps = _PROTOCOLS[key]
    except KeyError:
        raise ValueError(f"no protocol {name!r} for YLR {ylr!r} in Tables 3 and 4") from None
    if eps_y_percent <= 0:
        raise ValueError("eps_y_percent must be positive")
    out = []
    for n, a in steps:
        if a == "y":
            mu = 1.0
        elif isinstance(a, tuple):
            mu = a[1]
        else:
            mu = a / eps_y_percent
        out.append((n, mu))
    return out


def aguaguina2020_protocol_strains(name: str, ylr: float | None, eps_y_percent: float) -> list:
    """The same history as ``aguaguina2020_protocol`` but as (cycles, core strain as a fraction); printed percent amplitudes are divided by 100 exactly,
    the first-yield step uses ``eps_y_percent / 100`` and the CA steps use k times it. [REF L055 Aguaguina 2020, Tables 3-4]"""
    key = (name, None if name in ("JP", "CA") else (None if ylr is None else round(float(ylr), 2)))
    try:
        steps = _PROTOCOLS[key]
    except KeyError:
        raise ValueError(f"no protocol {name!r} for YLR {ylr!r} in Tables 3 and 4") from None
    ey = float(eps_y_percent) / 100.0
    if ey <= 0:
        raise ValueError("eps_y_percent must be positive")
    return [(n, ey if a == "y" else (ey * a[1] if isinstance(a, tuple) else round(a / 100.0, 12))) for n, a in steps]


def aguaguina2020_cpd(protocol: Sequence[tuple]) -> float:
    """CPD of symmetric cycles of ductility mu: each contributes 4 (mu - 1) (Eq. 8 with equal tension and compression); cycles with mu <= 1 add nothing. [REF L055 Aguaguina 2020]"""
    return sum(n * 4.0 * max(mu - 1.0, 0.0) for n, mu in protocol)


# Table 2: (specimen, Fysc kN/mm2, eps_y %, Asc mm2, Ly mm, Pysc kN, Dby mm); 35 rows, as the paper counts.
AGUAGUINA2020_TABLE2 = (
    ("1D", 0.268, 0.134, 6451.6, 3378.2, 1725.8, 4.52), ("3D", 0.303, 0.152, 10322.6, 3327.4, 3127.7, 5.04),
    ("5D", 0.268, 0.134, 14919.3, 3302.0, 3990.9, 4.42), ("99e3", 0.419, 0.209, 5149.0, 3450.0, 2154.9, 7.22),
    ("00e12", 0.285, 0.143, 7125.0, 3410.0, 2033.5, 4.87), ("EWC800A", 0.282, 0.141, 800.0, 2000.0, 225.6, 2.82),
    ("EWC800B", 0.282, 0.141, 800.0, 2000.0, 225.6, 2.82), ("BRB2", 0.293, 0.147, 2250.0, 1703.0, 659.3, 2.49),
    ("BRB4", 0.293, 0.147, 2250.0, 1703.0, 659.3, 2.49), ("TJI-2", 0.226, 0.110, 7603.9, 2600.0, 1720.0, 2.85),
    ("TJII-1", 0.252, 0.124, 27797.6, 8000.0, 7005.0, 9.88), ("1", 0.284, 0.139, 6880.0, 3000.0, 1950.5, 4.17),
    ("BRB-W-V1", 0.293, 0.145, 977.2, 1074.0, 286.5, 1.56), ("1 (Chou)", 0.367, 0.181, 3300.0, 2800.0, 1211.1, 5.06),
    ("CR", 0.380, 0.190, 2000.0, 1000.0, 760.0, 1.90), ("WES-R", 0.334, 0.167, 4000.0, 1700.0, 1336.0, 2.84),
    ("WES-C", 0.388, 0.194, 7525.0, 2060.0, 2919.7, 4.00), ("WES-J", 0.400, 0.190, 26500.0, 9500.0, 10600.0, 18.10),
    ("Type 1", 0.263, 0.131, 2816.0, 1800.0, 739.5, 2.36), ("P25S9", 0.295, 0.148, 1248.0, 1176.0, 368.2, 1.73),
    ("P23M7", 0.289, 0.145, 1664.0, 1176.0, 480.9, 1.70), ("P24L4", 0.278, 0.139, 1936.0, 1176.0, 538.2, 1.63),
    ("P23L5", 0.278, 0.139, 2288.0, 1176.0, 636.1, 1.63), ("P45M9", 0.289, 0.145, 2208.0, 1176.0, 638.1, 1.70),
    ("Type W", 0.277, 0.139, 1568.0, 945.0, 434.3, 1.31), ("L650S", 0.281, 0.141, 1584.0, 2218.0, 445.1, 3.12),
    ("L850S", 0.281, 0.141, 1584.0, 2925.0, 445.1, 4.11), ("CY110M15", 0.257, 0.125, 2080.0, 1000.0, 534.6, 1.25),
    ("CY138M15", 0.257, 0.125, 2080.0, 1000.0, 534.6, 1.25), ("C1-1", 0.370, 0.185, 1587.5, 2483.0, 587.4, 4.59),
    ("C2-1", 0.370, 0.185, 1587.5, 1001.0, 587.4, 1.85), ("S9", 0.385, 0.183, 2840.3, 3000.0, 1093.5, 5.50),
    ("S10", 0.385, 0.183, 2827.2, 3000.0, 1088.5, 5.50), ("S11", 0.385, 0.183, 2863.2, 3000.0, 1102.3, 5.50),
    ("S12", 0.385, 0.183, 2825.8, 3000.0, 1088.0, 5.50),
)


def aguaguina2020_specimen(name: str) -> dict:
    """Row of Table 2 as a dict in kN, mm and MPa (Fysc converted from kN/mm2). Raises KeyError for an unknown name or the ambiguous '1'; use '1 (Chou)' for Chou and Chen. [REF L055 Aguaguina 2020]"""
    rows = [r for r in AGUAGUINA2020_TABLE2 if r[0] == name]
    if not rows:
        raise KeyError(name)
    n, fy, ey, asc, ly, py, dby = rows[0]
    return {"name": n, "Fysc_MPa": fy * 1000.0, "eps_y_percent": ey, "Asc_mm2": asc, "Ly_mm": ly, "Pysc_kN": py, "Dby_mm": dby}


def aguaguina2020_result(specimen: str, protocol: str, ylr: float | None = None) -> dict:
    """Printed simulation result of Tables 5-6 for one specimen and protocol: mu_max, CPD, CPS (percent) and cumulative hysteretic energy Eh (paper units).

    ``protocol`` US, EU or CN needs ``ylr`` 0.50 or 0.60; JP and CA take None; GLP-1 and GLP-2 take their own YLR. Simulated demand, not a test result.
    [REF L055 Aguaguina 2020, Tables 5-6]
    """
    from components.sections.aguaguina2020_results import RESULTS
    key = (protocol, None if protocol in ("JP", "CA") else (None if ylr is None else round(float(ylr), 2)))
    try:
        mu, cpd, cps, eh = RESULTS[specimen][key]
    except KeyError:
        raise KeyError(f"no printed result for {specimen!r}, {protocol!r}, YLR {ylr!r}") from None
    return {"mu_max": mu, "CPD": cpd, "CPS_percent": cps, "Eh": eh}
