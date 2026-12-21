"""Mirror one leg across opposite bays on the checked modal basis. [REF mirror_compare.py.md]"""

import argparse
import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import diagonal_rating as bounds
from . import diagonal_screen as ds
from . import inverted_design as design

s = ds.s
ROOT = Path("Joint_Review/Consistency/NodePhases/Mirrored")
SHAPES = tuple("Single" + pattern for pattern in ds.PATTERNS)
CONTROL = "Inverted"


def cases(previous=False):
    for model in s.LINKS:
        for shape in SHAPES:
            yield model, shape
    if previous:
        yield "M6", CONTROL


def coefficient(shape, previous=False):
    s.require(shape in (*SHAPES, CONTROL), "Unknown control")
    if not previous:
        s.require(shape in SHAPES, "Active study has one size only")
        return design.COMMON
    return s.CD / 2 if shape == CONTROL else s.CD


def check_control(control, plan, baseline, source):
    s.require(
        plan == source
        and all(
            key in control and np.array_equal(control[key], values)
            for key, values in baseline.items()
        ),
        "Different control basis or source model",
    )


@lru_cache(maxsize=4)
def inputs(model, control):
    if control:
        plan, points, _ = design.inventory(model, Path.cwd())
        basis = ds.ROOT / "Apex"
        modes, links = s.basis(basis, model)
        s.require(links == plan["links"], "Different plan")
        baseline, _, _, source, _ = inputs(model, False)
        check_control(modes, plan, baseline, source)
        units = design.legs(links, points, coefficient(CONTROL, True))
        return dict(modes, axial=modes["Inverted"]), units, {}, plan, basis
    return (*ds.inputs(model), s.ROOT)


