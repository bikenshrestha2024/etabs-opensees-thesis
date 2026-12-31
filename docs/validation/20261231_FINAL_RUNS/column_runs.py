"""Columns of a finished run with either set of bars against their confined strength, every interval of an earthquake.

The curves, surfaces and limits are those of ``confined_columns.py``. That program and ``columns52.py`` stay as they were published: they know the first bar places
and the first interval only. Here the cages come from the run itself, so new bar places and second intervals are read too.
[REF docs/validation/20261230_CONFINED_STRENGTH/README.md; NBC105-2025 Annex A §4.2, printed p. 65]
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261230_CONFINED_STRENGTH")]
NAMES = {(20, 0): "20Ø36", (28, 0): "28Ø36", (48, 0): "48Ø36", (12, 44): "12Ø36 + 44Ø40"}      # bars of 36 and of 40 mm


def _read(path, digest=None):
    data = Path(path).read_bytes()
    if digest and hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{Path(path).name} changed after the run.")
    return json.loads(data)


def finished(outputs, place):
    """The finished runs of one folder with the interval and the bar tables they used."""
    rows = []
    for file in sorted((Path(outputs) / place / "Runs").glob("*/Finished.json")):
        job = _read(file.parent / "Identity.json")["job"]
        plan = job["plan"]
        rows.append(dict(place=place, job=file.parent.name, layout=job["layout"], axis=plan["orientation"], event=plan["event"], part=plan["peak_part"], bars=job["design_table_sha256"]))
    return rows


def cage_names(design):
    """The name of every column cage of a design by its id. An even arrangement has the same bars in other places, and so another id."""
    names = {}
    for key, section in design["sections"].items():
        if section["kind"] == "COLUMN":
            sizes = [round(math.sqrt(4 * a / math.pi)) for *_, a in json.loads(section["fibres_y_z_mm_area_mm2"])]
            count = sizes.count(36), sizes.count(40)
            if count not in NAMES or sum(count) != len(sizes):
                raise ValueError(f"The column cage {key} is not one of the four of the final sizes.")
            names[key] = NAMES[count]
    return names


def load(outputs, run):
    """Design, model and saved column forces of one run, after the check of its receipts."""
    from components.nonlinear_time_history.member_histories import SavedHistories

    top = Path(outputs) / run["place"] / "Runs" / run["job"]
    done = _read(top / "Finished.json")
    identity = _read(top / "Identity.json", done["identity_sha256"])
    folder = top / done["run"]
    data = folder / "NONLINEAR_RC" / run["axis"]
    _read(folder / "Completed.json", done["completed_sha256"])
    design, full = _read(folder / "Reinforcement_Design.json"), _read(data / "Full_Recorder_Index.json")
    if design["model_sha256"] != identity["job"]["model_sha256"] or design["layout"] != run["layout"]:
        raise ValueError(f"{run['job']}: the bars belong to another model.")
    saved = SavedHistories(data)
    group, = (g for g in saved.index["groups"] if g["category"] == "COLUMN")
    tags = {i + full["frame_tag_base"]: p for p in design["frame_map"] if p["kind"] == "COLUMN" for i in p["indices"]}
    if set(tags) != set(group["tags"]) or not saved.index["sign"].startswith("Pier N is positive in compression. Frame N is positive in tension"):
        raise ValueError(f"{run['job']}: the saved columns differ from the design.")
    return dict(data=data, design=design, full=full, tags=tags, group=group, values=saved.group("COLUMN")[2], time=saved.time, start=float(identity["job"]["plan"]["start_s"]))


def cages(outputs, run):
    """The four cages of a run as arguments of ``DesignedModel.section``, with the hoops and the confined strength that the model really used."""
    held = load(outputs, run)
    steel = _read(held["data"] / "Designed_Reinforcement_In_Model.json")
    used, out = {r["section_tag"]: r for r in steel["layouts"] if r["kind"] == "COLUMN"}, {}
    for tag, place in held["tags"].items():
        key = place["matched_id"]
        if key not in out:
            row, c = used[steel["frame_section"][str(tag - held["full"]["frame_tag_base"])]], held["design"]["sections"][key]
            out[key] = ("COLUMN", float(c["width_mm"]), float(c["depth_mm"]), float(c["fck_MPa"]), tuple(map(tuple, json.loads(c["fibres_y_z_mm_area_mm2"]))), float(c["cover_mm"]),
                        row["hoop_mm"], row["spacing_mm"], float(c["tie_bar_mm"]), int(float(c["legs_y"])), int(float(c["legs_z"]))), row["fcc_MPa"]
    cage_names(held["design"])
    return out


def compare(job):
    """Both ends of all columns of one run: design strength, axial limit and confined strength, with the bending in both directions together."""
    import confined_columns as cc
    from types import SimpleNamespace
    from components.nbc105 import rc_section_design as rc

    outputs, run, curves, limits, slanted = job
    held = load(outputs, run)
    names, plain = cage_names(held["design"]), {}
    for key in names:
        c = held["design"]["sections"][key]
        size, bars = float(c["width_mm"]), json.loads(c["fibres_y_z_mm_area_mm2"])
        plain[key] = size, SimpleNamespace(area=sum(a for *_, a in bars)), rc.interaction(size, size, [(size / 2 + y, a) for y, _, a in bars], 45., 550.)
    at = {c: held["group"]["channels"].index(c) for c in ("N", "MY_I", "MZ_I", "MY_J", "MZ_J")}
    rows = []
    for j, (tag, name) in enumerate(zip(held["group"]["tags"], held["group"]["members"], strict=True)):
        key, storey = held["tags"][tag]["matched_id"], 1 + held["full"]["storey_of"][str(tag)]
        size, cage, curve = plain[key]
        axial = -np.array(held["values"][:, j, at["N"]], float)
        for end, foot in (("I", "foot"), ("J", "top")):
            my, mz = (np.array(held["values"][:, j, at[f"M{d}_{end}"]], float) for d in "YZ")
            design = rc.column_use(cage, axial, my, mz, size=size, edge=None, fck=45, fy=550, height_mm=3800 if storey in (13, 25) else 4000, curve=curve)
            i = int(design.argmax())
            row = dict(run=run["job"], column=name, storey=storey, end=foot, cage=names[key], design_use=float(design.max()), record_s=held["start"] + float(held["time"][i]),
                       axial_kN=axial[i], My_kNm=my[i], Mz_kNm=mz[i], axial_use=float(axial.max()) / limits[key])
            for grade in cc.GRADES:
                for core in ("plain", "confined"):
                    row[f"M{grade:.0f}_{core}_use"] = float(cc.closeness(axial, my, mz, curves[key, grade, core]).max())
            rows.append(dict(row, both_axes_use=float(cc.both_axes(axial, my, mz, slanted[key]).max())))
    return rows
