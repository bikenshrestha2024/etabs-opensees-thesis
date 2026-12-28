"""Compare the retained R90 wall shells with a separate conforming geometry trial.

[REF docs/source/components/model/r90_wall_mesh.py.md]
"""

import csv
import itertools
import json
import math
import time
import webbrowser
from collections import Counter, defaultdict


def _rect(nodes, quad):
    a, b, c, d = (nodes[i] for i in quad)
    if not (
        a[:2] == d[:2]
        and b[:2] == c[:2]
        and a[2] == b[2] < c[2] == d[2]
        and (a[0] == b[0]) != (a[1] == b[1])
    ):
        raise ValueError(f"Expected an upright rectangular wall panel at {quad}")
    return a, b, c


def refine(nodes, panels, levels, headers=frozenset()):
    """Use common cuts across the core, preserving panel order and all existing tags.

    [REF docs/source/components/model/r90_wall_mesh.py.md]
    """
    coords = dict(nodes)
    tags = {xyz: tag for tag, xyz in coords.items()}
    if len(tags) != len(coords):
        raise ValueError("Coincident wall nodes require an identity review")
    next_tag = max(coords) + 1

    def node(point, z):
        nonlocal next_tag
        key = (*point[:2], z)
        if key not in tags:
            tags[key] = next_tag
            coords[next_tag] = key
            next_tag += 1
        return tags[key]

    cuts = sorted(set(levels) | {v[2] for v in nodes.values()})
    children = []
    for parent, source, quad in panels:
        a, b, c = _rect(nodes, quad)
        edges = [z for z in cuts if a[2] <= z <= c[2]]
        # The two existing panels run in either local direction. Preserve
        # their normals while adding three interior stations to each half.
        parts = 4 if source in headers else 1
        stations = [
            tuple(round(a[k] + (b[k] - a[k]) * i / parts, 7) for k in (0, 1))
            for i in range(parts + 1)
        ]
        for low, high in itertools.pairwise(edges):
            for left, right in itertools.pairwise(stations):
                children.append(
                    (
                        parent,
                        source,
                        (
                            node(left, low),
                            node(right, low),
                            node(right, high),
                            node(left, high),
                        ),
                    )
                )
    return coords, children


def inspect(nodes, panels, headers):
    """Check both header ends by shared vertical edges, including intermediate nodes.

    [REF docs/source/components/model/r90_wall_mesh.py.md]
    """
    areas = Counter()
    header_edges = defaultdict(Counter)
    wall_edges = set()
    ratios = []
    for tag, source, quad in panels:
        a, b, c = _rect(nodes, quad)
        width, height = math.dist(a, b), c[2] - b[2]
        ratios.append(max(width / height, height / width))
        areas[tag] += width * height
        left, right = (quad[0], quad[3]), (quad[1], quad[2])
        if source in headers:
            header_edges[source].update([left, right])
        else:
            wall_edges.update((left, right))
    if set(header_edges) != headers:
        raise ValueError("Missing coupling beam objects")
    for source, counts in header_edges.items():
        ends = {edge for edge, count in counts.items() if count == 1}
        if (
            not ends <= wall_edges
            or len({nodes[i][:2] for i, _ in ends}) != 2
            or max(counts.values()) > 2
        ):
            raise ValueError(f"Check coupling beam {source} at its wall interfaces")
    return areas, max(ratios)


