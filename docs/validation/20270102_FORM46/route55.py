"""Fixed-column, two-layer beam placement sensitivity for the current bar lines.

[REF docs/source/docs/validation/20270102_FORM46/route55.py.md]
"""
from __future__ import annotations

import math
from components.nbc105 import member_details as md, rc_section_design as rc

# Transverse bar centres in mm, measured from the beam centreline. Same path
# in every span of a line, without offset bends through the potential hinges.
_SLOTS = {
    "5Ø32": ((-140, 20, 190), (-140, 20)),
    "5Ø28": ((-140, 20, 190), (-140, 20)),
    "6Ø36": ((-286, -160, 0, 160, 286), (0,)),
    "6Ø32": ((-286, -160, 0, 160, 286), (0,)),
    "8Ø28": ((-286, -191, -135, 0, 135, 191, 286), (0,)),
    "8Ø32": ((-286, -160, 0, 160, 286), (-160, 0, 160)),
}
# Outside surfaces of the new courses from top and bottom faces respectively.
_SECOND = {(3, "X"): (130, 130), (5, "Y"): (130, 130), (12, "Y"): (146, 191),
           (13, "X"): (110, 110), (13, "Y"): (147, 147)}
SCHEDULE = "latest"  # the bars of 31 December 2026 that this study checked. Later tables change four beams of storey 13
_CLEAR = 5.0  # placement allowance used in line_bars.py, not a code tolerance


def _section(member, end):
    """The end section with the bars of this study, also after later bar tables. [REF docs/source/docs/validation/20270102_FORM46/route55.py.md]"""
    return md.scheduled(member, end, SCHEDULE)


def _layers(line, face):
    primary, secondary = _SLOTS[line[face]]
    number, diameter = map(int, line[face].split("Ø"))
    first = 25 + md.LARGEST_HOOP + float(line[face + "_level_mm"])
    second = _SECOND[int(line["storey"]), line["along"]][face == "bottom"]
    if (len(primary) + len(secondary) != number or not set(secondary) <= set(primary)
            or second - first - diameter < max(md.LEAST_GAP, diameter)):
        raise ValueError("Beam layers require revised spacing or count")
    return primary, secondary, diameter, first, second


def _crossing(member, end, face, second, diameter, lines):
    # Compare with all original perpendicular bars and candidate inner layers.
    # The existing main layer keeps its depth. The bottom face can step.
    gaps = []
    depth = _section(member, end)["depth_mm"]
    for other, edge in md._nodes()[1][md._at(member, end)]:
        if md.runs_along(other) == md.runs_along(member):
            continue
        sec = _section(other, edge)
        step = 0 if face == "top" else depth - sec["depth_mm"]
        sign = 1 if face == "top" else -1
        bands = [(sec["depth_mm"]/2 - sign*z - d/2, d)
                 for _, z, d in md.drawn_bars(sec, md.beam_level(other))]
        if other["member"] in lines:
            _, _, bar, _, inset = _layers(lines[other["member"]], face)
            bands.append((inset, bar))
        for near, bar in bands:
            gaps.append(max(near + step - second - diameter, second - near - step - bar))
    return min(gaps) if gaps else None


def _route(member, line, fit, columns, lines):
    face, end = fit["face"], fit["end"]
    primary, secondary, db, first, second = _layers(line, face)
    x, y, level = md._at(member, end)
    bars = []
    for k in (level, level + 1):
        col = columns.get((x, y, k))
        if col:
            sec = _section(col, "START")
            if (len(sec["bars"]) not in (20, 28) or {d for _, _, d in sec["bars"]} != {36}
                    or sec["width_mm"] != 1300 or sec["depth_mm"] != 1300):
                raise ValueError("Column schedule changed at a proposed route")
            axis = 1 if line["along"] == "X" else 0
            bars.extend((round(p[axis], 1), p[2]) for p in md.drawn_bars(sec))
    column = min(abs(v - c) - (db + d)/2 for v in primary + secondary for c, d in bars)
    crossing = _crossing(member, end, face, second, db, lines)
    outer = [b-a-db for a, b in zip(primary, primary[1:])]
    inner = [b-a-db for a, b in zip(secondary, secondary[1:])]
    n, room = len(primary) + len(secondary), int(fit["room_for"])
    centroid = sum(primary+secondary)/n
    loss = (second-first)*len(secondary)/n
    depth = float(line["depth_mm"]) - first - db/2
    sec = _section(member, end)
    if (fit["bars"] != line[face] or column < _CLEAR or (crossing is not None and crossing < _CLEAR)
            or min(outer + inner) < max(db, md.LEAST_GAP) or max(outer + inner) > md.WIDEST_GAP
            or max(map(abs,primary)) + db/2 + sec["link_mm"] + sec["cover_mm"] > sec["width_mm"]/2):
        raise ValueError("Check the proposed beam path against current geometry")
    return {"Beam":member["member"], "Storey":level, "Line":line["beams"], "Axis":line["along"],
            "End":end, "Face":face, "Bars":fit["bars"], "Existing spaces":room,
            "Conflict":"yes" if n > room else "no", "Primary x (mm)":", ".join(map(str,primary)),
            "Secondary x (mm)":", ".join(map(str,secondary)), "Primary inset (mm)":first,
            "Secondary inset (mm)":second, "Column gap (mm)":round(column, 4),
            "Crossing gap (mm)":round(crossing, 4) if crossing is not None else None,
            "Depth loss (mm)":loss, "Original d (mm)":depth, "Study d (mm)":depth-loss,
            "Column target (mm)":_CLEAR, "Outer min (mm)":min(outer), "Outer max (mm)":max(outer),
            "Inner max (mm)":max(inner, default=None), "Gap guide (mm)":md.WIDEST_GAP,
            "Vertical clear (mm)":second-first-db, "Hoop (mm)":sec["link_mm"], "Pitch (mm)":sec["pitch_mm"],
            "Study x (mm)":centroid,
            "Status":("Review lateral eccentricity, weak-axis bending, corners, ties and anchorage" if centroid
                      else "Projected fit only. Verify corners, side bars, ties and anchorage")}


