"""CHS static wall, plate and interface records. No solver calls.
[REF docs/validation/CHS457.md]
[REF docs/source/components/nbc105/chs457_walls.py.md]
"""

import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

from components.nbc105 import chs457
from components.nbc105.p28_joint_audit import panel_indices
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file
from components.nbc105.p28_r84_review import export
from components.nbc105.wall_section_actions import WALL_COMPONENTS, WallSections


class _Mesh:
    """Native export accessor for the existing wall-cut constructor."""

    def __init__(self, folder, name):
        self.coords = {
            int(x["node"]): tuple(float(x[k]) for k in ("x_m", "y_m", "z_m"))
            for x in rows(folder / f"{name}_Nodes.csv")
        }
        self.supports = {
            int(x["node"])
            for x in rows(folder / f"{name}_Nodes.csv")
            if x["role"] == "support"
        }
        require(len(self.supports) == 32, "physical supports")
        self.elements = {}
        self.tags = {}
        self.mapping = defaultdict(list)
        self.layers = defaultdict(dict)
        self.end_nodes = {}
        for row in rows(folder / f"{name}_Elements.csv"):
            t = int(row["element"])
            kind = row["family"]
            source = row["source"]
            nds = tuple(
                int(row[k])
                for k in ("node_1", "node_2", "node_3", "node_4", "node_5")
                if row[k]
            )
            require(
                t not in self.elements and all(n in self.coords for n in nds),
                "duplicate tag or missing node",
            )
            self.elements[t] = nds
            self.tags[t] = row["opensees_type"]
            if kind in ("SHEAR WALL", "COUPLING BEAM"):
                self.mapping["AREA:" + source].append(t)
            if kind in ("SHEAR WALL", "WALL STEEL PLATE"):
                pair = self.layers[source, nds]
                require(kind not in pair and len(nds) == 4, "duplicate wall layer")
                pair[kind] = t
            if kind in ("wall-corner", "wall-slab", "jamb tie", "transfer arm"):
                self.end_nodes[t] = (kind, source, nds)
        require(
            len(self.layers) == 3400 and all(len(q) == 2 for q in self.layers.values()),
            "unpaired layers",
        )
        self.plates = {
            v["SHEAR WALL"]: v["WALL STEEL PLATE"] for v in self.layers.values()
        }

    def eleNodes(self, tag):
        return self.elements[tag]

    def eleType(self, tag):
        return self.tags[tag]

    def getEleTags(self):
        return self.elements.keys()

    def nodeCoord(self, n):
        return self.coords[n]


def sections(root, name):
    """Build native R84 cuts, retaining the explicit coupling beam face pairs.
    [REF docs/validation/CHS457.md]
    """
    folder = Path(root) / "OpenSees_Python" / chs457.EXPORT
    require(
        name in NAMES and sha256_file(folder / f"{name}.py") == chs457.SOURCE[name],
        "wrong native script",
    )
    data = Path(root) / name / "OpenSees_Complete_Model_Data_V118.json"
    digest = sha256_file(data)
    domain = next(x for x in rows(folder / "Domains.csv") if x["layout"] == name)
    require(
        domain["model"] == digest and domain["script_sha256"] == chs457.SOURCE[name],
        "domain identity",
    )
    mesh = _Mesh(folder, name)
    obj = WallSections(mesh, json.loads(data.read_bytes()), digest, mesh.mapping)
    require(
        len(obj.line_faces) == 100
        and len(obj.tags) == len(mesh.plates)
        and len(obj.links) == 100,
        "section coverage",
    )
    obj.native_mesh = mesh
    return obj


def _cases():
    names = ["gravity", "ULS_gravity", "uls_preload", "sls_preload"]
    for axis in "XY":
        for sign in ("POS", "NEG"):
            for ecc in ("Eminus", "Eplus"):
                names.append(f"IS_INITIAL_{axis}_{sign}_{ecc}")
                for kind in ("ULS_E", "ULS_STABILITY", "SLS_E"):
                    names.append(f"ESM_{kind}_{axis}_{sign}_PARALLEL_{axis}{ecc}")
    return names


