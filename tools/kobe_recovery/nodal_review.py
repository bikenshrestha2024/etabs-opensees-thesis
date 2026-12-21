"""Build the private linked node and device review. [REF nodal_review.py.md]"""

import csv
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import diagonal_screen as ds
from . import m6_joint_equilibrium as balance
from .diagonal_select import eligible, rating
from .m6_wall_audit import digest, read, require
from .reversal_review import nanoseconds
from .stress_review import checked_scans

LINK = "https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/tools/kobe_recovery/"
DEVICE = "../../../Layouts_Study/Diagonal/"
GROUPS = {
    "TowerSelected": "Twin · inward",
    "TowerRegions": "Crossed · original spring",
    "TowerSeries": "Crossed · 90% series",
}
STYLE = """body{margin:0;background:#f4f7f9;color:#172f43;font:16px/1.5 'Segoe UI',sans-serif}
header{background:#132e43;color:white;padding:28px 5vw 20px}header a{color:#bfeee7;margin-right:22px}
main{width:min(1450px,94%);margin:auto}section{background:white;border:1px solid #dce5eb;padding:1em 1.4em;margin:20px auto;border-radius:12px}
h1{font-size:clamp(25px,3vw,41px);margin:4px 0 12px}h2{font-size:23px;margin:.2em 0}a{color:#006d65;font-weight:600}
p{max-width:112ch}small{letter-spacing:.11em}strong{color:#925110}
table{border-collapse:collapse;font-size:.94em;min-width:100%;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;text-align:right;white-space:nowrap;border-bottom:1px solid #d6e3ea}
th:first-child,td:first-child{text-align:left}th{position:sticky;top:0;color:white;background:#24455d}
tr:nth-child(even){background:#f2f8f8}tr:hover{background:#d9f1eb}.scroll{overflow:auto;max-height:480px}
aside{border-left:4px solid #bc741f;background:#fff6e9;padding:12px 15px;margin:12px 0}
nav{display:flex;flex-wrap:wrap;gap:10px}.cta{display:inline-block;padding:8px 14px;background:#016f67;color:white;border-radius:6px;text-decoration:none}
"""


def table(head, body):
    return (
        '<div class="scroll"><table><thead><tr>'
        + "".join(f"<th>{x}</th>" for x in head.split("|"))
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in body
        )
        + "</tbody></table></div>"
    )


def link(path, text):
    return f'<a href="{escape(path, quote=True)}">{escape(text)}</a>'


def unchanged(refresh):
    channels = refresh["channels"]
    return (
        channels["reaction_kN"]["nodes"] == 20755
        and channels["end_kN"]["nodes"] == 20730
        and channels["wall_kPa"]["nodes"] == 4662
        and channels["frame_kPa"]["nodes"] == 5018
        and channels["steel_kPa"]["nodes"] == 72
        and channels["slab_kN_m"]["nodes"] == 16675
        and len(channels) == 11
        and all(c["changed"] == 0 and c["max"] == 0 for c in channels.values())
    )


def phase_data(root):
    body = []
    spread = []
    for name in ("Refresh", "Selected"):
        p = root / name
        r = read(p / "Report.json")
        require(
            digest(p / "Capture.json") == r["capture_sha256"]
            and r["status"] == "SCREEN_COMPLETE"
            and r["openings"] == 100
            and unchanged(r["refresh"])
            and len(r["phases"]) == 3,
            "Review preload",
        )
        for j, (phase, n) in enumerate(
            zip(r["phases"], (1408, 4662, 20755), strict=True), 1
        ):
            file = phase["csv"]
            require(
                phase["phase"] == j
                and n == phase["nodes"]
                and not phase["failures"]
                and Path(file).name == file
                and phase["csv_sha256"] == digest(p / file),
                "Incomplete stage",
            )
            body.append(
                (
                    "Twin" if name == "Selected" else "Crossed",
                    link(name + "/" + file, f"{j} · {phase['name']}"),
                    f"{n:,}",
                    f"{phase['equations']:,}",
                    f"{phase['max_force_kN']:.3g}",
                    f"{phase['max_moment_kNm']:.3g}",
                    phase["failures"],
                )
            )
            if name == "Selected":
                spread.append(
                    (
                        phase["name"],
                        *(
                            f"{phase['diagonal'][k]['max_over_min']:,.1f}"
                            for k in ("UX", "UY", "UZ", "RX", "RY", "RZ")
                        ),
                    )
                )
    return body, spread, r


