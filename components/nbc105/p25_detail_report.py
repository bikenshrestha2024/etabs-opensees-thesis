"""Read-only dashboard for paired variants, H6 and detail studies.
[REF docs/validation/P25_H6.md] Derived tables only. No geometry is adopted.
"""

from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path

from components.nbc105 import p25_dashboard
from components.nbc105.p25 import require, sha256_file
from components.nbc105.p25_h6 import _read
from components.nbc105.p25_sensitivity import LAYOUTS, VARIANTS


def current(folder):
    """Bind detail links to the exact local results and refuse changed bundles. [REF docs/source/components/nbc105/p25_detail_report.py.md]"""
    try:
        root = folder / "Details"
        manifest = json.loads((root / "Evidence.json").read_bytes())
        if sha256_file(folder / "Snapshot.json") != manifest["snapshot"]:
            return None
        files = manifest["files"]
        if not isinstance(files, dict):
            return None
        if (
            not {
                "index.html",
                "Sensitivity.csv",
                "Identity.csv",
                "H6/Buckling.csv",
                "H6/Panel_actions.csv",
                "H6/Studs.csv",
                "H6/Interaction.csv",
                "Piers/index.html",
                "Roof/index.html",
                "Roof/Link_windows.csv",
                "Roof/Hoop_sweep.csv",
            }
            <= files.keys()
        ):
            return None
        for name, digest in files.items():
            path = (root / name).resolve()
            if not path.is_relative_to(root.resolve()) or sha256_file(path) != digest:
                return None
        return root / "index.html"
    except (OSError, KeyError, TypeError, ValueError):
        return None