def _offsets(tags, sizes, elements):
    require(
        tags.ndim == sizes.ndim == 1
        and len(tags) == len(sizes) == len(elements)
        and set(tags) == set(elements)
        and all(
            size == 6 * len(elements[t]) for t, size in zip(tags, sizes, strict=True)
        ),
        "tag or force width",
    )
    return dict(zip(tags, np.cumsum(sizes) - sizes, strict=True))


def _node_sums(steel, reverse, count):
    # Signed vector delivered to the plate by all other components at a shared node.
    result = np.zeros((count, 6))
    np.add.at(result, reverse, steel.reshape(-1, 6))
    return result


def _balance(force, points):
    error = abs(force[:, :, :3].sum(axis=1)).max()
    moment = abs(
        (force[:, :, 3:] + np.cross(points - points[:, :1], force[:, :, :3])).sum(
            axis=1
        )
    ).max()
    require(error < 1e-5 and moment < 1e-5, "connector force or moment imbalance")
    return float(error), float(moment)


def _strips(root, name, obj, offset):
    # Independent bottom-edge projection from native coordinates (shell and plate only).
    panels = []
    indices = []
    for i, c in enumerate(obj.cuts):
        z = round(c["z_low_m"] * 1000)
        if c["kind"] != "PIER" or z % 3800:
            continue
        indices.append(i)
        panels.append(
            {
                "axis": "XY"[c["axis"]],
                "u_start_mm": round(min(c["ends_m"]) * 1000),
                "wall_axis_mm": round(c["plane_m"] * 1000),
                "width_mm": round(c["length_m"] * 1000),
                "z_start_mm": z,
            }
        )
    require(
        len({obj.cuts[i]["member"] for i in indices}) == len(indices) == 225,
        "pier bottom edges",
    )
    terms = panel_indices(
        root / "OpenSees_Python" / chs457.EXPORT / "Run", name, panels
    )
    at = np.array([offset[t] + component for group in terms for t, component in group])
    starts = np.cumsum([0] + [len(g) for g in terms[:-1]])
    return indices, at, starts


def _maps(root, name, obj, offset):
    mesh = obj.native_mesh
    pier = [c for c in obj.cuts if c["kind"] == "PIER"]
    require(len(pier) == 375 and obj.cuts[:375] == pier, "pier rows")
    plates = [mesh.plates[t] for t in obj.tags]
    node, reverse = np.unique(
        [n for t in plates for n in mesh.elements[t]], return_inverse=True
    )

    def cols(tags, width):
        return np.array([offset[t] for t in tags])[:, None] + np.arange(width)

    layers = [cols(tags, 24) for tags in (obj.tags, plates)]
    width = 24 * len(obj.tags)
    matrices = (obj.map[: 12 * 375, :width], obj.map[: 12 * 375, width:])
    links = cols(obj.links, 30)
    families = {}
    for family in sorted({row[0] for row in mesh.end_nodes.values()}):
        tags = sorted(t for t, data in mesh.end_nodes.items() if data[0] == family)
        xyz = np.array([[mesh.coords[n] for n in mesh.elements[t]] for t in tags])
        families[family] = (tags, xyz, cols(tags, 6 * xyz.shape[1]))
    require(len(mesh.end_nodes) == 2000, "interface coverage")
    return (
        pier,
        node,
        reverse,
        layers,
        matrices,
        links,
        families,
        _strips(root, name, obj, offset),
    )


_GLOBAL = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")


def _interface_rows(key, mesh, nodes, forces, kind, tags):
    for metric, j in (("force", 0), ("moment", 3)):
        sizes = np.linalg.norm(forces[:, j : j + 3], axis=1)
        i = int(sizes.argmax())
        yield {
            **key,
            "family": kind,
            "metric": metric,
            "norm": sizes[i],
            "element": tags[i] if tags is not None else "",
            "node": nodes[i],
            "z_m": mesh.coords[nodes[i]][2],
            **dict(zip(_GLOBAL, forces[i], strict=True)),
        }


