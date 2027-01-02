"""Recorded loop of one member of a finished run: bending, shear, wall strain, brace or damper.

Reads the files of the run and changes nothing. Only comparable calculated and recorded responses share axes.

[REF docs/source/components/nonlinear_time_history/member_loops.py.md]
"""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from components.nbc105 import member_details as details
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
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
    """Choose one axis and one element end by the sampled curvature range."""
    _, k, axis, end = max((np.ptp(data[:, k, channels.index(f"K{a}_{e}")]), k, a, e)
                          for k in pick for a in axes for e in "IJ")
    # The local force at I acts against the section moment. Keep both coordinates at the same end.
    return k, axis, end


def _trace(times, x, y, *, run, source, tag=None, **labels):
    """Keep the sampled order and native values. Copy only the selected trace out of the memory map."""
    t, u, v = (np.array(values, dtype=float, copy=True) for values in (times, x, y))
    if (len(t) < 2 or t.ndim != 1 or t.shape != u.shape or t.shape != v.shape
            or not np.isfinite((t, u, v)).all() or not np.all(np.diff(t) > 0)):
        raise ValueError("The recorded times and response channels must be finite, paired and in increasing time.")
    return dict(x=u, y=v, run=run, source=source, tag=tag, time_s=t, samples=len(t), **labels)


def _wall_pick(histories, panels, pier=None):
    names, channels, data = histories.group("WALL")
    panel_map = {str(p["shell_index"]): p["pier_id"] for p in panels}
    if len(panel_map) != len(panels) or len(set(names)) != len(names):
        raise ValueError("Ambiguous boundary shell.")
    own = {k for k, owner in panel_map.items() if pier is None or pier == owner}
    if not own or not own.issubset(names):
        raise ValueError("Missing wall boundary history.")
    ids = np.array([i for i, name in enumerate(names) if name in own])
    spans = np.stack([np.ptp(data[:, ids, channels.index(f"{side}_vertical_strain")], axis=0)
                      for side in ("first", "last")])
    if not np.isfinite(spans).all():
        raise ValueError("Invalid wall history.")
    j, i = np.unravel_index(spans.argmax(), spans.shape)
    k = int(ids[i])
    return panel_map[names[k]], k, ("first", "last")[j]


def _widest_wall(histories, panels):
    """Pier ID for the widest sampled vertical strain range among the mapped boundary panels."""
    return _wall_pick(histories, panels)[0]


def _from_histories(histories, member, zone="START", panels=None, run=""):
    """Extract a paired response from an already mapped Member_History file. Invalid evidence raises."""
    family, name = member["family"], member["member"]
    category = "WALL" if family == "Shear wall" else family.upper()
    names, channels, data = histories.group(category)
    group, = [g for g in histories.index["groups"] if g["category"] == category]
    tags = group.get("tags")
    if len(set(channels)) != len(channels) or (tags is not None and len(tags) != len(names)):
        raise ValueError("Inconsistent channel or element mapping.")

    def selected(k, x, y, **details):
        return _trace(histories.time, x, y, run=run, source="Member_History.f32", tag=tags[k] if tags else None, **details)

    if family in ("Beam", "Column"):
        own = [i for i, n in enumerate(names) if n == name]
        if family == "Beam":
            zones = pieces(member)
            if len(own) != sum(map(len, zones.values())):
                raise ValueError("Incomplete beam mapping.")
            own = [own[i] for i in zones[zone]]
        elif len(own) != 1:
            raise ValueError("Ambiguous column history.")
        k, axis, end = _bending(data, channels, own, "Y" if family == "Beam" else "YZ")
        x = data[:, k, channels.index(f"K{axis}_{end}")]
        y = (-1 if end == "I" else 1) * data[:, k, channels.index(f"M{axis}_{end}")]
        axial = data[:, k, channels.index("N")]
        if not np.isfinite(axial).all():
            raise ValueError("Invalid frame axial history.")
        where = f"{zone.lower()} zone" if family == "Beam" else ("lower end" if end == "I" else "upper end")
        return selected(k, x, y, axis=axis, end=end, scale=1e3, xlabel=f"Local {axis} curvature (1/km)",
                        ylabel="Moment (kN·m)", where=f"{where}, {end}, local {axis}",
                        axial_kN=(float(axial.min()), float(axial.max())))
    if family == "Coupling beam":
        obj = member["source"].split()[-1]
        if names.count(obj) != 1:
            raise ValueError("Missing or duplicated coupling hinge.")
        k = names.index(obj)
        return selected(k, data[:, k, channels.index("slip_m")], data[:, k, channels.index("V_kN")],
                        scale=1e3, xlabel="Slip at midspan (mm)", ylabel="Shear (kN)", where=f"shear hinge {obj}")
    if family == "Shear wall":
        _, k, side = _wall_pick(histories, panels, name)
        return selected(k, data[:, k, channels.index(f"{side}_vertical_strain")],
                        data[:, k, channels.index(f"{side}_vertical_stress")] / 1e3,
                        scale=100., xlabel="Vertical strain (%), tension positive", shell_index=names[k], end=side,
                        ylabel="Wall end, concrete and bars (MPa)", where=f"shell {names[k]}, {side} RC panel")
    raise ValueError("No sampled response for this family.")


