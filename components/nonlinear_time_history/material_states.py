"""Follow the cover, the confined core and the steel of every member from the elastic to the crushed state.

[REF docs/source/components/nonlinear_time_history/material_states.py.md]
[REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804) Eqs. 5, 22-24 and 29 for the strength and peak strain of the confined core]
[REF L073 Shegay et al. 2019, doi:10.1193/080118EQS193M, Table 1 (NZ Assessment Guideline) for its strain limit eps_cu = 0.004 + 0.6 rho_st fyh eps_su / f'cc, with the values that the run itself reports]

A run saves the axial strain and the curvatures at both ends of every beam and column. Plane sections turn them
into the strain of any fibre, so no stress recorder per fibre is needed. The events are strain comparisons at the
saved samples and not a code acceptance.
"""
from __future__ import annotations

import csv
from itertools import count
from pathlib import Path

import numpy as np

from components.nonlinear_time_history import member_histories
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

FILE = "Material_States.csv"
ELASTIC = "ELASTIC"
# In the order a bending member normally passes them. (material, side, limit of the in-model report)
EVENTS = dict(
    CRACKED=("COVER", "tension", "eps_cr"),
    COVER_AT_STRENGTH=("COVER", "compression", "eps_c0"),
    STEEL_YIELDED=("STEEL", "both", "eps_y"),
    COVER_LOST=("COVER", "compression", "eps_cover_lost"),
    CORE_AT_STRENGTH=("CORE", "compression", "eps_cc"),
    CORE_CRUSHED=("CORE", "compression", "eps_cu"))
TEXT = dict(ELASTIC="Elastic and uncracked", CRACKED="Concrete cracked", COVER_AT_STRENGTH="Unconfined cover at its strength",
            STEEL_YIELDED="Steel yielded", COVER_LOST="Unconfined cover lost", CORE_AT_STRENGTH="Confined core at its strength",
            CORE_CRUSHED="Confined core at its strain limit")
MATERIALS = ("COVER", "CORE", "STEEL")
_TAGS = count(2_000_000_000)       # OpenSees cannot remove a material, so every replay takes a new tag


def strain(member, end, y, z):
    """Strain history of the fibre at ``y``, ``z`` (m) at end I or J of one saved member. Tension is positive.

    [REF docs/source/components/nonlinear_time_history/material_states.py.md]
    """
    return member[f"EPS_{end}"] - y * member.get(f"KZ_{end}", 0.) + z * member[f"KY_{end}"]


def replay(history, kind, *values):
    """Stress of one OpenSees uniaxial material along a strain history. Needs no model of the building.

    [REF docs/source/components/nonlinear_time_history/material_states.py.md]
    The material test commands are those of https://openseespydoc.readthedocs.io/en/latest/src/testUniaxialMaterial.html
    """
    import openseespy.opensees as ops

    tag, out = next(_TAGS), []
    ops.uniaxialMaterial(kind, tag, *values)
    ops.testUniaxialMaterial(tag)
    for value in history:
        ops.setStrain(float(value))
        out.append(ops.getStress())
    return np.array(out)


def _first(time, reached):
    """Time of the first true sample of every column, or None."""
    at = reached.argmax(axis=0)
    return [float(time[k]) if reached[k, m] else None for m, k in enumerate(at)]


def _rows(time, category, names, tags, limits, low, high):
    """One row per member from its strain envelopes in time, per material."""
    size, first = len(names), {}
    for event, (material, side, key) in EVENTS.items():
        limit = np.array([row.get(key) or np.inf for row in limits], dtype=float)
        if material not in low:
            first[event] = [None] * size
            continue
        reached = np.zeros((len(time), size), bool)
        if side != "compression":
            reached |= high[material] >= limit
        if side != "tension":
            reached |= -low[material] >= limit
        first[event] = _first(time, reached)
    out = []
    for m in range(size):
        row = dict(category=category, member=names[m], element=tags[m])
        for material in MATERIALS:
            found = material in low and not np.isnan(low[material][:, m]).any()      # NaN: this wall has no such concrete at its edges
            row[f"{material.lower()}_compression_strain"] = float(low[material][:, m].min(initial=0.)) if found else None
            row[f"{material.lower()}_tension_strain"] = float(high[material][:, m].max(initial=0.)) if found else None
        row.update({f"{event}_s": first[event][m] for event in EVENTS})
        row["state"] = next((e for e in reversed(EVENTS) if first[e][m] is not None), ELASTIC)
        out.append(row)
    return out


