"""What the outrigger truss, the belt truss, the cap truss and the dampers change in the nonlinear runs of M0 to M6.

Two runs are compared only when they have the same earthquake, direction, interval and bars, so that the layout is the one thing that differs.
Every change is a percentage of the reference run, and the mean is taken over the intervals. The reading says "No clear effect" when the
intervals disagree, because a mean alone would hide it. The rule for the reading belongs to this project, it comes from no code.

NBC 105:2025 §9.3.3, printed p. 47, takes the maximum for fewer than seven records. That rule is for the design check and stays in
``size_results``. This module compares layouts.
[REF docs/source/components/nonlinear_time_history/layout_effects.py.md]
[REF NBC105-2025 main code §9.3.3, printed p. 47]
"""
from __future__ import annotations

from collections import namedtuple
import csv
import math
from pathlib import Path

import numpy as np

from components.model import common_sections, outrigger_layout
from components.nbc105 import member_details
from components.nbc105.constants import GRAVITY_M_S2

LAYOUTS = tuple(f"M{k}" for k in range(7))
NAMES = {"M0": "Core and frame only", "M1": "Steel outrigger at storey 13", "M2": "Damped outrigger at storey 13", "M3": "Steel outrigger and belt truss at storey 13", "M4": "Damped outrigger and steel belt truss at storey 13",
         "M5": "Steel outrigger and belt truss at storey 13, steel cap truss at storey 25", "M6": "Damped outrigger and steel belt truss at storey 13, damped cap truss at storey 25"}
SYSTEMS = {"Conventional outrigger truss": (("M1", "M0"),), "Damped outrigger": (("M2", "M0"),), "Belt truss": (("M3", "M1"), ("M4", "M2")), "Cap truss": (("M5", "M3"), ("M6", "M4")),
           "Dampers in place of steel braces": (("M2", "M1"), ("M4", "M3"), ("M6", "M5"))}
BELOW = outrigger_layout.TEMPLATE_STOREY - 1                                  # the storey just below the outrigger
STEEL_T_M3 = 7.85
SMALL = .5                                                                    # a mean change below this many percent is no effect
MOST = .75                                                                    # share of the intervals that must agree for "mostly"
GROUPS = "Movement", "Floor acceleration", "Forces at the base", "Core moment", "Column force", "Energy", "Members"
FAMILIES = "Beams", "Columns", "Joints", "Shear walls", "Steel plates", "Coupling beams"

Measure = namedtuple("Measure", "key name unit group why")


def _both(key, name, unit, group, why):
    return [Measure(f"{key}_{a}_{unit}", f"{name} {a}", unit, group, why) for a in "XY"]


MEASURES = (
    *_both("top", "Top displacement", "mm", "Movement", "The usual aim of an outrigger"),
    *_both("drift", "Storey drift", "percent", "Movement", "NBC 105:2025 main code §5.5.3, p. 37"),
    *_both("base_shear", "Base shear", "kN", "Forces at the base", "A stiffer building can attract more force"),
    *_both("overturning", "Overturning moment at the base", "kNm", "Forces at the base", "The moment that core and columns share"),
    *_both("acceleration", "Floor acceleration", "g", "Floor acceleration", "Comfort and contents"),
    Measure("twist_mrad", "Largest twist of a floor", "mrad", "Movement", "The plan is not symmetric"),
    *_both("core_below", "Core moment below the outrigger", "kNm", "Core moment", f"Walls at storey {BELOW}. An outrigger works here first"),
    *_both("core_base", "Core moment at the base", "kNm", "Core moment", "PEER 2017/06 §D.11, pp. D-8 to D-9"),
    *_both("wall_shear", "Wall shear at the base", "kN", "Forces at the base", "An outrigger does not relieve shear"),
    Measure("column_force_kN", "Column axial force from the earthquake", "kN", "Column force", "PEER 2017/06 §D.11: the columns pay for the relief of the core"),
    Measure("members_energy_kJ", "Net member work at interval end", "kJ", "Energy", "Includes recoverable strain energy and hysteretic work. Damage needs separate checks."),
    *(Measure(f"use_{k}", f"D/C ratio, {k.lower()}", "ratio", "Members", "Highest governing check of these members") for k in FAMILIES),
)
SHARES = "core_share_X_percent", "core_share_Y_percent", "input_kJ", "members_share_percent", "damping_share_percent", "damper_share_percent"
_RESPONSE = tuple(m.key for m in MEASURES[:6])                                # these six are in Response.csv already