def _strength(member, line, zone):
    sec = md.scheduled(member, zone.upper(), SCHEDULE)
    h, w = sec["depth_mm"], sec["width_mm"]
    reach = md._reach(sec)
    installed = [(h/2-z, rc.bar_area(d)) for _, z, d in sec["bars"]]
    changed = [(h/2-z, rc.bar_area(d)) for _, z, d in sec["bars"] if abs(z)<reach]
    for face, sign in (("top", 1), ("bottom", -1)):
        p, q, db, first, second = _layers(line, face)
        main = [(h/2-sign*z, d) for _, z, d in sec["bars"] if sign*z>=reach]
        if (len(main) != len(p)+len(q) or any(d!=db or abs(pos-first-db/2)>.01 for pos,d in main)
                or sec["cover_mm"]!=25 or h!=float(line["depth_mm"]) or w!=float(line["width_mm"])):
            raise ValueError("Section and line schedule differ")
        for slots, inset in ((p,first),(q,second)):
            y = inset+db/2
            changed.append((y if sign==1 else h-y,len(slots)*rc.bar_area(db)))
    if not math.isclose(sum(a for _,a in installed),sum(a for _,a in changed)):
        raise ValueError("Study changed the total steel area")
    for sense in ("Hogging","Sagging"):
        def moment(bars):
            layers = [(h-z,a) for z,a in bars] if sense=="Hogging" else bars
            return float(rc.moment_capacity(rc.interaction(w,h,layers,md.CUBE,md.BAR_FY),0.))
        old,new = moment(installed),moment(changed)
        if not all(math.isfinite(m) and m>0 for m in (old,new)):
            raise ValueError("Invalid section resistance")
        yield {"Beam":member["member"], "Storey":member["storey"], "Line":line["beams"],
               "Zone":zone.upper(), "Direction":sense, "Installed (kNm)":old, "Study (kNm)":new,
               "Retained":new/old, "Loss (%)":100*(1-new/old),
               "Status":"Zero axial design sensitivity only. Check revised demand, confinement and restraint."}


def build():
    """Return the frozen geometric and flexural sensitivity, without changing any model.
    [REF docs/source/docs/validation/20270102_FORM46/route55.py.md]
    """
    fits = md._rows(md.SCHEDULES[SCHEDULE]/"Column_Fit.csv")
    failed = [f for f in fits if int(f["bars"].split("Ø")[0])>int(f["room_for"])]
    ids = {f["beam"] for f in failed}
    lines = {}
    for line in md._rows(md.SCHEDULES[SCHEDULE]/"Lines.csv"):
        beams = line["beams"].split()
        if ids.intersection(beams):
            for b in beams:
                if b in lines:
                    raise ValueError("Beam assigned to multiple continuous lines")
                lines[b] = line
    beams = {m["member"]:m for m in md.members("M0","Beam")}
    columns = {md._at(m,"START"):m for m in md.members("M0","Column")}
    routes = [_route(beams[f["beam"]],lines[f["beam"]],f,columns,lines) for f in fits if f["beam"] in lines]
    strength = [row for b,line in lines.items() for zone in ("start","middle","end")
                if beams[b][zone] for row in _strength(beams[b],line,zone)]
    if ((len(fits),len(failed),len(ids),len(lines),len(routes),len(strength)) != (2500,58,28,34,108,180)
            or len({r["Line"] for r in routes})!=18
            or len({(r["Beam"],r["End"],r["Face"]) for r in routes})!=108
            or sum(r["Conflict"]=="yes" for r in routes)!=58):
        raise ValueError("Review routing coverage against the current schedule")
    return {"Beam routing":routes,"Routing strength":strength}