def _pier_rows(key, piers, cut):
    combined = cut.sum(axis=0)
    for label, signals in (
        ("plate_shear", cut[1, :, :, 1]),
        ("section_shear", combined[:, :, 1]),
        ("plate_axial", cut[1, :, :, 0]),
        ("section_bending", combined[:, :, 4]),
    ):
        i, j = np.unravel_index(abs(signals).argmax(), signals.shape)
        c = piers[i]
        yield {
            **key,
            "metric": label,
            "pier": c["member"],
            "face": ("bottom", "top")[j],
            "row": i,
            "elevation_m": c["z_high_m" if j else "z_low_m"],
            "length_m": c["length_m"],
            **{
                prefix + "_" + k: v
                for prefix, x in zip(
                    ("RC", "plate", "corner", "total"), (*cut, combined), strict=True
                )
                for k, v in zip(WALL_COMPONENTS, x[i, j], strict=True)
            },
        }


def _recover(root, run, name, obj, manifest):
    mesh = obj.native_mesh
    cuts = []
    maps = None
    results = defaultdict(list)
    for case in _cases():
        key = {"layout": name, "case": case}
        path = run / (case + "_domain.npz")
        require(sha256_file(path) == manifest[path.name], "modified static capture")
        with np.load(path, allow_pickle=False) as archive:
            tags, sizes, force = (
                archive[k] for k in ("tags", "sizes", "global_end_forces")
            )
        if maps is None:
            base_tags, base_sizes = tags, sizes
            maps = _maps(root, name, obj, _offsets(tags, sizes, mesh.elements))
        require(
            np.array_equal(tags, base_tags)
            and np.array_equal(sizes, base_sizes)
            and force.shape == (int(sizes.sum()),)
            and np.isfinite(force).all(),
            "invalid recorder",
        )
        piers, nodes, rev, layers, (mat, linkmat), links, families, (idx, at, beg) = (
            maps
        )
        rc, steel = (force[v] for v in layers)
        # Shared corner elements are a third contribution, never counted twice.
        cut = np.array(
            [mat @ rc.ravel(), mat @ steel.ravel(), linkmat @ force[links].ravel()]
        ).reshape(3, 375, 2, 6)
        comparison = np.add.reduceat(force[at], beg).reshape(225, 2)
        delta = abs(cut[:2, idx, 0, 1].T - comparison).max()
        require(delta < 1e-7, "independent cut mismatch")
        cuts.append(cut)
        results["Piers"].extend(_pier_rows(key, piers, cut))
        nodal = _node_sums(steel, rev, len(nodes))
        results["Interfaces"].extend(
            _interface_rows(key, mesh, nodes, nodal, "shared plate node", None)
        )
        errors = []
        for family, (ids, points, take) in families.items():
            f = force[take].reshape(len(ids), -1, 6)
            errors.append(_balance(f, points))
            # The retained force and moment are from the same endpoint and case.
            n = [node for tag in ids for node in mesh.elements[tag]]
            results["Interfaces"].extend(
                _interface_rows(
                    key, mesh, n, f.reshape(-1, 6), family, np.repeat(ids, f.shape[1])
                )
            )
        support = run / (case + "_supports.csv")
        reactions = {}
        if not case.endswith("preload"):
            require(sha256_file(support) == manifest[support.name], "changed supports")
            raw = np.loadtxt(support, delimiter=",")
            reactions = {int(v[0]): v[1:] for v in raw}
            require(
                raw.shape == (32, 7)
                and np.isfinite(raw).all()
                and set(reactions) == mesh.supports,
                "missing reactions",
            )
        base = {
            n: v
            for n, v in zip(nodes, nodal, strict=True)
            if abs(mesh.coords[n][2]) < 1e-6
        }
        for n in sorted(mesh.supports):
            results["Supports"].append(
                {
                    **key,
                    "node": n,
                    "plate_present": n in base,
                    **{
                        prefix + "_" + k: v
                        for prefix, table in (("reaction", reactions), ("plate", base))
                        for k, v in zip(_GLOBAL, table.get(n, [""] * 6), strict=True)
                    },
                }
            )
        results["Summary"].append(
            {
                **key,
                "receipt": manifest[path.name],
                "bottom_check_error_kN": delta,
                "max_joint_force_residual_kN": max(y[0] for y in errors),
                "max_joint_moment_residual_kNm": max(y[1] for y in errors),
                "peak_abs_plate_shear_kN": abs(cut[1, :, :, 1]).max(),
                "peak_abs_total_shear_kN": abs(cut.sum(axis=0)[:, :, 1]).max(),
                "support_reactions": len(reactions),
                "support_plate_nodes": len(mesh.supports.intersection(base)),
            }
        )
    return results, cuts, piers