def paired(a, b):
    times = sorted(set(a) & set(b))
    high = [t for t in times if min(a[t]["drift_pct"], b[t]["drift_pct"]) >= 0.30]
    require(
        len(high) > 0 and times[0] == 0 and times[-1] == 3600000000,
        "Missing high-drift stations",
    )
    out = []
    for k in ("h462_kN", "h710_kN"):

        def distance(t, field=k):
            return abs(a[t][field] - b[t][field])

        peak = max(high, key=distance)
        out.extend((max(map(distance, times)), distance(peak), peak / 1e9))
    return len(times), len(high), *out


def cuts(root, proof):
    replay = read(root / "ForceReplayAll.json")
    checks = []
    rows = []
    details = []
    peak = 0
    for group, label in GROUPS.items():
        for axis in ("XY", "YX"):
            prev = None
            for n in (4, 8) if group == "TowerSeries" else (2, 4, 8, 16):
                key = group + f"/{axis}_{n}"
                folder = root.parent / "KobeReversal" / key
                doc = read(folder / "Report.json")
                config = read(folder / "Damping.json")
                rx = replay["cases"][key]
                hist = folder / "History.csv"
                exp = read(folder / "Experiment.json")
                require(
                    doc["complete"]
                    and doc["balanced"]
                    and doc["smooth"]
                    and doc["axis"] == axis
                    and doc["research_runtime"] == proof["runtime"]
                    and config["receipt"]
                    == digest(
                        root.parents[2]
                        / "Fitted_Kobe/Verification"
                        / proof["runtime"]["pyd_sha256"]
                        / "Adaptive_3/Cube"
                        / axis
                        / "Native_Assembly_And_Gravity.json"
                    )
                    and doc["divisions"] == n
                    and doc["sha256"] == digest(hist)
                    and doc["accepted_s"] > 3.599999
                    and doc["through_s"] == 3.6
                    and doc["test"] == "NormDispAndUnbalance"
                    and doc["tol"] == 1e-8
                    and doc["mixed_rhs"] == 1e-5
                    and exp["fraction"] == (0.9 if group == "TowerSeries" else 0.0)
                    and exp["method"]
                    == (
                        ["Newmark", 0.55, 0.275625]
                        if group == "TowerSeries"
                        else ["Newmark", 0.5, 0.25]
                    )
                    and all(
                        rx["digests"][f] == digest(folder / f)
                        for f in (
                            "History.csv",
                            "Damping.json",
                            "Report.json",
                            "Experiment.json",
                        )
                    )
                    and (
                        group != "TowerSelected"
                        or config["selection"] == proof["schedule_sha256"]
                    ),
                    "Changed cut",
                )
                samples = {}
                with hist.open(newline="") as stream:
                    for row in csv.DictReader(stream):
                        t = nanoseconds(float(row["t"]))
                        require(
                            t not in samples
                            and balance.balanced(
                                {k: float(row[k]) for k in balance.CHECKS}
                            ),
                            "Duplicate or failed row",
                        )
                        samples[t] = {
                            k: float(row[k])
                            for k in ("h462_kN", "h710_kN", "drift_pct")
                        }
                require(
                    len(samples) == doc["states"]
                    and all(t in samples for t in range(0, 3600000001, 10000000)),
                    "Clock",
                )
                stress = checked_scans(
                    folder, [t / 1e9 for t in samples], False, use_wall_limit=True
                )[0]
                peak = max(peak, stress)
                details.append(
                    (
                        link("../KobeReversal/" + key + "/History.csv", label),
                        axis,
                        10 / n,
                        len(samples),
                        f"{doc['peak_drift_pct']:.4f}",
                        doc["retries"],
                        f"{doc['elapsed_s']:.1f}",
                        f"{stress:.2g}",
                        f"{max(d['error_kN'] for d in rx['links'].values()):.3g}",
                    )
                )
                if prev:
                    diff = paired(prev, samples)
                    device = replay["comparisons"][
                        group + f"/{axis}_{n // 2}-{axis}_{n}"
                    ]
                    delta = max(v["high_kN"] for v in device.values())
                    rows.append(
                        (
                            label,
                            axis,
                            f"{20 / n:g} → {10 / n:g}",
                            diff[1],
                            *(f"{x:.4f}" for x in diff[2:]),
                            f"{delta:.5f}",
                        )
                    )
                    checks.append(
                        {
                            "group": group,
                            "axis": axis,
                            "fine_ms": 10 / n,
                            "common": diff[0],
                            "high": diff[1],
                            "d462_all": diff[2],
                            "d462_high": diff[3],
                            "t462": diff[4],
                            "d710_all": diff[5],
                            "d710_high": diff[6],
                            "t710": diff[7],
                            "device_high": delta,
                        }
                    )
                prev = samples
    ds.s.csv_table(root / "Refinement.csv", checks)
    return rows, details, peak


