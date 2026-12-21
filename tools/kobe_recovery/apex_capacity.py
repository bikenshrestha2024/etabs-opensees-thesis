"""Inverted V beam tie sensitivity at recorded extrema. [REF apex_capacity.py.md]"""

import argparse
import csv
import json
import math
from collections import defaultdict
from itertools import pairwise, product
from pathlib import Path

from .inverted_design import check, read, schedule, sha
from .inverted_design import study as active_study

EVENTS = (
    "Chi-Chi",
    "Gorkha",
    "Hector Mine",
    "Kobe",
    "Kocaeli",
    "Landers",
    "Loma Prieta",
    "Northridge",
)
CASES = tuple(
    product(EVENTS, ("XY", "YX"), (1.0, 0.85, 1.15), ("horizontal", "vertical"))
)
SECTION = "RC_BEAM_600x800_FIBER"
MISSING = (
    "Approved beam cage, steel grade, continuity, development lengths and splices",
    "Pin, gusset, weld, bolts, embedded plate, anchor group geometry and cyclic strengths",
    "Bearing, concrete strut, nodal confinement, splitting and breakout resistance",
    "Concurrent gravity, frame, diaphragm and device actions with connection eccentricity and design combinations",
    "Verified nonlinear histories and qualified maximum device properties",
)


def beam_card(home, layout, model_sha):
    base = home / "Joint_Review/Consistency"
    if layout == "M6":
        domain = base / "NodePhases/Inverted/Domain"
    else:
        runtime = read(base / "PatchedQuad.json")["native_module_sha256"]
        domain = (
            home
            / "Fitted_Kobe/Inverted/Verification"
            / runtime
            / "Adaptive_3/Layouts"
            / layout
            / "XY"
        )
    path = domain / "model/Research_Material_Assignment_V161.json"
    card = read(path)
    check(card["serialized_model_sha256"] == model_sha, "Beam card model mismatch")
    s = card["frame_sections"][SECTION]
    check(
        (
            s["width_mm"],
            s["depth_mm"],
            s["bars_along_y"],
            s["bars_along_z"],
            s["bar_diameter_mm"],
            s["fy_rebar_mpa"],
        )
        == (600, 800, 6, 2, 32, 500)
        and card["beam_core_confinement"]["sections"][SECTION]["mander"]["bar_count"]
        == 12,
        "Reassess changed beam cage",
    )
    area = s["bars_along_y"] * math.pi * s["bar_diameter_mm"] ** 2 / 4
    return {
        "beam_card_sha256": sha(path),
        "section": SECTION,
        "face_area_mm2": area,
        "fy_mpa": s["fy_rebar_mpa"],
        "face_yield_kN": area * s["fy_rebar_mpa"] / 1000,
        "trial_hoops": card["frame_detailing_trial"]["beam_core"],
        "card_approved": bool(card["approval"]),
        "has_reinforcement_evidence": bool(card["frame_reinforcement_evidence"]),
    }


def source_beam(beams, node, axis):
    """Require a continuous six metre host through the actual apex."""
    k = "XY".index(axis)
    ids = {
        tag
        for tag, segments in beams.items()
        if any(
            node in s["nodes"] and abs(s["basis"][0][k]) > 0.999999 for s in segments
        )
    }
    check(len(ids) == 1, f"Ambiguous collector at {node}")
    tag = ids.pop()
    span = sorted(beams[tag], key=lambda s: s["start"])
    check(
        abs(span[0]["start"]) < 1e-6
        and abs(span[-1]["end"] - 6) < 1e-6
        and all(
            not s["release_i"]
            and not s["release_j"]
            and abs(s["basis"][0][k]) > 0.999999
            and math.isclose(s["physical_width_m"], 0.6)
            and math.isclose(s["physical_depth_m"], 0.8)
            and s["properties"]["section"] == "Beam 600*800"
            and s["end"] > s["start"]
            for s in span
        )
        and all(
            i["nodes"][1] == j["nodes"][0] and abs(i["end"] - j["start"]) < 1e-6
            for i, j in pairwise(span)
        )
        and any(s["nodes"][1] == node and abs(s["end"] - 3) < 1e-6 for s in span),
        f"Review beam continuity at {node}",
    )
    return tag


