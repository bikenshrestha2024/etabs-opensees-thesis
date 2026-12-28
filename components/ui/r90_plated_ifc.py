"""Read-only, fingerprinted P28 study overlay. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from components.shared.file_hashing import sha256_file
from components.ui import r90_revit as rev

# Reviewed P28 snapshots (model, configuration, proposed pin review if present).
PINS = {
    "M0": (
        "9f51c9ae8566b3947aa7505f33d5529df5a2a9d9b86affebe6878c79ea1e3186",
        "6cf8c92f1b13dba51484c4fd769e653b2691e8ee3dc9ab63f0ade7e2c5ee2ba9",
        None,
    ),
    "M1": (
        "367389fe588f5c9d47b625cb5f6e229c11d9371ba48d4025be9f995b5d1d0261",
        "09174770482c96aef9b99cb452796659152ad308b5a474f844a47989ce951f5a",
        None,
    ),
    "M2": (
        "97440ea146185b34f1dc1b1119ad52be4a028bdca58942a6a46b1e6a7fb4bd24",
        "8f5785b570e046345c2aaba0f3a2b5f8600c0bb92f11795984972243e616dc20",
        "4ec7f5e57fb2d1152fe64cd0c2cf8d5a69a019cf21bf0fc60a904609b1d54d87",
    ),
    "M3": (
        "42cdf3a78a3dafcdb32f9e44a9dfd799014bd7118a9c6297e7a30b56d2c11015",
        "6709ce21bcb447820c910f7be3a49b70ab7e3220217df05115abed3fc1989b4a",
        None,
    ),
    "M4": (
        "cc1debca4a7b80732f07b8868fa36897595d3103d917b4b5e13d388352cc6ccf",
        "e4e1396f8292e82d52d2d42f271f786f241e69206ff4cc7c039d7fb57e10e9ba",
        "c2b47f40ca2d7ce60dffb4c3de3a8f647c86fc0e8377a571857c7a9350ac46f9",
    ),
    "M5": (
        "36d8a68dd5a49b907368a02cac681728182747203fa1313357ba3456e9716220",
        "b76a3f084103943f513a6f8144a4bfe3deea9a0b861f7d0b491a08dee951dd56",
        None,
    ),
    "M6": (
        "69f428e87ef682e53ac8f204f275b9415ff9155819aae24266cf6ffe674a507d",
        "c39d46ceb450e0bec16010ce8e6b1e1e1661ffccf9dafa40df5aad9906a726d4",
        "aba524669336128ade8ce491b7b36affabe95065563aab65d0e728fcec957014",
    ),
}


def _out(root):
    return rev.reports_root(Path(root) / "M0") / rev.TOGETHER / "R90_P28_IFC"


def _matches(case):
    pin = PINS.get(case.root.name)
    if not pin or pin[:2] != (case.model_sha256, case.config_sha256):
        return False
    return (
        not pin[2]
        or sha256_file(rev.review_path(case.root, case.model_sha256)) == pin[2]
    )


def page(case):
    """Only expose a complete matching export for the selected StudioCase. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    try:
        if not _matches(case):
            return None
        folder = _out(case.root.parent)
        index = folder / "index.html"
        manifest = json.loads((folder / "P28.json").read_text(encoding="utf-8"))
        if manifest["pins"] != {k: list(v) for k, v in PINS.items()}:
            return None
        for name in ("index.html", "P28_Plates.ifc", "P28_" + case.root.name + ".ifc"):
            if sha256_file(folder / name) != manifest["files"][name]:
                return None
        return index
    except (AttributeError, KeyError, ValueError, TypeError, OSError):
        return None


