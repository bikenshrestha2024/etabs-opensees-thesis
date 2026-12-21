"""Offline M0–M6 geometry explorer. [REF diagonal_view.py.md]"""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import diagonal_screen as ds
from . import inverted_design as design
from .diagonal_screen import require, s

TARGET = Path("Joint_Review/Consistency/NodePhases")
FILE = "model/OpenSees_Complete_Model_Data_V118.json"


def point(doc, node):
    return [round(v, 7) for v in doc["nodes"][str(node)]]


def bays(doc, links):
    """Collect opposing chords by their physical corners in metres."""
    devices = {r["source_frame"]: r for r in links}
    require(len(links) == len(devices), "Repeated frame in the source schedule")
    groups = defaultdict(list)
    for f in doc["frames"]:
        if f["category"] != "BRACE":
            continue
        a, b = sorted((point(doc, n) for n in f["nodes"]), key=lambda p: p[2])
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        require(
            (dx, dy) in ((0, 6), (6, 0)) and abs(b[2] - a[2] - 3.8) < 1e-6,
            "Unexpected brace dimensions",
        )
        lo = tuple(map(min, a, b))
        hi = tuple(map(max, a, b))
        groups[lo, hi].append((a, b, f))

    result = []
    for (lo, hi), pair in sorted(groups.items()):
        axis = "X" if lo[0] != hi[0] else "Y"
        k = "XY".index(axis)
        level = round(hi[2] / 3.8)
        require(
            level in (13, 25) and abs(hi[2] - 3.8 * level) < 1e-6, "Brace elevation"
        )
        require(
            len(pair) == 2 and len({tuple(p) for a, b, _ in pair for p in (a, b)}) == 4,
            "Missing opposing diagonal",
        )
        pair.sort(key=lambda row: row[0][k])
        frames = [f["object"] for _, _, f in pair]
        hosts = [devices.pop(t) for t in frames if t in devices]
        require(len(hosts) in (0, 2), "Unpaired substitution")
        if hosts:
            for row, (_, _, f) in zip(hosts, pair, strict=True):
                require(
                    row["nodes"] == f["nodes"]
                    and row["storey"] == level
                    and row["axis"] == axis
                    and row["bay"] == hosts[0]["bay"],
                    "Inconsistent damper bay",
                )
        mid = [[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z] for z in (lo[2], hi[2])]
        result.append(
            {
                "lo": list(lo),
                "hi": list(hi),
                "axis": axis,
                "level": level,
                "mid": mid,
                "label": hosts[0]["bay"] if hosts else " / ".join(frames),
                "frames": frames,
                "steel": not hosts,
            }
        )
    require(not devices, "Unmatched substitution")
    return sorted(result, key=lambda b: (b["level"], b["steel"], b["axis"], b["label"]))


def framing(doc):
    """Retain line work of the two decks bracketing each outrigger storey."""
    out = {13: [], 25: []}
    for f in doc["frames"]:
        if f["category"] not in ("BEAM", "COLUMN"):
            continue
        a, b = (point(doc, n) for n in f["nodes"])
        for level, members in out.items():
            if (level - 1) * 3.8 - 1e-6 <= min(a[2], b[2]) and max(
                a[2], b[2]
            ) <= level * 3.8 + 1e-6:
                members.append([a, b])
    return out


