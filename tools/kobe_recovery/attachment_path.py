"""Trace M6 inverted V joints in one verified gravity snapshot. [REF attachment_path.py.md]"""

import csv
import math
from collections import Counter, defaultdict, deque
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from .m6_wall_audit import digest, read, require
from .nodal_phases import LIMITS
from .nodal_review import STYLE, link, table, unchanged

TARGETS = ("COLUMN", "PIER", "BRACE")
DOFS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")


def joints(legs):
    """Return unique node IDs, retaining every leg that ends there."""
    apex, feet = defaultdict(list), defaultdict(list)
    for leg in legs:
        n, m = leg["nodes"]
        apex[m].append(leg["tag"])
        feet[n].append(leg["tag"])
    require(
        not apex.keys() & feet.keys()
        and len({r["tag"] for r in legs}) == len(legs)
        and all(len(tags) == 2 for tags in apex.values()),
        "Unpaired or duplicate legs",
    )
    return dict(apex), dict(feet)


def route(graph, start, targets):
    """One shortest route by count of physical beam elements, excluding all ties."""
    queue = deque([(start, ())])
    seen = {start}
    while queue:
        node, path = queue.popleft()
        if node in targets:
            return node, path
        for other, tag in sorted(graph.get(node, ())):
            if other not in seen:
                queue.append((other, (*path, tag)))
                seen.add(other)
    return None, ()


def balance(node, ends):
    """Subtract the constraint reaction only on tied coordinates. [REF nodal_phases.py]"""
    require(
        node["tied"] == [1, 2, 6]
        and not node.get("fixed")
        and ends
        and all(
            len(row) == 6 and all(map(math.isfinite, row))
            for row in [node["load"], node["reaction"], *ends]
        ),
        "Unexpected FVD restraint or action",
    )
    net = [math.fsum(a[i] for a in ends) - node["load"][i] for i in range(6)]
    err = [
        f - (node["reaction"][i] if i + 1 in node["tied"] else 0)
        for i, f in enumerate(net)
    ]
    require(
        all(
            abs(f - node["reaction"][i]) < LIMITS[i] and abs(err[i]) < LIMITS[i]
            for i, f in enumerate(net)
        ),
        "Joint force mismatch",
    )
    return err


def ids(values):
    return " ".join(map(str, sorted(values)))


def reference(folder, report, plan):
    """Source section IDs describe model assignments. The wall uses the fitted override."""
    from .m6_fitted_sections import REFERENCE_CARD

    base = folder / "Domain/model"

    def checked(name):
        path = base / f"OpenSees_Complete_{name}_V118.json"
        require(
            digest(path) == report["inputs_sha256"]["model/" + path.name],
            "Changed source mapping",
        )
        return read(path)

    model = checked("Model_Data")
    mapping = checked("Element_Map")
    cfg = checked("Model_Config")
    path = base / "Research_Material_Assignment_V161.json"
    require(digest(path) == REFERENCE_CARD, "Changed source materials")
    card = read(path)
    require(
        card["serialized_model_sha256"]
        == report["model_sha256"]
        == plan["model_sha256"],
        "Changed model",
    )
    owners = {tag: owner for owner, tags in mapping.items() for tag in tags}
    sections = {}
    for row in model["frames"]:
        p = row["properties"]["section"]
        if row["category"] == "BRACE":
            data = card["brace_steel"]
            name = f"{p} · Steel01 fy {data['fy_mpa']:g} MPa"
        else:
            code = cfg["frame_section_mapping"][p]
            rc = card["frame_sections"][code]
            name = f"{p} · RC section {rc['section_tag']} · {rc['core_model']} core · rebar fy {rc['fy_rebar_mpa']:g} MPa"
        sections["FRAME:" + row["object"]] = name
    for row in model["shells"]:
        p = row["properties"]
        sections["AREA:" + row["object"]] = p["property"] + " · " + p["material"]
    return owners, sections


