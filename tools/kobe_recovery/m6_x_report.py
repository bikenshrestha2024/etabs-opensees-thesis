"""Render the M6 X-bay screen from completed receipts. No solver or web service."""

import argparse
import csv
import hashlib
import io
import json
import math
from html import escape
from itertools import product
from pathlib import Path

LAYOUTS = ("photo", "high", "low", "outer", "middle", "flank")
MAIN = ("Landers", "Northridge", "Kobe", "Kocaeli", "Chi-Chi", "Hector Mine")
EXTRA = ("Gorkha", "Loma Prieta")
REGISTER = (
    Path(__file__).resolve().parents[2]
    / "docs/ground_motions/seismomatch_20261104/matched_component_register.csv"
)
FILES = {
    "Kobe report": "M6_X_Bay_Comparison.docx",
    "Kobe workbook": "outputs/M6_XBay_Kobe/M6_XBay_Kobe.xlsx",
}
PAGE = "X_Bay_Comparison.html"


def require(ok, field):
    if not ok:
        raise ValueError(f"Missing or inconsistent X-bay data in {field}")


def read_screen(folder, baseline=None):
    suite = baseline is not None
    events = MAIN + EXTRA if suite else ("Kobe",)
    scales = (1.0,) if suite else (0.85, 1.0, 1.15)
    proof = json.loads((folder / "Receipt.json").read_bytes())
    require(
        proof["scope"] == "ELASTIC_TOWER_NONLINEAR_MAXWELL_SCREEN"
        and set(proof["bases"]) == set(LAYOUTS),
        folder,
    )
    if suite:
        require(all(proof[k] == baseline[k] for k in ("solver", "bases")), folder)
    with REGISTER.open(encoding="utf-8-sig", newline="") as f:
        reg = {(r["event"], r["component"]): r for r in csv.DictReader(f)}
    require(
        proof["motion"]
        == {e: [reg[e, c]["matched_sha256"] for c in "AB"] for e in events},
        "motion hashes",
    )
    ends = {
        e: min(float(reg[e, c]["matched_end_time_s"]) for c in "AB") for e in events
    }
    keys = set(product(events, LAYOUTS, ("XY", "YX"), scales))

    def rows(name):
        raw = (folder / (name + ".csv")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == proof[name.lower()], name)
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            event = r.get("event", "Kobe")
            key = event, r["layout"], r["axis"], float(r["C_scale"])
            require(
                key in keys
                and (
                    not suite
                    or math.isclose(float(r["duration_s"]), ends[event], abs_tol=1e-8)
                ),
                key,
            )
            v = {
                k: float(x)
                for k, x in r.items()
                if k not in ("event", "axis", "layout", "bay")
            }
            require(all(math.isfinite(x) and x >= 0 for x in v.values()), key)
            yield key, v

    cases, devices = {}, {k: {} for k in keys}
    for k, r in rows("Summary"):
        require(k not in cases and r["max_step_change_pct"] <= 0.5, k)
        cases[k] = r
    require(cases.keys() == keys, "summary coverage")
    for k, r in rows("Devices"):
        require(r["tag"].is_integer() and r["tag"] not in devices[k], k)
        devices[k][r["tag"]] = r
    for k, group in devices.items():
        require(
            len(group) == 40 and group.keys() == devices["Kobe", k[1], "XY", 1].keys(),
            k,
        )
        for field in ("force_kN", "piston_mm"):
            require(
                math.isclose(
                    cases[k]["all_" + field], max(d[field] for d in group.values())
                ),
                k,
            )
        cases[k]["speed"] = max(d["velocity_m_s"] for d in group.values())
    return proof, cases


def table(columns, rows):
    head = "".join(f"<th scope=col>{escape(c)}</th>" for c in columns.split("|"))
    body = ""
    for label, *cells in rows:
        body += f"<tr><th scope=row>{escape(label)}</th>"
        body += "".join(f"<td>{escape(str(x))}</td>" for x in cells) + "</tr>"
    return f"<div class=scroll><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def peak(r):
    return r["drift_X_pct"]