def members(saved, report):
    """Largest strains, the time of every event and the final state of each beam, column and wall element.

    ``saved`` is a ``SavedHistories`` and ``report`` the in-model report of the designed steel. Times are None for
    events that did not happen.
    [REF docs/source/components/nonlinear_time_history/material_states.py.md]
    """
    time, out = saved.time, []
    steel = dict(eps_y=report["steel_fy_MPa"] / report["steel_E_MPa"])
    layouts = {r.get("section_tag", r.get("panel_tag")): {**r, **steel} for r in report["layouts"]}
    for group in saved.index["groups"]:
        category, tags = group["category"], group.get("tags", [])
        if category in ("BEAM", "COLUMN") and "EPS_I" in group["channels"]:
            names, channels, data = saved.group(category)
            limits = [layouts[report["frame_section"][str(t - FRAME_SOLVER_TAG_BASE)]] for t in tags]
            if any("fibre_points_m" not in r for r in limits):
                continue        # a run from before 24 December 2026 did not save the fibre positions
            low, high = {}, {}
            for material in MATERIALS:
                y, z = np.array([r["fibre_points_m"][material] for r in limits], dtype=np.float32).T
                for end in "IJ":
                    centre = data[:, :, channels.index(f"EPS_{end}")]
                    swing = z * abs(data[:, :, channels.index(f"KY_{end}")])
                    if f"KZ_{end}" in channels:
                        swing = swing + y * abs(data[:, :, channels.index(f"KZ_{end}")])
                    a, b = centre - swing, centre + swing
                    low[material] = np.minimum(low[material], a) if end == "J" else a
                    high[material] = np.maximum(high[material], b) if end == "J" else b
        elif category == "WALL" and "wall_edge_panels_by_shell" in report:
            names, channels, data = saved.group(category)
            edges = [[layouts[t] for t in report["wall_edge_panels_by_shell"][str(n)]] for n in names]
            limits = [{**a, **b} for a, b in edges]
            ends = [data[:, :, channels.index(c)] for c in ("first_vertical_strain", "last_vertical_strain")]
            # The concrete and the bars of a panel share one strain. The concrete of an edge is either plain or confined.
            confined = np.array([["fcc_MPa" in panel for panel in pair] for pair in edges]).T
            which = dict(COVER=~confined, CORE=confined, STEEL=np.ones_like(confined))
            low = {m: np.fmin(*(np.where(w, e, np.nan) for w, e in zip(which[m], ends))) for m in MATERIALS}
            high = {m: np.fmax(*(np.where(w, e, np.nan) for w, e in zip(which[m], ends))) for m in MATERIALS}
            cracked = np.logical_or(*(e >= np.array([pair[k]["eps_cr"] for pair in edges]) for k, e in enumerate(ends)))
        else:     # also the walls of a run from before 24 December 2026, which did not save the panels at their edges
            continue
        rows = _rows(time, category, names, tags, limits, low, high)
        if category == "WALL":
            for m, at in enumerate(_first(time, cracked)):
                rows[m]["CRACKED_s"] = at
                rows[m]["state"] = "CRACKED" if at is not None and rows[m]["state"] == ELASTIC else rows[m]["state"]
        out += rows
    return out


def write(folder, report):
    """Save the material states of a finished, stopped or running run beside its histories.

    [REF docs/source/components/nonlinear_time_history/material_states.py.md]
    """
    rows = members(member_histories.SavedHistories(folder), report)
    if not rows:
        return dict(status="NO_STRAIN_HISTORIES")
    with (Path(folder) / FILE).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows({k: f"{v:.6g}" if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    return dict(status="WRITTEN", members=len(rows))
