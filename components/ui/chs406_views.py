"""Publish both Studio views and the Revit exchange using the pinned CHS406 M45 trial.

[REF docs/validation/CHS406_VIEWS.md]
"""

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.model.common_sections import DAMPER
from components.model.damper_hosts import review_path
from components.model.elastic_wall_edges import plan_for_model
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nbc105 import chs406, chs457
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file
from components.ui import chs457_export as export
from components.ui import chs457_material_ifc as check_ifc
from components.ui import opensees_studio_project as studio
from components.ui import r90_revit as rev
from components.ui import studio_member_groups as groups
from components.ui.opensees_studio_case import load_case
from components.validation import report_folder

STUDY = "CHS406_NET45"
VIEWS = Path(report_folder.NAME) / report_folder.TOGETHER / "Views"
SECTION = "406.4*19.05 CHS"
NOTE = (
    "VIEW ONLY · CHS406_NET45 · M45 · 600 mm wall with a centred 28 mm plate. "
    "See ../../index.html for analysis progress. Use the net concrete solver for results. "
    "Here the coupling halves share a midpoint and the shell represents the physical envelope. "
    "No analysis cases or transferred results. FVD axes show the reference devices only."
)


def _verify_geometry(project, evidence, folder, name):
    """Match every visible structural element and node to the exported linear mesh."""
    nodes = rows(folder / f"{name}_Nodes.csv")
    xyz = {int(n["node"]): tuple(float(n[f"{k}_m"]) for k in "xyz") for n in nodes}
    supports = {int(n["node"]) for n in nodes if n["role"] == "support"}
    require(
        supports == set(PROJECT_PRIMARY_32) == set(evidence["physical_support_tags"]),
        "foundation identity",
    )
    visible = {n["tag"] for n in project["nodes"]}
    require(
        len(xyz) == len(nodes) and len(visible) == len(project["nodes"]),
        "duplicate nodes",
    )
    for n in project["nodes"]:
        require(
            math.dist(xyz[n["tag"]], [n[k] / 1000 for k in "xyz"]) < 1e-8, "moved node"
        )
        require(all(n["support"]) == (n["tag"] in supports), "changed support")

    data = rows(folder / f"{name}_Elements.csv")
    by_tag = {int(r["element"]): r for r in data}
    require(len(data) == len(by_tag), "duplicate source tags")
    # A linear zero-length joint has two coincident ends. Studio uses one midpoint
    # for both halves. A coordinate-only match could accidentally join other nodes.
    join = {
        int(r["node_2"]): int(r["node_1"])
        for r in data
        if r["family"] == "elastic joint"
    }
    require(
        len(join) == 100
        and xyz.keys() - visible == join.keys()
        and all(xyz[i] == xyz[j] for i, j in join.items()),
        "unmatched coupling joint",
    )
    omitted = {"wall-slab", "wall-corner", "jamb tie", "elastic joint"}
    tags = {int(r["element"]) for r in data if r["family"] not in omitted}
    for el in project["elements"]:
        if el["group"] == "FVD":
            require(el["tag"] not in by_tag, "duplicate device")
            continue
        r = by_tag[el["tag"]]
        fam = "transfer arm" if el["group"] == "COUPLING BEAM LINK" else el["group"]
        raw = [int(r[f"node_{n}"]) for n in range(1, 6) if r[f"node_{n}"]]
        require(
            r["family"] == fam and [join.get(i, i) for i in raw] == el["nodes"],
            "changed connectivity",
        )
        tags.remove(el["tag"])
    require(not tags, "missing structural elements")


def _tube(spec):
    return "{:g}*{:g} CHS".format(*spec["section_mm"])


