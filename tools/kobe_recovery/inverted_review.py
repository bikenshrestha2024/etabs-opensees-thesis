"""Active inverted V designs, local observations and separate tower pilots. [REF inverted_review.py.md]"""

import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

from .inverted_design import GRID, check, choose, read, schedule, sha
from .nodal_review import LINK, STYLE, link, nanoseconds, paired, table, unchanged


def sizes(home):
    plans = []
    tests = []
    for m in GRID:
        folder = home / "Layouts_Study/Inverted"
        doc = schedule(m, home)
        row = choose(doc["trials"])
        stamp = read(folder / m / "Demands.json")
        check(
            stamp["schedule"] == sha(folder / "Selected" / (m + ".json"))
            and all(
                sha(folder / m / f) == stamp["artifacts"][f]
                for f in ("Apex.csv", "Schedule.csv", "Devices.csv")
            ),
            "Changed leg demands",
        )
        for axis in ("XY", "YX"):
            path = folder / m / f"{m}_Kobe_{axis}"
            receipt = read(path / "Complete.json")
            check(
                receipt["candidate"] == "Inverted"
                and receipt["cd"] == doc["nominal"]
                and receipt["identity"]["event"] == "Kobe"
                and receipt["identity"]["assignment"] == axis
                and receipt["artifacts"]["Response.csv"] == sha(path / "Response.csv"),
                "Changed Kobe screen",
            )
        url = f"../../../Layouts_Study/Inverted/{m}/"
        plans.append(
            (
                link("Layouts.html#" + m + "-A", m),
                link(url + "Schedule.csv", str(len(doc["links"]))),
                doc["nominal"],
                f"{row['checks'][0]['drift']:.4f}",
                link(url + "Devices.csv", f"{row['bound']['force']:,.1f}"),
                f"{row['bound']['stroke']:.2f}",
                link(url + "Apex.csv", f"{stamp['maximum_apex_vertical_kN']:,.1f}"),
                *(
                    link(url + m + "_Kobe_" + axis + "/Response.csv", axis)
                    for axis in ("XY", "YX")
                ),
            )
        )
        for point in doc["trials"]:
            r = point["checks"][0]
            tests.append(
                (
                    m,
                    point["nominal"],
                    f"{r['drift']:.4f}",
                    f"{r['roof']:.1f}",
                    f"{r['base']:,.0f}",
                    f"{r['force']:,.0f}",
                    f"{point['bound']['force']:,.1f}",
                    "Selected"
                    if point == row
                    else ("Within" if point["eligible"] else "Over limit"),
                )
            )
    return plans, tests


def cuts(root, selected):
    results = []
    for axis in ("XY", "YX"):
        previous = None
        for n in (4, 8, 16):
            sub = f"../KobeReversal/Inverted/{axis}_{n}/"
            folder = root / sub
            if not (folder / "Report.json").exists():
                continue
            r = read(folder / "Report.json")
            d = read(folder / "Damping.json")
            check(
                d["selection"] == selected
                and r["complete"]
                and r["balanced"]
                and r["axis"] == axis
                and r["divisions"] == n
                and r["sha256"] == sha(folder / "History.csv"),
                "Unverified local test",
            )
            with (folder / "History.csv").open(newline="") as f:
                rows = {
                    nanoseconds(float(x["t"])): {
                        k: float(x[k])
                        for k in (
                            "drift_pct",
                            "apex_Fz_kN",
                            "n4860_error_kN",
                            "h462_kN",
                            "h710_kN",
                            "link105009_kN",
                            "link105010_kN",
                        )
                    }
                    for x in csv.DictReader(f)
                }
            check(len(rows) == r["states"] and max(rows) == 3600000000, "Local clock")
            diff = ["—"] * 3
            if previous:
                a = paired(previous, rows)
                high = [
                    t
                    for t in set(previous) & set(rows)
                    if min(rows[t]["drift_pct"], previous[t]["drift_pct"]) >= 0.30
                ]
                dev = max(
                    abs(rows[t][k] - previous[t][k])
                    for k in ("link105009_kN", "link105010_kN")
                    for t in high
                )
                diff = [f"{a[3]:.4f}", f"{a[6]:.4f}", f"{dev:.5f}"]
            results.append(
                (
                    link(sub + "History.csv", axis),
                    10 / n,
                    r["retries"],
                    f"{r['peak_drift_pct']:.4f}",
                    f"{max(abs(x['apex_Fz_kN']) for x in rows.values()):.2f}",
                    f"{max(abs(x['n4860_error_kN']) for x in rows.values()):.3g}",
                    *diff,
                )
            )
            previous = rows
    return results


