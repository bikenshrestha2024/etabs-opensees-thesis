"""Audit Direct M6 geometry in metres, paired openings and the 40 replacements.

[REF components/model/lintel_beam_hinge.py] [REF m6_header_corrections.py]
Compares existing staged inputs. No solver calls or edits to the two cases.
"""

import hashlib
import json
import math
from collections import Counter, defaultdict
from html import escape as esc

if __package__:
    from . import m6_header_corrections as hinge
else:
    import m6_header_corrections as hinge

MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
MAPPING = "model/OpenSees_Complete_Element_Map_V118.json"
DEMAND = "M6_Coupling_Research_Demand.json"
DEVICES = "Native_Device_Assignment.json"
ASSEMBLY = "Native_Assembly_And_Gravity.json"
LEVELS = (13, 25)
GRID_X = dict(zip(range(-6, 31, 6), "ABCDFGH"))
GRID_Y = dict(zip(range(0, 19, 6), "2345"))
BAYS = {
    "X": {"3-BC", "4-BC", "3-FG", "4-FG"},
    "Y": {"C-23", "D-23", "F-23", "C-45", "D-45", "F-45"},
}
ROLES = {13: {"BT": 36, "CO": 20, "CT": 0}, 25: {"BT": 0, "CO": 0, "CT": 56}}
OUTER_X = {f"{grid}-{span}" for grid in "34" for span in ("AB", "GH")}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def bay(a, b):
    x, y, z = a
    u, v, w = b
    require(
        x in GRID_X
        and u in GRID_X
        and y in GRID_Y
        and v in GRID_Y
        and abs(w - z - 3.8) < 1e-7
        and sorted([abs(u - x), abs(v - y)]) == [0, 6],
        "Unexpected brace endpoints",
    )
    if y == v:
        return "X", GRID_Y[y] + "-" + GRID_X[min(x, u)] + GRID_X[max(x, u)]
    return "Y", GRID_X[x] + "-" + GRID_Y[min(y, v)] + GRID_Y[max(y, v)]


def paired_headers(register):
    """Match the two levels by jamb coordinates. Display names can vary."""
    groups = defaultdict(dict)
    for h in register:
        level = h["storey"]
        if level in LEVELS:
            group = groups[h["span"]]
            require(level not in group, "Duplicate opening in the same plan position")
            group[level] = h
    require(all(set(g) == set(LEVELS) for g in groups.values()), "Unpaired opening")
    return [(g[13], g[25]) for g in groups.values()]


def outer_kind(name, kind):
    """Return a comparison-only replacement schedule at both elevations."""
    if name in OUTER_X:
        return "FVD"
    if name in BAYS["X"]:
        return "BRACE"
    return kind