def core(payload, piers, headers):
    """Take one solid per contiguous rectangular pier. Retain its source indices. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    shells = payload["shells"]
    plated = {i for i, s in enumerate(shells) if s["properties"].get("steel_plate_m")}
    used = set()
    rows = []
    for p in piers:
        indices = p["source_shell_indices"]
        if len(set(indices)) != len(indices) or used.intersection(indices):
            raise ValueError("Duplicate shell in pier register")
        used.update(indices)
        cells = [shells[i] for i in indices]
        if not all(
            s["category"] == "SHEAR WALL"
            and s["properties"].get("steel_plate_m") == 0.028
            and s["properties"]["thickness"] == 0.6
            and str(s["object"]) not in headers
            for s in cells
        ):
            raise ValueError("Inconsistent P28 shell or plated header")
        pts = np.array([payload["nodes"][str(j)] for s in cells for j in s["nodes"]])
        low, high = pts.min(0), pts.max(0)
        size = high - low
        normal = int(np.argmin(size[:2]))
        area = sum(s["area"] for s in cells)
        if size[normal] > 1e-7 or not math.isclose(
            size[2] * size[1 - normal], area, abs_tol=1e-6
        ):
            raise ValueError("Pier is not a continuous rectangular plate")
        size[normal] = cells[0]["properties"]["steel_plate_m"]
        body = rev.box((low + high) / 2, size)
        rows.append(
            rev.Part(
                "PLATE",
                "P28-" + p["id"],
                round(high[2] / 3.8),
                "Embedded 28 mm",
                (body,),
                " ".join(map(str, sorted(indices))),
            )
        )
    if used != plated:
        raise ValueError("Unassigned or missing plate shells")
    return sorted(rows, key=lambda p: p.key)


def layout(case, headers):
    """Only the 100 headers and the actual layout legs, avoiding any plate duplication. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    nodes = {int(k): np.array(x) for k, x in case.payload["nodes"].items()}
    devices = {}
    if PINS[case.root.name][2]:
        review = json.loads(rev.review_path(case.root, case.model_sha256).read_bytes())
        devices = {
            str(r["source_frame"]): (r["node_i"], r["node_j"])
            for r in review["proposed"]
        }
    grouped = by_object(case.payload)
    for name, header in headers.items():
        cells = grouped[str(name)]
        xyz = np.array([nodes[int(n)] for s in cells for n in s["nodes"]])
        lo, hi = xyz.min(0), xyz.max(0)
        if not np.allclose(hi - lo, [header["ln_m"], 0, header["depth_m"]]):
            raise ValueError("Changed coupling beam")
        yield rev.Part(
            "COUPLING",
            "CB" + str(name),
            round(hi[2] / 3.8),
            "Coupling beam",
            (
                rev.box(
                    (lo + hi) / 2, (header["ln_m"], header["tw_m"], header["depth_m"])
                ),
            ),
        )
    for f in case.payload["frames"]:
        if f["category"] != "BRACE":
            continue
        key = str(f["object"])
        device = key in devices
        i, j = devices.pop(key) if device else f["nodes"]
        if (
            device
            and f["properties"].get("ribs_m")
            or not device
            and f["properties"]["section"] != "350*350*16 SHS ribs 90*14"
        ):
            raise ValueError("Unexpected R90 brace or device assignment")
        a, b = nodes[int(i)], nodes[int(j)]
        u = np.cross(rev.Z, b - a)
        u /= np.linalg.norm(u)
        yield rev.Part(
            "FVD" if device else "BRACE",
            "F" + key,
            round(max(a[2], b[2]) / 3.8),
            "Cd5200 proposed axis only" if device else "SHS350x350x16 four ribs 90x14",
            rev.brace_bodies(a, b, u, device),
        )
    if devices:
        raise ValueError("Unassigned device")


def by_object(payload):
    """Group the plated wall shells by their design object. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    grouped = {}
    for s in payload["shells"]:
        if s["category"] == "SHEAR WALL" and not s["properties"].get("steel_plate_m"):
            grouped.setdefault(str(s["object"]), []).append(s)
    return grouped


def write_ifc(out, tag, parts):
    """Write the overlay IFC file from its parts. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    model = rev.Ifc(tag)
    for p in parts:
        model.add(p)
    path = out / (tag + ".ifc")
    path.write_text(
        model.finish().replace(f"R90_{tag}_P25.ifc", path.name), encoding="ascii"
    )
    return path