def prepare(model, shape, suite, previous=False):
    s.require((model, shape) in cases(previous), "Unregistered pattern")
    modes, links, nodes, plan, basis = inputs(model, shape == CONTROL)
    if shape == CONTROL:
        indices = list(range(len(links)))
        units = links
    else:
        indices, units = ds.schedule(links, nodes, shape, coefficient(shape, previous))
    s.require(
        len(units) == (s.LINKS[model] if shape == CONTROL else s.LINKS[model] // 2),
        "Wrong count",
    )
    identity = {
        "model": model,
        "shape": shape,
        "nominal": coefficient(shape, previous),
        "units": units,
        "model_sha256": plan["model_sha256"],
        "workbook_sha256": plan["workbook_sha256"],
        "records": [s.identity(basis, model, m) for m in suite.values()],
        "driver": s.sha(Path(ds.__file__)),
        "K": s.K,
        "alpha": 0.4,
    }
    return identity, modes, indices


def run(part, previous=False):
    suite = s.load_suite(s.DEFAULT_RECORDS)
    for i, (model, shape) in enumerate(cases(previous)):
        if i % 2 != part:
            continue
        key, modes, indices = prepare(model, shape, suite, previous)
        path = (ROOT if previous else ROOT / "Common") / (model + "_" + shape)
        path.mkdir(parents=True)
        for factor in s.SCALES:
            rows = []
            for m in suite.values():
                row, _, _ = ds.run(
                    modes, indices, m, key["nominal"] * factor, refine=True
                )
                rows.append(dict(factor=factor, **row))
            f = path / f"Cases_{factor}.csv"
            s.csv_table(f, rows)
            print(
                model,
                shape,
                factor,
                round(max(x["drift"] for x in rows), 6),
                flush=True,
            )
        design.write(
            path / "Trial.json",
            {
                "identity": key,
                "artifacts": {f.name: s.sha(f) for f in path.glob("Cases_*.csv")},
            },
        )


def envelopes(rows, records, cd):
    s.require(len(rows) == 48 and 0 < cd < float("inf"), "Incomplete comparison")
    peaks = {}
    for scale in s.SCALES:
        group = [r for r in rows if r["factor"] == scale]
        s.require(
            {(r["event"], r["axis"]) for r in group} == records, "Unexpected motions"
        )
        s.require(
            all(
                r["cd"] == cd * scale
                and 0 <= r["refinement"] <= 0.005
                and 0 <= r["balance_pct"] < 0.1
                and 0 <= r["work"] < float("inf")
                for r in group
            ),
            "Check inputs, refinement and balance",
        )
        peaks[scale] = dict(factor=scale, **bounds.envelope(group))
    nominal = peaks[1.0]
    limit = bounds.rating(list(peaks.values()), cd)
    reserve = design.reserve_force({"checks": list(peaks.values()), "nominal": cd})
    return {
        "reserve_kN": reserve,
        "drift_pct": nominal["drift"],
        "mean_drift_pct": nominal["mean_drift"],
        "roof_mm": nominal["roof"],
        "base_kN": nominal["base"],
        "accel_m_s2": nominal["accel"],
        "nominal_kN": nominal["force"],
        "bound_kN": limit["force"],
        "travel_mm": limit["stroke"],
        "eligible": bounds.eligible(limit) and reserve <= bounds.FORCE_LIMIT,
        "max_balance_pct": max(r["balance_pct"] for r in rows),
        "refinement_pct": 100 * max(r["refinement"] for r in rows),
    }


def collect(previous=False):
    suite = s.load_suite(s.DEFAULT_RECORDS)
    summaries = []
    for model, shape in cases(previous):
        key, _, _ = prepare(model, shape, suite, previous)
        path = (ROOT if previous else ROOT / "Common") / (model + "_" + shape)
        receipt = s.read(path / "Trial.json")
        s.require(receipt["identity"] == key, "Changed comparison inputs")
        rows = []
        for scale in s.SCALES:
            f = path / f"Cases_{scale}.csv"
            s.require(
                receipt["artifacts"][f.name] == s.sha(f), "Changed comparison results"
            )
            with f.open(encoding="utf-8", newline="") as stream:
                for raw in csv.DictReader(stream):
                    row = {
                        k: (v if k in ("event", "axis") else float(v))
                        for k, v in raw.items()
                    }
                    s.require(row["factor"] == scale, "Incorrect scale")
                    rows.append(row)
        result = envelopes(rows, set(suite), key["nominal"])
        kobe = {
            f"kobe_{r['axis']}_pct": r["drift"]
            for r in rows
            if r["event"] == "Kobe" and r["factor"] == 1.0
        }
        summaries.append(
            dict(
                model=model,
                shape=shape,
                count=len(key["units"]),
                cd=key["nominal"],
                **result,
                **kobe,
            )
        )
    return summaries


def row_html(r, previous=False):
    model, shape = r["model"], r["shape"]
    path = ("" if previous else "Common/") + model + "_" + shape
    label = {
        "SingleIn": "X in · Y in",
        "SingleOut": "X out · Y out",
        "SingleXY": "X in · Y out",
        "SingleYX": "X out · Y in",
        CONTROL: "Inverted V control",
    }[shape]
    view = "A" if shape == CONTROL else shape
    status = "Within" if r["eligible"] else "Over"
    links = " ".join(
        f'<a href="{path}/Cases_{k}.csv">{k:g}×</a>' for k in sorted(s.SCALES)
    )
    return f"""<tr><th>{model}</th><td><a href="../Layouts.html#{model}-{view}">{label}</a></td>
    <td>{r["count"]} × {r["cd"]:g}</td><td>{r["drift_pct"]:.4f}</td>
    <td>{r["kobe_XY_pct"]:.4f}</td><td>{r["kobe_YX_pct"]:.4f}</td>
    <td>{r["bound_kN"]:,.1f}</td><td>{r["reserve_kN"]:,.1f}</td><td>{r["travel_mm"]:.2f}</td>
    <td class="{status}">{status}</td><td>{links} <a href="{path}/Trial.json">Inputs</a></td></tr>"""


def publish(previous=False):
    results = collect(previous)
    file = "Previous.csv" if previous else "Summary.csv"
    page = "Previous.html" if previous else "index.html"
    label = "Earlier sizes" if previous else f"Common C = {design.COMMON:,}"
    description = (
        "The last row splits the earlier single coefficient equally across two legs."
        if previous
        else "Each single uses the same coefficient as one active inverted V leg. The active bay has two devices."
    )
    other = ROOT / ("index.html" if previous else "Previous.html")
    backlink = (
        f'<a href="{other.name}">{"Current C" if previous else "Earlier sizes"}</a>'
        if other.exists()
        else ""
    )
    s.csv_table(ROOT / file, results)
    peak = max(r["refinement_pct"] for r in results)
    body = "".join(row_html(r, previous) for r in results)
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Mirrored single dampers · M2, M4 and M6</title>
    <style>body{{font:16px/1.55 system-ui;color:#19344a;max-width:1280px;margin:3% auto;padding:0 1.3rem}}
    div{{overflow:auto}}table{{border-collapse:collapse;font-size:.92rem;width:100%;white-space:nowrap}}
    th,td{{padding:.55rem .65rem;text-align:right;border-bottom:1px solid #cbdadd}}td:nth-child(2){{text-align:left}}
    thead{{background:#173b51;color:white}}tr:nth-child(even){{background:#eff7f7}}
    a,.Within{{color:#006958}}.Over{{color:#a93a09;font-weight:700}}a{{text-underline-offset:3px;margin-right:.4rem}}
    p{{max-width:86ch}}nav{{display:flex;flex-wrap:wrap;gap:1rem}}h1{{line-height:1.2}}</style>
    <nav><a href="../Layouts.html">3D layouts</a><a href="../Inverted.html">Inverted V sizing</a>
    <a href="{file}">Download all measures</a>{backlink}</nav>
    <h1>Mirrored single dampers · {label}</h1>
    <p>Each opposing bay carries one leg. For X in, the upper pins point towards the core
    on grids 3 and 4, with / in B–C and \\ in F–G. X out reverses both slopes. Y follows the same rule.
    Select a pattern for its 3D geometry. Use the coefficients in this table for this comparison.</p>
    <p><b>Screening only.</b> Each row covers eight events in both component orders at three properties.
    Drift is the largest absolute interstorey drift at the centre in either direction at nominal C.
    The two Kobe columns isolate that record. {description}</p>
    <div><table><thead><tr><th>Model</th><th>Upper pins</th><th>Legs × C</th><th>Suite %</th>
    <th>Kobe XY %</th><th>Kobe YX %</th><th>Bound kN</th><th>Speed test kN</th><th>Travel mm</th><th>Limits</th><th>Histories · CSV</th>
    </tr></thead><tbody>{body}</tbody></table></div>
    <h2>How to read the limits</h2>
    <p>The provisional limits per leg are {bounds.FORCE_LIMIT:,.0f} kN and ±{bounds.STROKE_LIMIT:g} mm.
    Force takes the larger of peak force and 1.15 C times peak piston speed to the power 0.4,
    across all three property sets. Every layout also checks the force at 1.30 times peak piston speed.
    Both force checks and the travel limit must hold. Travel includes {bounds.ALLOWANCE:g} mm allowance.
    C uses kN·(s/m)<sup>0.4</sup>. The series stiffness is {s.K:,.1f} kN/m per leg.</p>
    <p>The model uses 96 fixed modes and nonlinear Maxwell devices. Peak checks changed by at most
    {peak:.4f}% when the step limit fell from 2.5 to 1.25 ms. The CSV files contain one row
    of peaks per history. The summary includes roof displacement, base shear and acceleration.
    These results leave nonlinear wall and frame response, connections, support stiffness and device qualification open.</p></html>"""
    (ROOT / page).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["first", "second", "publish"])
    parser.add_argument(
        "--previous",
        action="store_true",
        help="Reproduce the earlier independent sizing controls",
    )
    args = parser.parse_args()
    action = args.action
    if action == "publish":
        publish(args.previous)
    else:
        run(int(action == "second"), args.previous)
