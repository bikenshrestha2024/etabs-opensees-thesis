"""Reconstruct Direct XY/YX M6 element incidence, with no solver or changing histories.

[REF m6_connectivity.py, m6_member_history.py, components/model/assembly.py,
components/model/lintel_beam_hinge.py, modal.py base, m6_joint_audit.py.md]
"""

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from components.model import lintel_beam_hinge as hinge

from . import m6_connectivity, m6_member_history
from .m6_connectivity import require
from .m6_diagonal_paths import vertical_paths

ASSEMBLY = "Native_Assembly_And_Gravity.json"
DEMAND = "M6_Coupling_Research_Demand.json"
CORE = "Layered_Core_Transfer.json"
TYPES = {
    "BEAM": "ForceBeamColumn3d",
    "COLUMN": "ForceBeamColumn3d",
    "FVD": "TwoNodeLink",
    "BRACE": "CorotTruss",
    "FLOOR": "ShellDKGQ",
    "PIER": "ShellMITC4",
    "HALF": "ElasticTimoshenkoBeam3d",
    "ARM": "ElasticBeam3d",
    "HINGE": "ZeroLength",
}


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def pair(root):
    """Run the source audit once and require identical geometry inputs in the second case."""
    first = root / "XY"
    checked = m6_connectivity.audit(first)
    hashes = checked["files"]
    hashes[CORE] = digest(first / CORE)
    for key, sha in hashes.items():
        if key != ASSEMBLY:
            require(digest(root / "YX" / key) == sha, f"Different archive input {key}")
    snapshots = {}
    for name in ("XY", "YX"):
        file = root / name / ASSEMBLY
        data = json.loads(file.read_bytes())
        g = data["gravity"]
        scope = data["scope"]
        require(
            scope["orientation"] == name
            and scope["header_attachment"] == "SHARED_NODES"
            and scope["input_sha256"] == hashes[DEMAND]
            and g["gravity_frozen"] is True
            and g["steps"] == 5
            and abs(g["applied_vertical_load_kN"] - g["support_vertical_reaction_kN"])
            < 1e-6,
            f"Wrong Direct assembly {name}",
        )
        snapshots[name] = {
            "scope": {k: v for k, v in scope.items() if k != "orientation"},
            "damping": data["damping"],
            "contact": data["wall_slab"],
            "gravity": {
                k: v for k, v in g.items() if not k.startswith("elapsed_seconds")
            },
        }
    require(snapshots["XY"] == snapshots["YX"], "Different Direct receipts")
    return checked, snapshots["XY"]["gravity"]


class HeaderCommands:
    """Capture the current builder's proposed commands, with no native domain."""

    def __init__(self):
        self.nodes, self.elements, self.materials = {}, {}, {}

    def node(self, n, *xyz):
        require(n not in self.nodes, f"Duplicate spring node {n}")
        self.nodes[n] = xyz

    def element(self, kind, tag, i, j, *args):
        require(tag not in self.elements, f"Duplicate header tag {tag}")
        self.elements[tag] = kind, i, j, args

    def geomTransf(self, kind, *_):
        require(kind == "Linear", "Unexpected header transformation")

    def uniaxialMaterial(self, kind, tag, *args):
        self.materials[tag] = (kind, args)

    def check_hinge(self, tag):
        kind, i, j, args = self.elements[tag]
        require(
            kind == "zeroLength"
            and i != j
            and args[0] == "-mat"
            and args[7:] == ("-dir", 3, 1, 2, 4, 5, 6)
            and self.materials[args[1]][0] == "Hysteretic"
            and all(
                self.materials[t] == ("Elastic", (hinge.HINGE_RIGID_STIFFNESS,))
                for t in args[2:7]
            ),
            f"Unexpected shear or restraint directions {tag}",
        )
        return i, j