def compare(direct, headers=None):
    """Require both orientations to reference the same staged assembly and layout."""
    folder = direct / "YX"
    hashes = {}
    inputs = {}
    for name in (MODEL, MAPPING, DEMAND, DEVICES):
        raw = (folder / name).read_bytes()
        require(raw == (direct / "XY" / name).read_bytes(), f"XY/YX differ at {name}")
        hashes[name] = hashlib.sha256(raw).hexdigest()
        inputs[name] = json.loads(raw)
    model, mapping, demand, devices = (
        inputs[k] for k in (MODEL, MAPPING, DEMAND, DEVICES)
    )
    tags = {link["solver_tag"] for link in devices["links"]}
    links = {link["source_frame"]: link for link in devices["links"]}
    require(
        len(tags) == len(links) == len(devices["links"]) == 40,
        "Duplicate or missing FVD",
    )
    for axis in ("XY", "YX"):
        scope = json.loads((direct / axis / ASSEMBLY).read_bytes())["scope"]
        require(
            scope["orientation"] == axis
            and scope["layout"] == "M6"
            and scope["model_sha256"]
            == hashes[MODEL]
            == devices["model_sha256"]
            == demand["model_data_sha256"]
            and scope["input_sha256"] == hashes[DEMAND]
            and sorted(scope["active_fvd_tags"]) == sorted(tags),
            "Wrong Direct case or device tags",
        )
    roles = demand["input_identity"]["braced_levels"]
    require(
        len(roles) == 2 and {r["storey"]: r["roles"] for r in roles} == ROLES,
        "Unexpected truss layout",
    )
    if headers is None:
        headers, _ = hinge.inventory(folder)
    coord = {
        int(n): tuple(round(x, 6) for x in point) for n, point in model["nodes"].items()
    }
    require(len(coord) == len(set(coord.values())), "Coincident physical nodes")
    floors = {r["storey_number"]: r for r in model["diaphragms"]}
    masks = {k: Counter() for k in LEVELS}
    braces = {k: {} for k in LEVELS}
    walls = defaultdict(set)
    columns = {}
    legs = defaultdict(set)
    thickness = {}
    for e in model["frames"] + model["shells"]:
        oid, typ = e["object"], e["category"]
        pts = tuple(coord[n] for n in e["nodes"])
        if typ == "SHEAR WALL":
            if oid in headers:
                typ = "HEADER"
            else:
                for node in e["nodes"]:
                    walls[node].add(oid)
        k = math.ceil(max(z for x, y, z in pts) / 3.8 - 1e-7)
        if k not in LEVELS:
            continue
        local = tuple((x, y, round(z - (k - 1) * 3.8, 6)) for x, y, z in pts)
        require(min(p[2] for p in local) >= 0, "Member extends below compared storey")
        props = e["properties"]
        section = props.get("section") or props["property"]
        if typ == "COLUMN":
            section = (section, e["physical_width_m"], e["physical_depth_m"])
        if typ == "SHEAR WALL":
            section = (section, props["thickness"])
        if k == 13 and typ == "COLUMN":
            point = pts[0][:2]
            size = e["physical_width_m"]
            require(
                pts[1][:2] == point
                and point not in columns
                and size == e["physical_depth_m"]
                and size > 0,
                "Unexpected column footprint",
            )
            columns[point] = (size, oid)
        if k == 13 and typ == "SHEAR WALL":
            legs[oid].update(pt[:2] for pt in pts)
            require(
                thickness.setdefault(oid, props["thickness"]) == props["thickness"] > 0,
                "Inconsistent wall thickness",
            )
        if typ == "BRACE":
            direction, name = bay(*pts)
            require(
                local not in braces[k]
                and e["hinged_brace"]
                and e["release_i"]
                and e["release_j"],
                f"Duplicate diagonal or unexpected release at {oid}",
            )
            link = links.get(oid)
            expect = name in BAYS[direction]
            require(expect == (link is not None), f"Misplaced replacement at {oid}")
            if link:
                typ = "FVD"
                group = ("CD" if k == 13 else "EF")["XY".index(direction)]
                require(
                    link["nodes"] == e["nodes"]
                    and link["level"] == k
                    and link["group"] == group
                    and (link["axis"], link["bay"]) == (direction, name)
                    and mapping["FRAME:" + oid] == [link["solver_tag"]],
                    f"FVD endpoints or tags differ at {oid}",
                )
                section += str(
                    tuple(devices["selected"][group][q] for q in ("K", "Cd", "alpha"))
                )
            else:
                require(
                    not tags.intersection(mapping["FRAME:" + oid]),
                    "FVD on retained steel",
                )
            braces[k][local] = (oid, name, typ)
        masks[k][typ, section, tuple(sorted(local))] += 1
    require(
        masks[13] == masks[25] and braces[13].keys() == braces[25].keys(),
        "Unequal translated mesh or diagonal endpoints",
    )
    counts = Counter()
    for (typ, _, _), n in masks[13].items():
        counts[typ] += n
    require(
        counts
        == {
            "COLUMN": 18,
            "BEAM": 204,
            "BRACE": 36,
            "FVD": 20,
            "HEADER": 16,
            "SHEAR WALL": 170,
            "FLOOR": 592,
        },
        "Unexpected mesh counts",
    )
    diagonal_rows = []
    for local, (oid, name, typ) in sorted(braces[13].items()):
        upper, other, kind = braces[25][local]
        require((other, kind) == (name, typ), "Changed diagonal type")
        diagonal_rows.append((name, typ, oid, upper, local))
    core = []
    for oid, points in legs.items():
        a, b = min(points), max(points)
        require(
            a != b and any(len({p[i] for p in points}) == 1 for i in (0, 1)),
            "Wall leg is not grid aligned",
        )
        core.append((a, b, thickness[oid]))
    require(len(core) == 11 and len(columns) == 18, "Incomplete native plan")
    positions = Counter(d[0] for d in diagonal_rows)
    require(
        all(positions[b] == 2 for b in OUTER_X | BAYS["X"]),
        "Incomplete inner or outer X bay",
    )
    for name, _, _, _, ends in diagonal_rows:
        if name in OUTER_X | BAYS["X"]:
            n = sum(p[:2] in columns for p in ends)
            require(n == (2 if name in OUTER_X else 1), "X bay column mismatch")
            require(
                all(
                    p[:2] in columns or any(p[:2] in points for points in legs.values())
                    for p in ends
                ),
                "X bay wall mismatch",
            )
    for k in LEVELS:
        floor = floors[k]
        slaves = [coord[n] for n in floor["slave_node_tags"]]
        require(
            tuple(round(v, 6) for v in floor["master_xyz"])
            == (12, 9, round(k * 3.8, 6))
            and len(set(slaves)) == len(slaves) == 667
            and all(abs(z - 3.8 * k) < 1e-6 for x, y, z in slaves),
            f"Unexpected diaphragm at {k}",
        )
    require(
        len(
            {
                frozenset(coord[n][:2] for n in floors[k]["slave_node_tags"])
                for k in LEVELS
            }
        )
        == 1,
        "Unequal diaphragm plan",
    )
    register = []
    for h in headers.values():
        k = int(h["story"].removeprefix("Story"))
        left, right = h["ends"]
        pins = floors[k]["slave_node_tags"]
        require(
            h["top"] in pins
            and all(
                end[0] not in pins
                and end[2] in pins
                and walls[end[0]]
                and abs(coord[end[2]][2] - coord[end[0]][2] - h["depth_m"]) < 1e-6
                for end in (left, right)
            ),
            f"Unexpected jamb or seat at {h['object']}",
        )
        register.append(
            dict(
                storey=k,
                left=left,
                right=right,
                left_wall=sorted(walls[left[0]]),
                right_wall=sorted(walls[right[0]]),
                xyz=coord[right[0]],
                span=tuple(sorted((coord[left[0]][:2], coord[right[0]][:2]))),
                spandrel=h.get("spandrel") or "—",
                **{q: h[q] for q in ("bay", "object", "element", "vy_kN", "sy_m")},
            )
        )
    require(
        len(register) == 100
        and len({(r["storey"], r["span"]) for r in register}) == 100
        and len(paired_headers(register)) == 4
        and len({r["span"] for r in register}) == 4,
        "Missing opening pairs",
    )
    return {
        "counts": dict(counts),
        "diagonals": diagonal_rows,
        "columns": [(p, size, oid) for p, (size, oid) in sorted(columns.items())],
        "core": sorted(core),
        "register": register,
        "sha256": hashes,
    }


