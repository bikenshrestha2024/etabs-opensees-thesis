"""The common sections of M0 to M6 that everyone uses, and the check that a saved model really has them.

The current building is Trial 3: beams 650 × 1050 mm up to storey 13, 650 × 950 mm in storeys 14 to 24 and 950 × 1150 mm at the brace
and damper floors, wall plates of 55 mm in storeys 1 to 5 and 36 mm above, and braces of a round tube 406.4 × 20 mm without ribs.
``CURRENT_STUDY`` names the one study that new work uses. Older studies stay on disk as an archive. A new run on them is refused.
A section match identifies the research model. Member checks and nonlinear verification are separate.
[REF docs/source/components/model/common_sections.py.md]
"""
from __future__ import annotations

import argparse
import functools
import json
import math
from pathlib import Path

SINCE = "2026-12-31"
SAME, DIFFERENT = "CURRENT_SECTIONS", "OTHER_SECTIONS"
REBAR_MPA = 550  # longitudinal design basis, independent of nonlinear material qualification
REFERENCE_STUDY = "U900_4000"
FIRST_SCHEDULE = "Selective650_4000"
FORMER_STUDY = "Depth650_4000"                          # 27 to 30 December 2026: one plate of 36 mm in all storeys, no beam of 950 mm depth
CURRENT_STUDY = "OutriggerBeamsT3"
CASES = {FORMER_STUDY: "Depth650_4000/Cases", CURRENT_STUDY: "OutriggerBeams/T3/Cases"}      # folder with M0 to M6 below the outputs folder
STOREY_MM = tuple(3800 if k in (13, 25) else 4000 for k in range(1, 26))
SCHEDULES = (FIRST_SCHEDULE, FORMER_STUDY, CURRENT_STUDY)                                     # studies with a saved width for every beam
REVIEW_ONLY = (REFERENCE_STUDY, FIRST_SCHEDULE, FORMER_STUDY)                                 # readable, but no new run starts from them
MAIN_BEAM, UPPER_BEAM, WIDE_BEAM = (650, 1050), (650, 950), (950, 1150)                       # width and depth in mm
WIDE_BEAMS = {12: 20, 13: 30, 25: 28}                   # number of wide beams among the 30 of the storey
COMMON_BEAMS = {f"Beam {w}*{d}": w*d/1e6 for w, d in (MAIN_BEAM, UPPER_BEAM, WIDE_BEAM)}       # the three sizes of the current building
ROUND_MM = 406.4, 20                                    # outer diameter and wall of the round brace, no ribs
FORMER_TUBE_MM, FORMER_RIBS_MM = (350, 16), (84, 15)    # archive only: square tube with one rib along the middle of each face
FRAMES = {                                              # section name and area in m2. The beams include those of the older schedules
    "COLUMN": {"Col 1300*1300": 1.69},
    "BEAM": {f"Beam {w}*{d}": w*d/1e6 for d in (1050, 1150) for w in range(650, min(d, 1100) + 1, 50)},
    "BRACE": {"{:g}*{:g} CHS".format(*ROUND_MM): math.pi / 4 * (ROUND_MM[0] ** 2 - (ROUND_MM[0] - 2 * ROUND_MM[1]) ** 2) / 1e6},
}
FRAMES["BEAM"].update(COMMON_BEAMS)
FORMER_BRACE = {"{0}*{0}*{1} SHS ribs {2}*{3}".format(*FORMER_TUBE_MM, *FORMER_RIBS_MM): .026416}
SHELLS = {"SHEAR WALL": .6, "FLOOR": .14}               # thickness in m; a coupling beam is the wall above a door
PLATE, LOWER_PLATE, LOWER_STOREYS = .036, .055, 5       # steel plate in the middle of every wall pier, in m: LOWER_PLATE in storeys 1 to 5; none above a door
CONCRETE = 45.                                          # fck in MPa, CUBE strength. Take the cylinder strength from concrete_grade.cylinder_strength
DAMPER = {"Cd": 5200, "alpha": .4, "K": 362478.46104403114}      # kN(s/m)^alpha, -, kN/m for one leg
NAMES = {"COLUMN": "Columns", "BEAM": "Beams", "BRACE": "Steel braces", "SHEAR WALL": "Walls and coupling beams", "FLOOR": "Floor slab"}