def trace(folder, selection):
    from .m6_joint_audit import TYPES

    cap = read(folder / "Capture.json")
    report = read(folder / "Report.json")
    plan = read(folder / "Schedule.json")
    phase = report["phases"][-1]
    require(
        report["status"] == "SCREEN_COMPLETE"
        and cap["gravity"]["gravity_frozen"]
        and digest(folder / "Capture.json") == report["capture_sha256"]
        and cap["selection"] == report["selection"]
        and unchanged(report["refresh"])
        and digest(folder / "Native.json") == cap["files"]["Native.json"]
        and digest(folder / "Schedule.json")
        == report["schedule_sha256"]
        == digest(selection)
        and plan["selected"] == "Inverted"
        and plan["nominal"] == cap["selection"]["nominal"]
        and phase["name"] == "Building"
        and not phase["failures"]
        and digest(folder / phase["csv"]) == phase["csv_sha256"],
        "Unverified preload",
    )
    raw = read(folder / "Native.json")
    nodes = {int(n): v for n, v in raw["nodes"].items()}
    units = {int(t): v for t, v in raw["elements"].items()}
    legs = {r["tag"]: r for r in plan["links"]}
    apex, feet = joints(plan["links"])
    points = apex | feet
    require(
        len(apex) == 20
        and len(legs) == len(plan["links"]) == 40
        and len(nodes) == phase["nodes"]
        and set(legs) == {t for t, e in units.items() if e["kind"] == "TwoNodeLink"}
        and all(units[t]["nodes"] == leg["nodes"] for t, leg in legs.items()),
        "Wrong device inventory",
    )
    roles = {}
    targets = {k: set() for k in TARGETS}
    with (folder / phase["csv"]).open(newline="") as f:
        for r in csv.DictReader(f):
            n = int(r["node"])
            for k in TARGETS:
                if r[k]:
                    targets[k].add(n)
            for k in TYPES:
                for tag in map(int, r[k].split()):
                    require(
                        roles.setdefault(tag, k) == k
                        and units[tag]["kind"] == TYPES[k]
                        and n in units[tag]["nodes"],
                        "Phase type or incidence mismatch",
                    )
    require(set(roles) == set(units), "Incomplete types")
    owners, sections = reference(folder, report, plan)
    adjacency = defaultdict(list)
    incident = defaultdict(list)
    for tag, unit in units.items():
        for n in unit["nodes"]:
            if n in points:
                incident[n].append(tag)
        if roles[tag] == "BEAM":
            i, j = unit["nodes"]
            adjacency[i].append((j, tag))
            adjacency[j].append((i, tag))
    records = []
    connections = []
    for n, tags in sorted(points.items()):
        node = nodes[n]
        label = "Apex" if n in apex else "Foot"
        groups = defaultdict(list)
        ends = []
        start = len(connections)
        for tag in sorted(incident[n]):
            role = roles[tag]
            e = units[tag]
            groups[role].append(tag)
            ix = e["nodes"].index(n)
            vec = e["actions"][6 * ix : 6 * ix + 6]
            ends.append(vec)
            owner = owners[tag]
            if role == "FVD":
                props = legs[tag]["parameters"]
                name = f"ViscousDamper · C {props['Cd']:g} · alpha {props['alpha']} · K {props['K']:.6g} kN/m"
            else:
                name = sections[owner]
                if role == "PIER":
                    name += f" · fitted web {abs(cap['wall_concrete']['fpcc']):g} MPa · separate boundary zones"
                if role == "FLOOR":
                    name += " · " + cap["scope"]["slab_audit"]["section"]
            connections.append(
                {
                    "node": n,
                    "role": label,
                    "group": role,
                    "tag": tag,
                    "end": ix + 1,
                    "type": e["kind"],
                    "source": owner,
                    "section": name,
                    **dict(zip(DOFS, vec, strict=True)),
                }
            )
        require(sorted(tags) == sorted(groups["FVD"]), "Leg endpoint mismatch")
        err = balance(node, ends)
        out = {
            "node": n,
            "role": label,
            "bays": " ".join(sorted({legs[t]["bay"] for t in tags})),
            "storeys": ids({legs[t]["storey"] for t in tags}),
            "z_m": node["xyz"][2],
            "master": ids(node["parents"]),
            **{k: ids(groups[k]) for k in TYPES},
        }
        for k in TARGETS:
            endpoint, path = route(adjacency, n, targets[k])
            out[k + "_node"] = endpoint
            out[k + "_via"] = " ".join(map(str, path))
        for dof, values in (
            ("load", node["load"]),
            ("reaction", node["reaction"]),
            ("balance", err),
        ):
            out.update({dof + "_" + k: v for k, v in zip(DOFS, values, strict=True)})
        for k in TYPES:
            out[k + "_Fz_kN"] = math.fsum(
                e["Fz_kN"] for e in connections[start:] if e["group"] == k
            )
        out.update({"refresh_" + k: v for k, v in node["refresh"].items()})
        records.append(out)
    return records, connections