def openings(folder, model, mapped, xyz, incidence, put):
    plans = hinge.lintel_beam_hinge_plan(
        model,
        "TBI",
        model_dir=folder / "model",
        demand_path=folder / DEMAND,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    log = HeaderCommands()
    tags, _ = hinge.build_lintel_beam_hinges(log, model, plans)
    require(
        len(plans) == len(log.nodes) == 100
        and len(log.elements) == 900
        and not xyz.keys() & log.nodes.keys(),
        "Incomplete shared opening layout",
    )
    xyz.update(log.nodes)
    rows = []
    sources = set()
    for obj, plan in plans.items():
        left, mid, right = plan["header_stations"]
        local = {*left, *mid, *right}
        require(
            len(local) == 9
            and sources.isdisjoint(local)
            and all("PIER" in incidence[n] for n in (*left, *right))
            and all("FLOOR" in incidence[n] for n in (left[2], mid[2], right[2]))
            and tags[obj] == mapped["AREA:" + obj]
            and len(tags[obj]) == 9,
            f"Jamb or slab seat {obj}",
        )
        sources.update(local)
        a, b, s, *arms = tags[obj]
        i, j = log.check_hinge(s)
        require(
            i == mid[1] and j in log.nodes and xyz[i] == xyz[j], f"Spring pair {obj}"
        )
        links = [
            (left[0], left[1]),
            (left[1], left[2]),
            (right[0], right[1]),
            (right[1], right[2]),
            (i, mid[2]),
            (mid[0], j),
        ]
        for tag, ends in zip(
            [a, b, *arms], [(left[1], i), (j, right[1]), *links], strict=True
        ):
            kind = "HALF" if tag in (a, b) else "ARM"
            native = "ElasticTimoshenkoBeam" if kind == "HALF" else "elasticBeamColumn"
            require(
                log.elements[tag][:3] == (native, *ends),
                f"Replacement connection {tag}",
            )
            put(kind, tag, ends)
        put("HINGE", s, (i, j))
        rows.append(
            {
                "object": obj,
                "story": plan["story"],
                "bay": plan["bay"],
                "left_jamb": left,
                "right_jamb": right,
                "top_seats": [left[2], mid[2], right[2]],
                "bottom_mid": mid[0],
                "i": i,
                "j": j,
                "hinge": s,
                "halves": [a, b],
                "arms": arms,
                "left_wall_panels": sorted(incidence[left[1]]["PIER"]),
                "right_wall_panels": sorted(incidence[right[1]]["PIER"]),
                "mid_slab_panels": sorted(incidence[mid[2]]["FLOOR"]),
            }
        )
    require(
        len({r["j"] for r in rows}) == 100
        and len({(r["story"], r["bay"]) for r in rows}) == 100,
        "Repeated opening or spring",
    )
    return rows


def check_pairs(xyz, masters, slaves, headers):
    """Find even near duplicates on opposite sides of a rounding boundary."""
    buckets = defaultdict(list)
    expected = {tuple(sorted((r["i"], r["j"]))) for r in headers}
    contacts = {}
    close = {}
    eps = 1e-7
    for n, point in xyz.items():
        cell = tuple(math.floor(x / eps) for x in point)
        for at in itertools.product(*(range(x - 1, x + 2) for x in cell)):
            for other in buckets.get(at, ()):
                gap = math.dist(point, xyz[other])
                if gap > eps:
                    continue
                a, b = (n, other) if n in masters else (other, n)
                if a in masters and slaves.get(b) == a:
                    require(a not in contacts, f"Multiple coincident slaves of {a}")
                    contacts[a] = b
                else:
                    pair = tuple(sorted((a, b)))
                    require(pair in expected, f"Unexplained coincidence {pair}")
                    expected.remove(pair)
                close[n] = other
                close[other] = n
        buckets[cell].append(n)
    require(not expected, "Missing split node coincidence")
    return close, contacts


def reach(graph, start):
    seen = {start}
    stack = [start]
    while stack:
        neighbours = graph[stack.pop()] - seen
        seen.update(neighbours)
        stack.extend(neighbours)
    return seen


def assemble(folder, checked, data):
    mapped = json.loads((folder / m6_member_history.MAPPING).read_bytes())
    members = m6_member_history.inventory(folder, mapped)["members"]
    links = {r["tag"] for r in members if r["kind"] == "FVD"}
    headers = {
        r["object"] for r in json.loads((folder / DEMAND).read_bytes())["lintels"]
    }
    xyz = {int(n): tuple(p) for n, p in data["nodes"].items()}
    masters = {g["master_tag"]: tuple(g["master_xyz"]) for g in data["diaphragms"]}
    slaves = {
        n: g["master_tag"] for g in data["diaphragms"] for n in g["slave_node_tags"]
    }
    xyz.update(masters)
    incidence = defaultdict(lambda: defaultdict(list))
    graph = defaultdict(set)
    used, panels, vertical, types = {}, set(), [], Counter()
    counts = Counter()
    beams = defaultdict(list)
    by_object = Counter()

    def put(kind, tag, nodes):
        key = tuple(sorted(nodes))
        require(
            key not in used
            and len(set(nodes)) == len(nodes)
            and set(nodes) <= xyz.keys(),
            f"Duplicate, degenerate or missing element nodes {tag}",
        )
        used[key] = tag
        counts[kind] += 1
        types[TYPES[kind]] += 1
        for n in nodes:
            incidence[n][kind].append(tag)
        if kind not in ("BRACE", "FVD"):
            for a, b in zip(nodes, nodes[1:] + nodes[:1]):
                graph[a].add(b)
                graph[b].add(a)
        if kind in ("PIER", "COLUMN"):
            vertical.append(nodes)
        if kind == "PIER":
            panels.add(tag)

    for e in itertools.chain(data["frames"], data["shells"]):
        obj, nodes, kind = e["object"], e["nodes"], e["category"]
        if kind == "SHEAR WALL":
            if obj in headers:
                continue
            kind = "PIER"
        key = ("FRAME:" if len(nodes) == 2 else "AREA:") + obj
        tag = mapped[key][by_object[key]]
        by_object[key] += 1
        if kind == "BEAM":
            beams[obj].append(nodes)
        put("FVD" if tag in links else kind, tag, nodes)
    core = json.loads((folder / CORE).read_bytes())
    require(
        core["model_sha256"] == checked["model_sha256"]
        and sorted(panels) == sorted(core["wall_tags"]),
        "Wrong retained wall tags",
    )
    entries = openings(folder, data, mapped, xyz, incidence, put)
    require(
        dict(types) == checked["element_types"]
        and len(xyz) == checked["counts"]["native_nodes_expected"]
        and set(used.values()) == {t for a in mapped.values() for t in a},
        "Native inventory mismatch",
    )
    close, contacts = check_pairs(xyz, masters, slaves, entries)
    anchors = set(map(int, data["supports"]))
    transfer = checked["base"]["station_anchors"]
    physical = xyz.keys() - masters.keys()
    require(
        physical == reach(graph, min(anchors)),
        "Disconnected after opening replacement or diagonal-only joint",
    )
    require(
        all(
            set(map(int, v)) <= physical
            for v in [data["nodal_mass"], *data["gravity"].values()]
        ),
        "Load or mass points outside structural graph",
    )
    rounded = {n: tuple(round(t, 7) for t in p) for n, p in xyz.items()}
    paths = vertical_paths(
        rounded,
        vertical,
        anchors | transfer.keys(),
        set(itertools.chain.from_iterable(vertical)),
    )
    ends = Counter()
    for obj, chain in beams.items():
        for n in (chain[0][0], chain[-1][-1]):
            require(
                n in slaves and n in paths and paths[n][-1] in anchors,
                f"Beam end without fixed line {obj} at {n}",
            )
            ends["column" if "COLUMN" in incidence[n] else "pier"] += 1
    levels = critical(members, paths, incidence, anchors, slaves)
    singles = {n for n in physical if sum(map(len, incidence[n].values())) == 1}
    free = singles - anchors - transfer.keys()
    expected = {r["bottom_mid"] for r in entries}
    hanging = sorted(free - expected)
    rows = []
    for n in sorted(xyz):
        kind = (
            "MASTER"
            if n in masters
            else "FLOOR_SLAVE"
            if n in slaves
            else "FIXED"
            if n in anchors
            else "BASE_TIE"
            if n in transfer
            else "FREE"
        )
        rows.append(
            dict(
                node=n,
                x_m=xyz[n][0],
                y_m=xyz[n][1],
                z_m=xyz[n][2],
                role=kind,
                retained=slaves.get(n, transfer.get(n, [""])[0]),
                near_node=close.get(n, ""),
                vertical_foot=paths[n][-1] if n in paths else "",
                **{k: sorted(incidence[n].get(k, ())) for k in TYPES},
            )
        )
    metrics = {
        "elements_by_family": dict(counts),
        "structural_nodes": len(physical),
        "beam_objects": len(beams),
        "beam_end_incidence": dict(ends),
        "vertical_nodes": len(paths),
        "vertical_to_fixed": sum(p[-1] in anchors for p in paths.values()),
        "master_slave_pairs": len(contacts),
        "max_master_gap_m": max(
            (math.dist(xyz[a], xyz[b]) for a, b in contacts.items()), default=0
        ),
        "split_hinge_pairs": len(entries),
        "single_arm_bottom_nodes": len(free & expected),
        "other_unrestrained_single_element_nodes": hanging,
        "isolated_nodes_excluding_diagonals_and_mpcs": 0,
        "unexplained_coincidences": 0,
        "duplicate_elements": 0,
        "opening_bays": dict(Counter(e["bay"] for e in entries)),
        "critical": levels,
    }
    return metrics, rows, entries, members


def critical(members, paths, incidence, anchors, slaves):
    results = {}
    for story in (13, 25):
        local = [r for r in members if r["story"] == story]
        groups = defaultdict(list)
        ends = set()
        for r in local:
            for side in ("i", "j"):
                n = r["node_" + side]
                require(
                    n in slaves
                    and {"BEAM", "FLOOR"} <= incidence[n].keys()
                    and n in paths
                    and paths[n][-1] in anchors,
                    f"Unsupported level {story} node {n}",
                )
                r["path_" + side] = paths[n]
                if r["kind"] != "COLUMN":
                    ends.add(n)
                    need = "PIER" if r["core_end"] == side else "COLUMN"
                    require(need in incidence[n], f"Missing {need} at {n}")
            if r["kind"] != "COLUMN":
                groups[r["bay"]].append(r)
        for bay, pair in groups.items():
            require(
                len(pair) == 2
                and len({r[k] for r in pair for k in ("node_i", "node_j")}) == 4
                and math.dist(
                    *[
                        [(a + b) / 2 for a, b in zip(r["xyz_i"], r["xyz_j"])]
                        for r in pair
                    ]
                )
                < 1e-7,
                f"Unexpected diagonal crossing {bay}",
            )
        results[str(story)] = {
            "members": dict(Counter(r["kind"] for r in local)),
            "diagonal_nodes": len(ends),
            "pier_nodes": sum("PIER" in incidence[n] for n in ends),
            "independent_crossings": len(groups),
            "roles": dict(Counter(r["role"] for r in local if r["kind"] != "COLUMN")),
        }
    return results


def audit(root):
    checked, gravity = pair(root)
    xy = root / "XY"
    model = json.loads((xy / m6_member_history.MODEL).read_bytes())
    metrics, joints, openings, members = assemble(xy, checked, model)
    source = checked["files"]
    files = {k: v for k, v in source.items() if k != ASSEMBLY}
    for name in ("XY", "YX"):
        files[name + "/" + ASSEMBLY] = digest(root / name / ASSEMBLY)
    files["header_builder_checked"] = digest(Path(hinge.__file__))
    summary = {
        "status": "ARCHIVE_TOPOLOGY_ONLY",
        "engineering_acceptance": "NOT_VERIFIED",
        "inputs_sha256": files,
        "gravity": gravity,
        "source": checked["counts"],
        "model": metrics,
        "source_offset_policy": checked["review"],
        "base": checked["base"],
        "floors": checked["diaphragms"],
    }
    return summary, {"Joints": joints, "Openings": openings, "Transfer": members}


def note(summary, records):
    c = summary["source"]
    m = summary["model"]
    e = m["elements_by_family"]
    b = m["beam_end_incidence"]
    g = summary["gravity"]
    rows = []
    for level, r in m["critical"].items():
        x = r["members"]
        rows.append(
            f"| {level} | {x['COLUMN']} | {x['BRACE']} | {x['FVD']} | "
            f"{r['diagonal_nodes'] - r['pier_nodes']} | {r['pier_nodes']} | {r['independent_crossings']} |"
        )
    focus = []
    for r in records["Openings"]:
        if r["story"] in ("Story13", "Story25") or r["object"] in ("474", "829"):
            focus.append(
                f"| {r['story']} | {r['bay']} | {r['object']} | {r['left_jamb'][1]} | {r['i']} | "
                f"{r['j']} | {r['right_jamb'][1]} | {r['hinge']} |"
            )
    return f"""# Direct M6 · XY and YX joint connectivity

The two archives agree on the static input files and assembly checks. The graph uses
the mapped frame and retained shell tags plus a command capture from the shared
opening builder. Joint incidence is reconstructed from these files. No solver ran.

## Reachability and gravity

All {m["structural_nodes"]:,} structural nodes are reachable from one fixed support
through physical members and shell edges even when diagonal members and all constraint
links are omitted from the search. The complete inventory has {c["elements"]:,} elements,
{c["native_nodes_expected"]:,} expected nodes including {c["masters"]} masters, and
{c["equations_expected"]:,} expected free equations. The five-step archives record
{g["applied_vertical_load_kN"]:,.3f} kN downward and {g["support_vertical_reaction_kN"]:,.3f} kN
vertical reaction at frozen gravity. This checks the total only.

Of {m["vertical_nodes"]:,} wall and column nodes, {m["vertical_to_fixed"]:,} descend through
collinear member or wall edges to physical supports and the remaining
{m["vertical_nodes"] - m["vertical_to_fixed"]:,} to {c["stations"]} wall mesh stations.
There are {c["supports"]} six-DOF fixed feet. Each mesh station follows its first fixed
anchor in all six DOFs. Both anchors enter reaction recovery.

## Interfaces

* All {e["BEAM"]:,} beam segments share slab edges. The {m["beam_objects"]} beam objects
  include {c["added_beams"]} edge additions. Of their ends, {b["column"]:,} attach to columns
  and {b["pier"]} to retained piers. All reach fixed feet directly down those lines.
  The {e["COLUMN"]} column segments and the beams have no modelled end releases.
  Source rigid end offsets on {c["offset_beams"]} beams and {c["offset_columns"]} columns
  are absent from this nonlinear idealization.
* {e["FLOOR"]:,} slab and {e["PIER"]:,} retained wall panels share {c["shared_wall_nodes"]} nodes
  and {c["shared_wall_edges"]} edges. The {c["slaves"]:,} slab nodes share UX, UY and RZ
  through their floor diaphragm. Their UZ, RX and RY remain independent. Those three
  DOFs are fixed on the master only. Each master has a separate slave within
  {m["max_master_gap_m"]:.3g} m at most. Their tags must remain distinct.

| Storey | Columns | Trusses | FVD | Column end nodes | Pier end nodes | X crossings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

The two end-node columns count distinct diagonal joints per storey. Each joint shares
a beam and a floor panel. Every FVD replaces one host and spans from pier to column
or vice versa. Steel trusses join columns. Both families are axial. Their source
rotational releases are 4, 5, 6 at i and 5, 6 at j. Crossing diagonals have no common
midpoint node. No physical crossing detail can be inferred from this.

## Coupling beams and openings

Each of {e["HINGE"]} openings retains three pier nodes per jamb and three slab seats,
with the two top jamb tags counted in both groups. Each has two Timoshenko halves,
six stiff arms and a split shear spring. The coincident spring tags have a hysteretic
UZ relation and stiff elastic materials on the other five DOFs. The top middle seat
attaches to i and the lower middle station attaches to j through separate arms.

| Storey | Bay | Object | Left | i | j | Right | Hinge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(sorted(focus))}

## Exceptions and limits

The scan found {m["unexplained_coincidences"]} unexplained pairs within 1e−7 m,
{m["duplicate_elements"]} duplicate node sets and {c["hanging_nodes"]} hanging mesh nodes.
There are {m["single_arm_bottom_nodes"]} lower middle stations attached only to one arm.
Other unrestrained single-element tags are {m["other_unrestrained_single_element_nodes"]}.
Inspect the latter individually if present. Coincident tags were never merged.

The evidence supports topology only. It cannot establish stiffness rank, local
equilibrium, actual recorder histories, joint shear strength, anchorage, brace
buckling, diaphragm flexibility, reaction shares or convergence. The native counts
come from the assembly receipts. Per-element live domain interrogation was unavailable.

See [Joints.csv](Joints.csv), [Openings.csv](Openings.csv), [Transfer.csv](Transfer.csv)
and [Summary.json](Summary.json) for incidence, paths and file digests.
"""


def save(root, summary, records):
    out = root / "Window_245_345" / "JointAudit"
    require(
        out.resolve() == root.resolve() / "Window_245_345" / "JointAudit",
        "Redirected report directory",
    )
    texts = {
        "Summary.json": json.dumps(summary, indent=2, sort_keys=True, allow_nan=False)
        + "\n",
        "Report.md": note(summary, records),
    }
    for name, rows in records.items():
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: " ".join(map(str, v)) if isinstance(v, (list, tuple)) else v
                    for k, v in row.items()
                }
            )
        texts[name + ".csv"] = buffer.getvalue()
    out.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        file = out / name
        if file.exists():
            require(
                file.resolve() == out.resolve() / name
                and file.read_bytes() == text.encode("utf8"),
                f"Existing joint audit differs at {name}",
            )
            continue
        with file.open("x", encoding="utf8", newline="") as handle:
            handle.write(text)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    root = parser.parse_args().direct.resolve(strict=True)
    print(save(root, *audit(root)))
