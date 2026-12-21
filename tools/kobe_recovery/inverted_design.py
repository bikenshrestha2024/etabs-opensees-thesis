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

COMMON = 5200
GRID = {layout: (4800, 5000, COMMON, 5471) for layout in ("M2", "M4", "M6")}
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


# A sensitivity applied only to the estimated piston speed after the history.
# No factor is applied to the ground motions or material parameters.
SPEED_SCENARIO = 1.30


def study(home, layout):
    check(layout in GRID, "Expected a damped layout")
    return Path(home) / "Layouts_Study" / "Common"


def reserve_force(test):
    """Supplemental screening demand in kN, independent of the nominal time history."""
    cases = test["checks"]
    check(
        len(cases) == 3
        and {p["factor"] for p in cases} == {1, 0.85, 1.15}
        and all(0 <= p[k] < math.inf for p in cases for k in ("speed", "force")),
        "Missing property envelope",
    )
    speed = max(p["speed"] for p in cases)
    return max(
        max(p["force"] for p in cases),
        1.15 * test["nominal"] * (SPEED_SCENARIO * speed) ** 0.4,
    )


def choose(tests, *, layout=None):
    """An individual optimum is for diagnostics only. The common study fixes the coefficient."""
    clean = [
        x
        for x in tests
        if x["eligible"]
        and (
            layout is None
            or (x["nominal"] == COMMON and reserve_force(x) <= rating.FORCE_LIMIT)
        )
    ]
    check(bool(clean), "No eligible inverted V")
    return min(clean, key=lambda x: (x["checks"][0]["drift"], x["bound"]["force"]))


def comparison(tests):
    """Choose once over all three layouts, bounding the worst centre drift."""
    check(tests.keys() == GRID.keys(), "Missing layout")
    levels = []
    for c in GRID["M2"]:
        cases = []
        for m, rows in tests.items():
            check(tuple(p["nominal"] for p in rows) == GRID[m], "Changed common grid")
            cases.append(next(p for p in rows if p["nominal"] == c))
        if all(p["eligible"] and reserve_force(p) <= rating.FORCE_LIMIT for p in cases):
            levels.append((max(p["checks"][0]["drift"] for p in cases), c))
    check(bool(levels), "No common property set")
    return min(levels)[1]


def match_grids(sets):
    """Compare physical work points, independent of the assigned element tags."""
    check(sets.keys() == GRID.keys(), "Missing layout")
    records = {}
    for m, links in sets.items():
        for r in links:
            key = (r["storey"], r["axis"], r["bay"], r["node_i"], r["node_j"])
            group = records.setdefault(key, {})
            check(m not in group, "Repeated work point")
            group[m] = r["parameters"]
    for key, group in records.items():
        check(
            (key[0] == 13 and set(group) == set(GRID))
            or (key[0] == 25 and set(group) == {"M6"}),
            "Missing work point",
        )
        check(
            all(p == group["M6"] for p in group.values()),
            "Different properties at same grid",
        )
    return records


def shared(home):
    source = home / "Layouts_Study/Diagonal/Apex"
    data = {}
    tests = {}
    sets = {}
    for m, values in GRID.items():
        plan, points, basis = inventory(m, home)
        data[m] = (plan, points, basis)
        tests[m] = [trial(source, m, c, basis) for c in values]
        sets[m] = legs(plan["links"], points, COMMON)
    check(comparison(tests) == COMMON, "Reassess common selection")
    match_grids(sets)
    check(
        all(
            r["parameters"] == sets["M2"][0]["parameters"]
            for rows in sets.values()
            for r in rows
        ),
        "Inconsistent device cards",
    )
    return data, tests


def schedule(layout, home=None):
    """Read a selected study in a fresh solver process without importing a numerical runtime."""
    home = Path.cwd() if home is None else Path(home)
    check(layout in GRID, "Expected a damped layout")
    doc = read(study(home, layout) / "Selected" / (layout + ".json"))
    data, tests = shared(home)
    plan, points, basis = data[layout]
    cd = doc["nominal"]
    verified = tests[layout]
    check(
        doc["layout"] == layout
        and doc["selected"] == "Inverted"
        and doc["units_per_bay"] == 2
        and doc["basis"] == basis
        and all(plan[k] == doc[k] for k in ("model_sha256", "workbook_sha256"))
        and cd == COMMON
        and doc["folder"] == f"Apex/{layout}/{folder(cd)}"
        and doc["trials"] == verified
        and (
            doc["piston_speed_check"] == SPEED_SCENARIO
            and doc["check_force_kN"] == reserve_force(choose(verified, layout=layout))
        )
        and cd == choose(verified, layout=layout)["nominal"]
        and doc["links"] == legs(plan["links"], points, cd),
        "Schedule mismatch",
    )
    return doc


def publish(layout, home):
    from . import layout_screen as s

    root = home / "Layouts_Study"
    dest = study(home, layout)
    source = root / "Diagonal/Apex"
    data, tests = shared(home)
    plan, points, basis = data[layout]
    suite = s.load_suite(s.DEFAULT_RECORDS)
    signatures = [s.identity(source, layout, m) for m in suite.values()]
    trials = tests[layout]
    selected = choose(trials, layout=layout)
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
    doc.update(
        piston_speed_check=SPEED_SCENARIO, check_force_kN=reserve_force(selected)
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