def _verify_sizes(project, evidence, spec):
    nb, nf = export.COUNTS[spec["layout"]]
    sizes = dict(groups.SIZED, BRACE=groups.brace_group(_tube(spec)))
    counts = {
        sizes[k]: v
        for k, v in dict(
            BEAM=3300,
            COLUMN=300,
            LARGE_COLUMN=150,
            BRACE=nb,
            FVD=nf,
            FLOOR=7000,
            **{"SHEAR WALL": 3400, "COUPLING BEAM": 200},
        ).items()
    }
    counts[groups.PLATES] = 3400
    require(counts == evidence["member_group_counts"], "wrong member groups")
    primary = project["structure_groups"]
    require(len(primary[groups.LINKS]) == 600, "coupling links")
    selected = [tag for key in (*counts, groups.LINKS) for tag in primary.get(key, ())]
    elements = {e["tag"]: e for e in project["elements"]}
    require(
        len(selected) == len(set(selected)) and set(selected) == elements.keys(),
        "size groups overlap",
    )
    sections = {s["tag"]: s for s in project["sections"]}
    wall_panels = set()
    for key, t in ((sizes["SHEAR WALL"], 600), (groups.PLATES, 28)):
        panels = [elements[i] for i in primary[key]]
        pairs = {tuple(e["nodes"]) for e in panels}
        require(
            len(pairs) == 3400
            and all(
                e["kind"] == "shell"
                and e["thickness"] == t
                and sections[e["sec"]]["t"] == t
                for e in panels
            ),
            "wrong wall or plate section",
        )
        if wall_panels:
            require(wall_panels == pairs, "misaligned plates")
        wall_panels = pairs
    require(
        all(elements[i]["kind"] == "beam" for i in primary[sizes["COUPLING BEAM"]]),
        "shell headers",
    )
    require(
        set(primary.get(sizes["BRACE"], ())) == spec["changes"].keys(),
        "steel leg identity",
    )
    for i, row in spec["changes"].items():
        e = elements[i]
        s = sections[e["sec"]]
        require(
            e["nodes"] == row["nodes"]
            and e["kind"] == "truss"
            and e["mat"] == 3
            and s["name"] == _tube(spec)
            and math.isclose(s["A"], row["area"] * 1e6)
            and math.isclose(s["Iy"], row["iy"] * 1e12)
            and math.isclose(s["Iz"], row["iz"] * 1e12),
            "different CHS assignment",
        )


def _check_devices(case, evidence, count, reference):
    legs = evidence["fvd_reference_materials"]
    require(
        len(legs) == count
        and not evidence["fvd_override_problems"]
        and not evidence.get("fvd_placement_problem"),
        "wrong FVD assignment",
    )
    if not count:
        return None
    path = review_path(case.root, case.model_sha256)
    review = json.loads(path.read_bytes())
    original = json.loads(reference.read_bytes())
    require(
        review["proposed"] == original["proposed"],
        "FVD locations changed from the pinned layout",
    )
    require(
        review["identity"]["model_sha256"] == case.model_sha256
        and review["identity"]["config_sha256"] == case.config_sha256,
        "stale FVD source",
    )
    for leg, pin in zip(legs, review["proposed"], strict=True):
        require(
            leg["applied_to_studio_assembly"]
            and leg["source_frame"] == pin["source_frame"]
            and leg["nodes"] == [pin["node_i"], pin["node_j"]]
            and {
                "K": leg["K_kN_m"],
                "Cd": leg["Cd_kN_s_m_alpha"],
                "alpha": leg["alpha"],
            }
            == pin["parameters"]
            == DAMPER,
            "FVD work points or properties",
        )
    return sha256_file(path)


