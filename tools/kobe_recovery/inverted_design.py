"""Select and publish physical inverted V work points. [REF inverted_design.py.md]"""

import argparse
import csv
import hashlib
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

from . import diagonal_rating as rating
from .apex_projection import axes

GRID = {
    "M2": (5471, 5800, 6000),
    "M4": (5471, 6000, 6200, 6400, 6600),
    "M6": (5471, 6000, 6200, 6400),
}
LENGTH = math.hypot(3.0, 3.8)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, allow_nan=False)


def legs(plan, points, cd):
    """Map source lower ends to a real shared upper node. Keep source frame IDs for traceability."""
    pairs = defaultdict(list)
    out = []
    for src, (i, j) in zip(plan, points, strict=True):
        check(
            src["nodes"][0] == i
            and j != src["nodes"][1]
            and i != j
            and src["kind"] == "FVD",
            "Wrong leg",
        )
        key = src["storey"], src["axis"], src["bay"]
        pairs[key].append((i, j))
        out.append(
            dict(
                src,
                nodes=[i, j],
                node_i=i,
                node_j=j,
                length_m=LENGTH,
                parameters=dict(src["parameters"], Cd=cd),
            )
        )
    check(
        bool(out)
        and len({r["tag"] for r in out}) == len(out)
        and len({j for i, j in points}) == len(pairs),
        "Bad device inventory",
    )
    for ends in pairs.values():
        check(
            len(ends) == 2 and ends[0][0] != ends[1][0] and ends[0][1] == ends[1][1],
            "Expected two feet and one apex",
        )
    return out


def folder(cd):
    return "Inverted" if cd == 5471 else f"Inverted_{cd}"


def inventory(layout, home):
    base = home / "Layouts_Study/Diagonal/Apex/Bases" / layout
    stamp = read(base / "Basis.json")
    model = base / "model/OpenSees_Complete_Model_Data_V118.json"
    check(
        stamp["layout"] == layout
        and sha(model) == stamp["model"]
        and all(
            sha(base / f) == stamp["artifacts"][f]
            for f in ("Plan.json", "Midpoints.json", "Modes.npz")
        ),
        "Changed structure",
    )
    plan = read(base / "Plan.json")
    points = read(base / "Midpoints.json")["Inverted"]
    check(
        plan["model_sha256"] == stamp["model"]
        and len(points) == (40 if layout == "M6" else 20)
        and axes(read(model), plan["links"])["Inverted"] == points,
        "Changed midpoint geometry",
    )
    return plan, points, sha(base / "Basis.json")


def trial(root, layout, cd, basis):
    path = root / layout / folder(cd)
    report = read(path / "Report.json")
    check(
        report["layout"] == layout
        and report["direction"] == "Inverted"
        and report["source"] == basis,
        "Wrong geometry",
    )
    points = []
    inputs = {(m["event"], m["assignment"]) for m in report["inputs"]}
    for entry, factor in zip(report["results"], (1.0, 0.85, 1.15), strict=True):
        with (path / f"Cases_{cd * factor:g}.csv").open(newline="") as f:
            rows = [
                {k: (x if k in ("event", "axis") else float(x)) for k, x in row.items()}
                for row in csv.DictReader(f)
            ]
        check(
            inputs == {(r["event"], r["axis"]) for r in rows}
            and len(inputs) == 16
            and all(
                r["cd"] == cd * factor
                and r["refinement"] <= 0.005
                and r["balance_pct"] < 0.1
                for r in rows
            ),
            "Wrong case set or integration",
        )
        env = rating.envelope(rows)
        apex = max(rows, key=lambda r: abs(r["Fz_kN"]))
        check(
            entry["cd"] == cd * factor
            and all(math.isclose(entry[k], v) for k, v in env.items())
            and entry["apex"] == apex,
            "Inconsistent envelope",
        )
        points.append(dict(env, factor=factor, apex=apex))
    bound = rating.rating(points, cd)
    return {
        "nominal": cd,
        "checks": points,
        "bound": bound,
        "eligible": rating.eligible(bound),
        "source": sha(path / "Report.json"),
    }


def choose(tests):
    clean = [x for x in tests if x["eligible"]]
    check(bool(clean), "No eligible inverted V")
    return min(clean, key=lambda x: (x["checks"][0]["drift"], x["bound"]["force"]))


def schedule(layout, home=None):
    """Read a selected study in a fresh solver process without importing a numerical runtime."""
    home = Path.cwd() if home is None else Path(home)
    check(layout in GRID, "Expected a damped layout")
    doc = read(home / "Layouts_Study/Inverted/Selected" / (layout + ".json"))
    plan, points, basis = inventory(layout, home)
    cd = doc["nominal"]
    source = home / "Layouts_Study/Diagonal/Apex"
    verified = [trial(source, layout, c, basis) for c in GRID[layout]]
    check(
        doc["layout"] == layout
        and doc["selected"] == "Inverted"
        and doc["units_per_bay"] == 2
        and doc["basis"] == basis
        and all(plan[k] == doc[k] for k in ("model_sha256", "workbook_sha256"))
        and cd in GRID[layout]
        and doc["trials"] == verified
        and cd == choose(verified)["nominal"]
        and doc["links"] == legs(plan["links"], points, cd),
        "Schedule mismatch",
    )
    return doc


def publish(layout, home):
    from . import layout_screen as s

    root = home / "Layouts_Study"
    dest = root / "Inverted"
    source = root / "Diagonal/Apex"
    plan, points, basis = inventory(layout, home)
    suite = s.load_suite(s.DEFAULT_RECORDS)
    signatures = [s.identity(source, layout, m) for m in suite.values()]
    trials = [trial(source, layout, c, basis) for c in GRID[layout]]
    selected = choose(trials)
    cd = selected["nominal"]
    target = source / layout / folder(cd)
    check(
        all(
            read(source / layout / folder(c) / "Report.json")["inputs"] == signatures
            for c in GRID[layout]
        ),
        "Wrong records",
    )
    links = legs(plan["links"], points, cd)
    doc = dict(
        plan,
        layout=layout,
        selected="Inverted",
        basis=basis,
        folder=f"Apex/{layout}/{folder(cd)}",
        nominal=cd,
        units_per_bay=2,
        links=links,
        trials=trials,
        scope="Research only. Check actual flexibility, weight and connections.",
    )
    for axis in ("XY", "YX"):
        identity = next(
            i for i in signatures if i["event"] == "Kobe" and i["assignment"] == axis
        )
        path = dest / layout / f"{layout}_Kobe_{axis}"
        path.mkdir(parents=True)
        artifacts = {}
        for f in (
            "Response.csv",
            "Storeys.csv",
            "Floors.csv",
            "Openings.csv",
            "History.npz",
        ):
            shutil.copyfile(target / axis / f, path / f)
            artifacts[f] = sha(path / f)
        with (path / "Response.csv").open(newline="") as stream:
            clock = [float(r["time_s"]) for r in csv.DictReader(stream)]
        check(
            len(clock) == 4095
            and all(abs(t - i / 100) < 1e-8 for i, t in enumerate(clock)),
            "Kobe clock",
        )
        write(
            path / "Complete.json",
            {
                "identity": identity,
                "candidate": "Inverted",
                "cd": cd,
                "artifacts": artifacts,
            },
        )
    write(dest / "Selected" / (layout + ".json"), doc)
    print(layout, cd, len(links), selected["bound"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout", choices=GRID)
    publish(p.parse_args().layout, Path.cwd())