def layouts(root):
    data = []
    comparisons = []
    chevrons = []
    for layout in ("M2", "M4", "M6"):
        folder = root / "Selected"
        doc = read(folder / (layout + ".json"))
        name = doc["selected"]
        _, links, nodes, plan = ds.inputs(layout)
        nominal = doc["checks"][-1]["nominal"]
        _, expected = ds.schedule(links, nodes, name, nominal)
        require(
            expected == doc["links"]
            and plan["model_sha256"] == doc["model_sha256"]
            and doc["layout"] == layout
            and [r["factor"] for r in doc["checks"][-3:]] == [1.15, 0.85, 1.0]
            and all(
                r["candidate"] == name
                and r["nominal"] == nominal
                and r["force"] <= ds.LIMIT
                and r["stroke"] <= ds.STROKE
                for r in doc["checks"][-3:]
            ),
            "Schedule verification",
        )
        cases = doc["checks"][-3:]
        bound = rating(cases, nominal)
        require(eligible(bound), "Device allowance failed")
        upper = bound["force"]
        href = DEVICE + doc["folder"]
        data.append(
            (
                link(DEVICE + "Selected/" + layout + ".json", layout),
                name,
                len(expected),
                nominal,
                f"{cases[-1]['drift']:.4f}",
                f"{upper:,.1f}",
                f"{upper * doc['units_per_bay']:,.1f}",
                f"{bound['stroke']:.2f}",
                link(href + "/" + layout + "_Kobe_XY/Response.csv", "XY")
                + " · "
                + link(href + "/" + layout + "_Kobe_YX/Response.csv", "YX"),
            )
        )
        with (root / "Check" / layout / "Ranking.csv").open(newline="") as f:
            for r in csv.DictReader(f):
                if int(r["cd"]) == 5471:
                    comparisons.append(
                        (
                            link(DEVICE + "Check/" + layout + "/Ranking.csv", layout),
                            link("Layouts.html#" + layout + "-" + r["name"], r["name"]),
                            r["count"],
                            *(
                                f"{float(r[k]):,.4f}"
                                for k in (
                                    "drift",
                                    "roof",
                                    "base",
                                    "accel",
                                    "force",
                                    "stroke",
                                )
                            ),
                        )
                    )
        kinds = ["V", "Inverted"]
        if layout == "M6":
            kinds.extend(["V_6000", "Inverted_6000", "V_6200", "Inverted_6200"])
        for kind in kinds:
            path = f"Apex/{layout}/{kind}"
            r = read(root / path / "Report.json")
            require(
                r["layout"] == layout
                and r["direction"] == kind.split("_")[0]
                and r["source"] == digest(root / "Apex/Bases" / layout / "Basis.json"),
                "Changed apex basis",
            )
            base = r["results"][0]["cd"]
            factors = (1.0, 0.85, 1.15)
            points = [
                dict(q, factor=f) for q, f in zip(r["results"], factors, strict=True)
            ]
            require(
                all(abs(q["cd"] - base * q["factor"]) < 1e-8 for q in points),
                "Apex factors",
            )
            cap = rating(points, base)
            for row in points[:1]:
                a = row["apex"]
                chevrons.append(
                    (
                        link(
                            "Layouts.html#"
                            + layout
                            + ("-A" if kind.startswith("Inverted") else "-V"),
                            layout,
                        ),
                        link(
                            DEVICE + path + f"/Cases_{row['cd']:g}.csv", r["direction"]
                        ),
                        f"{row['cd']:g}",
                        f"{row['drift']:.4f}",
                        f"{row['roof']:.1f}",
                        f"{row['force']:,.1f}",
                        f"{cap['force']:,.1f}",
                        f"{cap['stroke']:.2f}",
                        "Within" if eligible(cap) else "Over",
                        a["apex"],
                        f"{a['Fz_kN']:+,.1f}",
                        f"{a['concurrent_H_kN']:,.1f}",
                        escape(a["event"] + " " + a["axis"]),
                    )
                )
    return data, comparisons, chevrons