def _grade(modulus):
    return round((modulus / 1e3 / 5000) ** 2, 1)


@functools.lru_cache(maxsize=2)
def _brace(former=False):
    """Shape of the brace in m, and its second moments of area and torsion constant in m4. Ribs leave the torsion constant of the tube as it is."""
    from components.nonlinear_time_history.buckling_braces import rib_section, round_section

    if not former:
        shape = [v / 1000 for v in ROUND_MM]
        inertia = round_section(*shape)[1]
        return dict(round_m=shape), dict(Iy=inertia, Iz=inertia, J=2 * inertia)
    width, wall = (v / 1000 for v in FORMER_TUBE_MM)
    shape = [v / 1000 for v in FORMER_RIBS_MM]
    inertia = (width ** 4 - (width - 2 * wall) ** 4) / 12 + rib_section(width, shape)[1]
    return dict(ribs_m=shape), dict(Iy=inertia, Iz=inertia, J=wall * (width - wall) ** 3)


def _join(values):
    return " and ".join(sorted(values))


def beam_schedule(storey):
    """Number of beams of each size (width, depth) in mm at the floor of one storey of the current building.

    [REF docs/source/components/model/common_sections.py.md]
    """
    wide = WIDE_BEAMS.get(storey, 0)
    ordinary = UPPER_BEAM if 13 < storey < 25 else MAIN_BEAM
    return {size: n for size, n in ((ordinary, 30 - wide), (WIDE_BEAM, wide)) if n}


def plate_schedule(study=CURRENT_STUDY):
    """Thickness in m of the wall plate in storeys 1 to 25 of one study. [REF docs/source/components/model/common_sections.py.md]"""
    lower = LOWER_STOREYS if study == CURRENT_STUDY else 0
    return (LOWER_PLATE,) * lower + (PLATE,) * (25 - lower)


def _rules(study, former=False):
    """Beam sections, floor levels in m and roof level in m of one study. An archive keeps its own."""
    flat = [4. * i for i in range(1, 26)]
    if former:
        return {"Beam 650*1050": .6825}, None, 95.
    if study == "Member4000":
        return {"Beam 800*1050": .84}, flat, 100.
    if study in (REFERENCE_STUDY, FIRST_SCHEDULE):
        return FRAMES["BEAM"], flat, 100.
    levels = [sum(STOREY_MM[:i]) / 1000 for i in range(1, 26)]
    return FRAMES["BEAM"] if study == FORMER_STUDY else COMMON_BEAMS, levels, levels[-1]