def plan(audit):
    """Draw the common plan once and identify the four actual header pairs."""
    return _draw(audit, outer=False)


def outer_plan(audit):
    """Draw the two affected X lines separately from the active M6 plan."""
    return _draw(audit, outer=True)


def _draw(audit, *, outer):
    height = 256 if outer else 458
    title = (
        "Outer X option only, A–B and G–H dampers"
        if outer
        else "Active M6 steel and FVD bays at both levels"
    )
    out = [f'<svg role="img" aria-label="{title}" viewBox="0 0 830 {height}">']

    def x(a):
        return 170 + 20 * a

    def y(b):
        return (330 if outer else 418) - 20 * b

    for t, name in GRID_X.items():
        out.append(
            f'<path d="M{x(t)} 36V{height - 24}"/><text x="{x(t)}" y="23">{name} · {t} m</text>'
        )
    for t, name in GRID_Y.items():
        if outer and name not in "34":
            continue
        out.append(
            f'<path d="M40 {y(t)}h748"/><text x="806" y="{y(t) + 4}">{name}</text>'
        )
    seen = set()
    for name, kind, _, _, (p, q) in audit["diagonals"]:
        if name in seen:
            continue
        if outer:
            if name not in OUTER_X | BAYS["X"]:
                continue
            kind = outer_kind(name, kind)
            out.append(
                f'<text x="{x((p[0] + q[0]) / 2)}" y="{y(p[1]) - 14}">{esc(name[2:])}</text>'
            )
        seen.add(name)
        color = "#087968" if kind == "FVD" else "#536580"
        out.append(
            f'<line x1="{x(p[0])}" y1="{y(p[1])}" x2="{x(q[0])}" y2="{y(q[1])}" stroke="{color}" stroke-width="6"><title>{esc(name)} · {esc(kind)} × 2</title></line>'
        )
    for (a, b), (c, d), width in audit["core"]:
        out.append(
            f'<line class="wall" x1="{x(a)}" y1="{y(b)}" x2="{x(c)}" y2="{y(d)}" '
            f'stroke="#233c50" stroke-width="{width * 20}" stroke-linecap="square">'
            f"<title>Core wall · {width:g} m thick</title></line>"
        )
    for (a, b), size, _ in audit["columns"]:
        if outer and b not in (6, 12):
            continue
        out.append(
            f'<rect class="column" x="{x(a - size / 2)}" y="{y(b + size / 2)}" '
            f'width="{20 * size}" height="{20 * size}" fill="#7053a3" stroke="white">'
            f"<title>Column · ({a:g}, {b:g}) m · {size:g} m square</title></rect>"
        )
    for low, high in paired_headers(audit["register"]):
        (a, b), (c, d) = high["span"]
        xx, yy = x((a + c) / 2), y(b)
        label = f"{high['bay']} · {low['object']} / {high['object']}"
        out.append(
            f'<line x1="{x(a)}" y1="{yy}" x2="{x(c)}" y2="{y(d)}" stroke="#c65a14" stroke-width="9"/>'
        )
        if not outer:
            out.append(
                f'<text x="{xx}" y="{yy + (27 if b > 9 else -17)}">{esc(label)}</text>'
            )
    return "".join(out) + "</svg>"