def _studio(case, spec, mesh, folder):
    name = spec["layout"]
    study_id = chs406.NET20 if case.root.parent.name == chs406.SOURCE20 else STUDY
    note = NOTE.replace(STUDY, study_id)
    cfg = json.loads(case.config_path.read_bytes())
    core = cfg["core_trial"]
    require(
        spec["comparison_sha256"] == case.model_sha256
        and cfg["outrigger_layout"]["variant"] == name
        and core["steel_round_mm"] == spec["section_mm"] == chs406.section(study_id)
        and core["wall_plate_mm"] == 28
        and spec["wall_trial"]["material"] == "M45_P28_net",
        "stale layout or section",
    )
    peer = studio.peer_single_source()
    brb = studio.guerrero2025_brb_steel02()["steel02"]
    project, evidence = studio._review_model(case, peer, brb)
    studio._apply_fvd_preview(project, [], evidence, case)
    studio._apply_sized_dampers(project, [], evidence, case)
    studio._apply_fvd_locations(project, evidence, case)
    reference = review_path(mesh.parents[1] / name, spec["model"])
    device_hash = _check_devices(case, evidence, export.COUNTS[name][1], reference)
    wall_plan = plan_for_model(
        cfg["elastic_wall_edge_plan"], case.payload, cfg["outrigger_layout"]
    )
    groups.replay_wall_splits(project, evidence, wall_plan)
    groups.assign(project, evidence, set(core["beam_shell_objects"]), _tube(spec))
    _verify_sizes(project, evidence, spec)
    _verify_geometry(project, evidence, mesh, name)
    # Use M45 base elastic properties from this exact input, avoiding the default
    # peer-review material previews. Studio uses kN/mm² in Tcl, kPa in Python.
    values = {
        r["properties"]["E"]
        for family in ("frames", "shells")
        for r in case.payload[family]
        if r["category"] != "BRACE"
    }
    require(
        len(values) == 1
        and math.isclose(next(iter(values)), 5e6 * math.sqrt(45), rel_tol=1e-6),
        "M45 modulus",
    )
    E = values.pop()
    project["title"] = f"{name} · {study_id} · VIEW ONLY"
    project["settings"]["thesis_chs406"] = note
    for m in project["materials"]:
        if m["tag"] in (1, 2):
            m.update(
                E=E / 1e6,
                name="M45 · "
                + ("frame and coupling" if m["tag"] == 1 else "wall envelope and slab"),
            )
        elif m["tag"] == 3:
            m["name"] = "CHS 406.4 × {:g} mm · no ribs".format(spec["section_mm"][1])
    for s in project["sections"]:
        if s["name"] == "400*400*20 SHS":
            s["name"] = "FVD host reference only"
    portable = studio._portable_project(project, evidence, peer, brb)
    portable["meta"]["description"] = note
    for data, key, suffix in ((project, "tag", "ospj"), (portable, "id", "osmodel")):
        data["materials"] = [
            m for m in data["materials"] if m[key] not in (4, 5, 6, 964000)
        ]
        target = folder / f"{name}.{suffix}"
        atomic_json(target, data)
        require(json.loads(target.read_bytes()) == data, "Studio readback failed")
    return {
        "nodes": len(project["nodes"]),
        "elements": len(project["elements"]),
        "groups": evidence["member_group_counts"],
        "devices_sha256": device_hash,
        "E_M45_kPa": E,
    }


