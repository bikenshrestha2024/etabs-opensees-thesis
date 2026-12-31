"""Wall shear of nonlinear time-history runs by ACI 318-25 Appendix A, with every number in N, mm and MPa.

The code prints its formulas in inches, pounds and psi. A coefficient k in front of √f'c (psi) becomes k √PSI in front of √f'c (MPa), where
PSI is one pound per square inch in MPa. Steel ratios have no unit, so the steel term keeps its form. No other unit conversion is used.
Every ``fck`` is the cube strength of the grade. ACI needs the cylinder strength, which ``cylinder_strength`` gives.

[REF ACI 318-25 §A.7.3.4, p. 625, Table A.9.1, p. 628, §A.11.1 to §A.11.3.2.1.2, pp. 629-630, §18.10.4.1 and §18.10.4.4, p. 354, Table 21.2.1, p. 430]
[REF ASCE/SEI 7-22 Eq. 16.4-1, p. 190]
[REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import re
from typing import NamedTuple

from components.nonlinear_time_history import wall_steel_plates
from components.sections.concrete_grade import cylinder_strength

PSI = 4.4482216152605 / 25.4 ** 2       # MPa in one psi: 1 lbf = 4.4482216152605 N and 1 in = 25.4 mm, both exact
EXPECTED_CONCRETE = 1.3                 # f'ce / f'c, Table A.9.1
HIGHEST_CONCRETE = 12000 * PSI          # MPa, largest f'c that counts for shear, §18.10.4.1
STRENGTH_FACTOR = .75 * .9              # φs of shear for a critical force, times B = 0.9 of the expected strength
DEMAND_FACTOR = 1.3                     # on the mean of the records, risk category II, ASCE 7-22 Eq. 16.4-1
WALLS_TOGETHER, SINGLE_PIER = 12, 15    # largest multiple of √f'c in psi, §A.11.3.2.1.2
CONCRETE_STRAIN, BAR_STRAIN = .005, .01  # the strength holds while the mean strains stay below these, §A.11.3.2.1(c)-(d)
STOREY_FORCES = "Storey_Forces_History.csv"
FILE = "Wall_Shear_ACI_Checks.csv"
SCOPES = dict(STOREY="All walls of one direction", PIER="Single pier")
RULE = "ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190"
BEAM_RULE = "ACI 318-25 §18.10.7.4 commentary, p. 365, with φ 0.85 of §21.2.4.4, p. 435"


class Limit(NamedTuple):
    """Shear stresses on the net area Acv, in MPa. [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]"""
    bars: float         # 1.5 (2 √f'ce + ρt fye)
    concrete: float     # 12 √f'c for all walls that share a storey force, 15 √f'c for one pier
    expected: float     # Vne, the smaller one
    allowed: float      # largest mean shear of the records
    governs: str


def root_factor(k):
    """Coefficient of √f'c in MPa for the coefficient ``k`` of √f'c in psi. [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]"""
    return k * math.sqrt(PSI)


def coupling_beam_limit(fck):
    """Largest design shear stress of a coupling beam with diagonal bars, in MPa on the gross section: 0.85 times 10 √f'c in psi.

    [REF ACI 318-25 §18.10.7.4 commentary, p. 365 and §21.2.4.4, p. 435; docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    return .85 * root_factor(10) * math.sqrt(cylinder_strength(fck))


def limit(fck, fy, ratio, *, single=False):
    """Shear strength and allowed mean shear of a slender wall. ``fck`` (cube) and ``fy`` in MPa, ``ratio`` is the horizontal steel ratio.

    1.3 Q <= φs B Rn with B Rn = 0.9 Vne. The printed §A.11.3.2.1.2 leaves √f'c out of the limit for walls that act together. It is read as
    12 √f'c, which is 1.5 times the 8 √f'c of §18.10.4.4, as the 15 √f'c of one pier is 1.5 times 10.
    The strength of the concrete stops at f'c = 12,000 psi. The specified yield strength stands for the expected one, which is on the safe side.
    [REF ACI 318-25 §A.11.3.2.1.1 and §A.11.3.2.1.2, p. 630; ASCE/SEI 7-22 Eq. 16.4-1, p. 190; docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    if not all(math.isfinite(v) for v in (fck, fy, ratio)) or fck <= 0 or fy <= 0 or ratio < 0:
        raise ValueError("Wall shear needs a positive concrete and steel strength and a steel ratio of zero or more.")
    strength = min(cylinder_strength(fck), HIGHEST_CONCRETE)
    bars = 1.5 * (root_factor(2) * math.sqrt(EXPECTED_CONCRETE * strength) + ratio * fy)
    concrete = root_factor(SINGLE_PIER if single else WALLS_TOGETHER) * math.sqrt(strength)
    expected = min(bars, concrete)
    return Limit(bars, concrete, expected, STRENGTH_FACTOR * expected / DEMAND_FACTOR, "bars" if bars < concrete else "concrete")


def storey_shears(forces):
    """{(direction, storey): largest shear of all walls together, in kN} from the storey force history of a run.

    [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    names = {name: re.fullmatch(r"S(\d+)_walls_V([XY])_kN", name) for name in forces or ()}
    return {(m[2], int(m[1])): max(abs(float(v)) for v in forces[name]) for name, m in names.items() if m}


def _row(scope, storey, member, stress, found):
    return dict(scope=scope, storey=int(storey), member=member, stress_MPa=stress, limit_MPa=found.allowed, use=stress / found.allowed, decides=found.governs)


def rows(planes, piers, shears, ratios, fy, plates=None):
    """All walls of one direction together, then every pier: stress on the net area over the allowed mean of the records.

    Forces are in kN, lengths in mm and areas in m2. Walls peak at different times, so the storey force of the history counts and not the sum
    of the wall peaks. It holds the small share of the cross walls. The least horizontal bars of the direction count for the storey.
    ``plates`` gives the thickness in mm of the steel plate of a pier. The plate alone must carry the factored shear, or the concrete
    wall alone. The two strengths are never added.
    [REF ACI 318-25 §A.11.3.2.1.2, p. 630; docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    together, found, plates = {}, [], plates or {}
    carried = {p["pier"]: wall_steel_plates.strength_stress(plates[p["pier"]], p["thickness_mm"]) / DEMAND_FACTOR for p in piers if plates.get(p["pier"])}
    area = {p["pier"]: p["length_mm"] * p["thickness_mm"] / 1e6 for p in piers}
    steel = {p["pier"]: (plates.get(p["pier"]) or 0.) / p["thickness_mm"] for p in piers}         # part of the thickness taken by the plate

    def better(wall, plate, steel):
        """The stress is on the whole wall, so the concrete alone counts with its own part of the thickness."""
        wall = wall._replace(allowed=wall.allowed * (1 - steel))
        return wall._replace(allowed=plate, governs="plate") if plate > wall.allowed else wall

    for row in planes:
        level = row["plane"].rsplit("_", 1)[0] + "_"
        place = together.setdefault((row["plane"][0], row["storey"]), dict(area=0., ratios=[], plate=0., steel=0., fck=(row["limit"] / .62) ** 2))
        place["area"] += row["area"]
        place["plate"] += sum(v * area[pier] for pier, v in carried.items() if pier.startswith(level))
        place["steel"] += sum(v * area[pier] for pier, v in steel.items() if pier.startswith(level))
        place["ratios"] += [v for pier, v in ratios.items() if pier.startswith(level)]
    for (axis, storey), place in together.items():
        if place["ratios"] and (axis, storey) in shears:
            found.append(_row("STOREY", storey, f"All {axis} walls", shears[axis, storey] / place["area"] / 1e3, better(limit(place["fck"], fy, min(place["ratios"])), place["plate"] / place["area"], place["steel"] / place["area"])))
    for row in piers:
        if row["pier"] in ratios and row["shear_kN"] is not None and row["limit"]:
            found.append(_row("PIER", row["storey"], row["pier"], row["shear_kN"] / (row["length_mm"] * row["thickness_mm"]) * 1e3,
                              better(limit((row["limit"] / .62) ** 2, fy, ratios[row["pier"]], single=True), carried.get(row["pier"], 0.), steel[row["pier"]])))
    return found


def run_rows(folder, piers, planes, fy, storey_base_z_m, plates=None):
    """The rows of one run from its pier and wall checks and its saved storey forces. [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]"""
    path, history = Path(folder) / STOREY_FORCES, {}
    if path.is_file():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for line in csv.DictReader(stream):
                if None not in line.values() and None not in line:                # a line that is still being written is left out
                    for name, value in line.items():
                        history.setdefault(name, []).append(float(value or 0.))
    return _of_checks(piers, planes, storey_shears(history), {p["pier"]: p["horizontal_ratio"] for p in piers}, fy, storey_base_z_m, plates)


def _of_checks(piers, planes, shears, ratios, fy, storey_base_z_m, plates=None):
    """Rows from the pier and wall checks as numbers or as the text of their saved tables."""
    storey = lambda row: max((k for k, base in enumerate(storey_base_z_m, 1) if base <= float(row["z_min_m"]) + 1e-3), default=1)
    size = lambda row, name: float(row[name]) if row[name] not in (None, "") else None
    return rows([dict(plane=p["plane"], storey=storey(p), area=size(p, "net_area_m2"), limit=size(p, "stress_limit_MPa")) for p in planes],
                [dict(pier=p["pier"], storey=storey(p), limit=size(p, "stress_limit_MPa"), **{k: size(p, k) for k in ("shear_kN", "length_mm", "thickness_mm")}) for p in piers],
                shears, ratios, fy, plates)


def older_rows(design_file, run):
    """Rows of a run that was saved before this rule, from its checks, storey forces and design bars. Empty without a design.

    [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    if not Path(design_file).is_file() or not run["index"]:
        return []
    return rows_of_design(json.loads(Path(design_file).read_text(encoding="utf-8")), run)


def rows_of_design(design, run, *, plates=True):
    """Rows of a saved run from its checks, storey forces and the bars of ``design``. ``plates=False`` leaves the steel plates out.

    [REF ACI 318-25 §A.11.3.2.1, p. 630; docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]
    """
    ratios = {w["pier"]: w["horizontal_ratio"] or 0. for w in design.get("walls") or ()}
    return _of_checks(run["pier_checks"], run["plane_checks"], storey_shears(run["forces"]), ratios, design["steel_fy_MPa"], run["index"]["storey_base_z_m"],
                      {w["pier"]: w["plate_mm"] for w in design.get("walls") or () if w.get("plate_mm")} if plates else None)


def highest(found):
    """{scope: highest use}. [REF docs/source/components/nonlinear_time_history/aci_wall_shear.py.md]"""
    return {scope: max(r["use"] for r in found if r["scope"] == scope) for scope in SCOPES if any(r["scope"] == scope for r in found)}
