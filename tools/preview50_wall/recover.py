"""Recover independent Preview50 wall-line MRSM envelopes from completed runs.

[REF tools/preview50_wall/README.md] [REF components/shared/component_transfer.py]
No solver imports, model changes or overwrites. All forces use kN and m.
"""

import argparse
import csv
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

if __name__ == "__main__":
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    if os.name == "nt":
        import psutil

        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)

import numpy as np

PLATES = [55, 55, 50, 45, 40] + [36] * 20
HEIGHTS = [3800 if n in (13, 25) else 4000 for n in range(1, 26)]
CASES = [f"{axis}_E{ecc}" for axis in "XY" for ecc in ("0", "minus", "plus")]
# Planar line names, in-plane axis, constant coordinate, lower and upper limits.
LINES = {f"P{i}.1": ("Y", x, 6, 12) for i, x in enumerate((6, 12, 18), 1)}
for j, y in ((2, 6), (3, 12)):
    for i, (lo, hi) in enumerate(((6, 8), (10, 14), (16, 18)), 1):
        LINES[f"P{i}.{j}"] = ("X", y, lo, hi)


def _require(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def _close(a, b, detail):
    _require(np.allclose(a, b, rtol=1e-7, atol=1e-6), detail)


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def _json(path):
    return json.loads(path.read_bytes())


def _pair(layers, rc):
    """Require exactly one attached plate with the same ordered nodes per RC cell."""
    plate = {nodes: tag for tag, nodes in layers.items() if 8000000 <= tag < 8900000}
    _require(
        len(layers) == 2 * len(rc) == 2 * len(plate) > 0, "Missing or duplicate shell"
    )
    _require(set(layers) == set(plate.values()) | rc, "Unknown shell")
    _require({layers[t] for t in rc} == set(plate), "RC and steel topology differs")
    return [(t, plate[layers[t]]) for t in sorted(rc)]


def _areas(segments, start, end, plate_mm):
    """Only paired strips count. No gaps, overlaps or repeated gross area."""
    _require(0 < plate_mm < 600 and end > start, "Impossible material area")
    cursor = start
    for left, right in sorted(segments):
        _close(left, cursor, "Gap or overlap in wall cut")
        _require(right > left, "Empty wall strip")
        cursor = right
    _close(cursor, end, "Incomplete wall cut")
    length = end - start
    return (
        0.6 * length,
        (0.6 - plate_mm / 1000) * length,
        plate_mm * length / 1000,
        0.6 * length**3 / 12,
    )


def _recover(family):
    """Signed centre-line N, in-plane V, M at the reference point (12,9)."""
    parts = [v for k, v in family.items() if k not in ("TOTAL", "APPLIED_ABOVE")]
    _require(
        np.max(np.abs(sum(parts) - family["TOTAL"])) < 1e-6, "Modal family imbalance"
    )
    return family["SHELLMITC4"][:, [2, 1, 3]] * [1.0, 1.0, -1.0]


def _named_geometry(row, g):
    """Reject mismatched names, axes and legacy tables that have already changed."""
    _require(row["axis"] == g["axis"], "Pier orientation")
    midpoint = 0.5 * (g["start_m"] + g["end_m"])
    xy = [midpoint, g["plane_m"]] if row["axis"] == "X" else [g["plane_m"], midpoint]
    _close([float(row["cx_m"]), float(row["cy_m"])], xy, "Wrong wall centre")
    _close(float(row["length_m"]), g["end_m"] - g["start_m"], "Wrong wall length")
    _close(float(row["area_m2"]), 2 * g["gross_m2"], "Unexpected source area")
    _close(float(row["inertia_m4"]), 2 * g["gross_I_m4"], "Unexpected source inertia")


def _cqc(values, corr, scale):
    squares = np.sum((values.T @ corr) * values.T, axis=1)
    _require(
        np.isfinite(squares).all() and min(squares) >= 0, "Invalid CQC quadratic form"
    )
    return scale * np.sqrt(squares)


def _mesh(root, state):
    """Use the saved gravity connectivity only. Read neither gravity loads nor forces."""
    data = _json(root / "OpenSees_Complete_Model_Data_V118.json")
    mapping = _json(root / "OpenSees_Complete_Element_Map_V118.json")
    sources = {tuple(map(int, cell["nodes"])) for cell in data["shells"]}
    concrete = {
        t for name, tags in mapping.items() if name.startswith("AREA:") for t in tags
    }
    with np.load(state, allow_pickle=False) as saved:
        tags, kinds, ptr, nodes = (
            saved[k]
            for k in (
                "element_tags",
                "element_types",
                "element_pointer",
                "element_nodes",
            )
        )
        coords = dict(zip(saved["node_tags"].tolist(), saved["node_xyz"], strict=True))
    layers = {
        t: tuple(nodes[ptr[i] : ptr[i + 1]].tolist())
        for i, (t, k) in enumerate(zip(tags.tolist(), kinds.tolist(), strict=True))
        if k.upper() == "SHELLMITC4"
    }
    _require(len(layers) == 6800, "Unexpected wall shell inventory")
    segments = defaultdict(list)
    elevations = np.cumsum([0] + HEIGHTS).tolist()
    for rc, steel in _pair(layers, concrete.intersection(layers)):
        ref = data["shells"][(steel - 8000000) % 100000]
        _require(
            rc in mapping["AREA:" + str(ref["object"])], "Wrong parent of paired shell"
        )
        props = ref["properties"]
        _close(props["thickness"], 0.6, "Wall thickness")
        points = np.array([coords[n] for n in layers[rc]])
        along = int(np.ptp(points[:, 1]) > np.ptp(points[:, 0]))
        left, right = min(points[:, along]), max(points[:, along])
        (line,) = [
            name
            for name, (axis, x, a, b) in LINES.items()
            if axis == "XY"[along]
            and a - 1e-6 <= left < right <= b + 1e-6
            and np.max(abs(points[:, 1 - along] - x)) < 1e-6
        ]
        _require(
            (layers[rc] not in sources) == (line == "P2.1"), "Family mapping changed"
        )
        for face, level in (("BOTTOM", min(points[:, 2])), ("TOP", max(points[:, 2]))):
            mm = round(1000 * level)
            if mm not in elevations:
                continue
            _close(level, mm / 1000, "Cut elevation")
            floor = elevations.index(mm) + int(face == "BOTTOM")
            _require(1 <= floor <= 25, "Unexpected storey")
            _close(props["steel_plate_m"] * 1000, PLATES[floor - 1], "Plate schedule")
            ends = points[abs(points[:, 2] - level) < 1e-6, along]
            _require(len(ends) == 2, "Expected two wall end nodes")
            _close(sorted(ends), [left, right], "Strip ends")
            segments[floor, face, line].append((left, right))
    result = {}
    for (floor, face, name), spans in sorted(segments.items()):
        axis, plane, start, end = LINES[name]
        area, net, plate, inertia = _areas(spans, start, end, PLATES[floor - 1])
        z = elevations[floor - int(face == "BOTTOM")] / 1000
        result[floor, face, name] = {
            "storey": floor,
            "cut": face,
            "z_m": z,
            "line": name,
            "axis": axis,
            "plane_m": plane,
            "start_m": start,
            "end_m": end,
            "cells": len(spans),
            "plate_mm": PLATES[floor - 1],
            "gross_m2": round(area, 6),
            "net_RC_m2": round(net, 6),
            "steel_m2": round(plate, 6),
            "gross_I_m4": round(inertia, 6),
        }
    _require(len(result) == 450, "Incomplete wall-line map")
    return layers, result


def _case(folder, layout, state, case, meta, model, layers, geometry):
    prefix = f"{state}_{case}_"
    files = {
        key: folder / (prefix + name)
        for key, name in {
            "index": "Component_Transfer_Index.json",
            "modes": "Modal_Component_Values.npz",
            "piers": "Wall_Pier_Actions.csv",
            "families": "Storey_Family_Actions.csv",
            "shells": "Shell_Actions.csv",
            "shell_index": "Shell_Actions_Index.json",
        }.items()
    }
    _require(
        meta["model_sha256"] == model
        and meta["limit_state"] == state
        and meta["mass_participation_percent"] >= 90
        and meta["support_case"] == "PHYSICAL_32",
        "Unqualified independent spectrum",
    )
    for name in ("index", "shell_index"):
        info = _json(files[name])
        _require(
            (
                info["method"],
                info["response_case"],
                info["limit_state"],
                info["model_sha256"],
            )
            == ("MRSM", case, state, model),
            "Foreign results",
        )
    found = set()
    for row in _rows(files["shells"]):
        if row["type"] == "ShellMITC4":
            tag = int(row["solver_tag"])
            _require(
                tag not in found
                and tuple(int(row[f"node_{k}"]) for k in range(1, 5)) == layers.get(tag)
                and row["response_case"] == case
                and row["limit_state"] == state,
                "Spectrum and gravity shell nodes differ",
            )
            found.add(tag)
    _require(found == set(layers), "Missing spectrum shells")
    fam, pier = list(_rows(files["families"])), list(_rows(files["piers"]))
    _require(
        all(
            (r["response_case"], r["limit_state"], r["method"]) == (case, state, "MRSM")
            for r in fam + pier
        ),
        "Mismatched case table",
    )
    with np.load(files["modes"], allow_pickle=False) as modes:
        corr, v, p = (modes[k] for k in ("cqc_correlation", "storey_family", "pier"))
        scale = float(modes["force_scale"].item())
    _close(scale, meta["force_scale"], "Force scale")
    _require(
        scale > 0
        and v.shape == (96, len(fam), 6)
        and p.shape == (96, len(pier), 10)
        and corr.shape == (96, 96)
        and np.isfinite(corr).all(),
        "Modal dimensions",
    )
    _close(corr, corr.T, "CQC symmetry")
    _close(np.diag(corr), 1.0, "CQC diagonal")
    _require(np.linalg.eigvalsh(corr).min() >= -1e-9, "Invalid CQC correlation matrix")
    groups = defaultdict(dict)
    for i, row in enumerate(fam):
        block = groups[int(row["storey"]), row["cut"]]
        _require(row["family"] not in block, "Duplicate family")
        block[row["family"]] = i
    lines = {}
    for i, row in enumerate(pier):
        if row["kind"] == "PIER_WALL_LINE":
            key = (int(row["storey"]), row["cut"], row["set"])
            _require(key not in lines, "Duplicate named line")
            lines[key] = i
    _require(
        set(lines) == {k for k in geometry if k[2] != "P2.1"}, "Unexpected named lines"
    )
    results = {}
    for (floor, face), ix in groups.items():
        family = {k: v[:, i] for k, i in ix.items()}
        centre = _recover(family)
        sums = np.zeros((96, 3))
        for name in LINES:
            key = (floor, face, name)
            g = geometry[key]
            if name == "P2.1":
                row = fam[ix["SHELLMITC4"]]
                _require(int(row["elements"]) == 2 * g["cells"], "Mixed family")
                _close(
                    [float(row[k]) for k in ("x_ref_m", "y_ref_m")],
                    [12, 9],
                    "Centre datum",
                )
                signed = centre
                fields = ("Fz_kN", "Fy_kN", "Mx_kNm")
            else:
                j = lines[key]
                row = pier[j]
                _named_geometry(row, g)
                sums += p[:, j, [1, 2, 0]]
                signed = p[:, j, [0, 6, 7]]
                fields = ("N_kN", "V_inplane_kN", "M_inplane_kNm")
            _close(float(row["z_m"]), g["z_m"], "Wrong cut")
            values = _cqc(signed, corr, scale)
            _close(
                values,
                [float(row[k]) for k in fields],
                "CQC response differs from saved envelope",
            )
            results[key] = values
        _require(
            np.max(abs(sums - family["SHEAR WALL"][:, :3])) < 1e-6, "Pier sum mismatch"
        )
    _require(set(results) == set(geometry), "Missing modal cuts")
    return results, dict(
        layout=layout,
        state=state,
        case=case,
        force_scale=scale,
        **{k + "_sha256": _sha(f) for k, f in files.items()},
    )


def _layout(study, layout, states):
    root = study / "Cases" / layout
    build = _json(study / "Build" / f"Built{layout}.json")
    model = _sha(root / "OpenSees_Complete_Model_Data_V118.json")
    config = root / "OpenSees_Complete_Model_Config_V118.json"
    cfg = _json(config)
    _require(
        build["layout"] == layout
        and build["model_sha256"] == model
        and build["config"] == _sha(config)
        and cfg["core_trial"]["plate_schedule_mm"] == PLATES
        and cfg["storey_heights_mm"] == HEIGHTS,
        "Preview50 identity",
    )
    (gravity,) = (root / "02_GRAVITY").rglob(
        "Gravity_GRAVITY_1.0D_1.0L_Response_State.npz"
    )
    receipt = _json(gravity.with_name("Gravity_Result_V110.json"))
    _require(
        receipt["ok"]
        and len(set(receipt["support_node_tags"])) == 32
        and all(
            _sha(root / k) == digest
            for k, digest in receipt["model_input_sha256"].items()
        ),
        "Gravity source mismatch",
    )
    layers, geometry = _mesh(root, gravity)
    rows, sources = [], []
    binding = {
        "model_sha256": model,
        "config_sha256": build["config"],
        "gravity_sha256": _sha(gravity),
        "map_sha256": _sha(root / "OpenSees_Complete_Element_Map_V118.json"),
    }
    for state in states:
        (result,) = (root / "05_MRSM/RUNS" / state).glob(
            "*/02_RESULTS/MRSM_Results_V132.json"
        )
        metadata, cases = _json(result), {}
        for case in CASES:
            cases[case], source = _case(
                result.parent,
                layout,
                state,
                case,
                metadata[case],
                model,
                layers,
                geometry,
            )
            sources.append(dict(**source, **binding, result_sha256=_sha(result)))
        for key, shape in geometry.items():
            row = dict(
                layout=layout,
                state=state,
                **shape,
                source="SHELLMITC4" if key[2] == "P2.1" else "NAMED_LINE",
                scope="MRSM_INDEPENDENT_NONCONCURRENT",
            )
            for i, label in enumerate(("N_kN", "V_in_kN", "M_in_kNm")):
                winner = max(CASES, key=lambda c: cases[c][key][i])
                row[label] = round(float(cases[winner][key][i]), 7)
                row[label + "_case"] = winner
            rows.append(row)
        print(layout, state, "450 wall cuts, 6 independent cases", flush=True)
    return rows, sources


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path, help="New directory outside the study")
    parser.add_argument("layouts", nargs="+", choices=[f"M{i}" for i in range(7)])
    parser.add_argument(
        "--states", nargs="+", choices=("ULS", "SLS"), default=["ULS", "SLS"]
    )
    args = parser.parse_args()
    _require(
        not args.output.resolve().is_relative_to(args.study.resolve())
        and not args.output.exists(),
        "Use a fresh directory outside the native study",
    )
    _require(
        all(len(v) == len(set(v)) for v in (args.layouts, args.states)),
        "Duplicate request",
    )
    rows, sources = [], []
    for layout in args.layouts:
        cuts, receipts = _layout(args.study, layout, args.states)
        rows.extend(cuts)
        sources.extend(receipts)
    args.output.mkdir(parents=True)
    for name, data in (("WallLines.csv", rows), ("Sources.csv", sources)):
        with (args.output / name).open("x", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    _main()
