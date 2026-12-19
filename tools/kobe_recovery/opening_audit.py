"""Review the actual floor polygons and effective masses for all layouts."""

from pathlib import Path
import csv, math
from collections import Counter
from mode_audit import write, read, digest, check


def inspect(home):
    with (home / "Mode_Contributions.csv").open(encoding="utf-8-sig") as f:
        table = list(csv.DictReader(f))
    rows = []
    for i in range(7):
        k = f"M{i}"
        case = home / "Layouts" / k
        source = read(case / "OpenSees_Element_Connectivity.json")
        xyz = {x["opensees_node_tag"]: x["coordinates_m"] for x in source["node_map"]}
        members = source["elements"]
        panels = read(case / "OpenSees_Complete_Model_Data_V118.json")
        points = panels["nodes"]
        floors = [r for r in panels["shells"] if r["category"] == "FLOOR"]
        walls = [r for r in panels["shells"] if r["category"] == "SHEAR WALL"]
        tags = lambda group: {n for c in group for n in c["nodes"]}
        interior = tags(floors) & tags(walls)
        check(len(interior) == 1025, "shared interface count")
        counts = Counter()
        edge_nodes = set()
        groups = set()
        for e in members:
            p = [xyz[n] for n in e["node_tags"]]
            for x in (8, 16):
                if e["category"] == "FLOOR":
                    for a, b in zip(p, p[1:] + p[:1]):
                        if a[0] == b[0] == x and sorted((a[1], b[1])) == [6, 12]:
                            counts["source"] += 1
                            groups.add((x, round(a[2], 6)))
                elif e["category"] in ("BEAM", "SHEAR WALL"):
                    if (
                        all(v[0] == x for v in p)
                        and min(v[1] for v in p) < 12
                        and max(v[1] for v in p) > 6
                    ):
                        counts["line_support"] += 1
        for cell in floors:
            ns = cell["nodes"]
            for a, b in zip(ns, ns[1:] + ns[:1]):
                x, y, z = points[str(a)]
                u, v, w = points[str(b)]
                if (
                    x == u
                    and (x, round(z, 6)) in groups
                    and min(y, v) >= 6
                    and max(y, v) <= 12
                ):
                    counts["segments"] += 1
                    for n in [a, b]:
                        if 6 < points[str(n)][1] < 12:
                            edge_nodes.add(n)
        check(
            len(groups) == 50
            and counts["source"] == 50
            and counts["segments"] == 300
            and len(edge_nodes) == 250,
            "Opening shape",
        )
        check(
            not counts["line_support"]
            and not edge_nodes & (tags(panels["frames"]) | tags(walls)),
            "Check line attachments",
        )
        a = [
            x
            for x in table
            if x["layout"] == k and x["basis"] == "layout" and x["axis"] == "Y"
        ]
        check(len(a) == 96, "Incomplete participation")
        j = max(range(40, 96), key=lambda j: float(a[j]["gain_pp"]))
        rows.append(
            dict(
                layout=k,
                FVDs=a[0]["FVDs"],
                Y_40=float(a[39]["cumulative_pct"]),
                Y_96=float(a[-1]["cumulative_pct"]),
                first_90=next(x["mode"] for x in a if float(x["cumulative_pct"]) >= 90),
                band_count_6p70_to_6p75=sum(6.70 < float(x["Hz"]) < 6.75 for x in a),
                gain_41_to_prepeak_pp=math.fsum(float(x["gain_pp"]) for x in a[40:j]),
                next_peak=j + 1,
                peak_Hz=a[j]["Hz"],
                gain_pp=float(a[j]["gain_pp"]),
                shared_wall_floor_tags=len(interior),
                source_free_edges=counts["source"],
                mesh_edge_segments=counts["segments"],
                interior_edge_nodes=len(edge_nodes),
                connectivity_sha256=digest(case / "OpenSees_Element_Connectivity.json"),
            )
        )
        del panels, floors, walls, points
    write(home / "Y_Opening_Audit.csv", rows)
    return rows


if __name__ == "__main__":
    import sys

    inspect(Path(sys.argv[1]))