def generate(root):
    """Read all seven verified saved P28 layouts. No solver, no case writes. [REF docs/source/components/ui/r90_plated_ifc.py.md]"""
    from components.nonlinear_time_history.wall_boundary_mapping import (
        node_derived_pier_layout,
    )

    root = Path(root).resolve()
    out = _out(root)
    out.mkdir(parents=True, exist_ok=True)
    files = []
    table = []
    signature = None
    for key in PINS:
        c = rev.load_case(root / key)
        if not _matches(c):
            raise ValueError(f"Unverified P28 layout {key}")
        headers = rev.lintel_beam_hinge_plan(c.payload, "TBI", with_demand=False)
        piers = node_derived_pier_layout(c.payload, c.model_sha256)["piers"]
        plates = core(c.payload, piers, headers)
        if (
            len(headers) != 100
            or len(plates) != 225
            or sum(len(p.source.split()) for p in plates) != 3200
        ):
            raise ValueError("Incomplete P28 core")
        if signature is None:
            signature = plates
            files.append(write_ifc(out, "P28_Plates", plates))
            cells = out / "Plate_sources.csv"
            rev.table(
                cells,
                [
                    {
                        "plate": p.key,
                        "storey": p.level,
                        "global_id": rev.guid("P28_Plates/" + p.key),
                        "volume_m3": round(math.prod(p.bodies[0].size), 6),
                        "source_shell_indices_0_based": p.source,
                    }
                    for p in plates
                ],
            )
            files.append(cells)
        elif plates != signature:
            raise ValueError(f"Core differs in {key}")
        parts = list(layout(c, headers))
        files.append(write_ifc(out, "P28_" + key, parts))
        count = sum(p.kind == "BRACE" for p in parts)
        devices = sum(p.kind == "FVD" for p in parts)
        table.append(
            f'<tr><td><a href="P28_{key}.ifc">{key}</a></td><td>{count}</td><td>{4*count}</td><td>{devices}</td></tr>'
        )
    index = out / "index.html"
    index.write_text(
        """<!doctype html><meta charset="utf-8"><title>R90 · 28 mm plate coordination</title>
<style>body{font:17px/1.55 Segoe UI,sans-serif;color:#15324b;max-width:900px;margin:4% auto;padding:18px}table{width:100%;text-align:left;border-collapse:collapse}td,th{padding:9px;border-bottom:1px solid #c7d4dd}th{background:#15324b;color:white}a{color:#045783}aside{padding:16px;background:#fff2db;border-left:4px solid #a85619}</style>
<h1>R90 · 28 mm wall plates</h1><p>In Revit, link <a href="P28_Plates.ifc">the shared plates</a> and one layout below at the IFC origin.
Each layout includes 100 coupling beams. Hide the other layouts and all P25 overlays.</p>
<table><tr><th>Layout</th><th>SHS legs</th><th>Ribs</th><th>Proposed damper axes</th></tr>"""
        + "".join(table)
        + """</table><p><a href="Plate_sources.csv">225 pier solids mapped to 3,200 shell indices</a> ·
<a href="P28.json">Source fingerprints</a></p>
<aside>The plates follow shell centrelines within the 600 mm wall. Plate edges meet at analytical junctions and may overlap locally in 3D.
These links show source geometry only. Exclude them from fabrication quantities. The damper axes are symbolic.
P25 boundary framing, connectors and details do not transfer to this study.</aside>""",
        encoding="utf-8",
    )
    files.append(index)
    (out / "P28.json").write_text(
        json.dumps(
            {"pins": PINS, "files": {p.name: sha256_file(p) for p in files}}, indent=2
        ),
        encoding="utf-8",
    )
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(generate(parser.parse_args().root))
