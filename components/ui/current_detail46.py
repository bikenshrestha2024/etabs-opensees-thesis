"""Read Trial 3 detailing for Form 46, separately from installed histories.

[REF docs/source/components/ui/current_detail46.py.md]
"""
from collections import Counter
from hashlib import sha256
import json
from math import isclose, pi

from components.nbc105 import member_details as md


def _verify(folder):
    digest = json.loads((folder / "Digest.json").read_bytes())
    for name in ("Map.csv", "Sections.csv", "WallAndHeader.json"):
        data = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != digest.get(name):
            raise ValueError(f"Unexpected {name} in reinforcement tables")
    return digest


def _mapping(folder):
    rows = md._rows(folder / "Map.csv")
    found = {(r["kind"], r["member"], r["zone"] or "START"): r["matched_id"] for r in rows}
    if len(found) != len(rows):
        raise ValueError("Repeated frame zone")
    return found


def _strength(core=None):
    out = {"Cube (MPa)": md.CUBE, "Cylinder (MPa)": md.curves()["concrete"]["cylinder_MPa"],
           "Rebar (MPa)": md.BAR_FY}
    if core is not None:
        if not 0 < core["ecc"] < core["ecu"] or not core["fcc"] > out["Cylinder (MPa)"]:
            raise ValueError("Unexpected confined core strength or strain")
        out.update({"Confined (MPa)": core["fcc"], "Peak strain": core["ecc"], "Cutoff strain": core["ecu"]})
    return out


def _frame(m, zone, section_id, baseline):
    s = md.sections()[section_id]
    beam = m["family"] == "Beam"
    faces = md.bar_text(s)
    width, depth = s["width_mm"], s["depth_mm"]
    raw = md.raw_sections()[section_id]
    if (m["family"].upper() != s["kind"] or float(raw["fck_MPa"]) != md.CUBE or float(raw["fy_MPa"]) != md.BAR_FY
            or max(d for _, _, d in s["bars"]) > 40 or (beam and not width < depth <= 1200)
            or (not beam and max(width, depth) > 1400)
            or not isclose(sum(pi*d*d/4 for _, _, d in s["bars"]), s["As_mm2"], abs_tol=.001)):
        raise ValueError(f"Unexpected frame detailing in {section_id}")
    return {"Zone": zone if beam else "FULL", "Width (mm)": width, "Depth (mm)": depth,
            "Top bars": faces["top"] if beam else None, "Bottom bars": faces["bottom"] if beam else None,
            "Side bars": faces["side"] if beam else None, "Edge bars": None if beam else faces["top"],
            "Area (mm²)": s["As_mm2"], "Model cover (mm)": s["cover_mm"], "Hoop (mm)": s["link_mm"],
            "Pitch (mm)": s["pitch_mm"], "Legs": f'{s["legs_y"]}×{s["legs_z"]}',
            "Vertical legs (mm²/m)": s["legs_y"] * pi*s["link_mm"]**2 / 4 * 1000 / s["pitch_mm"],
            **_strength(md.curves()["sections"][section_id]), "Latest ID": section_id, "Earlier baseline ID": baseline,
            "Same ID": section_id == baseline}


def _wall(m):
    w = md.wall(m["member"])
    h, end, t = w["end_hoops"], w["end_bars"], m["plate_mm"]
    if (t != (55 if m["storey"] <= 5 else 36) or w["thickness_mm"] != 600 or w["fck_MPa"] != md.CUBE
            or not isclose(w["length_mm"], 1000*m["length_m"])
            or max(end[1], w["web_bars"][0], w["horizontal_bars"][0]) > 40):
        raise ValueError("Unexpected wall or plate")
    return {"Total (mm)": w["thickness_mm"], "Plate (mm)": t, "Plate yield (MPa)": md.PLATE_FY,
            "Net RC (mm)": w["thickness_mm"]-t, "Curtains": 2, "Vertical Ø @ mm": "{:g} @ {:g}".format(*w["web_bars"]),
            "Second bars, each end and face": "{}Ø{:g}".format(*w["pair_bars"]) if "pair_bars" in w else "None", "Horizontal Ø @ mm": "{:g} @ {:g}".format(*w["horizontal_bars"]), "End zone (mm)": w["end_zone_mm"],
            "Each end": f"{end[0]}Ø{end[1]:g}", "Hoop (mm)": h["hoop_mm"], "Pitch (mm)": h["spacing_mm"],
            "Tie leg limit (mm)": h["link_mm"], "Horizontal cover (mm)": md.WALL_COVER,
            "End hoop cover (mm)": md.WALL_COVER+w["horizontal_bars"][0]-h["hoop_mm"],
            **_strength(md.curves()["walls"][m["member"]]), "Confinement": "End zones only, hoops on both sides of plate"}