def differences(payload, *, replaced=(), dampers=(), former=False, study=CURRENT_STUDY):
    """Plain sentences for every element type that differs from the common sections; empty when the model has them.

    ``replaced`` names the steel braces whose place the dampers take. They carry no force, so their size does not count.
    ``study`` compares with the sections of that study, the current building by default.
    ``former`` compares with the ribbed brace of the archived study. Only code that reads that archive uses it.
    [REF docs/source/components/model/common_sections.py.md]
    """
    if former and study == "Member4000":
        raise ValueError("Member4000 cannot use a legacy brace")
    replaced, found, grades = set(map(str, replaced)), [], set()
    shape, stiffness = _brace(former)
    beams, levels, roof_m = _rules(study, former)
    sections = dict(FRAMES, BEAM=beams)
    if levels and ("diaphragms" in payload or study == "Member4000"):
        if sorted(g["master_xyz"][2] for g in payload.get("diaphragms", ())) != levels:
            found.append("Expected 25 levels at the declared storey heights")
    if former:
        sections["BRACE"] = FORMER_BRACE
    for kind, wanted in sections.items():
        other = {}
        for frame in payload["frames"]:
            if frame["category"] != kind or str(frame["object"]) in replaced:
                continue
            p = frame["properties"]
            if kind != "BRACE":
                grades.add(_grade(p["E"]))
            if not math.isclose(p["A"], wanted.get(p["section"], -1), rel_tol=1e-6):
                other[p["section"]] = f" with {p['A']:.4g} m2" if p["section"] in wanted else ""
            elif kind == "BRACE":
                if any(p.get(k) != v for k, v in shape.items()) or any(
                        not math.isclose(p.get(k, 0.), v, rel_tol=1e-6) for k, v in stiffness.items()):
                    other[p["section"]] = " with a different tube or inertia"
            elif study != "Member4000" and not former and ("physical_width_m" in frame or "config_sha256" in payload):
                width, depth = tuple(float(v)/1000 for v in p["section"].split()[1].split("*")) if kind == "BEAM" else (1.3, 1.3)
                if (not math.isclose(frame.get("physical_width_m", -1.), width) or frame.get("physical_depth_m") != depth
                        or not math.isclose(p.get("Iy", 0), width * depth**3 / 12, rel_tol=1e-7)
                        or not math.isclose(p.get("Iz", 0), depth * width**3 / 12, rel_tol=1e-7)):
                    other[p["section"]] = " with inconsistent dimensions or inertia"
        if other:
            found.append(f"{NAMES[kind]}: {_join(k + v for k, v in other.items())} instead of {_join(wanted)}")
    for kind, wanted in SHELLS.items():
        parts = [s["properties"] for s in payload["shells"] if s["category"] == kind]
        grades.update(_grade(p["E"]) for p in parts)
        other = {p["thickness"] for p in parts if not math.isclose(p["thickness"], wanted, abs_tol=1e-6)}
        if other:
            found.append(f"{NAMES[kind]}: {_join(f'{1e3 * t:g} mm' for t in other)} instead of {1e3 * wanted:g} mm")
    plates = {s["properties"].get("steel_plate_m") for s in payload["shells"] if s["category"] == "SHEAR WALL"} - {None}
    expected = {PLATE} if former else set(plate_schedule(study))
    if plates != expected:
        found.append(f"Steel plates in the walls: {_join(f'{1e3 * t:g} mm' for t in plates) or 'none'} instead of {_join(f'{1e3 * t:g} mm' for t in expected)}")
    if grades - {CONCRETE}:
        found.append(f"Concrete: {_join(f'M{g:g}' for g in grades - {CONCRETE})} instead of M{CONCRETE:g}")
    for key, wanted in DAMPER.items():
        other = {card[key] for card in dampers if not math.isclose(card[key], wanted, rel_tol=1e-6)}
        if other:
            found.append(f"Dampers: {key} {_join(f'{v:g}' for v in other)} instead of {wanted:g}")
    # Compare exported loads as well as section names. A bare section table
    # has no equivalent forces. The assignment audit checks each panel.
    if not former and "unfactored_patterns" in payload:
        for key, total, roof in (("Roof Live", 720., True), ("Live", 46080., False)):
            loads = payload["unfactored_patterns"].get(key, {})
            if (not math.isclose(-sum(v[2] for v in loads.values()), total, abs_tol=1e-6)
                    or any(math.isclose(payload["nodes"][str(n)][2], roof_m, abs_tol=1e-6) != roof
                           for n, v in loads.items() if abs(v[2]) > 1e-9)):
                found.append("Roof and occupied live loads require 1.5 and 4.0 kN/m² on their respective floors")
                break
    return found


def _depths(cfg, widths):
    """Reject a missing dimension, an over-wide section or a stale map of the transfer beams."""
    depths, study = cfg.get("beam_depths_mm"), cfg.get("member_scope", {}).get("study")
    if depths is None and study not in CASES:
        depths = dict.fromkeys(widths, 1050)
    if (not isinstance(depths, dict) or depths.keys() != widths.keys()
            or any(type(d) is not int or (d not in (1050, 1150) and (study, d) != (CURRENT_STUDY, UPPER_BEAM[1])) or widths[key] > d
                   for key, d in depths.items())):
        raise ValueError("Every beam needs its actual depth and width <= depth")
    return depths


def _widths(cfg):
    """Reconcile the 750 common span widths with the exact overrides sent to assembly."""
    widths = cfg.get("beam_widths_mm", {})
    if (not isinstance(widths, dict) or len(widths) != 750
            or any(not key.isdecimal() or type(value) is not int or value not in range(650, 1101, 50)
                   for key, value in widths.items())):
        raise ValueError("Expected 750 physical beam widths from 650 to 1100 mm in 50 mm steps")
    depths = _depths(cfg, widths)
    overrides = {key: dict(assigned_section=f"Beam {w}*{depths[key]}", width_m=w/1000, depth_m=depths[key]/1000)
                 for key, w in widths.items() if (w, depths[key]) != (650, 1050)}
    if cfg.get("frame_property_overrides", {}) != overrides:
        raise ValueError("Physical beam widths differ from assembly overrides")
    return widths