def ranking(cases, events, kobe=False):
    rows = []
    for n in LAYOUTS:
        group = [
            (e, a, r)
            for (e, name, a, c), r in cases.items()
            if name == n and e in events and c == 1
        ]
        e, a, worst = max(group, key=lambda item: peak(item[2]))
        mean = sum(
            max(peak(cases[m, n, b, 1]) for b in ("XY", "YX")) for m in events
        ) / len(events)
        y = max(r["drift_Y_pct"] for _, _, r in group)
        roof = [max(r[f"roof_{b}_mm"] for _, _, r in group) for b in "XY"]
        detail = (
            [f"{peak(cases['Kobe', n, b, 1]):.4f}" for b in ("XY", "YX")]
            if kobe
            else [f"{mean:.4f}", f"{e} {a}"]
        )
        rows.append(
            (
                peak(worst),
                [
                    n.title(),
                    f"{peak(worst):.4f}",
                    *detail,
                    f"{y:.4f}",
                    f"{roof[0]:.1f}",
                    f"{roof[1]:.1f}",
                ],
            )
        )
    rows.sort()
    val, row = rows[0]
    cols = "X in XY|X in YX" if kobe else "Mean X|Governing pair"
    return (
        f"<p class=lead><strong>{row[0]}</strong> has the lowest worst X drift "
        f"at <b>{val:.4f}%</b>. {rows[1][1][0]} follows at {rows[1][0]:.4f}%.</p>"
        + table(
            f"Layout|Worst X|{cols}|Worst Y|Roof X, mm|Roof Y, mm", [r for _, r in rows]
        )
    )


def matrix(cases, events):
    rows = []
    for e in events:
        values = [max(peak(cases[e, n, a, 1]) for a in ("XY", "YX")) for n in LAYOUTS]
        rows.append(
            [
                e,
                *[f"{v:.4f}" for v in values],
                LAYOUTS[values.index(min(values))].title(),
            ]
        )
    return table("Record|" + "|".join(n.title() for n in LAYOUTS) + "|Lowest X", rows)


def devices(cases):
    rows = []
    for n in LAYOUTS:
        runs = [r for (_, name, _, _), r in cases.items() if name == n]
        force = max(
            max(r["all_force_kN"] for r in runs),
            5471 * 1.15 * max(r["speed"] for r in runs) ** 0.4,
        )
        stroke = max(r["all_piston_mm"] for r in runs) + 10
        energy = [cases["Kobe", n, b, 1]["X_energy_kJ"] / 1000 for b in ("XY", "YX")]
        rows.append(
            [
                n.title(),
                f"{energy[0]:.2f}",
                f"{energy[1]:.2f}",
                f"{force:,.1f}",
                f"{stroke:.1f}",
                "Exceeds" if force > 3000 or stroke > 125 else "Within",
            ]
        )
    return table("Layout|XY, MJ|YX, MJ|Force, kN|Stroke, mm|Limits", rows)


STYLE = """body{max-width:1060px;margin:2rem auto;padding:0 1rem;color:#18364a;background:#fff;
font:16px/1.5 system-ui}nav{display:flex;gap:1.5rem;flex-wrap:wrap}a,b,strong{color:#00675d}
h1,h2,h3{line-height:1.2;margin:1.2em 0 .4em}h1{font-size:clamp(1.8rem,4vw,2.7rem)}
p{max-width:90ch;margin:.6em 0}.lead{font-size:1.13rem}.scroll{overflow:auto;margin:1em 0}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:.48em .8em;text-align:right;white-space:nowrap;border-bottom:1px solid #d6e2e7}
thead{background:#19374c;color:white}th:first-child{text-align:left}tbody tr:nth-child(even){background:#f1f6f8}
tbody tr:hover{background:#e3f2ee}.lead+.scroll tbody tr:first-child{background:#d6efea;font-weight:650}
aside{border-left:4px solid #b87826;background:#fff7e5;padding:.7rem 1rem;margin:1.5em 0}
footer{border-top:1px solid #cedbe1;padding-top:1em;margin-top:2em;font-size:.92rem}
@media print{body{font-size:10pt}nav{display:none}table{break-inside:avoid}h2,h3{break-after:avoid}}"""


