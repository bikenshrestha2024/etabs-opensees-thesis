"""Beam and column rows of a verified bar pack, in the form of a bar design.

A bar pack names every bar and link of every section and the members that use it. The result tables read beams, columns, hoops and depths instead.
This module only rearranges the pack. It chooses no bar and changes no run.

[REF IS 456:2000 38.1, 39.1, 40.2 and 40.4 for the strengths]
[REF docs/source/components/nonlinear_time_history/bar_pack.py.md]
"""
from __future__ import annotations

import json
from pathlib import Path

LINEAR = "Linear_Results.json"     # highest use, level and axial force of the linear checks, beside the runs of a trial building
KEPT = dict(beams=("beam", "zone", "z_m", "use"), beams_present_bars=("beam", "zone", "z_m", "use"), columns=("segment", "z_m", "N_kN"), columns_present_bars=("column", "use"))
COVER = {"BEAM": 25., "COLUMN": 40.}
OUTER = 100.                       # mm, the bars of one face stand in at most this height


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


def linear_results(folder):
    """The linear results saved above a run folder, or None. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    path = next((p / LINEAR for p in list(Path(folder).parents)[:4] if (p / LINEAR).is_file()), None)
    return json.loads(path.read_bytes()) if path else None


def keep_linear(results, folder):
    """Save the part of the linear results that the tables need. [REF docs/source/components/nonlinear_time_history/bar_pack.py.md]"""
    path = Path(folder) / LINEAR
    path.write_text(json.dumps({k: [{c: r[c] for c in names} for r in results[k]] for k, names in KEPT.items()}, separators=(",", ":")), encoding="utf-8")
    return path