def _check_storeys(payload, cfg):
    """Every beam and wall plate of the current building must have the size of its own storey."""
    from bisect import bisect_left
    from collections import Counter

    from components.nonlinear_time_history.wall_steel_plates import validate_schedule

    nodes = payload["nodes"]
    levels = [sum(STOREY_MM[:i]) / 1000 for i in range(1, 26)]
    storey = lambda beam: bisect_left(levels, max(nodes[str(n)][2] for n in beam["nodes"]) - 1e-6) + 1
    beams = {str(f["object"]): (storey(f), f["properties"]["section"]) for f in payload["frames"] if f["category"] == "BEAM"}
    if Counter(beams.values()) != Counter({(k, f"Beam {w}*{d}"): n for k in range(1, 26) for (w, d), n in beam_schedule(k).items()}):
        raise ValueError("Beams of 650 × 950 mm belong in storeys 14 to 24 and beams of 950 × 1150 mm in storeys 12, 13 and 25")
    validate_schedule(cfg, nodes, [dict(s, nodes=list(map(str, s["nodes"]))) for s in payload["shells"] if s["properties"].get("steel_plate_m")])


def _check_inventory(folder, payload, hosts, cfg):
    """Count the actual analysis components, excluding steel placeholders replaced by dampers."""
    from collections import Counter

    expected = dict(M0=(0, 0), M1=(20, 0), M2=(0, 20), M3=(56, 0), M4=(36, 20), M5=(112, 0), M6=(72, 40))
    widths = _widths(cfg) if cfg["member_scope"]["study"] in SCHEDULES else None
    beams = [f for f in payload["frames"] if f["category"] == "BEAM"]
    objects = {str(f["object"]) for f in beams}
    if len(objects) != 750 or (widths is not None and set(widths) != objects):
        raise ValueError("Expected the same 750 physical beam locations")
    depths = _depths(cfg, widths) if widths else dict.fromkeys(objects, 1050)
    if any(f["properties"]["section"] != f"Beam {widths[str(f['object'])] if widths else 900}*{depths[str(f['object'])]}" for f in beams):
        raise ValueError("A beam segment differs from its assigned span width")
    replaced = set(map(str, hosts))
    active = Counter(f["category"] for f in payload["frames"] if str(f["object"]) not in replaced)
    if ((active["BRACE"], len(hosts)) != expected.get(folder.name)
            or active["BEAM"] != 3300 or active["COLUMN"] != 450):
        raise ValueError("The 4 m study frame or damper inventory differs")
    counts = Counter((s["category"], s["properties"].get("steel_plate_m")) for s in payload["shells"])
    study = cfg["member_scope"]["study"]
    plated = Counter(("SHEAR WALL", t) for t in plate_schedule(study) for _ in range(128))
    if counts != {**plated, ("SHEAR WALL", None): 200, ("FLOOR", None): 7000}:
        raise ValueError("The 4 m study requires the current plate, coupling regions and slab mesh")
    if study == CURRENT_STUDY:
        _check_storeys(payload, cfg)


