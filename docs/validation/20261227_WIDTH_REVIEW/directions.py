"""Recover column interaction by case family from both corrected width studies.

From the project repository use python -B ../outputs/WidthReview/directions.py.
Requires completed Frame/recheck.py outputs for both widths. This reader never
builds a domain or calls a solver. It uses the project action parser and
section kernel, independently enumerating member ends, signs and amplification.

ColumnDirections contains a governing tuple per width, layout, column, family,
state and direction. ColumnSummary counts distinct physical columns, so row
counts across layouts and families need not add. FRAME25 combines both the
first-order and swayed isolated-frame variants, distinguished by case ID.
Sign strings follow recorded local (axial, My, Mz) increments before conversion
of axial force to compression positive. MRSM signs are envelope bounds. ESM is
an adverse comparison in these studies. Neither represents a response history.

BeamDrivers covers flagged zones for each pull rule. Analysis shear and torque
are separate maxima. Capacity shear and brace pull are design rules, not input
case IDs. BeamComponents traces each scalar peak by family. A matching pair of
case names does not establish simultaneous maxima or an MRSM signed response.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1] / "kobe-y-drift-nltha-speed"
if not (REPO / "components/nbc105/rc_section_design.py").is_file():
    REPO = Path.cwd()
sys.path.insert(0, str(REPO))
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
from components.nbc105 import linear_foundation_combinations as lin
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd

# SHA-256 of ordered model hashes joined by "|" for the corrected elevations.
PIN = {
    750: "d5622c7f82ba14328cf86038c8e39359d258e7b61b93527d0bf6390e7e020cfc",
    800: "973207d8bc45ee2247763f5c45a989f8b195e6205787d89ddc974e4fa36f4b31",
}
LAYOUTS = [f"M{i}" for i in range(7)]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def close(x, y, label):
    need(math.isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-7),
         f"{label} differs ({x} versus {y})")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def inputs(root, width):
    frame = root / "Frame"
    weights = table(root / "Build/Weights.csv")
    sources = table(frame / "Sources.csv")
    need([r["layout"] for r in weights] == [r["layout"] for r in sources] == LAYOUTS,
         f"{root} expected ordered M0–M6 registers")
    hashes = "|".join(r["model_sha256"] for r in weights)
    need(hashlib.sha256(hashes.encode()).hexdigest() == PIN[width], f"Wrong model set {root}")
    for w, r in zip(weights, sources):
        need(w["model_sha256"] == r["model_sha256"] and int(r["folders"]) == 49
             and int(r["groups"]) == 41 and float(r["side_m"]) == 2.91
             and float(r["head_m"]) == 2.455, f"Stale frame source {r['layout']}")
        close(w["level25_roof_kN"], 720, "Roof live load")
        close(w["level25_other_kN"], 0, "Ordinary roof live load")
    return sources


def actions(root, width, source):
    layout, digest = source["layout"], source["model_sha256"]
    folder = root / f"U{width}" / layout
    model = folder / "OpenSees_Complete_Model_Data_V118.json"
    cfg = folder / "OpenSees_Complete_Model_Config_V118.json"
    quarter = root / "Frame" / (layout + "_quarter.npz")
    for path, expected in ((model, digest), (cfg, source["config_sha256"]),
                           (quarter, source["quarter_sha256"])):
        need(sha(path) == expected, f"Hash mismatch {path}")
    p = json.loads(model.read_bytes())
    need(p["config_sha256"] == source["config_sha256"], f"Config mismatch {model}")
    folders = rd.design_folders(folder, digest)
    need(Counter(k[:8] for k in folders) == {
        "ESM_ULS_": 16, "MRSM_ULS": 16, "ESM_SLS_": 8, "MRSM_SLS": 8, "ULS_GRAV": 1,
    }, f"Incomplete combinations {folder}")
    actual = hashlib.sha256()
    for case, path in sorted(folders.items()):
        files = [path / (lin.MEMBER_ENVELOPES if case.startswith("MRSM") else lin.MEMBER_ACTIONS),
                 path / lin.WALL_ACTIONS]
        if case == "ULS_GRAVITY":
            files.append(path / lin.CAPACITY_GRAVITY)
        receipt = next(d / lin.FOUNDATION_RECEIPT for d in (path, path.parent)
                       if (d / lin.FOUNDATION_RECEIPT).is_file())
        card = json.loads(receipt.read_bytes())
        need(card["model_sha256"] == digest and card["coupling_beam_basis"] == "TBI"
             and card["wall_concrete"] == "BESIDE_PLATE", f"Incompatible receipt {receipt}")
        for file in files + [receipt]:
            actual.update(f"{case} {file.name} {sha(file)}\n".encode())
    need(actual.hexdigest() == source["files_sha256"], f"Changed action files {folder}")
    a = rd.Actions(folders)
    place = rd.member_places(p, a)
    esm = [i for i, name in enumerate(a.names) if name.startswith("ESM_ULS_")]
    labels = [prefix + a.names[i][4:] for prefix in ("FRAME25_", "FRAME25_PD_") for i in esm]
    with np.load(quarter, allow_pickle=False) as f:
        need(f["model_sha256"].item() == digest and f["case_names"].tolist() == labels
             and len(labels) == 16 and len(a.names) == 25, f"Quarter frame identity {folder}")
        g, e = f["frame_g"], f["frame_e"]
        need(np.array_equal(g, a.frame_g[esm + esm]) and e.shape == g.shape
             and np.isfinite(e).all(), f"Quarter frame actions {folder}")
    a.frame_g = np.concatenate((a.frame_g, g))
    a.frame_e = np.concatenate((a.frame_e, e))
    a.names.extend(labels)
    return p, a, place, rd.beside_braces(p, place)


def family(name):
    if name == "ULS_GRAVITY":
        return "GRAVITY", "ULS", "-"
    return name.split("_")[0], ("ULS" if "_ULS_" in name else "SLS"), name.split("_")[-1][0]


def case_id(name, signs):
    if name.startswith("MRSM") or name == "ULS_GRAVITY":
        return name
    return name.replace("_PM_", "_POS_" if signs[0] > 0 else "_NEG_")


def schedules(frame, width):
    columns, beams = table(frame / "Columns.csv"), table(frame / "Beams.csv")
    saved_b, saved_c, _ = json.loads((frame / "Recheck.json").read_bytes())
    col = {r["column"]: r for r in saved_c}
    bmap = {(r["beam"], r["zone"]): r for r in saved_b}
    need(len(columns) == len(col) == len({r["column"] for r in columns}) == 450
         and len(beams) == len(bmap) == len({(r["beam"], r["zone"]) for r in beams}) == 1786,
         f"Incomplete frame registers {frame}")
    coords = defaultdict(list)
    for r in table(frame / "ColumnCoordinates.csv"):
        coords[r["cage"]].append(tuple(float(r[k]) for k in ("x_mm", "y_mm", "diameter_mm")))
    curves = {}
    for cage, points in coords.items():
        need(len(set(points)) == len(points) and set(points) == {(y, x, d) for x, y, d in points}
             == {(-x, y, d) for x, y, d in points}, f"Asymmetric cage {cage}")
        layers = defaultdict(float)
        for x, y, d in sorted(points):
            layers[650 + y] += rc.bar_area(d)
        curves[cage] = (SimpleNamespace(area=sum(layers.values())),
                        rc.interaction(1300, 1300, list(layers.items()), 45, 550))
    for r in columns:
        orig = col[r["column"]]
        cage = r["cage"]
        need(orig["cage"] == cage and orig["case"] == r["case"]
             and int(r["segment"]) == orig["segment"] and float(r["size_mm"]) == 1300
             and float(r["fck_MPa"]) == 45 and float(r["longitudinal_fy_MPa"]) == 550
             and len(coords[cage]) == int(r["bars"]), f"Column identity {r['column']}")
        close(curves[cage][0].area, r["steel_mm2"], "Cage steel")
        for key in ("N_kN", "My_kNm", "Mz_kNm", "bending_use", "brace_factor"):
            close(r[key], orig[key], key)
    flagged = []
    for r in beams:
        b = bmap[r["beam"], r["zone"]]
        need(float(r["width_mm"]) == b["width_mm"] == width and float(r["grade_MPa"]) == 550
             and r["hog_case"] == b["hog_case"] and r["sag_case"] == b["sag_case"],
             f"Beam identity {r['beam']}")
        for key, orig in (("analysis_kN", "V_analysis_kN"), ("capacity_kN", "V_capacity_kN"),
                          ("T_kNm", "T_kNm"), ("use", "use"), ("max_pull_use", "max_pull_use")):
            close(r[key], b[orig], key)
        if r["reason"] or r["max_pull_reason"] or max(float(r["use"]), float(r["max_pull_use"])) > 1:
            flagged.append((r, b["segments"]))
    return columns, curves, flagged


def column_directions(width, layout, columns, curves, p, a, place, adjacent):
    # Enumerate each physical end separately. Include the plain ULS tuple as
    # well as the raised tuple, only in layouts with an active adjacent brace.
    indices = [int(r["segment"]) for r in columns]
    for i, r in zip(indices, columns):
        f = p["frames"][i]
        need(f["category"] == "COLUMN" and str(f["object"]) == r["column"]
             and f["physical_width_m"] == f["physical_depth_m"] == 1.3, "Column placement")
        close(f["length"], 3.8, "Storey height")
    loc = [place[i] for i in indices]
    near = np.array([k in adjacent for k in loc])
    grav, eq = (x[:, loc][..., [0, 4, 5]] for x in (a.frame_g, a.frame_e))
    groups = defaultdict(list)
    meta, values = [], []
    signs = list(itertools.product((-1, 1), repeat=3))
    for factor in (1., 2.75):
        for j, name in enumerate(a.names):
            if factor > 1 and not (near.any() and name.startswith(("ESM_ULS_", "MRSM_ULS_"))):
                continue
            opts = signs if name.startswith("MRSM_") else [signs[0], signs[-1]]
            if name == "ULS_GRAVITY":
                opts = [signs[-1]]
            for end, direction in itertools.product((0, 1), opts):
                groups[family(name)].append(len(meta))
                meta.append((name, end, direction, factor))
                values.append(grav[j, :, end] + factor * eq[j, :, end] * direction)
    values = np.array(values)
    values[:, :, 0] *= -1
    use = np.full(values.shape[:2], np.nan)
    for key, (cage, curve) in curves.items():
        where = np.array([r["cage"] == key for r in columns])
        if where.any():
            n, my, mz = np.moveaxis(values[:, where], -1, 0)
            use[:, where] = rc.column_use(cage, n, my, mz, size=1300, edge=56, fck=45,
                                           fy=550, height_mm=3800, curve=curve)
    use[np.ix_([t[3] > 1 for t in meta], ~near)] = -np.inf
    need(np.all(np.isfinite(use) | (use == -np.inf)), f"Invalid interaction {width} {layout}")
    for (method, state, axis), ids in groups.items():
        peaks = np.asarray(ids)[np.argmax(use[ids], axis=0)]
        for k, (i, c) in enumerate(zip(peaks, columns)):
            name, end, s, factor = meta[i]
            n, my, mz = values[i, k]
            yield dict(width_mm=width, layout=layout, column=c["column"], storey=c["storey"],
                       cage=c["cage"], family=method, state=state, axis=axis,
                       case=name, source=case_id(name, s), cut=("I+", "J-")[end],
                       signs="".join("+" if v > 0 else "-" for v in s) if method != "GRAVITY" else "",
                       scope="CQC_COMPONENT_BOUND" if method == "MRSM" else "SIGNED_STATIC",
                       adjacent=int(near[k]), earthquake_factor=factor, N_kN=n, My_kNm=my,
                       Mz_kNm=mz, bending_use=use[i, k], exceeds=int(use[i, k] > 1))


def beam_components(width, layout, flagged, p, a, place):
    groups = defaultdict(list)
    for j, name in enumerate(a.names):
        groups[family(name)[0]].append(j)
    for b, segments in flagged:
        need(all(str(p["frames"][i]["object"]) == b["beam"] for i in segments), "Beam placement")
        loc = [place[i] for i in segments]
        for method, ids in groups.items():
            rec = dict(width_mm=width, beam=b["beam"], zone=b["zone"], layout=layout, family=method)
            for ch, comp in (("V", 2), ("T", 3)):
                g, e = (x[..., comp][np.ix_(ids, loc)] for x in (a.frame_g, a.frame_e))
                vmax = np.abs(g) + np.abs(e)
                j, k, end = np.unravel_index(vmax.argmax(), vmax.shape)
                sign = 1 if g[j, k, end] * e[j, k, end] >= 0 else -1
                name = a.names[ids[j]]
                rec[ch] = vmax[j, k, end]
                rec[ch + "_source"] = case_id(name, (sign,))
                rec[ch + "_sign"] = ("+" if sign > 0 else "-") if method != "GRAVITY" else ""
                rec[ch + "_segment"] = segments[k]
                rec[ch + "_cut"] = ("I+", "J-")[end]
            yield rec


def beam_drivers(width, flagged, components):
    by_zone = defaultdict(list)
    for r in components:
        by_zone[r["beam"], r["zone"]].append(r)
    for b, _ in flagged:
        data = by_zone[b["beam"], b["zone"]]
        peak = {}
        for ch, field in (("V", "analysis_kN"), ("T", "T_kNm")):
            r = max(data, key=lambda x: x[ch])
            close(r[ch], b[field], field)
            peak[ch + "_layout"] = r["layout"]
            peak[ch + "_family"] = r["family"]
            peak.update({k: v for k, v in r.items() if k.startswith(ch + "_")})
        for branch, pull, prefix in (("SUPPORT", "pull_kN", ""), ("BOTH_MAX", "max_pull_kN", "max_pull_")):
            if not b[prefix + "reason"] and float(b[prefix + "use"]) <= 1:
                continue
            v = dict(analysis=float(b["analysis_kN"]), capacity=float(b["capacity_kN"]), pull=float(b[pull]))
            d = min(float(b["top_d_mm"]), float(b["bottom_d_mm"]))
            shear = 1.05 * max(v.values()) * 1000 / (width * d)
            torsion = 1.6 * float(b["T_kNm"]) * 1e6 / (width * width * d)
            close(shear + torsion, b[prefix + "tau_MPa"], "Combined shear stress")
            close(v["capacity"], float(b["gravity_kN"]) + float(b["sway_kN"]), "Capacity shear")
            yield dict(width_mm=width, beam=b["beam"], zone=b["zone"], storey=b["storey"],
                       branch=branch, reason=b[prefix + "reason"], use=b[prefix + "use"],
                       V_rule="+".join(k for k in v if math.isclose(v[k], max(v.values()))),
                       analysis_kN=v["analysis"], capacity_kN=v["capacity"], pull_kN=v["pull"],
                       T_kNm=b["T_kNm"], V_MPa=shear, T_MPa=torsion, stress_MPa=shear+torsion,
                       exceeds_without_torque=int(shear > 4), flexure_use=b["flexure"],
                       hog_pair=b["hog_case"], sag_pair=b["sag_case"], **peak)


def summarize(rows, columns):
    buckets = defaultdict(dict)
    for r in rows:
        family_name, state, axis, layout = (r[k] for k in ("family", "state", "axis", "layout"))
        for key in ((layout, family_name, state, axis), ("ALL", family_name, state, axis),
                    (layout, family_name, "ALL", "ALL"), ("ALL", family_name, "ALL", "ALL"),
                    ("ALL", "ALL", "ALL", "ALL")):
            current = buckets[key]
            if r["column"] not in current or r["bending_use"] > current[r["column"]]["bending_use"]:
                current[r["column"]] = r
    all_cases = buckets[("ALL",) * 4]
    for c in columns:
        row = all_cases[c["column"]]
        for field in ("bending_use", "N_kN", "My_kNm", "Mz_kNm"):
            close(row[field], c[field], f"Column {c['column']} {field}")
        need(row["layout"] + " " + row["case"] == c["case"], f"Column case {c['column']}")
    for (layout, method, state, axis), group in sorted(buckets.items()):
        need(len(group) == 450, "Missing column family")
        peak = max(group.values(), key=lambda r: r["bending_use"])
        yield dict(width_mm=peak["width_mm"], layout=layout, family=method, state=state, axis=axis,
                   columns=len(group), exceeds=sum(r["exceeds"] for r in group.values()),
                   peak_use=peak["bending_use"], peak_column=peak["column"], peak_storey=peak["storey"],
                   peak_layout=peak["layout"], peak_source=peak["source"], peak_signs=peak["signs"],
                   peak_cut=peak["cut"], peak_factor=peak["earthquake_factor"], scope=peak["scope"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="Parent of Level750 and Level800")
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    output = defaultdict(list)
    for width in PIN:
        root = args.root.resolve() / f"Level{width}"
        frame = root / "Frame"
        sources = inputs(root, width)
        provenance = {name + "_sha256": sha(frame / (name + ext)) for name, ext in
                      (("Sources", ".csv"), ("Columns", ".csv"), ("ColumnCoordinates", ".csv"),
                       ("Beams", ".csv"), ("Recheck", ".json"))}
        columns, curves, flagged = schedules(frame, width)
        rows, components = [], []
        for src in sources:
            layout = src["layout"]
            p, a, place, adjacent = actions(root, width, src)
            rows.extend(column_directions(width, layout, columns, curves, p, a, place, adjacent))
            components.extend(beam_components(width, layout, flagged, p, a, place))
            output["DirectionInputs"].append(dict(width_mm=width, **src, **provenance))
            print(f"{width} {layout} checked 49 filesets and 16 isolated cases", flush=True)
            del p, a
        output["ColumnDirections"].extend(rows)
        output["ColumnSummary"].extend(summarize(rows, columns))
        output["BeamComponents"].extend(components)
        output["BeamDrivers"].extend(beam_drivers(width, flagged, components))
    args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in output.items():
        if rows:
            with (args.output / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
                out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
                out.writeheader()
                out.writerows(rows)
            print(name, len(rows), flush=True)
    for r in output["ColumnSummary"]:
        if r["layout"] == r["state"] == "ALL":
            print(r["width_mm"], r["family"], r["exceeds"], round(r["peak_use"], 6),
                  r["peak_layout"], r["peak_column"], r["peak_source"])


if __name__ == "__main__":
    main()
