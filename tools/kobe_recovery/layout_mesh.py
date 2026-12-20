"""Read grouped live-study mesh geometry in metres without calling OpenSees.

[REF layout_mesh.py.md, m6_connectivity.py.md]
"""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from .core_patch import template
from .m6_connectivity import PROJECT_PRIMARY_32, audit, check_transfer, require

MODEL = "OpenSees_Complete_Model_Data_V118.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def quality(points):
    """Scale each corner cross product by both adjacent lengths, using the panel normal."""
    q = np.asarray(points, dtype=float)
    require(
        q.ndim == 3 and q.shape[1:] == (4, 3) and len(q) and np.isfinite(q).all(),
        "Invalid corners",
    )
    edges = np.roll(q, -1, axis=1) - q
    lengths = np.linalg.norm(edges, axis=2)
    normal = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    area2 = np.linalg.norm(normal, axis=1)
    require(lengths.min() > 0 and area2.min() > 0, "Collapsed panel")
    unit = normal / area2[:, None]
    tangent = edges / lengths[:, :, None]
    jac = (np.cross(tangent, np.roll(tangent, -1, axis=1)) * unit[:, None, :]).sum(
        axis=2
    )
    require(jac.min() > 0, "Folded or concave panel")
    planes = np.cross(edges, np.roll(edges, -1, axis=1))
    offset = (np.roll(edges, -2, axis=1) * planes).sum(axis=2) / np.linalg.norm(
        planes, axis=2
    )
    return {
        "min_edge_m": float(lengths.min()),
        "max_edge_m": float(lengths.max()),
        "max_aspect": float((lengths.max(axis=1) / lengths.min(axis=1)).max()),
        "min_scaled_jacobian": float(jac.min()),
        "max_warp_mm": float(1000 * np.abs(offset).max()),
    }


def convergence(path):
    """Compare each slab patch to the finest matching shell and restraint."""
    data = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["shell"], row["line_rotation"], row["pitch_m"])
            require(key not in data, "Duplicate patch")
            values = {
                k: float(v)
                for k, v in row.items()
                if k not in ("shell", "line_rotation", "pitch_m")
            }
            require(
                all(math.isfinite(n) for n in values.values())
                and math.isclose(
                    values["load_kN"], values["recovered_kN"], rel_tol=1e-7
                )
                and values["f1_Hz"] > 0
                and values["left_mm"] != 0,
                "Patch data",
            )
            data[key] = values
    require(
        set(data)
        == {
            (shell, bc, p)
            for shell in ("ShellDKGQ", "ShellMITC4")
            for bc in ("rotation_fixed", "rotation_free")
            for p in ("local", "1.0", "0.5", "0.25", "0.125")
        },
        "Incomplete slab patch series",
    )
    result = []
    for (shell, bc, pitch), v in data.items():
        ref = data[shell, bc, "0.125"]
        result.append(
            dict(
                shell=shell,
                line_rotation=bc,
                pitch_m=pitch,
                **v,
                disp_error_pct=100 * abs(v["left_mm"] / ref["left_mm"] - 1),
                freq_error_pct=100 * abs(v["f1_Hz"] / ref["f1_Hz"] - 1),
            )
        )
    return result


def core_interfaces(xyz, floors, walls, mass):
    """Locate the first slab's mass centre and intact core squares using source tags."""
    cells = [q for q in floors if abs(xyz[q[0]][2] - 3.8) < 1e-7]
    tags = {n for q in cells for n in q}
    weights = {n: mass[str(n)] for n in tags}
    total = math.fsum(weights.values())
    require(
        all(math.isfinite(v) and v >= 0 for v in weights.values()) and total > 0,
        "Invalid first floor mass",
    )
    centre = [
        math.fsum(w * xyz[n][axis] for n, w in weights.items()) / total
        for axis in (0, 1)
    ]
    # Match the generator's station precision for geometry only. An edge must
    # have identical node tags at both ends to count as shared.
    xy = {n: tuple(round(v, 7) for v in xyz[n][:2]) for n in tags}
    patch = [
        q for q in cells if all(8 <= xy[n][0] <= 16 and 6 <= xy[n][1] <= 12 for n in q)
    ]
    require(
        Counter(frozenset(xy[n] for n in q) for q in patch)
        == Counter(map(frozenset, template())),
        "Core slab differs from the local refinement template",
    )

    def edges(q):
        return [tuple(sorted(pair)) for pair in zip(q, q[1:] + q[:1])]

    wall_edges = {edge for q in walls for edge in edges(q) if tags.issuperset(edge)}
    squares = []
    joins = Counter()
    for q in patch:
        sides = edges(q)
        if not all(math.dist(xy[a], xy[b]) == 1 for a, b in sides):
            continue
        common = [side for side in sides if side in wall_edges]
        require(len(common) == 2, "Missing shared wall edges on core square")
        joint = set(common[0]).intersection(common[1])
        require(len(joint) == 1, "Shared wall edges must meet at a corner")
        joins.update(joint)
        squares.append([xy[n] for n in q])
    require(
        len(joins) == 2 and set(joins.values()) == {2},
        "Expected two core squares at each of two shared junctions",
    )
    return {
        "mass_centre_m": centre,
        "wall_edges_m": [[xy[a], xy[b]] for a, b in sorted(wall_edges)],
        "junctions_m": sorted(xy[n] for n in joins),
        "squares_m": squares,
    }