@functools.lru_cache(maxsize=32)
def _read(folder, stamp, former=False):
    """Differences and the size of every beam and column of one saved layout, kept until its model or damper review changes."""
    from components.model.damper_hosts import review_path
    from components.model.outrigger_layout import MODEL
    from components.shared.file_hashing import sha256_file

    from components.model.outrigger_layout import CONFIG
    from components.model.damper_hosts import trial_hosts

    path = Path(folder) / MODEL
    config = path.parent / CONFIG
    cfg = json.loads(config.read_bytes()) if config.is_file() else {}
    scope = cfg.get("member_scope", {}).get("study")
    payload, review = json.loads(path.read_bytes()), review_path(folder, sha256_file(path))
    legs = json.loads(review.read_bytes()).get("proposed", []) if review.is_file() else []
    current = scope in (*SCHEDULES, REFERENCE_STUDY)
    if not current and not former and "config_sha256" in payload:
        raise ValueError(f"Archived or unmarked model. Expected {CURRENT_STUDY}")
    if current:
        if former:
            raise ValueError("A current model cannot use the archived brace")
        _mass_basis(path.parent)
        if payload.get("config_sha256") != sha256_file(config):
            raise ValueError("The 4 m model and configuration differ")
        hosts = trial_hosts(path.parent, sha256_file(path), payload["config_sha256"], cfg)
        if len(hosts) != len(legs) or len({str(leg["source_frame"]) for leg in legs}) != len(legs):
            raise ValueError("The 4 m damper legs are missing or duplicated")
        _check_inventory(path.parent, payload, hosts, cfg)
        if any(event["source"].startswith(("STUDS:", "RECEIVER:")) for event in payload["load_provenance"]):
            raise ValueError("The 4 m study includes hardware loads")
    places = {(f["category"], str(f["object"])): f["properties"]["section"] for f in payload["frames"] if f["category"] != "BRACE"}
    return differences(payload, replaced=[leg["source_frame"] for leg in legs], dampers=[leg["parameters"] for leg in legs], former=former,
                       study=scope if current or scope == "Member4000" else CURRENT_STUDY), places


def _layout(folder, former=False):
    from components.model.outrigger_layout import MODEL

    folder = Path(folder).resolve()
    reviews = sorted(folder.glob("09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/*/Inverted_V_Review.json"))
    from components.model.outrigger_layout import CONFIG
    paths = [folder / MODEL, *reviews]
    if (folder / CONFIG).is_file():
        paths.append(folder / CONFIG)
    return _read(str(folder), tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in paths), former)


def case_differences(folder, *, former=False):
    """Differences of one saved layout. A model that cannot be read is named.

    [REF docs/source/components/model/common_sections.py.md]
    """
    return _compared(folder, former)[0]


def require_current(folder):
    """Refuse a new run on a layout with other sections than the current building.

    [REF docs/source/components/model/common_sections.py.md]
    """
    found = case_differences(folder)
    if not found and _mass_basis(Path(folder)) in REVIEW_ONLY:
        found.append("Previous schedules are for review only")
    if found:
        raise ValueError(f"{Path(folder).name} is not the current building. {'. '.join(found)}. Use the study {CURRENT_STUDY}.")


def _compared(folder, former=False):
    """Differences of a layout and the sizes of its beams and columns, or the reason and no sizes."""
    try:
        found, places = _layout(folder, former)
        return list(found), places
    except (OSError, KeyError, ValueError) as error:
        return [f"The sections could not be compared: {error}"], {}


def _check_receiver_elevations(rows):
    """Heights are measured up from the lower floor. Beam offsets are measured down."""
    storey = rows.get("storey_height_m", 3.8)
    depth = rows.get("beam_depth_m", 1.0)
    if (storey, depth) not in {(3.8, 1.0), (4.0, 1.05)}:
        raise ValueError("Unverified storey and beam dimensions for the receiver inventory")
    if (not math.isclose(rows.get("side_elevation_m", -1.), storey - .14 - 1.5 / 2, abs_tol=1.e-9)
            or not math.isclose(rows.get("head_elevation_m", -1.), storey - depth - .05 - .59 / 2, abs_tol=1.e-9)):
        raise ValueError("Receiver weights need the side and head heights above the lower floor")