def compare(case):
    """Replay wall splits from the selected case and build a separate two-direction refinement.

    [REF docs/source/components/model/r90_wall_mesh.py.md]
    """
    from components.model.elastic_wall_edges import plan_for_model
    from components.model.lintel_beam_hinge import lintel_objects
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    if case.root.name not in {f"M{i}" for i in range(7)}:
        raise ValueError("Select an R90 layout from M0 through M6")
    cfg = json.loads(case.config_path.read_bytes())
    data = case.payload
    plan = plan_for_model(cfg["elastic_wall_edge_plan"], data, cfg["outrigger_layout"])
    headers = set(map(str, cfg["core_trial"]["beam_shell_objects"]))
    if headers != set(lintel_objects()):
        raise ValueError("Check the R90 header register")
    splits = {s["parent"]: s for s in plan["splits"]}
    panels = []
    for tag, panel in enumerate(
        data["shells"], FRAME_SOLVER_TAG_BASE + len(data["frames"])
    ):
        if panel["category"] != "SHEAR WALL":
            continue
        split = splits.pop(tag, None)
        if split and panel["nodes"] != split["parent_nodes"]:
            raise ValueError(f"Incorrect wall parent {tag}")
        for child, ids in split["children"] if split else [(tag, panel["nodes"])]:
            panels.append((child, str(panel["object"]), tuple(ids)))
    if splits:
        raise ValueError("Missing wall parents")
    all_nodes = {**data["nodes"], **plan["new_nodes"]}
    nodes = {
        i: tuple(round(v, 7) for v in all_nodes[str(i)])
        for _, _, ids in panels
        for i in ids
    }
    # Keep the 2.3 m opening and 1.5 m header bands aligned on all pier faces.
    # Six rows per band produce a 250 mm square mesh over each opening.
    levels = sorted({v[2] for v in nodes.values()})
    cuts = []
    for low, high in itertools.pairwise(levels):
        if round(high - low, 6) not in (1.5, 2.3):
            raise ValueError("Expected the retained 2.3 m and 1.5 m wall bands")
        n = 6
        cuts.extend(round(low + i * (high - low) / n, 7) for i in range(1, n))
    trial_nodes, trial = refine(nodes, panels, cuts, headers)
    counts = Counter(source for _, source, _ in trial if source in headers)
    if any(counts[h] != 48 for h in headers):
        raise ValueError("Expected eight by six cells above each opening")
    base_area, base_ratio = inspect(nodes, panels, headers)
    trial_area, trial_ratio = inspect(trial_nodes, trial, headers)
    if base_area.keys() != trial_area.keys() or any(
        not math.isclose(area, trial_area[tag], abs_tol=1e-8)
        for tag, area in base_area.items()
    ):
        raise ValueError("Trial mesh changed parent areas")
    return (nodes, panels, base_ratio), (trial_nodes, trial, trial_ratio), headers


def write_review(case):
    """Save the two meshes, including the child-to-parent map, outside solver inputs.

    [REF docs/source/components/model/r90_wall_mesh.py.md]
    """
    from components.validation.report_folder import reports_root

    baseline, trial, headers = compare(case)
    out = reports_root(case.root) / case.root.name / "Wall_mesh" / str(time.time_ns())
    out.mkdir(parents=True)
    views = []
    for name, (nodes, panels, ratio) in zip(
        ("Linear", "Trial"), (baseline, trial), strict=True
    ):
        with (out / (name + "_nodes.csv")).open("x", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["node", "x_m", "y_m", "z_m"])
            writer.writerows((i, *nodes[i]) for i in sorted(nodes))
        faces = defaultdict(list)
        with (out / (name + "_panels.csv")).open(
            "x", newline="", encoding="utf-8"
        ) as f:
            writer = csv.writer(f)
            writer.writerow(
                ["element", "linear_parent", "object", "family", "i", "j", "k", "l"]
            )
            for index, (tag, source, ids) in enumerate(panels, 1):
                header = source in headers
                eid = tag if name == "Linear" else index
                writer.writerow(
                    (eid, tag, source, "Coupling beam" if header else "Pier", *ids)
                )
                a, b, c = _rect(nodes, ids)
                axis = int(a[0] == b[0])
                level = math.ceil(round((c[2] - case.payload["base_z_m"]) / 3.8, 7))
                face = f"{'XY'[axis]} wall at {'YX'[axis]} = {a[1 - axis]:g} m"
                faces[f"{face}|{level}"].append(
                    [
                        min(a[axis], b[axis]),
                        a[2],
                        abs(a[axis] - b[axis]),
                        c[2] - a[2],
                        header,
                        eid,
                        tag,
                    ]
                )
        views.append(
            {
                "name": name,
                "count": len(panels),
                "ratio": round(ratio, 3),
                "faces": faces,
            }
        )
    page = out / "Wall_mesh.html"
    page.write_text(
        _PAGE.replace("DATA_HERE", json.dumps(views, separators=(",", ":"))).replace(
            "LAYOUT_HERE", case.root.name + " · " + case.model_sha256[:12]
        ),
        encoding="utf-8",
    )
    return page