def demand(pair, rows, cd, face_yield, fy):
    """Read actual concurrent components at both peak instants, per event and orientation."""
    axis = pair[0]["axis"]
    tags = {a["tag"] for a in pair}
    check(
        len(tags) == len(pair) == 2
        and axis in ("X", "Y")
        and all(r["axis"] == axis for r in pair)
        and all(math.isfinite(v) and v > 0 for v in (cd, face_yield, fy)),
        "Invalid joint or units",
    )
    values = {}
    for r in rows:
        factor = float(r["factor"])
        key = (r["event"], r["axis"], factor, r["controlling"])
        x, y, z, t = (float(r[k]) for k in ("fx_kN", "fy_kN", "fz_kN", "t_s"))
        h, cross = (x, y) if axis == "X" else (y, x)
        check(
            all(map(math.isfinite, (h, cross, z, t)))
            and t >= 0
            and abs(cross) < 1e-6
            and math.isclose(float(r["cd"]), cd * factor)
            and {int(r["leg_a"]), int(r["leg_b"])} == tags
            and key not in values,
            "Invalid or duplicated apex record",
        )
        values[key] = {
            "event": r["event"],
            "orientation": r["axis"],
            "factor": factor,
            "t_s": t,
            "h_kN": h,
            "z_kN": z,
        }
    check(values.keys() == set(CASES), "Incomplete apex cases")
    for key in CASES[::2]:
        a = values[key]
        b = values[(*key[:3], "vertical")]
        check(
            abs(a["h_kN"]) >= abs(b["h_kN"]) and abs(b["z_kN"]) >= abs(a["z_kN"]),
            "Incorrectly labelled peak",
        )
    h = max(values.values(), key=lambda r: abs(r["h_kN"]))
    z = max(values.values(), key=lambda r: abs(r["z_kN"]))
    force = abs(h["h_kN"])
    return {
        "horizontal_kN": force,
        "signed_horizontal_kN": h["h_kN"],
        "concurrent_z_kN": h["z_kN"],
        "vertical_kN": z["z_kN"],
        "concurrent_h_kN": z["h_kN"],
        "horizontal_case": h,
        "vertical_case": z,
        "required_tie_mm2": force * 1000 / fy,
        "one_face_ratio": force / face_yield,
        "both_faces_ratio": force / (2 * face_yield),
        "pin_model_moment_kNm": abs(z["z_kN"]) * 6 / 4,
        "pin_model_shear_kN": abs(z["z_kN"]) / 2,
    }


def screen(home, layout, study=None):
    """Return a research screen only, never a connection release."""
    check(layout in ("M2", "M4", "M6"), "Expected a damped model")
    home = Path(home)
    root = Path(study) if study is not None else active_study(home, layout)
    if (root / "Apex.csv").is_file():
        check(root.name == layout, "Wrong model folder")
        root = root.parent
    selection = root / "Selected" / f"{layout}.json"
    path = root / layout / "Apex.csv"
    stamp = read(root / layout / "Demands.json")
    doc = read(selection)
    check(
        doc["layout"] == layout
        and doc["selected"] == "Inverted"
        and stamp["schedule"] == sha(selection)
        and stamp["artifacts"]["Apex.csv"] == sha(path),
        "Changed apex demands or selection",
    )
    check(
        doc == schedule(layout, home) and len(doc["links"]) == stamp["units"],
        "Wrong active schedule",
    )
    cd = doc["nominal"]
    card = beam_card(home, layout, doc["model_sha256"])
    beams = defaultdict(list)
    model = (
        home
        / "Layouts_Study/Diagonal/Apex/Bases"
        / layout
        / "model/OpenSees_Complete_Model_Data_V118.json"
    )
    for f in read(model)["frames"]:
        if f["category"] == "BEAM":
            beams[f["object"]].append(f)
    pairs = defaultdict(list)
    for link in doc["links"]:
        pairs[link["node_j"]].append(link)
    records = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            records[int(row["node"])].append(row)
    check(records.keys() == pairs.keys(), "Apex roster mismatch")
    nodes = []
    for node, pair in sorted(pairs.items()):
        r = pair[0]
        beam = source_beam(beams, node, r["axis"])
        result = demand(pair, records[node], cd, card["face_yield_kN"], card["fy_mpa"])
        nodes.append(
            dict(
                node=node,
                beam=beam,
                storey=r["storey"],
                axis=r["axis"],
                bay=r["bay"],
                legs=[link["tag"] for link in pair],
                **result,
            )
        )
    peak_vertical = max(abs(r["vertical_kN"]) for r in nodes)
    check(
        math.isclose(peak_vertical, stamp["maximum_apex_vertical_kN"]),
        "Vertical envelope mismatch",
    )
    return dict(
        layout=layout,
        nominal=cd,
        status="UNVERIFIED",
        missing=list(MISSING),
        nodes=nodes,
        peak_horizontal_kN=max(r["horizontal_kN"] for r in nodes),
        peak_vertical_kN=peak_vertical,
        max_one_face_ratio=max(r["one_face_ratio"] for r in nodes),
        max_both_faces_ratio=max(r["both_faces_ratio"] for r in nodes),
        schedule_sha256=stamp["schedule"],
        apex_sha256=stamp["artifacts"]["Apex.csv"],
        scope="Reduced response. Trial steel yield sensitivity only. No joint or beam capacity approval.",
        **card,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path)
    parser.add_argument("layout", choices=("M2", "M4", "M6"))
    parser.add_argument("--study", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            screen(args.home, args.layout, args.study), indent=2, allow_nan=False
        )
    )