def screened(root, name):
    """Only the modal envelopes. The force and drift need not be simultaneous."""
    out = defaultdict(list)

    def add(kind, row):
        vals = {k: float(row[k]) for k in ("cd", "drift", "force")}
        require(
            all(math.isfinite(x) and x > 0 for x in vals.values()), "Invalid screen"
        )
        if "apex" in row:
            a = row["apex"]
            vals["vertical"] = float(a["Fz_kN"])
            vals["node"] = int(a["apex"])
            require(math.isfinite(vals["vertical"]), "Missing midpoint force")
        out[kind].append(vals)

    with (root / "Check" / name / "Ranking.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            add(r["name"], r)
    require(set(out) == set(ds.TYPES), "Missing slope")
    for kind, rows in out.items():
        require(
            sorted(r["cd"] for r in rows)
            == ([5471] if kind == "Crossed" else list(ds.SIZES)),
            "Missing size",
        )
    for shape, key in (("V", "V"), ("Inverted", "A")):
        for cd in (5471, 6000, 6200) if name == "M6" else (5471,):
            sub = shape if cd == 5471 else f"{shape}_{cd}"
            doc = s.read(root / "Apex" / name / sub / "Report.json")
            require(
                doc["layout"] == name
                and doc["direction"] == shape
                and doc["results"][0]["cd"] == cd
                and doc["source"] == s.sha(root / "Apex/Bases" / name / "Basis.json"),
                "Unexpected midpoint trial",
            )
            add(key, doc["results"][0])
    return {k: sorted(rows, key=lambda x: x["cd"]) for k, rows in out.items()}


def layout(home, name):
    base = home / "Layouts_Study/Bases" / name
    basis = s.read(base / "Basis.json")
    require(
        basis["layout"] == name
        and basis["artifacts"]["Plan.json"] == s.sha(base / "Plan.json"),
        "Changed plan",
    )
    plan = s.read(base / "Plan.json")
    domain = (
        home / TARGET / "Audit/Domain"
        if name == "M6"
        else home / "Fitted_Kobe/Inputs" / name / "Gravity"
    )
    require(s.sha(domain / FILE) == plan["model_sha256"], "Changed model")
    doc = s.read(domain / FILE)
    links = plan["links"]
    require(len(links) == s.LINKS.get(name, 0), "Source link count")
    rows = bays(doc, links)
    require(
        len(rows) == (0, 10, 10, 28, 28, 56, 56)[s.LAYOUTS.index(name)], "Brace count"
    )
    data = {"bays": rows, "frame": framing(doc), "hash": plan["model_sha256"]}
    if not links:
        return data
    path = design.study(home, name) / "Selected" / f"{name}.json"
    pick = design.schedule(name, home)
    require(
        pick["layout"] == name
        and all(pick[k] == plan[k] for k in ("model_sha256", "workbook_sha256")),
        "Selection source",
    )
    choice = "A"
    cd = pick["links"][0]["parameters"]["Cd"]
    schemes = {}
    for kind in ds.TYPES:
        _, units = ds.schedule(links, doc["nodes"], kind, cd)
        group = defaultdict(list)
        for u in units:
            group[u["source_frame"]].append(u["tag"])
        schemes[kind] = group
    reviewed = screened(home / "Layouts_Study/Diagonal", name)
    reviewed["A"] = [
        {
            "cd": item["nominal"],
            "drift": item["checks"][0]["drift"],
            "force": item["checks"][0]["force"],
            "vertical": item["checks"][0]["apex"]["Fz_kN"],
            "node": item["checks"][0]["apex"]["apex"],
            "eligible": item["eligible"],
            "reserve_short": design.reserve_force(item) > design.rating.FORCE_LIMIT,
        }
        for item in pick["trials"]
    ]
    sources = {u["source_frame"]: u for u in pick["links"]}
    for row in rows:
        if row["steel"]:
            continue
        actual = [sources[f] for f in row["frames"]]
        row["apex"] = actual[0]["node_j"]
        row["units"] = [u["tag"] for u in actual]
        require(
            all(point(doc, u["node_j"]) == row["mid"][1] for u in actual),
            "Wrong beam midpoint",
        )
    return dict(
        data,
        selected=choice,
        schemes=schemes,
        schedule=s.sha(path),
        cd=cd,
        results=reviewed,
    )


def render(data):
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    return template.replace("/*DATA*/", payload)


def publish(home):
    """Atomically refresh the private viewer after all seven sources validate."""
    target = home / TARGET / "Layouts.html"
    require(target.absolute() == target.resolve(), "Redirected output")
    html = render({name: layout(home, name) for name in s.LAYOUTS})
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=target.parent, delete=False
    ) as f:
        f.write(html)
    Path(f.name).replace(target)
    return target


if __name__ == "__main__":
    print(publish(Path.cwd()))