def page(audit, reports, *, comparison=False):
    """Render an offline report. Each attempt belongs to a single case."""
    if __package__:
        from .m6_response_watch import table
    else:
        from m6_response_watch import table
    register = sorted(audit["register"], key=lambda h: (-h["storey"], h["bay"]))
    headings = (
        "Level",
        "Spandrel (check)",
        "Bay",
        "Area",
        "Spring tag",
        "Right UX node",
        "Wall",
        "Right X, Y, Z (m)",
        "Vu-derived Vy (kN)",
        "sy (µm)",
    )

    def header(h):
        return (
            h["storey"],
            h["spandrel"],
            h["bay"],
            h["object"],
            h["element"],
            h["right"][0],
            ", ".join(h["right_wall"]),
            ", ".join(f"{v:g}" for v in h["xyz"]),
            f"{h['vy_kN']:,.3f}",
            f"{h['sy_m'] * 1e6:.4f}",
        )

    rows = []
    for axis, r in reports.items():
        if r.get("pending"):
            rows.append((axis, "Checking records", *("—",) * 7))
            continue
        for e in reversed(r["events"]):
            if j := e.get("jamb"):
                ratio = j["rotation_fraction"]
                rows.append(
                    (
                        axis,
                        e["failure_index"],
                        f"{e['start_s']:.8g}",
                        j["story"],
                        f"{j.get('spandrel') or '—'} · {j['object']}",
                        f"{e['node']} {e['dof']}",
                        j["upper"],
                        "—" if ratio is None else f"{ratio:.4f}",
                        "Reached" if e["recovered"] else "Open",
                    )
                )
    link = (
        '<p><a href="X_Bay_Comparison.html">Compare X layouts under the registered motions</a></p>'
        if comparison
        else ""
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>M6 · Outrigger and cap truss</title>
<style>body{{margin:2rem auto;padding:0 1em;max-width:1100px;color:#19374c;font:16px/1.5 system-ui}}
a,b{{color:#00695e}}h1,h2{{line-height:1.2}}h2{{margin-top:1.6em}}p{{max-width:82ch}}
div{{overflow:auto;max-height:56vh}}table{{border-spacing:0;width:100%;font-variant-numeric:tabular-nums}}
td,th{{padding:7px;text-align:right;white-space:nowrap}}th{{position:sticky;top:0;background:#19374c;color:white}}tr:nth-child(even){{background:#eef7f5}}
svg{{display:block;max-width:850px;width:100%;margin:auto;background:#f6f9fc}}path{{fill:none;stroke:#ccd8e1;stroke-dasharray:4 3}}text{{text-anchor:middle;fill:#19374c;font:bold 13px system-ui}}code{{overflow-wrap:anywhere}}</style>
<style>.key{{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 22px;list-style:none;padding:0;font-size:14px}}
.key li::before{{content:"";display:inline-block;width:18px;height:6px;background:var(--ink);margin-right:6px;vertical-align:middle}}
.key .post::before{{width:12px;height:12px}}.key .core::before{{height:10px}}</style>
<a href="Evidence.html">Live response</a> · <a href="Retry_History.html">Rejected attempts</a>
<p>Check the <a href="Evidence.html">latest receipt</a> before reading retry counts. Reload this snapshot to refresh.</p>
<h1>Storey 13 outriggers and storey 25 cap truss</h1>
<p><b>Same plan, different elevation and restraint.</b> The storey bands are 45.6–49.4 m and 91.2–95.0 m. Translating by 45.6 m aligns all 56 diagonal positions, 18 columns, 204 beam segments, 170 wall cells and 592 slab cells per level. Each diaphragm has 667 constrained joints. The roof has no storey above it.</p>
<p>Storey 13 has 20 conventional outrigger positions and 36 steel belt diagonals. All 56 roof positions are labelled cap truss. At each level M6 replaces the same 8 X and 12 Y diagonals with dampers, leaving 36 steel diagonals. No belt damper was found.</p>
<h2>Active M6 · X dampers between columns and core walls</h2>
<p>On lines 3 and 4, B–C spans X = 0 to 6 m and F–G spans X = 18 to 24 m. B and G are columns. C and F are wall corners. Each highlighted bay represents two crossed members in elevation.</p>
<ul class="key"><li style="--ink:#087968">Damper pair</li><li style="--ink:#536580">Steel pair</li>
<li class="post" style="--ink:#7053a3">Column</li><li class="core" style="--ink:#233c50">Core wall</li>
<li style="--ink:#c65a14">Coupling beam</li></ul>
{plan(audit)}
<p>The squares and dark wall lines follow the native column and shell dimensions. The labels at each opening give the bay and the two area IDs in storey 13 / 25 order.</p>
<h2>Comparison only · X dampers between columns</h2>
<p>Moving one bay outward on each side puts the X dampers at A–B (−6 to 0 m) and G–H (24 to 30 m). B–C and F–G return to steel. The diagram shows only lines 3 and 4. All 24 Y dampers stay in place.</p>
{outer_plan(audit)}
<p>At storey 13 this would replace eight <b>belt</b> diagonals and restore eight steel outrigger diagonals. At storey 25 the swap stays within the cap truss. Both layouts use 16 X and 24 Y dampers. The outer option leaves the active run unchanged.</p>
{link}
<h2>Wall spandrels modelled as coupling beams</h2>
<p>Native jamb coordinates pair the openings. Spandrel S labels are display cross-checks only. At W42, area 823 represents a 2 m × 1.5 m concrete strip in the 0.6 m wall. Two beam halves, a central shear spring and six arms represent that strip once. The spring values use modal demand and assumed reinforcement. They do not certify the installed bars.</p>
{table(headings, [header(h) for h in register if h["storey"] in LEVELS])}
<h2>Lower jamb corrections</h2>
<p>At the roof, 2530 and 2528 are 1.5 m below the slab at X = 16 m. The damper joints lie at X = 18 m on the floor. The ratio −1.5 × ΔRY / ΔUX compares the rotational contribution in metres to the same joint’s horizontal correction. A value near one is consistent with rotation. It cannot establish hinge slip or damage. A dash marks an unavailable component.</p>
{table(("Case", "#", "Start s", "Level", "Spandrel · area", "Leader", "Top node", "Ratio", "Target"), rows)}
<details><summary>All 100 coupling beams</summary>{table(headings, [header(h) for h in register])}</details>
<details><summary>All 56 paired diagonal positions</summary>
{table(("Bay", "M6 use", "13 frame", "25 frame", "Lower X, Y (m)", "Upper X, Y (m)"), [(b, t, i, j, p[:2], q[:2]) for b, t, i, j, (p, q) in audit["diagonals"]])}</details>
<details><summary>Identical XY and YX staged inputs · SHA-256</summary>{table(("File", "Digest"), audit["sha256"].items())}</details>
<p>Research comparison using the staged M6 inputs. The demand record lacks an EDB fingerprint.</p></html>"""