def cut_rows(root, selection, records):
    """At the largest absolute vertical apex action, keep all simultaneous vertical terms."""
    from .force_replay import _load
    from .m6_joint_trial import INVERTED_JOINTS
    from .refined_inverted import preload

    source = root.parent / "KobeReversal/Corrected"
    apex_load = next(
        record["load_Fz_kN"] for record in records if record["node"] == 4860
    )
    data = []
    for axis in ("XY", "YX"):
        for n in (32, 16, 8, 4, 2):
            folder = source / f"{axis}_{n}"
            path = folder / "Report.json"
            if (
                not path.is_file()
                or not read(path).get("complete")
                or not (folder / "Damping.json").is_file()
            ):
                continue
            result, d, tags, rows = _load(folder)
            preload(d, rows, read(selection)["model_sha256"], apex_load)
            require(
                result["axis"] == axis
                and result["divisions"] == n
                and result["through_s"] == 7.0
                and d["selection"] == digest(selection)
                and d["apex"] == 4860
                and tags == [105009, 105010],
                "Different local test",
            )
            peak = max(rows, key=lambda row: abs(row["apex_Fz_kN"]))
            for node, groups in INVERTED_JOINTS.items():
                loads = {
                    key: peak[f"n{node}_{key}_kN"]
                    if key in groups | {"inertia", "damping"}
                    else 0.0
                    for key in (
                        "beam",
                        "slab",
                        "column",
                        "brace",
                        "wall",
                        "link",
                        "inertia",
                        "damping",
                    )
                }
                gravity = apex_load if node == 4860 else 0.0
                reaction = 0.0 if node == 4860 else peak[f"n{node}_reaction_kN"]
                residual = math.fsum(loads.values()) - gravity - reaction
                require(
                    abs(residual) < LIMITS[2]
                    and abs(residual - peak[f"n{node}_error_kN"]) < 1e-8,
                    "Local Z transfer mismatch",
                )
                data.append(
                    {
                        "case": folder.name,
                        "time_s": peak["t"],
                        "node": node,
                        **{k + "_kN": v for k, v in loads.items()},
                        "applied_kN": gravity,
                        "reaction_kN": reaction,
                        "residual_kN": residual,
                    }
                )
            break
    return data


def page(records, connections, cuts):
    def signed(x):
        return f"{x:+,.3f}" if x else "0"

    def path(row, k):
        dest = row[k + "_node"]
        if dest == row["node"]:
            return "Direct"
        return f"{dest} via {row[k + '_via']}" if dest else "No beam route"

    roles = Counter(r["role"] for r in records)
    shared = sum(r["role"] == "Foot" and len(r["FVD"].split()) > 1 for r in records)
    parts = ("BEAM", "FLOOR", "COLUMN", "PIER", "BRACE", "FVD")
    routes = []
    loads = []
    for r in records:
        routes.append(
            (
                r["node"],
                r["role"],
                r["storeys"],
                escape(r["bays"]),
                r["FVD"],
                r["BEAM"],
                r["FLOOR"],
                *(path(r, k) for k in TARGETS),
            )
        )
        loads.append(
            (
                r["node"],
                r["role"],
                *(signed(r[k + "_Fz_kN"]) if r[k] else "—" for k in parts),
                signed(r["load_Fz_kN"]),
                f"{r['balance_Fz_kN']:.3g}",
            )
        )
    detail = [
        (
            r["node"],
            r["group"],
            r["tag"],
            r["end"],
            escape(r["source"]),
            r["type"],
            escape(r["section"]),
            *(signed(r[key]) for key in DOFS),
        )
        for r in connections
    ]
    dynamic = [
        (
            link("../KobeReversal/Corrected/" + r["case"] + "/History.csv", r["case"]),
            f"{r['time_s']:.7g}",
            r["node"],
            *(
                signed(r[k + "_kN"])
                for k in (
                    "beam",
                    "slab",
                    "column",
                    "wall",
                    "brace",
                    "link",
                    "damping",
                    "inertia",
                    "applied",
                    "reaction",
                )
            ),
            f"{r['residual_kN']:.3g}",
        )
        for r in cuts
    ]
    peak = max(abs(r["balance_Fz_kN"]) for r in records)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>M6 · inverted V connections</title><style>{STYLE}</style><header>
