"""Generate a read-only P25 layout comparison from sealed tables. [REF docs/validation/P25.md]"""

import csv
from html import escape
from pathlib import Path

from components.nbc105.p25 import require


def html(folder):
    """Overview page of a plated review folder. [REF docs/source/components/nbc105/p25_dashboard.py.md]"""
    folder = Path(folder)

    def read(key):
        with (folder / (key + ".csv")).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def link(path, label):
        if not (folder / path).is_file():
            return ""
        return f'<a href="{escape(path)}">{escape(label)}</a>'

    def links(keys):
        return " ".join(
            link(k + ".csv", k.replace("Proposed_", "").replace("_", " ").capitalize())
            for k in keys.split()
        )

    groups = read("Comparison")
    response = read("Response")
    coverage = read("Coverage")
    require(
        len(groups) == 35
        and len(response) == 56
        and [x["layout"] for x in coverage] == [f"M{i}" for i in range(7)],
        "incomplete P25 dashboard",
    )
    annex = read("Proposed_Annex_B")
    shear = read("Proposed_IS")
    beam = read("Diagonal_trial")
    steel = read("Plate")
    local = read("Piers")
    data = []
    for c in coverage:
        name = c["layout"]

        def group(table, layout=name):
            return [r for r in table if r["layout"] == layout]

        results = group(groups)
        resp = group(response)
        require(len(results) == 5 and len(resp) == 8, "layout missing")

        def peak(state, key, resp=resp):
            return max(float(r[key]) for r in resp if r["state"] == state)

        scripts = " ".join(
            link(f"../{name}/{name}.{ext}", ext) for ext in ("py", "tcl")
        )
        data.append(f"""<tr><th>{name}</th><td>{c["BRACE"]} / {c["FVD_sites"]}</td>
        <td>{float(c["gravity_kN"]):,.1f}</td><td>{float(c["seismic_kN"]):,.1f}</td>
        <td>{peak("ULS", "MRSM_pct"):.3f}%</td><td>{peak("SLS", "MRSM_pct"):.3f}%</td>
        <td>{sum(int(r["retained_flags"]) for r in results):,} → {sum(int(r["proposed_flags"]) for r in results):,}</td>
        <td>{max(float(r["proposed_max"]) for r in results):.5f}</td>
        <td>{sum(r["result"] == "FLAG" for r in group(annex))}</td>
        <td>{sum(float(r["depth_use"]) > 1 for r in group(shear) if r["state"] == "ULS")}</td><td>{scripts}</td></tr>""")
    reference = link("Members.html", "All checks and alternatives")
    details = link("Details/index.html", "Plate sensitivity · H6 · anchorage and piers")
    if details and (folder / "Snapshot.json").is_file():
        from components.nbc105.p25_detail_report import current

        if current(folder) is None:
            details = ""
    revit = link("../../Revit25/index.html", "Revit IFC models")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P25 · M0–M6 | Linear study</title>
<style>
body{{margin:auto;padding:3% 4%;max-width:1400px;background:#f5f8fa;color:#132c41;font:16px/1.5 system-ui,sans-serif}}
h1{{font-size:clamp(26px,3vw,40px);margin:10px 0}}h2{{font-size:19px;margin:0 0 10px}}header{{border-top:5px solid #08756a;padding-top:20px}}
section,article{{padding:20px 22px;background:white;border:1px solid #dbe5eb;border-radius:10px;margin:12px 0}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}p{{margin:8px 0 15px}}
small{{color:#476273}}a{{color:#075b82;display:inline-block;margin:3px 14px 3px 0;text-underline-offset:3px}}
table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}td,th{{padding:10px;border-bottom:1px solid #e1eaef;text-align:right}}
thead{{background:#17374b;color:#fff}}tbody tr:hover{{background:#edf8f6}}.open{{background:#fff1d2;color:#673f05;padding:15px 18px;border-radius:7px}}
</style><header><b>R90 &nbsp; / &nbsp; 25 mm embedded plate &nbsp; / &nbsp; Updated mass</b>
<h1>Gravity, P–Δ and seismic response</h1>
<p>One proposed schedule across M0–M6 · {sum(int(r["checks"]) for r in groups):,} paired member checks ·
{sum(int(r["proposed_flags"]) for r in groups):,} proposed force flags</p></header>
<p class="open"><b>Design review remains open.</b> {sum(r["local_screen"] == "SHORT" for r in local)} local pier proportions require review.
Check plate transfer, boundary members and bar clearances. Nonlinear acceptance is separate.</p>
{details}
<section><h2>Layout comparison</h2><div style="overflow:auto"><table><thead><tr><th>Layout</th><th>Steel / FVD legs</th><th>D + L<br>kN</th><th>Seismic<br>kN</th>
<th>MRSM<br>ULS drift</th><th>MRSM<br>SLS drift</th><th>Force flags<br>saved → proposed</th><th>Peak use</th><th>Annex B</th><th>IS shear<br>ULS</th><th>Scripts</th></tr></thead>
<tbody>{"".join(data)}</tbody></table></div><p><small>Peak use includes SLS force diagnostics and ULS ESM comparisons. Annex B counts adjacent-member flags. IS counts depth-based flags by member and method. FVD locations are reserved for histories.</small></p>
{links("Comparison Response Coverage Source_check Native_gravity")} {reference} {revit}</section>
<main><article><h2>Common frame schedule</h2> {links("Proposed_beams Proposed_columns Proposed_joints Proposed_checks")}</article>
<article><h2>Core and openings</h2><p>Peak diagonal use {max(float(r["use"]) for r in beam):.4f}. Plate section proxy {max(float(r["ratio"]) for r in steel):.4f} of nominal yield.</p>
{links("Diagonal_trial Plate Proposed_net_shear Proposed_boundary Detail_Headers Detail_Trim_offset Detail_Roof_split")}</article>
<article><h2>Separate checks</h2>{links("Proposed_Annex_B Proposed_IS Piers Detail_Piers Detail_Joints Detail_Beam_flags Combinations")}</article></main></html>"""


def publish(folder):
    """Save the overview page beside the review tables. [REF docs/source/components/nbc105/p25_dashboard.py.md]"""
    path = folder / "P25.html"
    path.write_text(html(folder), encoding="utf-8", newline="\n")
    return path