def pilots(root, proof):
    rows = []
    for axis in ("XY", "YX"):
        folder = root / "Dynamic1" / axis
        doc = read(folder / "Report.json")
        samples = doc["rows"]
        require(
            doc["axis"] == axis
            and not doc["full_record"]
            and not doc["changed"]
            and unchanged(doc["refresh"])
            and doc["runtime"] == proof["runtime"]
            and doc["selection"]["schedule_sha256"] == proof["schedule_sha256"]
            and digest(folder / "Nodes.csv") == doc["nodes_sha256"]
            and [nanoseconds(x["t"]) for x in samples]
            == [10000000, 20000000, 30000000],
            "Tower pilot changed",
        )
        for r in samples:
            rows.append(
                (
                    link(f"Dynamic1/{axis}/Nodes.csv", axis),
                    r["t"],
                    r["iterations"],
                    f"{r['solve_s']:.2f}",
                    f"{r['force_kN']:.3g}",
                    f"{r['moment_kNm']:.3g}",
                    *(
                        f"{r[k + '_' + d + '_' + unit]:.5g}"
                        for k, unit in (
                            ("roof", "mm"),
                            ("base", "kN"),
                            ("drift", "pct"),
                        )
                        for d in "XY"
                    ),
                    link(f"Dynamic1/{axis}/Report.json", "Report"),
                )
            )
    return rows


def conditions(root):
    out = []
    for label, r in sorted(
        read(root / "Condition/ColumnMajor/Report.json")["cases"].items()
    ):
        out.append(
            (
                escape(label),
                f"{r['station']['h462_kN']:+.3f}",
                f"{r['spring_kN_m']['462']:,.0f}",
                f"{r['static']['scaled']:,.0f}",
                f"{r['steps']['0.078125']['scaled']:,.1f}",
                f"{r['modes']['centres']['462']['period_ms']:.4f}",
            )
        )
    return out