def show(case):
    """Write the wall mesh page and open it. [REF docs/source/components/model/r90_wall_mesh.py.md]"""
    webbrowser.open(write_review(case).as_uri())


_PAGE = """<!doctype html><meta charset="utf-8"><title>R90 wall mesh</title>
<style>
body{font:16px/1.45 Segoe UI,sans-serif;color:#16324a;background:#f4f7fa;max-width:1040px;margin:24px auto;padding:0 20px}
h1{font-size:24px}h2{font-size:17px;margin-bottom:5px}select{padding:6px;font:inherit;margin:0 18px 0 6px}
svg{display:block;width:100%;height:clamp(185px,28vh,320px);background:white;border:1px solid #cedce7}
rect{stroke:#245378;stroke-width:1;vector-effect:non-scaling-stroke}rect:hover{fill:#f8ca50}a{color:#095884}
</style>
<h1>LAYOUT_HERE &nbsp; Wall and coupling beam mesh</h1>
<label>Elevation<select id="plane"></select></label><label>Storey<select id="floor"></select></label>
<p>Each 2 m opening has a 600 × 1500 mm coupling beam. The linear mesh uses 2 × 1 shells per beam and the trial uses 8 × 6. Blue panels are wall piers. Orange panels are coupling beams. Hover over a panel for dimensions and tags.</p>
<main></main>
<p>The trial is geometry only. Its tags are local to these tables. The linked analyses still use the linear mesh.
The diagrams show shells only. Transfer connectors, slabs and frames are omitted.
Added nodes along the floor line need slab and diaphragm coordination. Rebuild edge transfers, loads, mass and recorders and compare responses before adopting this mesh.</p>
<script>
const meshes=DATA_HERE, plane=document.querySelector('#plane'), floorBox=document.querySelector('#floor');
const keys=Object.keys(meshes[0].faces).map(k=>k.split('|'));
for(const k of [...new Set(keys.map(x=>x[0]))].sort())plane.add(new Option(k,k));
for(const k of [...new Set(keys.map(x=>+x[1]))].sort((a,b)=>a-b))floorBox.add(new Option(k,k));
function draw(){
 const key=plane.value+'|'+floorBox.value;
 document.querySelector('main').innerHTML=meshes.map(({name,count,ratio,faces})=>{
 const rows=faces[key],x=Math.min(...rows.map(r=>r[0])),z=Math.max(...rows.map(r=>r[1]+r[3]));
 const w=Math.max(...rows.map(r=>r[0]+r[2]))-x,h=z-Math.min(...rows.map(r=>r[1]));
 const cells=rows.map(([a,b,u,v,beam,id,parent])=>
 `<rect x="${a}" y="${z-b-v}" width="${u}" height="${v}" fill="${beam?'#ee9a52':'#c6deed'}"><title>#${id} · linear #${parent} · ${Math.round(u*1000)} × ${Math.round(v*1000)} mm</title></rect>`).join('');
 return `<h2>${name} · ${count.toLocaleString()} panels across all storeys · max aspect ratio ${ratio} &nbsp; <a href="${name}_nodes.csv">Nodes</a> · <a href="${name}_panels.csv">Panels</a></h2><svg viewBox="${x-.08} -.08 ${w+.16} ${h+.16}">${cells}</svg>`
 }).join('');
}
plane.onchange=floorBox.onchange=draw;draw()
</script>"""