def html(review, study=None):
    """Page of the thickness trials, plate checks and links to the detail studies. [REF docs/source/components/nbc105/p25_detail_report.py.md]"""
    root = review / "Details"

    def data(file):
        return _read(root / f"{file}.csv")

    d = data("Sensitivity")
    b = data("H6/Buckling")
    actions = data("H6/Panel_actions")
    studs = data("H6/Studs")
    interactions = data("H6/Interaction")
    threshold = min(float(v["elastic_threshold_mm"]) for v in interactions)
    roof = data("Roof/Ends")
    dims = data("Roof/Dimensions")[0]
    lengths = data("Piers/Locations")
    require(
        len(actions) == 1575
        and len(roof) == 56
        and len(lengths) == 700
        and all(x["local_status"] == "SHORT" for x in lengths),
        "detail inventory",
    )
    require(
        len(d) == 112
        and len({(r["variant"], r["layout"], r["state"], r["axis"]) for r in d}) == 112,
        "study coverage",
    )

    def peak(rows, key):
        return max(float(r[key]) for r in rows)

    def label(k):
        return "25 mm · ½E" if k == "25soft" else k + " mm"

    def cells(items):
        return "".join(f"<td>{i}</td>" for i in items)

    def row(k, rows):
        def high(state, method):
            return f"{peak([r for r in rows if r['state'] == state], method + '_pct'):.4f}%"

        first = rows[0]
        shade = ' class="focus"' if k == "25" else ""
        values = [
            label(k),
            f"{float(first['gravity_kN']):,.1f}",
            f"{float(first['seismic_kN']):,.1f}",
            f"{float(first['T1_s']):.4f}",
            high("ULS", "ESM"),
            high("ULS", "MRSM"),
            high("SLS", "ESM"),
            high("SLS", "MRSM"),
        ]
        return f"<tr{shade}>" + cells(values) + "</tr>"

    tabs = []
    for name in LAYOUTS:
        content = []
        files = []
        for key in VARIANTS:
            rows = [r for r in d if r["variant"] == key and r["layout"] == name]
            require(
                {(r["state"], r["axis"]) for r in rows}
                == {("ULS", "X"), ("ULS", "Y"), ("SLS", "X"), ("SLS", "Y")},
                "missing direction",
            )
            content.append(
                row(key, sorted(rows, key=lambda r: r["state"], reverse=True))
            )
            if study:
                directory = (review.parent if key == "25" else study / key) / name
                links = []
                for ext in ("py", "tcl"):
                    source = directory / (name + "." + ext)
                    require(source.is_file(), "missing companion model")
                    path = Path(os.path.relpath(source, root)).as_posix()
                    links.append(f'<a href="{escape(path)}">{ext}</a>')
                files.append(f"<span>{label(key)} {' '.join(links)}</span>")
        tabs.append(
            f'<section data-model="{name}"><h3>{name} · maximum over both directions</h3>'
            '<div class="scroll"><table><thead><tr><th>Plate</th><th>D + L · kN</th><th>W · kN</th><th>T₁ ULS · s</th>'
            "<th>ESM ULS</th><th>MRSM ULS</th><th>ESM SLS</th><th>MRSM SLS</th></tr></thead><tbody>"
            + "".join(content)
            + '</tbody></table></div><div class="files">'
            + "".join(files)
            + "</div></section>"
        )
    plate = [r for r in b if r["t_mm"] == "25" and r["terms_z"] == "64"]

    def min_ratio(rows):
        return min(float(r["elastic_lba_over_Vn"]) for r in rows)

    table = []
    hardware = 0.0
    for width, count in ((2000, 100), (4000, 50), (6000, 75)):
        panel = [
            r for r in plate if int(r["width_mm"]) == width and r["panel"] == "regular"
        ]
        v = next(r for r in studs if int(r["width_mm"]) == width and r["t_mm"] == "25")
        hardware += float(v["net_stud_kN"]) * count
        ratios = [
            min_ratio(r for r in panel if r["restraint"] == k)
            for k in ("0", "0.01", "0.1", "1.0", "fixed points")
        ]
        table.append(
            "<tr>"
            + cells(
                [
                    f"{width / 1000:g} m",
                    *[f"{r:.3f}" for r in ratios],
                    v["total_studs"],
                    f"{float(v['expected_plate_kN']):,.1f}",
                ]
            )
            + "</tr>"
        )
    bridge = [r for r in plate if r["face"] == "bridge"]
    moved = [r for r in plate if r["panel"] != "regular" and r["face"] != "bridge"]
    roof_note = (
        f"Minimum ratio for the moved roof grid, testing each face alone, was {min_ratio(moved):.3f}."
        if moved
        else "No moved roof grid was available."
    )
    if bridge:
        roof_note += f' The two-leaf roof trial adds 32 studs per tower. Its minimum ratio was {min_ratio(bridge):.3f}. <a href="H6/Bridge_studs.csv">Roof stations</a>'
    revit = ""
    if (review.parent.parent / "Revit25/index.html").is_file():
        revit = (
            '<a href="../../../Revit25/index.html">IFC models and roof conflicts ↗</a>'
        )
    item = next(r for r in studs if r["t_mm"] == "25")
    buttons = "".join(f'<button data-id="{k}">{k}</button>' for k in (*LAYOUTS, "All"))
    require(
        all(row["screen"] == "BLOCKED" for row in data("Roof/Link_windows"))
        and len(data("Roof/Link_windows")) == 5,
        "review link status",
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P25 | Plate sensitivity and detailing</title><style>
*{{box-sizing:border-box}}body{{font:16px/1.55 system-ui,sans-serif;color:#162f43;background:#f3f7f9;margin:0}}
header{{background:#13334a;color:#fff;padding:30px 5vw}}h1{{font-size:clamp(24px,3vw,36px);line-height:1.15;max-width:900px}}
main{{max-width:1220px;margin:auto;padding:18px}}article,.card{{background:white;border:1px solid #d9e3e8;border-radius:10px;padding:20px;margin:12px 0}}
nav,.files{{display:flex;flex-wrap:wrap;gap:12px}}nav{{padding:12px 0}}a{{color:#006367;text-underline-offset:4px}}
button{{font:inherit;border:1px solid #b8ced2;background:white;border-radius:6px;padding:6px 17px;cursor:pointer}}
button[aria-pressed=true]{{background:#055c5c;color:white}}button:hover{{box-shadow:0 0 0 2px #8bbfd0}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse;text-align:right;white-space:nowrap;width:100%;font-variant-numeric:tabular-nums;font-size:14px}}
th,td{{padding:10px;border-bottom:1px solid #dce5eb}}th{{color:#435e72}}td:first-child,th:first-child{{text-align:left}}
.focus{{background:#e2f5ec;color:#064f45;font-weight:650}}h2,h3{{line-height:1.2;margin:10px 0}}
.files,small{{color:#425c6d;font-size:14px}}.files{{margin-top:12px}}.warn{{padding:14px 18px;border-left:5px solid #aa570d;background:#fff3d9;color:#653608}}
.cards{{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr))}}@media print{{section[hidden]{{display:block}}button{{display:none}}}}
</style><header><b>COMMON480 &nbsp; / &nbsp; R90 &nbsp; / &nbsp; M0–M6</b><h1>How sensitive is the tower to the embedded plate?</h1>
25 mm retained · 600 mm gross wall · explicit coupling beams · linear analysis</header><main>
<nav><a href="../P25.html">← P25 results</a>{revit}<a href="https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/validation/P25_H6.md">Methods and references</a></nav>
<div class="warn"><b>Composite action remains unverified.</b> The response model ties steel to concrete. The stud layout and revised bars are proposals. The solved model has no qualified steel perimeter frame, slip law or nonlinear plate test.</div>
<article><h2>Building response</h2><nav>{buttons}</nav>{"".join(tabs)}
<p>Only plate thickness or elastic stiffness changes. The ½E trial retains the 25 mm mass and halves the plate modulus. All runs use shared nodes. ULS ESM is comparative. The design response uses MRSM with upward force scaling and unscaled drift. Only the reference has the proposed member-force schedule.</p>
<nav><a href="Sensitivity.csv">112 directional results</a><a href="Identity.csv">Model fingerprints</a><a href="../Proposed_Annex_B.csv">Annex B</a><a href="../Proposed_IS.csv">IS shear</a></nav></article>
<article><h2>Elastic buckling · 25 mm web</h2>
<p>Each value is the calculated elastic buckling shear divided by nominal plate shear. Below 1.0, the panel buckles before nominal yield in that idealisation. The percentages are fractions of the axial stiffness of one bare stud used as transverse restraint.</p>
<div class="scroll"><table><thead><tr><th>Pier</th><th>Free web</th><th>1%</th><th>10%</th><th>100%</th><th>Rigid ties</th><th>Studs / storey</th><th>Expected web kN</th></tr></thead><tbody>{"".join(table)}</tbody></table></div>
<p>{roof_note} The assumed four supported edges and RC stiffness need physical justification. The inelastic response cannot be inferred from an elastic eigenvalue.</p>
<p>Highest plate shear divided by conditional design shear across {len(actions):,} panels was {peak(actions, "conditional_steel_V_use"):.4f}. The earlier combined stress proxy is a separate check.</p>
<nav><a href="H6/Buckling.csv">Modes and restraints</a><a href="H6/Studs.csv">Stud sizing</a><a href="H6/Panel_actions.csv">Every panel</a></nav></article>
<div class="cards"><div class="card"><h2>Connector design</h2>108,800 studs per building on the regular grid, 19 × 180 mm on two faces. Full expected plate shear gives {float(item["average_shear_kN"]):.2f} kN per stud under uniform sharing. The reduced steel ceiling is {float(item["per_stud_shear_steel_kN"]):.2f} kN. An assumed first-mode bow of {threshold:.2f} mm exhausts the worst elastic steel interaction screen. Breakout, group effects and inelastic tension remain open. Stud steel would add approximately {hardware:.1f} kN net per building, excluded from these plate-only runs.<p><a href="H6/Interaction.csv">1, 2 and 3 mm bow trials</a></p></div>
<div class="card"><h2>Local wall proportions</h2><p>Four 2 m arms per floor give 700 local flags. Moving the openings inward by 500 mm would resolve the local ratio geometrically. It changes the centre anchorage seat and requires new analysis.</p><a href="Piers/index.html">Compare pier options</a></div>
<div class="card"><h2>Roof anchorage</h2><p>{len(roof)} ends · peak trial force use {peak(roof, "use"):.4f}. The D32 option has {float(dims["seat_mm"]):.1f} mm longitudinal reserve. The 128 mm group misses the NBC Figure 5-1 dimension. The 300 mm trial spans both leaves with no width reserve. All five rectangular hoop sizes tested clash with the opposite diagonal. <a href="Roof/Hoop_sweep.csv">Adjusting D16 angles and pitches</a> leaves less than 1 mm of clearance at best. Confinement, eccentricity and weld access remain open.</p><a href="Roof/index.html">End forces and bar paths</a></div></div>
</main><script>
function show(id){{document.querySelectorAll('[data-model]').forEach(el=>el.hidden=id!=='All'&&el.dataset.model!==id);
document.querySelectorAll('[data-id]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.id===id));}}
document.querySelectorAll('[data-id]').forEach(el=>el.onclick=()=>show(el.dataset.id));show('M0');
</script></html>"""


def publish(review, study=None):
    """Save the detail page with the reduced tables and the fingerprints of its sources. [REF docs/source/components/nbc105/p25_detail_report.py.md]"""
    root = review / "Details"
    path = root / "index.html"
    path.write_text(html(review, study), encoding="utf8", newline="\n")
    if study:
        # Seal the new evidence separately. Never revise the source snapshot.
        evidence = {
            "snapshot": sha256_file(review / "Snapshot.json"),
            "files": {
                f.relative_to(root).as_posix(): sha256_file(f)
                for f in sorted(root.rglob("*"))
                if f.is_file() and f.suffix in {".csv", ".html"}
            },
        }
        (root / "Evidence.json").write_text(
            json.dumps(evidence, indent=2), encoding="utf8"
        )
    p25_dashboard.publish(review)
    return path
