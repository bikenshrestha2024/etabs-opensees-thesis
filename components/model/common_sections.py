"""The common sections of M0 to M6 that everyone uses, and the check that a saved model really has them.

The steel braces are a 350 × 16 mm tube with four 84 × 15 mm ribs. Older studies have ribs of 90 × 14 mm with the same area.
A section match identifies the research model. Member checks and nonlinear verification are separate.
[REF docs/source/components/model/common_sections.py.md]
"""
from __future__ import annotations

import argparse
import functools
import json
import math
from pathlib import Path

SINCE = "2026-12-26"
SAME, DIFFERENT = "CURRENT_SECTIONS", "OTHER_SECTIONS"
TUBE_MM, RIBS_MM = (350, 16), (84, 15)                 # square tube, and depth and thickness of one rib along the middle of each face
FRAMES = {                                              # section name and area in m2
    "COLUMN": {"Col 1100*1100": 1.21, "Col 1250*1250": 1.5625},
    "BEAM": {"Beam 480*1000": .48},
    "BRACE": {"{0}*{0}*{1} SHS ribs {2}*{3}".format(*TUBE_MM, *RIBS_MM): .026416},
}
SHELLS = {"SHEAR WALL": .6, "FLOOR": .14}               # thickness in m; a coupling beam is the wall above a door
PLATE = .028                                            # steel plate in the middle of every wall pier, in m; none above a door
CONCRETE = 45.                                          # fck in MPa
DAMPER = {"Cd": 5200, "alpha": .4, "K": 362478.46104403114}      # kN(s/m)^alpha, -, kN/m for one leg
NAMES = {"COLUMN": "Columns", "BEAM": "Beams", "BRACE": "Steel braces", "SHEAR WALL": "Walls and coupling beams", "FLOOR": "Floor slab"}


def _grade(modulus):
    return round((modulus / 1e3 / 5000) ** 2, 1)


@functools.lru_cache(maxsize=1)
def _brace():
    """Second moments of area and torsion constant of the common brace in m4. The ribs leave the torsion constant of the tube as it is."""
    from components.nonlinear_time_history.buckling_braces import rib_section

    width, wall = (v / 1000 for v in TUBE_MM)
    inertia = (width ** 4 - (width - 2 * wall) ** 4) / 12 + rib_section(width, [v / 1000 for v in RIBS_MM])[1]
    return dict(Iy=inertia, Iz=inertia, J=wall * (width - wall) ** 3)


def _join(values):
    return " and ".join(sorted(values))


def differences(payload, *, replaced=(), dampers=()):
    """Plain sentences for every element type that differs from the common sections; empty when the model has them.

    ``replaced`` names the steel braces whose place the dampers take. They carry no force, so their size does not count.
    [REF docs/source/components/model/common_sections.py.md]
    """
    replaced, found, grades = set(map(str, replaced)), [], set()
    for kind, wanted in FRAMES.items():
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
                if p.get("ribs_m") != [v / 1000 for v in RIBS_MM] or any(
                        not math.isclose(p.get(k, 0.), v, rel_tol=1e-6) for k, v in _brace().items()):
                    other[p["section"]] = " with different ribs or inertia"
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
    return found


@functools.lru_cache(maxsize=32)
def _read(folder, stamp):
    """Differences and the size of every beam and column of one saved layout, kept until its model or damper review changes."""
    from components.model.damper_hosts import review_path
    from components.model.outrigger_layout import MODEL
    from components.shared.file_hashing import sha256_file

    path = Path(folder) / MODEL
    payload, review = json.loads(path.read_bytes()), review_path(folder, sha256_file(path))
    legs = json.loads(review.read_bytes()).get("proposed", []) if review.is_file() else []
    places = {(f["category"], str(f["object"])): f["properties"]["section"] for f in payload["frames"] if f["category"] != "BRACE"}
    return differences(payload, replaced=[leg["source_frame"] for leg in legs], dampers=[leg["parameters"] for leg in legs]), places


def _layout(folder):
    from components.model.outrigger_layout import MODEL

    folder = Path(folder).resolve()
    reviews = sorted(folder.glob("09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/*/Inverted_V_Review.json"))
    return _read(str(folder), tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in (folder / MODEL, *reviews)))


def case_differences(folder):
    """Differences of one saved layout. A model that cannot be read is named, so the note never stops a run.

    [REF docs/source/components/model/common_sections.py.md]
    """
    return _compared(folder)[0]


def _compared(folder):
    """Differences of a layout and the sizes of its beams and columns, or the reason and no sizes."""
    try:
        found, places = _layout(folder)
        return list(found), places
    except (OSError, KeyError, ValueError) as error:
        return [f"The sections could not be compared: {error}"], {}


def study(root):
    """One row per layout of a study. Every beam and column must also keep its size and place in all layouts.

    [REF docs/source/components/model/common_sections.py.md]
    """
    from components.model.outrigger_layout import PRESETS

    rows, first = [], None
    for name in PRESETS:
        found, places = _compared(Path(root) / name)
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