<small>M6 · SHARED COEFFICIENT · STOREYS 13 AND 25</small>
<h1>Where each damper connects</h1>
<nav>{link("Common_cut.html", "Kobe time-step comparison")}{link("InvertedCommon/Report.json", "Preload checks")}
{link("Attachment_Joints.csv", "Joint balances CSV")}{link("Attachment_Ends.csv", "Element forces CSV")}
{link("Attachment_Cut.csv", "Local Kobe CSV") if cuts else ""}</nav></header>
<main><section><h2>{roles["Apex"]} beam midpoints and {roles["Foot"]} lower joints</h2>
<p>Each of the 40 legs meets the slab and a beam. At the bottom, {shared} joints receive legs from two bays. A shared joint appears once. Each apex lies between a pier and a column. The nearest retained steel brace meets the frame at the column.</p>
<p>Direct means the elements meet at the listed node. Each other entry gives one destination node and the beam element tags along a shortest route. The search excludes diaphragm ties, shell shortcuts and devices. A route establishes connectivity. Its length gives no force fraction.</p>
{table("Node|Role|Truss storey|Bay|FVD|Beam|Slab|Column|Wall pier|Steel brace", routes)}</section>
<section><h2>Whole-building gravity preload</h2>
<p>Global vertical resisting forces in kN by element family. An em dash marks a family absent from this joint. Peak absolute vertical imbalance is {peak:.3g} kN. The two horizontal translations and vertical-axis rotation are constrained at the floor. The joint CSV subtracts their constraint reactions separately.</p>
{table("Node|Role|Beam|Slab|Column|Pier|Brace|FVD|Applied|Residual", loads)}
<aside>Gravity alone cannot qualify a damper, beam, collector or anchor. A zero damper force under preload does not establish how much force the joint will carry under earthquake excitation.</aside></section>
<section><h2>Local Kobe response · 3–BC only</h2>
<p>The finest complete 7 s calculation for each available direction is sampled at its largest absolute combined vertical damper action on the beam. Link entries are resisting forces, opposite to the load applied to the beam. The two lower cut nodes are restrained. Their reactions represent artificial boundaries. All values are global Z components in kN.</p>
{table("Case|Time (s)|Node|Beam|Slab|Column|Pier|Brace|Link|Damping|Inertia|Applied|Reaction|Residual", dynamic) if dynamic else "No completed local histories available."}</section>
<section><h2>{len(connections)} incident element ends</h2>
<p>Full preload forces in kN and moments in kN·m. End order follows each native element. Source object labels identify the original assignments. Links replace the diagonal frame source at the recorded work points. Material entries describe the source cards and fitted wall override. The checks concern repeatability of element and layer outputs. A node has no single material stress.</p>
{table("Node|Family|Tag|End|Source|Element|Section or law|Fx|Fy|Fz|Mx|My|Mz", detail)}</section></main></html>"""


def main():
    home = Path.cwd()
    root = home / "Joint_Review/Consistency/NodePhases"
    selection = home / "Layouts_Study/Common/Selected/M6.json"
    from .inverted_design import schedule

    require(read(selection) == schedule("M6", home), "Wrong shared coefficient")
    records, connections = trace(root / "InvertedCommon", selection)
    cuts = cut_rows(root, selection, records)
    html = page(records, connections, cuts)
    for name, rows in (("Joints", records), ("Ends", connections), ("Cut", cuts)):
        if not rows:
            continue
        with NamedTemporaryFile(
            "w", encoding="utf-8-sig", newline="", dir=root, delete=False
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        Path(stream.name).replace(root / ("Attachment_" + name + ".csv"))
    with NamedTemporaryFile("w", encoding="utf-8", dir=root, delete=False) as stream:
        stream.write(html)
    target = root / "Attachments.html"
    Path(stream.name).replace(target)
    print(target)


if __name__ == "__main__":
    main()