def tower(root, selected):
    entries = []
    folder = root / "Inverted"
    if (folder / "Report.json").is_file():
        r = read(folder / "Report.json")
        check(
            r["schedule_sha256"] == selected
            and r["status"] == "SCREEN_COMPLETE"
            and unchanged(r["refresh"]),
            "Check preload",
        )
        for phase in r["phases"]:
            check(
                phase["csv_sha256"] == sha(folder / phase["csv"])
                and not phase["failures"],
                "Check preload phase",
            )
            entries.append(
                (
                    link("Inverted/" + phase["csv"], phase["name"]),
                    f"{phase['nodes']:,}",
                    "Gravity",
                    f"{phase['max_force_kN']:.3g}",
                    f"{phase['max_moment_kNm']:.3g}",
                    "Unchanged",
                )
            )
    for axis in ("XY", "YX"):
        p = root / "InvertedDynamic1" / axis
        if not (p / "Report.json").exists():
            entries.append((axis, "—", "Unverified", "—", "—", "Pending"))
            continue
        r = read(p / "Report.json")
        check(
            r["axis"] == axis
            and not r["changed"]
            and not r["full_record"]
            and [x["t"] for x in r["rows"]] == [0.01, 0.02, 0.03]
            and r["selection"]["schedule_sha256"] == selected
            and unchanged(r["refresh"])
            and r["nodes_sha256"] == sha(p / "Nodes.csv"),
            "Check tower pilot",
        )
        entries.append(
            (
                link(f"InvertedDynamic1/{axis}/Report.json", axis),
                link(f"InvertedDynamic1/{axis}/Nodes.csv", "Nodes"),
                f"{r['rows'][-1]['t']:.3f} s",
                f"{max(x['force_kN'] for x in r['rows']):.3g}",
                f"{max(x['moment_kNm'] for x in r['rows']):.3g}",
                "Unchanged",
            )
        )
    return entries


def main(home):
    root = home / "Joint_Review/Consistency/NodePhases"
    plans, tests = sizes(home)
    selected = sha(home / "Layouts_Study/Inverted/Selected/M6.json")
    files = " ".join(
        link(f, x)
        for f, x in (("Inverted_Kobe.xlsx", "Excel"), ("Inverted_Kobe.docx", "Word"))
        if (root / f).is_file()
    )
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inverted V · Design trials</title><style>{STYLE}</style>
<header><small>M0–M6 &nbsp; / &nbsp; RESEARCH STUDY</small><h1>Inverted V dampers</h1>
<nav><a href="Layouts.html">3D layouts</a><a href="#apex">Beam forces</a><a href="#tower">M6 tower</a><a href="../Review.html">Stress checks</a><a href="Review.html">Earlier layouts</a><a href="{LINK}inverted_design.py.md">Sources</a>{files}</nav></header>
<main><section><h2>Selected sizes for the three damped configurations</h2>
<p>Two inclined dampers connect separate lower corners to the upper beam midpoint. Each leg spans 3.0 m horizontally and rises 3.8 m. Steel X bays remain intact. M0, M1, M3 and M5 have no damper substitutions.</p>
{table("3D|Leg list|C per leg|Drift %|Bound kN/leg|Travel mm|Peak Fz kN|Kobe XY|Kobe YX", plans)}
<p>Select a model to rotate the geometry, a leg count for its schedule, a force for per-device peaks or XY and YX for the Kobe response. Peak Fz is the maximum absolute vertical midpoint force over all sampled times and property trials. The device force and travel are separate envelopes.</p>
<aside><strong>Screening only.</strong> Eight record pairs in two assignments use 96 elastic modes with nonlinear Maxwell links. Confirm physical stiffness, weight, piston limits, pin details, vertical transfer and cyclic beam capacity before design use. Full nonlinear histories remain unverified.</aside>
</section><section><h2>Coefficient and capacity checks</h2>
<p>C is in kN/(m/s)⁰·⁴ per leg. For each configuration choose the lowest worst centre drift among tested sizes meeting the provisional 3,000 kN and 125 mm limits. The force bound uses the greater of peak force and 1.15 C times peak piston speed raised to 0.4. The checks cover ±15% in C and an extra 10 mm of travel. Axial stiffness remains an assumed 362,478 kN/m per leg.</p>
{table("Model|C|Drift %|Roof mm|Base kN|Nominal kN/leg|Bound kN/leg|Trial", tests)}
</section><section id="apex"><h2>M6 opening and beam transfer</h2>
<p>The local model follows the selected storey 13 Kobe deformation through 3.60 s at bay 3–BC. Lower nodes 1204 and 1208 meet at upper node 4860. Compare each step size to the preceding row of the same orientation. Differences are largest absolute changes at common times with prescribed vector drift ≥0.30%. All forces are in kN.</p>
{table("History|Step ms|Retries|Drift %|Peak Fz|Apex residual|Δ462|Δ710|Δ leg", cuts(root, selected))}
</section><section id="tower"><h2>M6 full tower checks</h2>
<p>Preload phases overlap. The final column checks for a change after reassembly at a fixed state. Residuals are unbalanced free-equation components. The initial three increments cannot establish high-drift accuracy.</p>
{table("Check|Coverage|Through|Max kN|Max kN·m|Refresh", tower(root, selected))}
</section></main></html>"""
    with NamedTemporaryFile("w", dir=root, encoding="utf8", delete=False) as out:
        out.write(html)
    Path(out.name).replace(root / "Inverted.html")


if __name__ == "__main__":
    main(Path.cwd())