def render(root):
    phases, spread, proof = phase_data(root)
    tests = pilots(root, proof)
    diff, details, stress = cuts(root, proof)
    active = (
        link("Inverted.html", "Current inverted V sizing and results")
        if (root / "Inverted.html").is_file()
        else ""
    )
    selected, trials, apex = layouts(ds.ROOT)
    require(
        digest(ds.ROOT / "Selected/M6.json") == proof["schedule_sha256"],
        "Changed selection",
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Archive · M6 joint equilibrium and damper alternatives</title><style>{STYLE}</style>
<header><small>M6 &nbsp; / &nbsp; EARLIER RESEARCH TRIALS</small><h1>Joint equilibrium and damper alternatives</h1>
<nav><a href="../Review.html">Stress checks</a><a href="Layouts.html">3D layouts</a><a href="#midpoint">V and inverted V</a><a href="#phases">Node checks</a><a href="#tower">Kobe tower</a><a href="#cut">462 and 710</a><a href="../Reversal/Review.html">Previous reversal</a><a href="{LINK}nodal_sources.md">Sources</a></nav></header>
<main><section><h2>Earlier diagonal trials</h2><p>{active}</p>
<p><a class="cta" href="Layouts.html#M6-V">View V in 3D</a> <a class="cta" href="Layouts.html#M6-A">View inverted V</a> <a class="cta" href="Layouts.html#M6-TwinIn">View parallel pair</a></p>
<p>For M6, two parallel cylinders with upper ends towards the core gave the lowest worst centre drift of the refined alternatives shown here. A shared work point can carry both forces. Check the pins, collector, anchorage and eccentricity before choosing that layout. The V spreads load to two corners but adds a concentrated load to the beam.</p>
<aside><strong>Full nonlinear series on hold.</strong> The eight-record, two-orientation comparison uses 96 elastic tower modes and nonlinear Maxwell dampers. The full nonlinear tower reached only 0.03 s in each pilot below. The local high-drift test applies prescribed motion. None of these verifies full-record performance or connection capacity.</aside>
{table("Trial|Slope|Units|C per unit|Drift %|Bound kN/unit|Bound kN/pair|Travel mm|Kobe histories", selected)}
<p>Force bounds use the greater of observed demand and 1.15 C times the highest piston speed raised to 0.4 across three coefficients. Travel includes 10 mm extra. The working limits of 3,000 kN and 125 mm, C in kN/(m/s)⁰·⁴ and K of 362,478 kN/m per unit require supplier verification. Twin end loads are conservative sums. M6 retains 36 steel X bays and uses 40 units across 20 other bays at storeys 13 and 25.</p></section>
<section id="midpoint"><h2>Where the pair meets the beam</h2>
<p>V connects to the lower midpoint. Inverted V connects to the upper midpoint. Select a model for the 3D view or a shape for the nominal event rows. The last columns pair the largest sampled vertical force with the simultaneous horizontal magnitude at that node. Signs follow the recorder convention. The apex sample may come from a different event than the peak drift.</p>
{table("3D|Shape|C|Drift %|Roof mm|Peak kN/unit|Bound kN/unit|Travel mm|Limits|Node|Fz kN|H kN|Event", apex)}
<p>Nominal response is shown alongside per-device bounds across ±15% in C. Apex forces are sampled at input knots. They can miss peaks between samples. Verify beam bending, shear, joint rotation, vertical restraint and cyclic anchorage. New leg lengths use the same trial K. Check the actual series stiffness and full-stroke envelope.</p>
<details><summary>Compare all diagonal orientations at C = 5,471</summary>
<p>Initial ranking with the same coefficient per device. Click a name for the 3D view and a model for all tested sizes. The offset X drawing illustrates a clearance option. The crossed calculation uses the original centre lines.</p>
{table("Model|Pattern|Units|Drift %|Roof mm|Base kN|Accel m/s²|Force kN|Stroke mm", trials)}</details>
<p>{link(LINK + "chevron_screen.py.md", "Midpoint method")} · {link(LINK + "diagonal_select.py.md", "Screening and sizing")}</p></section>
<section id="phases"><h2>Three checks under seismic preload</h2>
<p>Open the CSVs for node IDs and residuals. The phases overlap. They cover all 100 openings, wall nodes and the complete model with 25 diaphragm masters. Gravity here uses dead load plus 30% live load, with zero roof live contribution. The separate full gravity case uses 1D + 1L.</p>
{table("Schedule|Phase|Nodes|Equations|Max kN|Max kN·m|Flags", phases)}
<p>Compare the <a href="Refresh/Report.json">crossed assembly</a> and <a href="Selected/Report.json">parallel assembly</a>. Reassembling at the same state checks wall integration points, frame fibres, steel stresses, slab resultants, end actions and reactions. Zero change means reproducible readings. Stress belongs to the adjoining material points. Slab resultants and joint equilibrium have different units and roles. The 300 internal coupling nodes and 25 masters do not supply continuum stresses.</p>
<h3>Earlier parallel trial · largest to smallest diagonal by free coordinate</h3>
{table("Phase|UX|UY|UZ|RX|RY|RZ", spread)}
<p>These stiffness ranges highlight contrasts for investigation. The global condition number has not been measured.</p></section>
<section id="tower"><h2>Full tower · first three increments</h2>
{table("Nodes|s|Iter.|Solve s|Residual kN|Residual kN·m|Roof X mm|Roof Y mm|Base X kN|Base Y kN|Drift X %|Drift Y %|File", tests)}
<p>These early steps retain gravity offsets. A same-state audit follows the third step of each orientation. Elapsed time also includes setup and data checks. No strong-motion speedup or completion date follows from this start.</p></section>
<section id="cut"><h2>Openings 462 and 710 · local step refinement</h2>
<p>Each row compares simultaneous signed actions at common committed times up to 3.60 s. All differences are absolute in kN. High means prescribed vector drift ≥0.30% in both samples. Times are seconds. The threshold isolates part of this test and has no design significance.</p>
{table("Trial|Axis|Step ms|High samples|462 all|462 high|At s|710 all|710 high|At s|Device high", diff)}
<p><a href="Refinement.csv">Download differences</a> · <a href="ForceReplayAll.json">Independent Maxwell integration</a></p>
<p>The parallel trial changes both the device path and its driving history. Compare successive step sizes within a trial. The imposed motion excludes tower feedback. Initial-stiffness damping can suppress fast local response. These smaller differences alone cannot validate damping or select a physical coupling law.</p>
<details><summary>All twenty local histories and solver costs</summary>
{table("History|Axis|ms|States|Drift %|Retries|Elapsed s|Stress Δ kPa|RK4 Δ kN", details)}
<p>Maximum wall stress change on refresh was {stress:.3g} kPa. Each reduced assembly checks 100 panels and two openings. Both increment and residual tests remain active.</p></details>
<h3>Separate reversal experiment · why two equilibrated steps differ</h3>
<p>At the 462 reversal, a large spring tangent change coincided with different vertical inertia and a 643 kN change in shear. Scaled matrix condition estimates were similar. These 840-equation local checks cannot establish tower conditioning. The effective matrix column uses a 0.078125 ms increment.</p>
{table("Local state|462 kN|Tangent kN/m|Scaled K|Scaled effective|462 mode ms", conditions(root))}
<p><a href="Condition/ColumnMajor/Report.json">Matrix checks</a> · {link(LINK + "damped_cut.py.md", "Damping and limitations")} · {link(LINK + "nodal_review.py.md", "Reproduction and scope")}</p>
</section></main></html>"""


def main():
    root = Path("Joint_Review/Consistency/NodePhases")
    html = render(root)
    with NamedTemporaryFile("w", encoding="utf-8", dir=root, delete=False) as f:
        f.write(html)
    Path(f.name).replace(root / "Review.html")
    print(root / "Review.html")


if __name__ == "__main__":
    main()