def _layout(one, layout):
    p = one / "Layouts_Study" / "Bases" / layout
    basis = read(p / "Basis.json")
    model = p / "model" / MODEL
    require(
        basis["layout"] == layout
        and basis["model"] == digest(model)
        and basis["source"]
        == digest(one / "Edge_Beams" / "Gravity" / layout / "Verified.json"),
        "Layout source changed",
    )
    for name in ("Plan.json", "Modes.npz", "Base_Transfer.json"):
        require(basis["artifacts"][name] == digest(p / name), "Changed mesh evidence")
    with np.load(p / "Modes.npz") as f:
        headers = set(map(str, f["opening_id"]))
    plan = read(p / "Plan.json")
    transfer = read(p / "Base_Transfer.json")
    payload = read(model)
    xyz = {int(k): v for k, v in payload["nodes"].items()}
    anchors = set(PROJECT_PRIMARY_32)
    stations = {int(k): v for k, v in transfer["stations"].items()}
    require(
        plan["model_sha256"] == transfer["model"] == basis["model"]
        and transfer["anchors"] == sorted(anchors)
        and payload["supports"] == {str(k): [1] * 6 for k in anchors},
        "Support identity",
    )
    require(
        len(stations) == 23
        and anchors | stations.keys() == {k for k, v in xyz.items() if v[2] == 0},
        "Base coverage",
    )
    require(
        len(headers) == 100 and len(plan["links"]) == basis["devices"],
        "Component inventory",
    )
    floors = []
    walls = []
    removed = Counter()
    for panel in payload["shells"]:
        nodes = panel["nodes"]
        require(
            len(set(nodes)) == len(nodes) == 4 and all(n in xyz for n in nodes),
            "Invalid shell tags",
        )
        if panel["category"] == "FLOOR":
            floors.append(nodes)
        elif panel["category"] == "SHEAR WALL":
            if panel["object"] in headers:
                removed[panel["object"]] += 1
            else:
                walls.append(nodes)
        else:
            raise ValueError("Unknown shell")
    require(
        removed == Counter({n: 4 for n in headers})
        and len(floors) == 14800
        and len(walls) == 4250,
        "Changed shell inventory",
    )
    wall_nodes = {n for quad in walls for n in quad}
    require(stations.keys() <= wall_nodes, "Station off wall")
    for n, v in stations.items():
        check_transfer(n, v, xyz, anchors & wall_nodes)
    slab = np.array([[xyz[n] for n in q] for q in floors])
    wall = np.array([[xyz[n] for n in q] for q in walls])
    require(
        np.allclose(slab[:, :, 2], slab[:, :1, 2])
        and np.allclose(wall[:, 0, 2], wall[:, 1, 2])
        and np.allclose(wall[:, 0, :2], wall[:, 3, :2]),
        "Panel axes",
    )
    h = hashlib.sha256()
    for array in (slab, wall):
        order = np.asarray(array, dtype="<f8").reshape(-1, 12)
        h.update(order[np.lexsort(order.T)].tobytes())
    row = {
        "layout": layout,
        "model_sha256": basis["model"],
        "nodes": len(xyz),
        "supports": len(anchors),
        "stations": len(stations),
        "devices": len(plan["links"]),
        "slabs": len(slab),
        "walls": len(wall),
        "headers": len(headers),
        "core": core_interfaces(xyz, floors, walls, payload["nodal_mass"]),
        "slab": quality(slab),
        "wall": quality(wall),
        "geometry_sha256": h.hexdigest(),
    }
    return row, slab, wall


def inspect(one: Path):
    """Read the seven current bases and independently recheck both Direct assemblies."""
    one = Path(one)
    layouts = []
    direct = []
    patch = one / "Core_Slab_Convergence.csv"
    sources = {patch.name: digest(patch)}
    for i in range(7):
        layout = f"M{i}"
        row, slab, wall = _layout(one, layout)
        layouts.append(row)
        sources[layout] = digest(
            one / "Layouts_Study" / "Bases" / layout / "Basis.json"
        )
    plan = slab[np.isclose(slab[:, 0, 2], 3.8), :, :2]
    elevation = wall[np.isclose(wall[:, :, 1], 6.0).all(axis=1)][:, :, [0, 2]]
    require(len(plan) == 592 and len(elevation) == 1000, "M6 display section")
    for axis in ("XY", "YX"):
        path = one / "M6_Edge_Kobe/Load_Path/Step_Trials/Direct" / axis
        native = audit(path)
        receipt = path / "Native_Assembly_And_Gravity.json"
        scope = read(receipt)["scope"]
        counts = native["counts"]
        require(
            native["orientation"] == axis
            and native["model_sha256"] == layouts[-1]["model_sha256"]
            and scope["header_attachment"] == "SHARED_NODES"
            and scope["wall_panels"] == layouts[-1]["walls"]
            and scope["slab_panels"] == layouts[-1]["slabs"]
            and counts["lintels"] == layouts[-1]["headers"],
            "M6 topology mismatch",
        )
        direct.append(
            {
                "axis": axis,
                "slabs": scope["slab_panels"],
                "walls": scope["wall_panels"],
                "headers": scope["shear_hinges"],
                "attachment": scope["header_attachment"],
                "model_sha256": native["model_sha256"],
                "counts": counts,
            }
        )
        sources[axis] = digest(receipt)
    return {
        "layouts": layouts,
        "direct": direct,
        "convergence": convergence(patch),
        "plan": plan.tolist(),
        "elevation": elevation.tolist(),
        "notes": [
            "Coordinates are in metres. The M6 plan cuts storey 1 at z = 3.8 m. The elevation at y = 6 m omits replacement beams.",
            "The 100 coupling beams replace 400 source wall cells. Geometry excludes those cells.",
            "Patch errors use the 0.125 m mesh for the same shell and rotation restraint. Tower drift, base shear and header-force convergence remain unverified.",
        ],
        "sources": sources,
    }
