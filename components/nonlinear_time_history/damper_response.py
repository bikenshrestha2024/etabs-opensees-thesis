"""Force, stroke, speed and energy of the fluid viscous dampers of one finished run, for each storey and direction, and their loops.

A damper has two separate limits. Its force must stay below the rated force and its piston must not reach the end of the cylinder. The
design values carry the margins of ``components.sections.damper_sizing``: 15 % on the damper constant, 30 % on the speed and on the stroke,
and 10 mm of spare travel. The rating of 3,000 kN and 125 mm is a project assumption until a maker confirms it.
[REF docs/source/components/nonlinear_time_history/damper_response.py.md]
[REF ASCE/SEI 7-22 §18.2.4.6, printed p. 207, for the factor 1.3 on stroke and speed]
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from components.sections import damper_sizing


def _table(folder, name):
    found, = Path(folder).glob(f"NONLINEAR_RC/*/{name}")
    return found


def _last(path):
    """The last line of an energy table by column name."""
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        last = None
        for last in csv.DictReader(file):
            pass
    return last or {}


def rows(folder):
    """One row for each storey and direction of a run, the lower storey first. A layout without dampers gives none.

    [REF docs/source/components/nonlinear_time_history/damper_response.py.md]
    """
    card = json.loads((Path(folder) / "Inputs.json").read_bytes())
    if not card["devices"]:
        return []
    damper_sizing.run_rows(folder)                                            # stops when a damper is missing, doubled or from another run
    with _table(folder, "Device_Demand_Summary.csv").open(encoding="utf-8-sig", newline="") as file:
        found = {int(r["element_tag"]): r for r in csv.DictReader(file)}
    plan, energy = card["plan"], _last(_table(folder, "Energy_Balance.csv"))
    given = float(energy.get("input_kJ") or 0)
    frame = {d["tag"]: str(d["source_frame"]) for d in card["devices"]}
    out = []
    for storey in sorted({d["storey"] for d in card["devices"]}):
        here = [d for d in card["devices"] if d["storey"] == storey]
        demand = {d["tag"]: (float(found[d["tag"]]["peak_force_kN"]), float(found[d["tag"]]["peak_displacement_m"])) for d in here}
        for r in damper_sizing.demand_rows(card["layout"], here, demand, ""):
            legs = [d["tag"] for d in here if d["axis"] == r["axis"]]
            work = sum(float(found[t]["signed_force_displacement_work_kNm"]) for t in legs)
            out.append(dict(layout=card["layout"], event=plan["event"], direction=plan["orientation"], part=int(plan.get("peak_part") or 1), storey=storey, along=r["axis"], dampers=len(legs),
                            force_kN=round(r["peak_force_kN"], 1), design_force_kN=round(r["design_force_kN"], 1), rated_force_kN=r["rated_force_kN"], force_use=round(r["force_use"], 5),
                            force_damper=frame[max(legs, key=lambda t: demand[t][0])],
                            stroke_mm=round(r["peak_stroke_mm"], 2), design_stroke_mm=round(r["design_stroke_mm"], 2), rated_stroke_mm=r["rated_stroke_mm"], stroke_use=round(r["stroke_use"], 5),
                            stroke_damper=frame[max(legs, key=lambda t: demand[t][1])],
                            speed_m_s=round(max(float(found[t]["peak_velocity_m_s"]) for t in legs), 4), energy_kJ=round(work, 1), energy_share_percent=round(100 * work / given, 2) if given else ""))
    return out


def loops(folder):
    """{damper: time, movement, speed and force of every saved step}. [REF docs/source/components/nonlinear_time_history/damper_response.py.md]"""
    names = dict(time_s="time_s", stroke_mm="relative_displacement_m", speed_m_s="relative_velocity_m_s", force_kN="signed_force_kN")
    held = {}
    with _table(folder, "Device_Accepted_Step_History.csv").open(encoding="utf-8-sig", newline="") as file:
        lines = csv.reader(file)
        head = next(lines)
        frame, at = head.index("source_frame"), [head.index(c) for c in names.values()]
        for line in lines:
            held.setdefault(line[frame], []).append([float(line[k]) for k in at])
    out = {name: dict(zip(names, np.array(values).T)) for name, values in held.items()}
    for one in out.values():
        one["stroke_mm"] = 1e3 * one["stroke_mm"]
    return out


def work_kJ(loop):
    """Energy taken by one damper up to every step: the area inside its loop. [REF docs/source/components/nonlinear_time_history/damper_response.py.md]"""
    force, move = loop["force_kN"], loop["stroke_mm"] / 1e3
    return np.concatenate([[0.], np.cumsum(.5 * (force[1:] + force[:-1]) * np.diff(move))])
