"""Recorded loop of one member of a finished run: bending, shear, wall strain, brace or damper.

Reads the files of the run and changes nothing. The drawings of ``components.ui.member_drawings`` lay these loops over the calculated ones.

[REF docs/source/components/nonlinear_time_history/member_loops.py.md]
"""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from components.nbc105 import member_details as details
from components.nonlinear_time_history.member_histories import SavedHistories


def folder(root, name, direction):
    """Folder with the histories of a run, or None. [REF docs/source/components/nonlinear_time_history/member_loops.py.md]"""
    return next(iter(sorted(Path(root, "Runs", name).glob(f"M*/NONLINEAR_RC/{direction}"))), None)


@lru_cache(None)
def _zones():
    found = {}
    with (details.BARS / "Map.csv").open(encoding="utf-8-sig", newline="") as file:
        for r in csv.DictReader(file):
            if r["kind"] == "BEAM":
                found.setdefault(r["member"], {})[r["zone"]] = json.loads(r["indices"])
    return found


def pieces(member):
    """Pieces of a beam in each zone, counted from 0 in the order of the model. [REF docs/source/components/nonlinear_time_history/member_loops.py.md]"""
    zones = _zones()[member["member"]]
    order = {k: i for i, k in enumerate(sorted(k for v in zones.values() for k in v))}
    return {zone: sorted(order[k] for k in v) for zone, v in zones.items()}


def _bending(data, channels, pick, axes):
    """Curvature and moment of the end with the widest curvature range. End forces at I act against the force in the section."""
    best = max(((np.ptp(data[:, k, channels.index(f"K{a}_{e}")]), k, a, e) for k in pick for a in axes for e in "IJ"))
    _, k, a, e = best
    return data[:, k, channels.index(f"K{a}_{e}")], (-1 if e == "I" else 1) * data[:, k, channels.index(f"M{a}_{e}")], a, e


def _table(path, keep=None):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return [r for r in csv.DictReader(file) if keep is None or keep(r)]


def _read(place, member, zone):
    family, name = member["family"], member["member"]
    if family in ("Beam", "Column"):
        names, channels, data = SavedHistories(place).group(family.upper())
        own = [k for k, n in enumerate(names) if n == name]
        if family == "Beam":
            zones = pieces(member)
            own = [own[k] for k in zones.get(zone) or zones["START"]]
        x, y, axis, end = _bending(data, channels, own, "Y" if family == "Beam" else "YZ")
        where = f"{zone.lower()} zone" if family == "Beam" else f"{'lower' if end == 'I' else 'upper'} end, bending about its {axis.lower()} axis"
        return dict(x=x, y=y, scale=1e3, xlabel="Curvature (1/km), top in tension positive" if family == "Beam" else "Curvature (1/km)", ylabel="Moment (kN·m)", where=where)
    if family == "Coupling beam":
        names, channels, data = SavedHistories(place).group("COUPLING BEAM")
        k = names.index(member["source"].split()[-1])
        return dict(x=data[:, k, channels.index("slip_m")], y=data[:, k, channels.index("V_kN")], scale=1e3, xlabel="Slip at midspan (mm)", ylabel="Shear (kN)", where="shear hinge")
    if family == "Shear wall":
        zones = json.loads((place.parents[1] / "Wall_Boundary_Zones.json").read_text(encoding="utf-8"))["panels"]
        names, channels, data = SavedHistories(place).group("WALL")
        own = {str(p["shell_index"]) for p in zones if p["pier_id"] == name}
        _, k, side = max((np.ptp(data[:, k, channels.index(f"{s}_vertical_strain")]), k, s) for k, n in enumerate(names) if n in own for s in ("first", "last"))
        return dict(x=data[:, k, channels.index(f"{side}_vertical_strain")], y=data[:, k, channels.index(f"{side}_vertical_stress")] / 1e3, scale=100., xlabel="Strain (%), tension positive",
                    ylabel="Wall end, concrete and bars (MPa)", where="edge with the largest strain range")
    if family == "Steel brace":
        rows = _table(place / "Brace_History.csv")
        x, y = (np.array([float(r[f"B{name}_{k}"]) for r in rows]) for k in ("extension_m", "N_kN"))
        return dict(x=x, y=y, scale=1e3, xlabel="Extension (mm)", ylabel="Axial force (kN), tension positive", where="whole brace")
    rows = _table(place / "Device_Accepted_Step_History.csv", lambda r: r["source_frame"] == name)
    x, y = (np.array([float(r[k]) for r in rows]) for k in ("relative_displacement_m", "signed_force_kN"))
    return dict(x=x, y=y, scale=1e3, xlabel="Movement (mm)", ylabel="Force (kN)", where="whole damper") if rows else None


def read(place, member, zone="START", run=""):
    """Loop of a member as {x, y, scale, xlabel, ylabel, where, run}, or None when the run has no such record.

    [REF docs/source/components/nonlinear_time_history/member_loops.py.md]
    """
    try:
        found = _read(Path(place), member, zone)
    except (OSError, KeyError, ValueError, IndexError):
        return None
    return found and dict(found, x=np.array(found["x"], float), y=np.array(found["y"], float), run=run)
