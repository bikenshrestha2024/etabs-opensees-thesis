"""The common sections of M0 to M6 that everyone uses, and the check that a saved model really has them.

The steel braces are a round tube of 406.4 × 20 mm without ribs. ``CURRENT_STUDY`` names the one study that new work uses.
Older studies stay on disk as an archive. A new run on them is refused.
A section match identifies the research model. Member checks and nonlinear verification are separate.
[REF docs/source/components/model/common_sections.py.md]
"""
from __future__ import annotations

import argparse
import functools
import json
import math
from pathlib import Path

SINCE = "2026-12-27"
SAME, DIFFERENT = "CURRENT_SECTIONS", "OTHER_SECTIONS"
REBAR_MPA = 550  # longitudinal design basis, independent of nonlinear material qualification
# The user decided on 27 December 2026: beams 650 × 1,050 mm, wider only at the outrigger and cap truss levels as required.
# U800 stays here only until the accepted 650 mm study is published. Change the study and FRAMES together.
CURRENT_STUDY = "U800"               # folder with M0 to M6 that every new check, run and report uses
ROUND_MM = 406.4, 20                                    # outer diameter and wall of the round brace, no ribs
FORMER_TUBE_MM, FORMER_RIBS_MM = (350, 16), (84, 15)    # archive only: square tube with one rib along the middle of each face
FRAMES = {                                              # section name and area in m2
    "COLUMN": {"Col 1300*1300": 1.69},
    "BEAM": {"Beam 800*1000": .8},
    "BRACE": {"{:g}*{:g} CHS".format(*ROUND_MM): math.pi / 4 * (ROUND_MM[0] ** 2 - (ROUND_MM[0] - 2 * ROUND_MM[1]) ** 2) / 1e6},
}
FORMER_BRACE = {"{0}*{0}*{1} SHS ribs {2}*{3}".format(*FORMER_TUBE_MM, *FORMER_RIBS_MM): .026416}
SHELLS = {"SHEAR WALL": .6, "FLOOR": .14}               # thickness in m; a coupling beam is the wall above a door
PLATE = .036                                            # steel plate in the middle of every wall pier, in m; none above a door
CONCRETE = 45.                                          # fck in MPa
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


def differences(payload, *, replaced=(), dampers=(), former=False, member4000=False):
    """Plain sentences for every element type that differs from the common sections; empty when the model has them.

    ``replaced`` names the steel braces whose place the dampers take. They carry no force, so their size does not count.
    ``former`` compares with the ribbed brace of the archived study. Only code that reads that archive uses it.
    [REF docs/source/components/model/common_sections.py.md]
    """
    replaced, found, grades = set(map(str, replaced)), [], set()
    shape, stiffness = _brace(former)
    sections = dict(FRAMES)
    roof_m = 95.
    if member4000:
        if former:
            raise ValueError("Member4000 cannot use a legacy brace")
        sections["BEAM"] = {"Beam 800*1050": .84}
        elevations = sorted(g["master_xyz"][2] for g in payload.get("diaphragms", ()))
        if elevations != [4. * i for i in range(1, 26)]:
            found.append("Member4000 requires 25 levels at 4 m")
        roof_m = 100.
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
        if other:
            found.append(f"{NAMES[kind]}: {_join(k + v for k, v in other.items())} instead of {_join(wanted)}")
    for kind, wanted in SHELLS.items():
        parts = [s["properties"] for s in payload["shells"] if s["category"] == kind]
        grades.update(_grade(p["E"]) for p in parts)
        other = {p["thickness"] for p in parts if not math.isclose(p["thickness"], wanted, abs_tol=1e-6)}
        if other:
            found.append(f"{NAMES[kind]}: {_join(f'{1e3 * t:g} mm' for t in other)} instead of {1e3 * wanted:g} mm")
    plates = {s["properties"].get("steel_plate_m") for s in payload["shells"] if s["category"] == "SHEAR WALL"} - {None}
    if plates != {PLATE}:
        found.append(f"Steel plates in the walls: {_join(f'{1e3 * t:g} mm' for t in plates) or 'none'} instead of {1e3 * PLATE:g} mm")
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
    member4000 = cfg.get("member_scope", {}).get("study") == "Member4000"
    payload, review = json.loads(path.read_bytes()), review_path(folder, sha256_file(path))
    legs = json.loads(review.read_bytes()).get("proposed", []) if review.is_file() else []
    if member4000:
        _mass_basis(path.parent)
        if payload.get("config_sha256") != sha256_file(config):
            raise ValueError("Member4000 model and configuration differ")
        hosts = trial_hosts(path.parent, sha256_file(path), payload["config_sha256"], cfg)
        if len(hosts) != len(legs) or len({str(leg["source_frame"]) for leg in legs}) != len(legs):
            raise ValueError("Member4000 damper legs are missing or duplicated")
        if any(event["source"].startswith(("STUDS:", "RECEIVER:")) for event in payload["load_provenance"]):
            raise ValueError("Member4000 includes hardware loads")
    places = {(f["category"], str(f["object"])): f["properties"]["section"] for f in payload["frames"] if f["category"] != "BRACE"}
    return differences(payload, replaced=[leg["source_frame"] for leg in legs], dampers=[leg["parameters"] for leg in legs], former=former, member4000=member4000), places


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
    if found != SAME:
        raise ValueError(f"{Path(root).name} is not the current building. {found} Use the study {CURRENT_STUDY}.")


def main(argv=None):
    """[REF docs/source/components/model/common_sections.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", type=Path, help="Folder that holds M0 to M6")
    rows = study(parser.parse_args(argv).study)
    for row in rows:
        print(row["layout"], "current sections" if row["status"] == SAME else row["differences"])
    return int(any(row["status"] != SAME for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