# --- one run ---

def _columns(path, wanted):
    """Named columns of a saved table as one array for each name."""
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        heads = next(csv.reader(file))
        places = [k for k, h in enumerate(heads) if wanted(h)]
        values = np.loadtxt(file, delimiter=",", usecols=places, ndmin=2)
    return {heads[p]: values[:, k] for k, p in enumerate(places)}


def _last(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        row = None
        for row in csv.DictReader(file):
            pass
    return {k: float(v) for k, v in row.items() if k}


def measures(folder):
    """The measures of one finished run that Response.csv does not hold. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    path, = Path(folder).glob("NONLINEAR_RC/*/Storey_Forces_History.csv")
    saved, out = path.parent, {}
    forces = _columns(path, lambda h: h.startswith(("S1_total_", "S1_walls_", f"S{BELOW}_walls_")))
    largest = lambda name: float(abs(forces[name]).max())
    for axis, moment in (("X", "MY"), ("Y", "MX")):                            # MY bends the building in X
        whole, core = forces[f"S1_total_{moment}_kNm"], forces[f"S1_walls_{moment}_kNm"]
        at = int(abs(whole).argmax())
        out |= {f"overturning_{axis}_kNm": float(abs(whole[at])), f"core_base_{axis}_kNm": float(abs(core).max()), f"core_below_{axis}_kNm": largest(f"S{BELOW}_walls_{moment}_kNm"),
                f"core_share_{axis}_percent": 100 * float(core[at] / whole[at]), f"wall_shear_{axis}_kN": largest(f"S1_walls_V{axis}_kN")}
    floors = _columns(saved / "Building_Nonlinear_history.csv", lambda h: h.endswith(("_absolute_accel_m_s2", "_RZ_rad")))
    for axis in "XY":
        out[f"acceleration_{axis}_g"] = max(float(abs(v).max()) for n, v in floors.items() if f"_U{axis}_" in n) / GRAVITY_M_S2
    out["twist_mrad"] = 1e3 * max(float(abs(v).max()) for n, v in floors.items() if n.endswith("_RZ_rad"))
    columns = _columns(saved / "Column_Axial_History.csv", lambda h: h.endswith("_N_kN"))
    out["column_force_kN"] = max(float(abs(v - v[0]).max()) for v in columns.values())                     # the first step holds gravity only
    energy, kinds = _last(saved / "Energy_Balance.csv"), _last(saved / "Energy_By_Member_Kind.csv")
    members = sum(v for k, v in kinds.items() if k not in ("time_s", "Links_kJ", "Dampers_kJ"))
    denominator = energy["input_kJ"]
    share = lambda value: (100 * value / denominator if value is not None and math.isfinite(value)
                           and math.isfinite(denominator) and denominator > 0 else None)
    return out | dict(input_kJ=energy["input_kJ"], members_energy_kJ=members, members_share_percent=share(members), damping_share_percent=share(energy["rayleigh_kJ"]),
                      damper_share_percent=share(kinds.get("Dampers_kJ")))


# --- tables ---

def _number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def joined(response, extra, checks):
    """One row for each run with all measures as numbers. Each number comes from its own table. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    more, out = {r["run"]: r for r in extra}, []
    for r in response:
        uses = {k: [_number(c["use"]) for c in checks if c["run"] == r["run"] and c["member"] == k] for k in FAMILIES}
        row = {k: r[k] for k in ("run", "layout", "event", "direction", "part", "bars", "start_s", "length_s")}
        row |= {k: _number(r.get(k)) for k in _RESPONSE} | {k: _number(more.get(r["run"], {}).get(k)) for k in (*(m.key for m in MEASURES[6:] if m.group != "Members"), *SHARES)}
        out.append(row | {f"use_{k}": max(v, default=None) for k, v in uses.items()})
    return out


def _motion(row):
    """What must be equal in two runs that are compared."""
    return row["event"], row["direction"], str(row["part"]), float(row["start_s"]), float(row["length_s"]), row["bars"]


def pairs(rows, new, old):
    """Runs of two layouts that differ in the layout only, as (new, old). [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    def index(layout):
        picked = [r for r in rows if r["layout"] == layout]
        found = {_motion(r): r for r in picked}
        if len(found) != len(picked):
            raise ValueError(f"Duplicate motion for {layout}")
        return found
    found = index(old)
    return [(r, found[key]) for key, r in index(new).items() if key in found]


def change(matched, key):
    """Mean, lowest and highest change in percent, the number of intervals and how many of them are lower. None without any. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    values = [100 * (a[key] / b[key] - 1) for a, b in matched if a.get(key) is not None and b.get(key)]
    return dict(count=len(values), mean=sum(values) / len(values), low=min(values), high=max(values), lower=sum(v < 0 for v in values)) if values else None


def reading(found):
    """The change in words. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    if found["count"] == 1:
        return "One interval only"
    if abs(found["mean"]) < SMALL:
        return "No clear effect"
    word, agree = ("lower", found["lower"]) if found["mean"] < 0 else ("higher", found["count"] - found["lower"])
    return f"{word.capitalize()} in every interval" if agree == found["count"] else f"Mostly {word}" if agree >= MOST * found["count"] else "No clear effect"


def _rows(name, matched):
    for m in MEASURES:
        found = change(matched, m.key)
        if found:
            yield dict(system=name, measure=m.key, name=m.name, intervals=found["count"], lower=found["lower"], mean_percent=found["mean"], lowest_percent=found["low"], highest_percent=found["high"], reading=reading(found))


def systems(rows):
    """Change by each system over all matched pairs that differ in this system only. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    return [r for name, both in SYSTEMS.items() for r in _rows(name, [p for new, old in both for p in pairs(rows, new, old)])]


def _keys(rows):
    found = {}
    for r in rows:
        found.setdefault(_motion(r), set()).add(r["layout"])
    return [k for k, v in found.items() if v == set(LAYOUTS)]


def complete(rows):
    """Intervals with all seven layouts and equal bars, as (earthquake, direction, part). [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    return [k[:3] for k in _keys(rows)]


def _full(rows):
    motions = set(_keys(rows))
    return [r for r in rows if _motion(r) in motions]


def layouts(rows):
    """Change of M1 to M6 against M0, in the same complete intervals for all six. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    full = _full(rows)
    return [r for k in LAYOUTS[1:] for r in _rows(k, pairs(full, k, "M0"))]


def best(rows):
    """The lowest and the second lowest layout of every measure, M0 included. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    means, out = {(r["system"], r["measure"]): r["mean_percent"] for r in layouts(rows)}, {}
    for m in MEASURES:
        if all((k, m.key) in means for k in LAYOUTS[1:]):
            out[m.key] = tuple(sorted(LAYOUTS, key=lambda k: means.get((k, m.key), 0.))[:2])
    return out


def balance(rows):
    """Mean change of each group of measures against M0, and the mean of the groups with and without the column force.

    Every group counts once, however many measures it has. Equal weights are a choice of this project, so the column force is shown apart:
    its effect on the strength is in the group Members already. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]
    """
    group, out, found = {m.key: m.group for m in MEASURES}, {}, layouts(rows)
    mean = lambda values: sum(values) / len(values)
    for k in LAYOUTS[1:]:
        mine = [r for r in found if r["system"] == k]
        if mine:
            out[k] = {g: mean(v) for g in GROUPS if (v := [r["mean_percent"] for r in mine if group[r["measure"]] == g])}
            out[k] |= {"all": mean(list(out[k].values())), "without column force": mean([v for g, v in out[k].items() if g != "Column force"] or [0.])}
    return out


def winner(found, kind):
    """The layout with the lowest mean of ``balance``. M0 is the line at zero. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    return min(("M0", *found), key=lambda k: found[k][kind] if k in found else 0.)


def steadiness(rows, kind):
    """How often each layout wins when only one of the complete intervals is taken. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    out = {}
    for motion in _keys(rows):
        name = winner(balance([r for r in rows if _motion(r) == motion]), kind)
        out[name] = out.get(name, 0) + 1
    return dict(sorted(out.items()))


def added(layout):
    """Braces, their steel in tonnes and the dampers of one layout. End plates and gussets are not in the weight. [REF docs/source/components/nonlinear_time_history/layout_effects.py.md]"""
    outer, wall = (v / 1e3 for v in common_sections.ROUND_MM)
    braces = member_details.members(layout, "Steel brace") if layout != "M0" else []
    return dict(braces=len(braces), steel_t=sum(b["length_m"] for b in braces) * math.pi * wall * (outer - wall) * STEEL_T_M3, dampers=len(member_details.members(layout, "Damper")) if layout != "M0" else 0)
