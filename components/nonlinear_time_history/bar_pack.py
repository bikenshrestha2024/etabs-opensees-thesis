"""Beam and column rows of a verified bar pack, in the form of a bar design.

A bar pack names every bar and link of every section and the members that use it. The result tables read beams, columns, hoops and depths instead.
This module only rearranges the pack. It chooses no bar and changes no run.

[REF IS 456:2000 38.1, 39.1, 40.2 and 40.4 for the strengths]
[REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

LINEAR = "Linear_Results.json"     # highest use, level and axial force of the linear checks, beside the runs of a trial building
KEPT = dict(beams=("beam", "zone", "z_m", "use"), beams_present_bars=("beam", "zone", "z_m", "use"), columns=("segment", "z_m", "N_kN"), columns_present_bars=("column", "use"))
COVER = {"BEAM": 25., "COLUMN": 40.}
SECOND_BARS = "Line_Bars"          # folder with the bars of the runs from 1 January 2027 on, inside the folder of the queue
PAIR_BARS = "Pair_Bars"            # the third set, for the earthquakes named in its setup file. A run may be older and keep another set
NAMES = dict(first="earlier", second="latest", third="paired")  # stable saved keys, including the historic "latest"
HECTOR_SETUP = "d297cacc9e64395b02fe961b3b040a48a672a1980139588ddf61b4f3b4cecb31"
OUTER = 100.                       # mm, the bars of one face stand in at most this height

# 2df5c0bd corrected the installed beam zones after the common queue was prepared.
# Only this original setup uses the six corrected tables. M5 retained its original digest.
_ORIGINAL_SETUP = "c2ac86ae70bb83667faeadcd13aa6ac6a445827dc53548c9ab3eda8634a0f28e"
_REVISED_DESIGNS = {
    "M0": "dececdebf705b46966ac8b10f62ddb6a21caddbe1c70c1605943d388f784914b",
    "M1": "5c39db2ecde592ea8f87a9fa56d2997b93aad432d077380e4a85f1b150cc0d3d",
    "M2": "84f3dd36b6225a3386d0be80b39a1209fbf46b686a07a95ace10a6ddf445a94f",
    "M3": "50a360665f288b992611d871bb68baf2c9d8ec0ce412a823e1383cf9fd22786c",
    "M4": "6a44d06bef4e2b2ae9ed3cbdf3f7a71ea35a3de5ecfeb69c98b11acce343fb6a",
    "M6": "8e92f19493acd899b9541022bf210a5da070d81246cae0f0315f43a64068adec",
}


def frame_row(section):
    """One beam or column section of a pack: sizes in mm, stresses in MPa, moments in kN m.

    [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
    """
    from components.nbc105 import rc_section_design as rc

    kind, (width, depth, fck, link, pitch) = section["kind"], (float(section[k]) for k in ("width_mm", "depth_mm", "fck_MPa", "link_mm", "pitch_mm"))
    bars = [tuple(p) for p in json.loads(section["fibres_y_z_mm_area_mm2"])]
    faces = {}
    for name, sign in (("top", 1), ("bottom", -1)):
        half = [(sign * z, a) for _, z, a in bars if sign * z > 0]
        layer = [(z, a) for z, a in half if kind == "COLUMN" or z >= max(z for z, _ in half) - OUTER]
        area = sum(a for _, a in layer)
        faces[name] = depth / 2 + sum(z * a for z, a in layer) / area, area
    row = dict(fck_MPa=fck, depth_mm=depth, top_effective_mm=faces["top"][0], bottom_effective_mm=faces["bottom"][0], T_kNm=0.,
               hoops=dict(hoop_mm=link, spacing_mm=pitch, legs=int(section["legs_y"]), stress_limit_MPa=rc.table_20(fck),
                          concrete_MPa=min(rc.table_19(100 * a / (width * d), fck) for d, a in faces.values()),
                          provided_mm2_per_m=int(section["legs_y"]) * rc.bar_area(link) / pitch * 1e3),
               model_section=(kind, width, depth, fck, bars, *(float(section[k]) for k in ("cover_mm", "link_mm", "pitch_mm", "tie_bar_mm")),
                              int(section["legs_y"]), int(section["legs_z"])),
               curves=[rc.interaction(width, depth, [(depth / 2 + side * z, a) for _, z, a in bars], fck, float(section["fy_MPa"])) for side in (1, -1)])
    return dict(row, size_mm=width) if kind == "COLUMN" else dict(row, width_mm=width)


def design_rows(pack, results=None):
    """The pack with beam and column rows. ``results`` gives the highest linear use, the level and the axial force of every member.

    Without ``results`` the rows hold sizes, bars and shear strength only.
    [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
    """
    from components.nbc105.rc_section_design import moment_capacity

    results = results or dict.fromkeys(("beams", "beams_present_bars", "columns", "columns_present_bars"), ())
    known = {(r["beam"], r["zone"]): r for r in (*results["beams"], *results["beams_present_bars"])}
    pressed = {r["segment"]: r for r in results["columns"]}
    held = {r["column"]: r for r in results["columns_present_bars"]}
    made = {name: frame_row(s) for name, s in pack["sections"].items()}
    beams, columns = [], []
    for part in pack["frame_map"]:
        row = {k: v for k, v in made[part["matched_id"]].items() if k != "curves"}
        curves = made[part["matched_id"]]["curves"]
        if part["kind"] == "COLUMN":
            segment, = part["indices"]
            row.update(column=part["member"], segment=segment)
            if known:
                force = pressed[segment]
                row.update(z_m=force["z_m"], N_kN=force["N_kN"], use=held[part["member"]]["use"], Mr_kNm=float(moment_capacity(curves[0], force["N_kN"])))
            columns.append(row)
        else:
            hogging, sagging = (float(moment_capacity(c, 0.)) for c in curves)
            row.update(beam=part["member"], zone=part["zone"], segments=part["indices"], Mr_hogging_kNm=hogging, Mr_sagging_kNm=sagging)
            if known:
                linear = known[part["member"], part["zone"]]
                row.update(z_m=linear["z_m"], use=linear["use"])
            beams.append(row)
    headers = [dict({k: v for k, v in b.items() if k != "diagonal_hoops_mm"}, thickness_m=.6, depth_m=1.5) for b in pack["coupling_beams"]]
    return dict(pack, cover_mm=COVER, beams=beams, columns=columns, coupling_beams=headers)


def is_pack(design):
    """True for a design that names its sections by a map only. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    return bool(design) and "frame_map" in design and "beams" not in design


def _checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Changed evidence in {path.name}")
    return json.loads(raw)


def setup_folder(root, digest):
    """The folder whose setup file a run names: the folder of the queue, or ``Line_Bars`` or ``Pair_Bars`` in it with a later set of bars.

    Without a match the folder of the queue comes back, and the check of the caller names the changed file.
    [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
    """
    for name in (PAIR_BARS, SECOND_BARS):
        file = Path(root) / name / "Setup.json"
        if file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest() == digest:
            return file.parent
    return Path(root)


def display_name(tag):
    """Human-readable schedule without migrating saved identities. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    return {"new": "Line bars", "latest": "Line bars", "paired": "Paired",
            "earlier": "Earlier", "original": "Original"}.get(tag, tag)


def next_folder(root, event, layout=None, orientation=None, part=None):
    """The folder with the bars that a waiting run of this earthquake will take, as ``nonlinear_run.bar_folder`` chooses it at the start.

    The run program works with its own pinned copy of the components, so it cannot call this function.
    [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
    """
    third = Path(root) / PAIR_BARS / "Setup.json"
    if (Path(root).name == "Nonlinear_M0_M6"
            and (event, orientation, part) == ("Hector Mine", "XY", 2) and layout in ("M4", "M5", "M6")):
        _checked(third, HECTOR_SETUP)
        return third.parent
    if third.is_file() and event in json.loads(third.read_bytes()).get("events", ()):
        return third.parent
    second = Path(root) / SECOND_BARS
    return second if (second / "Setup.json").is_file() else Path(root)


def set_of(place):
    """``first``, ``second`` or ``third`` for a folder of ``setup_folder`` or ``next_folder``. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    return {SECOND_BARS: "second", PAIR_BARS: "third"}.get(Path(place).name, "first")


def bar_set(folder):
    """``first``, ``second`` or ``third``: the set of bars that a run used. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    folder = Path(folder)
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    root = folder.parents[2]
    if root.name == "Proof":
        root = root.parent
    digest = identity["setup_sha256"]
    place = setup_folder(root, digest)
    if (root.name == "Nonlinear_M0_M6" or folder.parents[2].name == "Proof") and (
            not (place/"Setup.json").is_file() or hashlib.sha256((place/"Setup.json").read_bytes()).hexdigest() != digest):
        raise ValueError("Cannot identify this run's installed bar schedule")
    return set_of(place)


def _common_results(root, folder):
    identity = json.loads((folder.parent / "Identity.json").read_bytes())
    job, binding = identity["job"], identity["binding"]
    root = setup_folder(root, identity["setup_sha256"])
    setup = _checked(root / "Setup.json", identity["setup_sha256"])
    inputs = _checked(folder / "Inputs.json", identity["inputs_sha256"])
    layout, study = job["layout"], setup["study"]
    trial = study.removeprefix("OutriggerBeams")                               # T1, or T3 with the final sizes
    if not (trial in ("T1", "T3") and layout in {f"M{i}" for i in range(7)} and layout == inputs["layout"]
            and study == job["study"]
            and job["id"] == binding["job"] == folder.parent.name == f"{study}_{folder.name}"
            and folder.name.startswith(layout + "_") and binding["inputs_sha256"] == identity["inputs_sha256"]
            and all(setup["cases"][layout][k] == job[k] == inputs[k] == binding[k]
                    for k in ("model_sha256", "config_sha256"))):
        raise ValueError(f"{trial}: run, layout or model identity mismatch")
    expected = setup["design_sha256"][layout]
    if identity["setup_sha256"] == _ORIGINAL_SETUP:
        expected = _REVISED_DESIGNS.get(layout, expected)
    design = _checked(root / "Linear" / f"{trial}_{layout}_AISC.json", expected)
    if (design["name"] != f"{trial}_{layout}" or design["model_sha256"] != inputs["model_sha256"]
            or design["share"] != .3):
        raise ValueError(f"{trial} requires the matching layout and 30% residual compression case")
    return _compact(design)


def linear_results(folder):
    """Read the common layout's checked design or a legacy trial's saved rows.

    [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
    """
    folder = Path(folder)
    parents = list(folder.parents)[:4]
    common = next((p for p in parents if p.name == "Nonlinear_M0_M6"), None)
    if common is not None:
        return _common_results(common, folder)
    path = next((p / LINEAR for p in parents if (p / LINEAR).is_file()), None)
    return json.loads(path.read_bytes()) if path else None


def _compact(results):
    return {k: [{c: r[c] for c in names} for r in results[k]] for k, names in KEPT.items()}


def keep_linear(results, folder):
    """Save the part of the linear results that the tables need. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    path = Path(folder) / LINEAR
    path.write_text(json.dumps(_compact(results), separators=(",", ":")), encoding="utf-8")
    return path