def _coupling(m):
    b = md.coupling_beam(m["member"])
    n, db = b["diagonal_bars"]
    hoop, pitch, sets = b["diagonal_hoops_mm"]
    c = md.COUPLING_CAGE
    count = Counter(kind for *_, kind in md.coupling_bars())
    if (m["length_m"] != 2 or b["fck_MPa"] != md.CUBE or db > 40 or
            not isclose(n*pi*db**2/4, b["diagonal_provided_mm2"])):
        raise ValueError("Unexpected coupling beam detailing")
    return {"Width (mm)": 600, "Depth (mm)": 1500, "Each diagonal": f"{n}Ø{db:g}",
            "Angle (°)": b["diagonal_angle_deg"], "Diagonal area (mm²)": b["diagonal_provided_mm2"],
            "Diagonal hoop (mm)": hoop, "Hoop pitch (mm)": pitch, "Overlapping hoops": sets,
            "Top and bottom each": f'{count["main"]//2}Ø{c["main_mm"]:g}',
            "Per side face": f'{count["side"]//2}Ø{c["side_mm"]:g}', "Stirrup (mm)": c["stirrup_mm"],
            "Stirrup pitch (mm)": c["stirrup_spacing_mm"], "Legs": 4, "Stirrup cover (mm)": md.WALL_COVER,
            "Diagonal cover (mm)": md.DIAGONAL_FACE-db/2, **_strength(), "Resistance basis": "Diagonal bars only"}


def _link(m):
    b, d = md.curves()["brace"], md.curves()["damper"]
    brace = m["family"] == "Steel brace"
    return {"Tube OD (mm)": b["width_m"]*1000 if brace else None, "Tube wall (mm)": b["wall_m"]*1000 if brace else None,
            "Steel yield (MPa)": md.BRACE_FY if brace else None, "Cd": None if brace else d["Cd"],
            "Cd unit": None if brace else "kN·(s/m)^α", "Exponent": None if brace else d["alpha"],
            "Series K (kN/m)": None if brace else d["K"], "Assumed force (kN)": None if brace else md.RATED_KN,
            "Assumed ±stroke (mm)": None if brace else md.STROKE_MM,
            "Review": "Hinged tube, confirm connections" if brace else "Confirm device ratings and supports"}


def tables():
    """Detailing of new runs, plus earlier baseline IDs for reference. The X wall piers differ from the earlier sets only in their second bars.

    [REF docs/source/components/ui/current_detail46.py.md]
    """
    packs = []
    for folder in (md.BARS, md.RUNNING):
        _verify(folder)
        pack = json.loads((folder / "WallAndHeader.json").read_text("utf8"))
        pack["walls"] = [{k: v for k, v in w.items() if k not in ("pair_bars", "end_ratio", "web_ratio")} for w in pack["walls"]]
        packs.append({k: pack[k] for k in ("walls", "coupling_beams")})
    if packs[0] != packs[1]:
        raise ValueError("Earlier and new wall details differ in more than the second bars")
    latest, earlier = _mapping(md.BARS), _mapping(md.RUNNING)
    if latest.keys() != earlier.keys():
        raise ValueError("Frame zone coverage differs between schedules")
    concrete = md.curves()["concrete"]
    if (concrete["cube_MPa"] != md.CUBE or concrete["cylinder_MPa"] != 36
            or md.curves()["steel"]["fy_MPa"] != md.BAR_FY):
        raise ValueError("Unexpected common strength basis")
    out = {"Frame detailing": [], "Wall detailing": [], "Coupling detailing": [], "Braces and FVDs": []}
    # A given object number can denote a brace in one layout and a damper in another.
    places = set()
    counts = Counter()
    for m in md._all_members():
        kind, member = m["family"], m["member"]
        row = {"Layouts": m["layouts"], "Family": kind, "Member": member, "Storey": m["storey"], "Length (m)": m["length_m"]}
        for layout in row["Layouts"].split():
            key = layout, ("Diagonal" if kind in md.FAMILIES[4:] else kind), member
            if key in places:
                raise ValueError("Duplicate member in layout")
            places.add(key)
            counts[layout, kind] += 1
        if kind in ("Beam", "Column"):
            for zone in md.ZONES:
                if not m[zone.lower()]:
                    continue
                key = (kind.upper(), member, zone)
                section_id = latest.pop(key, None)
                if section_id != md.section_of(m, zone) or earlier[key] != md.running_section(m, zone)["id"]:
                    raise ValueError("Member and bar tables disagree")
                out["Frame detailing"].append({**row, **_frame(m, zone, section_id, earlier[key])})
        elif kind == "Shear wall":
            out["Wall detailing"].append({**row, **_wall(m)})
        elif kind == "Coupling beam":
            out["Coupling detailing"].append({**row, **_coupling(m)})
        elif kind in ("Steel brace", "Damper"):
            out["Braces and FVDs"].append({**row, **_link(m)})
        else:
            raise ValueError("Unknown member type")
    for i, (braces, devices) in enumerate(zip((0,20,0,56,36,112,72), (0,0,20,0,20,0,40))):
        if tuple(counts[f"M{i}", k] for k in md.FAMILIES) != (750,450,225,100,braces,devices):
            raise ValueError(f"Incorrect member counts in M{i}")
    if latest or [len(r) for r in out.values()] != [2228,225,100,152]:
        raise ValueError("Incomplete Trial 3 schedule")
    return out
