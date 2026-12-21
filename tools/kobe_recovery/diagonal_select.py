"""Rank, re-size and refine the non-crossing diagonal screen. [REF diagonal_select.py.md]"""

import argparse
import json
from pathlib import Path

from . import diagonal_screen as ds
from . import layout_sizing
from .diagonal_screen import require, s


def envelope(rows):
    keys = ("drift", "roof", "base", "accel", "force", "speed", "stroke", "balance_pct")
    require(
        len({(r["event"], r["axis"]) for r in rows}) == len(rows) == 16
        and all(0 <= r[k] < float("inf") for r in rows for k in keys),
        "Incomplete envelope",
    )
    return dict(
        mean_drift=sum(r["drift"] for r in rows) / len(rows),
        **{k: max(r[k] for r in rows) for k in keys},
    )


def eligible(record):
    return record["force"] <= ds.LIMIT and record["stroke"] <= ds.STROKE


def rating(rows, cd):
    require(
        len(rows) == 3 and {r["factor"] for r in rows} == {1.0, 0.85, 1.15},
        "Missing coefficient extremes",
    )
    limit = max(
        max(r["force"] for r in rows), 1.15 * cd * max(r["speed"] for r in rows) ** 0.4
    )
    stroke = max(r["stroke"] for r in rows) + layout_sizing.ALLOWANCE
    return {"force": limit, "stroke": stroke}


def ranking(folder, layout, plan, suite):
    table = []
    receipts = [s.identity(s.ROOT, layout, m) for m in suite.values()]
    for name in ds.TYPES:
        doc = s.read(folder / (name + ".json"))
        require(
            doc["model"] == plan["model_sha256"]
            and doc["layout"] == layout
            and doc["name"] == name
            and doc["inputs"] == receipts
            and doc["driver"] == s.sha(Path(ds.__file__)),
            "Changed search",
        )
        for cd in (5471,) if name == "Crossed" else ds.SIZES:
            rows = [r for r in doc["rows"] if r["cd"] == cd]
            require(
                {(r["event"], r["axis"]) for r in rows} == set(suite), "Wrong events"
            )
            table.append(dict(name=name, count=doc["size"], cd=cd, **envelope(rows)))
    return sorted(table, key=lambda r: (r["drift"], r["mean_drift"], r["force"]))


def select(layout, root):
    modal, links, nodes, plan = ds.inputs(layout)
    suite = s.load_suite(s.DEFAULT_RECORDS)
    ranked = ranking(root / "Search" / layout, layout, plan, suite)
    out = root / "Check" / layout
    out.mkdir(parents=True)
    s.csv_table(out / "Ranking.csv", ranked)
    attempts = []
    for row in ranked:
        name, cd = row["name"], row["cd"]
        if name == "Crossed" or not eligible(row):
            continue
        indices, units = ds.schedule(links, nodes, name, cd)
        case = out / f"{name}_{cd}"
        case.mkdir()
        for factor in (1.15, 0.85, 1.0):
            summaries = []
            devices = []
            for m in sorted(suite.values(), key=lambda x: x.event != "Kobe"):
                summary, res, modes = ds.run(
                    modal, indices, m, cd * factor, refine=True
                )
                summaries.append(summary)
                for j, unit in enumerate(units):
                    devices.append(
                        {
                            "event": m.event,
                            "axis": m.orientation,
                            "tag": unit["tag"],
                            "bay": unit["bay"],
                            "storey": unit["storey"],
                            "cd": cd * factor,
                            "force_kN": res[5][j],
                            "piston_mm": 1000 * res[6][j],
                            "speed_mps": res[7][j],
                            "work_kJ": res[8][j],
                        }
                    )
                if factor == 1 and m.event == "Kobe":
                    folder = case / s.case_id(layout, m)
                    folder.mkdir()
                    s.csv_table(folder / "Storeys.csv", s.export(folder, m, modes, res))
                    meta = {
                        "identity": s.identity(s.ROOT, layout, m),
                        "candidate": name,
                        "cd": cd,
                        "artifacts": {p.name: s.sha(p) for p in folder.iterdir()},
                    }
                    (folder / "Complete.json").write_text(
                        json.dumps(meta, indent=2, allow_nan=False)
                    )
            stat = envelope(summaries)
            attempts.append(
                dict(
                    candidate=name,
                    nominal=cd,
                    factor=factor,
                    refinement=max(r["refinement"] for r in summaries),
                    **stat,
                )
            )
            s.csv_table(case / f"Envelope_{factor}.csv", summaries)
            s.csv_table(case / f"Devices_{factor}.csv", devices)
            print(layout, name, cd, factor, round(stat["force"]), flush=True)
            if (
                not eligible(stat)
                or 1.15 * cd * stat["speed"] ** 0.4 > ds.LIMIT
                or stat["stroke"] + layout_sizing.ALLOWANCE > ds.STROKE
            ):
                break
        else:
            require(eligible(rating(attempts[-3:], cd)), "Review hardware allowance")
            chosen = dict(
                plan,
                layout=layout,
                selected=name,
                units_per_bay=len(units) // (len(links) // 2),
                links=units,
                checks=attempts,
                driver=s.sha(Path(__file__)),
                folder=str(case.relative_to(root).as_posix()),
                scope="Elastic structure, nonlinear Maxwell links. Research trial only.",
            )
            dest = root / "Selected"
            dest.mkdir(exist_ok=True)
            with (dest / f"{layout}.json").open("x") as f:
                json.dump(chosen, f, indent=2, allow_nan=False)
            return
    raise ValueError("No qualifying trial")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout", choices=s.LINKS)
    select(p.parse_args().layout, ds.ROOT)