def _view_data(parts):
    """Return physical centre lines and panel corners for the local, offline 3D display."""
    records = []
    for part in parts:
        b = part.bodies[0]
        kind = part.kind
        x, y, z = b.centre
        a, c, d = (k / 2 for k in b.size)
        if kind == "SLAB":
            pts = [
                (x + i * a, y + j * c, z)
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
        elif kind in ("WALL", "PLATE", "COUPLING"):
            # The wall envelope is centred about both concrete leaves.
            if kind == "WALL":
                x, y, z = (
                    (u + v) / 2
                    for u, v in zip(b.centre, part.bodies[1].centre, strict=True)
                )
            along = (a, 0) if a > c else (0, c)
            pts = [
                (x + i * along[0], y + i * along[1], z + j * d)
                for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
        elif kind == "BEAM":
            pts = [(x + i * a, y, z) if a > c else (x, y + i * c, z) for i in (-1, 1)]
        else:
            if kind == "COLUMN":
                kind += str(round(2000 * a))
            pts = [
                [u + i * d * v for u, v in zip(b.centre, b.along, strict=True)]
                for i in (-1, 1)
            ]
        records.append(
            [kind, part.level, *[round(float(t), 6) for point in pts for t in point]]
        )
    return records


def _ifc(case, name, folder, study_id=STUDY):
    nb, nf = export.COUNTS[name]
    parts = list(rev.members(case, layout={"legs": nf}, plate=0.028))
    counts = Counter(p.kind for p in parts)
    require(
        counts == Counter(**rev.FIXED_COUNTS, BRACE=nb, FVD=nf),
        "wrong count of physical members",
    )
    model = rev.Ifc(f"{study_id}_{name}")
    members = []
    references = defaultdict(list)
    for p in parts:
        gid = model.add(p)
        mat = {
            "PLATE": "Steel P28",
            "BRACE": f"CHS 406.4 x {chs406.section(study_id)[1]:g}",
            "FVD": "Axis only",
        }.get(p.kind, "M45")
        if p.kind != "FVD":
            references[mat].append(model.contents[p.level][-1])
        members.append(
            {
                "member": p.key,
                "family": p.kind,
                "storey": p.level,
                "section": p.section,
                "model_objects": p.source,
                "material": mat,
                "global_id": gid,
            }
        )
    by_tag = {m["member"]: m for m in members}
    for r in members:
        if r["family"] == "WALL":
            check_ifc._pair(r, by_tag)
    for mat, targets in sorted(references.items()):
        material = model.entity("IFCMATERIAL", rev.quoted(mat))
        batch = ",\n".join(
            ",".join(targets[i : i + 40]) for i in range(0, len(targets), 40)
        )
        model.rooted(
            "IFCRELASSOCIATESMATERIAL",
            "material/" + mat,
            mat,
            "(" + batch + ")",
            material,
        )
    target = folder / f"{name}.ifc"
    text = model.finish().replace(f"R90_{model.layout}_P25.ifc", target.name)
    text = text.replace("'R90'", "'CHS406'").replace(
        "'OpenSees R90 geometry'", "'OpenSees CHS406 geometry'"
    )
    text = text.replace(f"'R90 {model.layout}'", f"'{model.layout}'")
    require(
        text.count("IFCCIRCLEHOLLOWPROFILEDEF(")
        == nb
        == text.count(",0.2032,0.01905);")
        and "SHS350" not in text,
        "incorrect IFC tube",
    )
    target.write_text(text, encoding="ascii")
    ids = check_ifc._members(target.read_text(encoding="ascii"), members)
    for m in members:
        if m["family"] != "FVD":
            require(
                ids[m["member"]] in references[m["material"]], "incorrect IFC material"
            )
    rev.table(folder / f"{name}_members.csv", members)
    rev.table(
        folder / f"{name}_supports.csv",
        [
            dict(
                zip(
                    ("support", "x_m", "y_m", "z_m"),
                    (i, *case.payload["nodes"][str(i)]),
                    strict=True,
                )
            )
            for i in PROJECT_PRIMARY_32
        ],
    )
    clashes = list(rev.conflicts(parts))
    if clashes:
        rev.table(folder / f"{name}_contacts.csv", clashes)
    return {
        "counts": dict(counts, BRACE=nb, FVD=nf),
        "plate_junctions": sum(r["scope"] == "PLATE_JUNCTION" for r in clashes),
        "opening_envelopes": sum(r["scope"] == "OPENING_ENVELOPE" for r in clashes),
    }, _view_data(parts)


def _trial(spec, path):
    if not path.is_file():
        return None
    actual = json.loads(path.read_bytes())
    # JSON stores node and frame tag keys as strings.
    for key, value in json.loads(json.dumps(spec)).items():
        require(actual[key] == value, "different solver trial data for " + key)
    return sha256_file(path)


def _net_uses(study, layout, parts):
    """Map only checked quantities. No borrowed slab colours or inferred connection results."""
    import re
    from components.nbc105.p28_linear import rows
    from components.ui.progress_board import STOREY_M

    def records(key):
        for r in rows(study / (key + ".csv")):
            if r["layout"] == layout and r.get("action") != "IS_INITIAL":
                yield r

    uses = {}
    def add(k, ratio, text):
        u = float(ratio)
        require(math.isfinite(u) and u >= 0, "invalid ratio")
        if k not in uses or u > uses[k][0]:
            uses[k] = [u, "NET20 / " + text]

    for r in records("BeamBars/ByLayout"):
        add("F" + r["beam"], r["use"], f"Flexure {r['mark']} {r['case']}")
    for r in records("ColumnBars/Checks"):
        add("F" + r["column"], r["use"], f"PM and shear {r['mark']} {r['action']}")
    for r in records("Forces/Braces"):
        for a in ("gravity", "ULS_gravity", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS"):
            add("F" + r["brace"], r[a + "_full"], f"Pin to pin {a}")
    for r in records("FVD/Devices"):
        u = max(float(r["design_force_kN"]) / 3000, float(r["design_stroke_mm"]) / 125)
        add("F" + r["source_frame"], u, "Reduced force and stroke / 3000 kN, 125 mm")
    for r in records("Modes/WallChecks"):
        axis, line, low, start = re.match(
            r"([XY])([\d.]+)_Z([\d.]+)-[\d.]+_[XY]([\d.]+)-", r["pier"]
        ).groups()
        k = f"{int(float(low)/STOREY_M + 1e-6)+1:02d}-{axis}{float(line):g}-{float(start):g}"
        add("W" + k, r["gross_index"], f"Total shear on gross wall {r['action']}")
        add("P" + k, r["plate_interaction"], f"Plate stress only {r['action']}, connectors open")
    cb = {}
    for r in records("Anchors/Checks"):
        line, low, start = map(float, re.match(
            r"X([\d.]+)_Z([\d.]+)_gap([\d.]+)-", r["member"]
        ).groups())
        cb[line, int(low/STOREY_M + 1e-6)+1, start] = r
    for part in parts:
        if part.kind == "COUPLING":
            (x, y, _), (w, *_) = part.bodies[0].centre, part.bodies[0].size
            r = cb[round(float(y), 3), part.level, round(float(x-w/2), 3)]
            u = max(float(r[a]) for a in
                    ("gravity", "ULS_gravity", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS"))
            add(part.key, u, f"Diagonal area {r['mark']}, anchorage open")
    require(set(uses) == {p.key for p in parts if p.kind != "SLAB"},
            f"{layout} incomplete net colour assignments")
    return uses


def _coloured(study, case, folder):
    from components.ui import progress_board as board
    from components.ui.revit406 import _checked
    n = case.root.name
    parts = list(rev.members(case, layout={"legs": export.COUNTS[n][1]}, plate=0.028))
    target = folder / "Revit20"
    target.mkdir(exist_ok=True)
    files = board.write_revit(target, n, parts, _net_uses(study, n, parts))
    for path in files:
        _checked(path, n, path.stem.split("_")[-1])
    return [p.relative_to(folder).as_posix() for p in files]


def build(study):
    """Export all seven matched layouts without invoking a solver. [REF docs/validation/CHS406_VIEWS.md]"""
    study = Path(study).resolve()
    require(study.name in (STUDY, chs406.NET20), "expected isolated CHS406_NET45 output or NET20_406")
    root = study.parent / export.ROOT
    mesh = root / "OpenSees_Python" / chs457.EXPORT
    folder = study / VIEWS
    folder.mkdir(parents=True, exist_ok=True)
    records = {}
    display = {}
    for name in NAMES:
        case = load_case(study.parent / chs406.profile(study)[1] / name)
        spec = chs406.plan(root, name, study=study)
        trial = _trial(spec, study / "Run" / name / "Trial.json")
        project = _studio(case, spec, mesh, folder)
        coordination, display[name] = _ifc(case, name, folder, study.name)
        outputs = [f"{name}.{ext}" for ext in ("osmodel", "ospj", "ifc")]
        outputs.extend([f"{name}_members.csv", f"{name}_supports.csv"])
        if coordination["plate_junctions"] or coordination["opening_envelopes"]:
            outputs.append(f"{name}_contacts.csv")
        if study.name == chs406.NET20:
            outputs.extend(_coloured(study, case, folder))
        records[name] = {
            "source_sha256": case.model_sha256,
            "config_sha256": case.config_sha256,
            "mesh_sha256": {
                kind: sha256_file(mesh / f"{name}_{kind}.csv")
                for kind in ("Nodes", "Elements")
            },
            "base_script_sha256": spec["base_script"],
            "trial_sha256": trial,
            "net_card": spec["wall_trial"],
            "studio": project,
            "ifc": coordination,
            "files": {key: sha256_file(folder / key) for key in outputs},
        }
        print(
            name,
            project["elements"],
            "Studio elements,",
            sum(coordination["counts"].values()),
            "IFC members",
            flush=True,
        )
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    if study.name == chs406.NET20:
        template = template.replace("406.4 × 19.05", "406.4 × 20")
    index = folder / "index.html"
    data = json.dumps(
        {"scene": display, "layouts": records}, separators=(",", ":"), allow_nan=False
    )
    index.write_text(template.replace("/*MODEL_DATA*/", data), encoding="utf-8")
    atomic_json(
        folder / "Views.json",
        {
            "study": study.name,
            "note": NOTE.replace(STUDY, study.name),
            "layouts": records,
            "index_sha256": sha256_file(index),
        },
    )
    return index


if __name__ == "__main__":
    import sys

    print(build(sys.argv[1]))