def _identity(folder, name, *, net45=False):
    from components.nbc105 import chs406
    read = lambda file: json.loads((folder / file).read_bytes())
    hashes = read("Verified.json")
    for filename in ("Trial.json", "complete.json"):
        require(sha256_file(folder / filename) == hashes[filename], "changed receipt")
    trial = read("Trial.json")
    done = read("complete.json")
    # The solver sorts integer node/tag keys numerically before writing JSON.
    # Lexical sorting of mixed four- and five-digit tags gives a different hash.
    for key in ("changes", "delta"):
        trial[key] = {int(tag): value for tag, value in trial.get(key, {}).items()}
    code = sha256(json.dumps(trial, sort_keys=True).encode()).hexdigest()
    require(
        trial["layout"] == done["layout"] == name
        and trial["base_script"] == chs457.SOURCE[name]
        and trial["section_mm"] == (chs406.section(folder.parent.parent) if net45 else [457.2, 19.05])
        and trial["model"] == trial["reference_model"]
        and trial["steel"] == len(trial["changes"]) == chs457.LEGS[name]
        and all(x["kind"] == "BRACE" for x in trial["changes"].values())
        and done["stage"] == "all"
        and done["model_sha256"] == code,
        "CHS identity",
    )
    require(
        {k for k in hashes if k.endswith("_domain.npz")}
        == {x + "_domain.npz" for x in _cases()},
        "static schedule",
    )
    if net45:
        from components.nbc105.chs457_net import check_grade
        check_grade(trial, 45, net45=True, study=folder.parent.parent)
    return hashes, code


def build(root, study, out, *, net45=False):
    """Rebuild completed static cuts. Keep incomplete runs visible and separate.
    [REF docs/validation/CHS457.md]
    """
    root, study, out = map(Path, (root, study, out))
    require(
        not out.resolve().is_relative_to(root.resolve())
        and not out.resolve().is_relative_to((study / "Run").resolve()),
        "separate output required",
    )
    out.mkdir(parents=True, exist_ok=True)
    index = []
    tables = defaultdict(list)
    for name in NAMES:
        run = study / "Run" / name
        entry = {
            "layout": name,
            "status": "PENDING",
            "signed_cases": 0,
            "MRSM": "See separate Modes replay",
            "model": "",
            "archive_sha256": "",
        }
        index.append(entry)
        if not (run / "Verified.json").is_file():
            continue
        hashes, model = _identity(run, name, net45=net45)
        results, cuts, piers = _recover(root, run, name, sections(root, name), hashes)
        dest = out / name / "Signed.npz"
        dest.parent.mkdir(exist_ok=True)
        with dest.with_suffix(".tmp").open("wb") as f:
            np.savez_compressed(
                f,
                cases=_cases(),
                layers=["RC", "plate", "corner"],
                faces=["bottom", "top"],
                components=WALL_COMPONENTS,
                members=[p["member"] for p in piers],
                z_m=[[p["z_low_m"], p["z_high_m"]] for p in piers],
                actions=cuts,
            )
        dest.with_suffix(".tmp").replace(dest)
        for key, group in results.items():
            tables[key].extend(group)
        entry.update(
            status="SIGNED STATIC",
            signed_cases=len(cuts),
            model=model,
            archive_sha256=sha256_file(dest),
        )
    for key in ("Summary", "Piers", "Interfaces", "Supports"):
        export(out, key, tables[key], ("layout", "case"))
    export(out, "Index", index, ("layout", "status"))
    return index