def _mass_basis(folder):
    """Distinguish layout sets even when all section dimensions are identical."""
    from components.model.outrigger_layout import CONFIG

    path = folder / CONFIG
    if not path.is_file():
        return None
    cfg = json.loads(path.read_bytes())
    scope = cfg.get("member_scope", {})
    if scope.get("study") in (*SCHEDULES, REFERENCE_STUDY):
        selective = scope["study"] in SCHEDULES
        if selective:
            _widths(cfg)
        if scope["study"] in CASES and cfg.get("storey_heights_mm") != list(STOREY_MM):
            raise ValueError("Use 3.8 m between 12–13 and 24–25, and 4 m elsewhere")
        trial, roof = cfg.get("core_trial", {}), cfg.get("roof_trial", {})
        if scope["study"] == CURRENT_STUDY and trial.get("plate_schedule_mm") != [round(1e3 * t) for t in plate_schedule()]:
            raise ValueError("The wall plate is 55 mm in storeys 1 to 5 and 36 mm above")
        resize = trial.get("resize", {})
        if (scope.get("layout") != folder.name or scope.get("hardware_mass") is not False
                or "connection_weights" in cfg or roof.get("reinforcement_trial_MPa") != REBAR_MPA
                or roof.get("roof_live_kPa") != 1.5 or trial.get("storey_height_m") != 4.
                or trial.get("columns_mm") != [1300, 1300] or trial.get("wall_plate_mm") != 36.
                or resize.get("beam_m") != [(.65 if selective else .9), 1.05] or resize.get("slab_m") != .14):
            raise ValueError("The 4 m study requires current Fe550, floor geometry and member loads")
        return scope["study"]
    if scope.get("study") == "Member4000":
        trial = cfg.get("core_trial", {})
        if (scope.get("layout") != folder.name or scope.get("hardware_mass") is not False
                or "connection_weights" in cfg or cfg.get("roof_trial", {}).get("reinforcement_trial_MPa") != REBAR_MPA
                or trial.get("storey_height_m") != 4. or trial.get("resize", {}).get("beam_m") != [.8, 1.05]):
            raise ValueError("Member4000 requires the matching Fe550 frame without local connection weights")
        return "Member4000"
    rows = cfg.get("connection_weights")
    if rows is None:
        return None
    if not isinstance(rows, dict) or rows.get("layout") != folder.name:
        raise ValueError("Connection weights belong to a different layout")
    if cfg.get("roof_trial", {}).get("reinforcement_trial_MPa") != REBAR_MPA:
        raise ValueError("The connection study requires the current reinforcement grade")
    if not rows.get("studs") or bool(rows.get("receiver")) != (folder.name != "M0"):
        raise ValueError("Stud or receiver schedule does not match the layout")
    _check_receiver_elevations(rows)
    return rows["studs"]


def study(root):
    """One row per layout of a study. Every beam and column must also keep its size and place in all layouts.

    [REF docs/source/components/model/common_sections.py.md]
    """
    from components.model.outrigger_layout import PRESETS

    rows, first, reference = [], None, None
    for name in PRESETS:
        found, places = _compared(Path(root) / name)
        try:
            basis = _mass_basis(Path(root) / name)
            if not rows:
                reference = basis
            elif basis != reference:
                found.append("Connection mass basis differs from the first layout")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            found.append(f"Cannot verify connection schedule. {error}")
        first = first or places
        moved = sum(places.get(k) != first.get(k) for k in {*places, *first}) if places else 0
        if moved:
            found.append(f"{moved} beams or columns have another size than in {next(iter(PRESETS))}")
        rows.append(dict(layout=name, status=DIFFERENT if found else SAME, differences="; ".join(found)))
    return rows


def note(root):
    """One line about a study for the windows and logs. [REF docs/source/components/model/common_sections.py.md]"""
    old = {}
    for row in study(root):
        if row["differences"]:
            old.setdefault(row["differences"], []).append(row["layout"])
    return "OLD SECTIONS. " + ". ".join(f"{', '.join(names)}: {text}" for text, names in old.items()) if old else SAME


def require_current_study(root):
    """Refuse new work on a study with other sections than the current building.

    [REF docs/source/components/model/common_sections.py.md]
    """
    found = note(root)
    if found == SAME and _mass_basis(Path(root) / "M0") in REVIEW_ONLY:
        found = "Previous schedules are for review only."
    if found != SAME:
        raise ValueError(f"{Path(root).name} is not the current building. {found} Use the study {CURRENT_STUDY}.")


def main(argv=None):
    """[REF docs/source/components/model/common_sections.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", type=Path, help="Folder that holds M0 to M6")
    root = parser.parse_args(argv).study
    rows = study(root)
    for row in rows:
        if row["status"] == SAME:
            label = "reference only" if _mass_basis(root / row["layout"]) in REVIEW_ONLY else "current sections"
            print(row["layout"], label)
        else:
            print(row["layout"], row["differences"])
    return int(any(row["status"] != SAME for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