def _accepted(path, run, x, y, frame=None, **labels):
    """Select only the requested columns from the wide accepted-step files or one damper's rows."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        headings = next(reader, [])
        if not headings or len(headings) != len(set(headings)):
            raise ValueError("Missing or duplicated recorder headings.")
        it, ix, iy = map(headings.index, ("time_s", x, y))
        owner = headings.index("source_frame") if frame is not None else None
        element = headings.index("element_tag") if "element_tag" in headings else None
        times, values, forces, tags = [], [], [], set()
        for row in reader:
            if len(row) != len(headings):
                raise ValueError("Incomplete recorder row.")
            if owner is not None and row[owner] != frame:
                continue
            times.append(float(row[it]))
            values.append(float(row[ix]))
            forces.append(float(row[iy]))
            if element is not None:
                tags.add(row[element])
    if len(tags) > 1:
        raise ValueError("Device tag changed during the record.")
    return _trace(times, values, forces, run=run, source=path.name, tag=next(iter(tags), None), scale=1e3, **labels)


def cover_peak(histories, ledger, category, tags=None):
    """Reconstruct extreme compression at both ends. Positive magnitudes, dimensionless strains.

    [REF docs/source/components/nonlinear_time_history/member_loops.py.md]
    """
    names, channels, data = histories.group(category)
    group, = [g for g in histories.index["groups"] if g["category"] == category]
    chosen = [i for i, tag in enumerate(group["tags"]) if tags is None or tag in tags]
    if not chosen or (tags is not None and len(chosen) != len(tags)):
        raise ValueError("Cover history has no unique frame selection")
    layouts = {r["section_tag"]: r for r in ledger["layouts"] if r.get("kind") == category}
    laws = [layouts[ledger["frame_section"][str(group["tags"][i]-FRAME_SOLVER_TAG_BASE)]] for i in chosen]
    limits = np.array([r["eps_cover_lost"] for r in laws])
    if not np.all(limits > 0):
        raise ValueError("Invalid cover cutoff")
    def compression(material, end):
        y, z = np.asarray([law["fibre_points_m"][material] for law in laws], dtype=np.float32).T
        swing = z * np.abs(data[:, chosen, channels.index("KY_"+end)])
        if "KZ_"+end in channels:
            swing += y * np.abs(data[:, chosen, channels.index("KZ_"+end)])
        return swing - data[:, chosen, channels.index("EPS_"+end)]
    both = np.array([compression("COVER", end) for end in "IJ"])
    if not np.isfinite(both).all():
        raise ValueError("Invalid cover history")
    peak = both.max(axis=(0, 1))
    j = int(np.argmax(peak / limits))
    e, i = np.unravel_index(both[:, :, j].argmax(), both[:, :, j].shape)
    end, law = "IJ"[e], laws[j]
    core = float(compression("CORE", end)[i, j])
    if not (np.isfinite(core) and law["eps_cu"] > law["eps_cc"] > 0):
        raise ValueError("Invalid paired core evidence")
    above = both[:, :, j].max(axis=0) >= limits[j]
    return dict(member=names[chosen[j]], element=group["tags"][chosen[j]], end=end, segments=len(chosen),
                flagged=int((peak >= limits).sum()), samples=int(above.sum()), at=float(histories.time[i]),
                first=float(histories.time[above.argmax()]) if above.any() else None,
                strain=float(peak[j]), limit=float(limits[j]), ratio=float(peak[j]/limits[j]),
                core=core, core_limit=law["eps_cu"], core_ratio=core/law["eps_cu"])


def read(place, member, zone="START", run=""):
    """Recorded pairs, times, source and location, or None for missing or invalid evidence.

    [REF docs/source/components/nonlinear_time_history/member_loops.py.md]
    """
    try:
        place = Path(place)
        family, name = member["family"], member["member"]
        if family == "Coupling beam" and (place / "Coupling_Beam_History.csv").is_file():
            obj = member["source"].split()[-1]
            return _accepted(place / "Coupling_Beam_History.csv", run, f"L{obj}_slip_m", f"L{obj}_V_kN",
                             xlabel="Slip at midspan (mm)", ylabel="Shear (kN)", where=f"shear hinge {obj}")
        if family == "Steel brace":
            return _accepted(place / "Brace_History.csv", run, f"B{name}_extension_m", f"B{name}_N_kN",
                             xlabel="Extension (mm)", ylabel="Axial force (kN), tension positive", where="whole brace")
        if family == "Damper":
            return _accepted(place / "Device_Accepted_Step_History.csv", run, "relative_displacement_m",
                             "signed_force_kN", frame=name, xlabel="Terminal movement (mm)",
                             ylabel="Force (kN)", where="damper terminals")
        panels = None
        if family == "Shear wall":
            panels = json.loads((place.parents[1] / "Wall_Boundary_Zones.json").read_text(encoding="utf-8"))["panels"]
        histories = SavedHistories(place)
        loop = _from_histories(histories, member, zone, panels, run)
        ledger = place / "Designed_Reinforcement_In_Model.json"
        if family in ("Beam", "Column") and ledger.is_file():
            try:
                category = family.upper()
                group, = [g for g in histories.index["groups"] if g["category"] == category]
                tags = [tag for tag, own in zip(group["tags"], group["members"], strict=True) if own == name]
                if family == "Beam":
                    tags = [tags[i] for i in pieces(member)[zone]]
                loop["cover"] = cover_peak(histories, json.loads(ledger.read_bytes()), category, tags)
            except (OSError, KeyError, ValueError, TypeError, IndexError):
                loop["cover"] = None
        return loop
    except (OSError, KeyError, ValueError, TypeError, IndexError, csv.Error):
        return None