def render(root):
    root = root.resolve(strict=True)
    x = root / "XBayCheck"
    proof, kobe = read_screen(x / "Bays/Screen6")
    suite = x / "Bays/Suite6"
    section = "<p>Awaiting a completed Suite6 receipt. Only Kobe is shown.</p>"
    if (suite / "Receipt.json").is_file():
        _, records = read_screen(suite, proof)
        for k, r in kobe.items():
            if k[-1] == 1:
                require(all(math.isclose(records[k][v], n) for v, n in r.items()), k)
        section = f"""<h2>Six main records</h2>
<p>Worst X is the largest peak across all twelve orientations. Mean X averages the larger
of XY and YX for each record. Roof and Y peaks may occur in different runs.</p>
{ranking(records, MAIN)}
<h3>Peak X drift by record (%)</h3>{matrix(records, MAIN)}
<aside><strong>Sensitivity only</strong> · Excluded from the ranking. Gorkha’s 322.940 s pair
requires source provenance review. Loma Prieta stops at the common 39.975 s end,
trimming component B from 39.980 s.</aside>{matrix(records, EXTRA)}"""
    links = "".join(
        f'<a href="../../XBayCheck/{path}">{label}</a>'
        for label, path in FILES.items()
        if (x / path).is_file() and (x / path).resolve() == x / path
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>M6 · X-bay comparison</title><style>{STYLE}</style>
<nav><a href="Level_Layout.html">← Level layout</a>{links}</nav>
<h1>M6 · X-direction damper placement</h1>
<p>Elastic tower comparison with nonlinear Maxwell dampers. Separate from the live
nonlinear tower runs. These results support further testing only.</p>
<p>Rankings use peak floor-centre interstorey drift (%) at nominal damping.
XY and YX swap the two horizontal components. Lower drift ranks first.</p>
{section}
<h2>Kobe · 40.94 s</h2>{ranking(kobe, ("Kobe",), True)}
<h3>Energy and device limits under Kobe</h3>
<p>Energy sums the 16 X dampers at nominal C. Checks span all 40 devices, both orientations
and 85%, 100% and 115% of C. Checked force is the larger of peak force and
1.15 C × peak piston speed<sup>0.4</sup>. Stroke includes a 10 mm allowance.
Limits are 3,000 kN and 125 mm.</p>{devices(kobe)}
<h2>How the bays change</h2>
<p>Each choice replaces two steel diagonals per bay with dampers. At storey 13,
Photo retains the belt steel. Changing from Photo restores eight X outrigger diagonals
and replaces eight belt diagonals. Storey 25 uses the roof cap. All 24 Y devices stay in place.</p>
{table("Layout|Storey 13|Storey 25", [(n.title(), *map(BAYS.get, ends)) for n, ends in PATTERNS.items()])}
<footer>OpenSees gravity-loaded elastic modes (96) · 2.5% modal damping · 2.5 and 1.25 ms steps.
Maxwell spring 362,478.461 kN/m, C = 5,471 kN/(m/s)<sup>0.4</sup>.
<p>Background on <a href="https://global.ctbuh.org/resources/papers/download/320-worlds-tallest-steel-shear-walled-building.pdf#page=4">belt trusses</a>
and <a href="https://doi.org/10.24200/sci.2018.20691">diagonal dampers</a>.</p></footer></html>"""


BAYS = {
    "photo": "BC + FG on 3, 4",
    "outer": "AB + GH on 3, 4",
    "middle": "CD + DF on 2, 5",
    "flank": "BC + FG on 2, 5",
}
PATTERNS = {name: (name, name) for name in BAYS}
PATTERNS.update(high=("photo", "outer"), low=("outer", "photo"))


def publish(root):
    root = root.resolve(strict=True)
    target = root / "Step_Trials/Direct" / PAGE
    require(
        target.resolve() == target and (target.parent / "Level_Layout.html").is_file(),
        target,
    )
    page = render(root)
    target.write_text(page, encoding="utf-8")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("load_path", type=Path)
    print(publish(parser.parse_args().load_path))
