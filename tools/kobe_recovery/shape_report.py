"""Offline M0 native mode review from exported vectors and verified inertia load cuts."""

import csv
import sys
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def render(home):
    import numpy as np

    dest = home / "Mode_Review/M0"
    modes = read(dest / "Mode_Shapes.csv")
    cuts = read(dest / "Modal_Section.csv")
    table = read(home / "Y_Opening_Audit.csv")
    if (
        len(modes) != 70
        or len(table) != 7
        or max(float(x["shape_error"]) for x in cuts) > 1.0e-3
        or max(float(x["error_fraction"]) for x in cuts) > 1.0e-5
    ):
        raise ValueError("Incomplete reconstruction")
    with np.load(dest / "Node_Map.npz") as data:
        xyz = data["xyz"]
        masters = data["masters"]
        slab = data["slab"]
        order = masters[np.argsort(xyz[masters, 2])]
    cluster = modes[40:65]
    zmin = min(float(x["z_slab_off_wall_pct"]) for x in cluster)
    if not all(float(x["x"]) in [8, 16] and float(x["y"]) == 9.0 for x in cluster):
        raise ValueError("Review antinodes for the changed model")
    at40 = sum(float(x["Y_pct"]) for x in modes[:40])
    at66 = sum(float(x["Y_pct"]) for x in modes[:66])
    delta66 = float(modes[65]["Y_pct"])
    if not at40 < 90 <= at66 or at66 - delta66 >= 90 or zmin < 99:
        raise ValueError("Recheck the modal sequence before interpreting the plateau")
    body = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Export 5 | Why Y participation pauses</title>
<style>body{margin:2vw auto;padding:0 2vw;max-width:1120px;background:#f3f6f8;color:#152f48;font:16px/1.5 system-ui}
h1{letter-spacing:-.035em;line-height:1.12}h2{margin-top:28px}h3,p{margin:9px 0}article{border:1px solid #dce4e9;background:white;
padding:17px;border-radius:12px;margin:12px 0;overflow:auto}section{display:grid;gap:14px;grid-template-columns:1.2fr 1fr}
@media(max-width:850px){section{display:block}}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;
white-space:nowrap}td,th{padding:7px;text-align:right;border-bottom:1px solid #dee6ed}td:first-child,th:first-child{text-align:left}
th{background:#1e3e55;color:white}a{color:#006957}svg{width:100%;max-height:415px}small{font-size:14px;color:#415970}
strong{color:#065f55}tr:nth-child(even){background:#f3f8f9}</style>
<small>EXPORT 5 &nbsp; / &nbsp; ELASTIC REFERENCE &nbsp; / &nbsp; 1 m SLAB &nbsp; / &nbsp; 32 SUPPORTS</small>
<h1>Why Y participation pauses before mode 66</h1>
<p><a href="Mode_Audit.html">Mass and base shear</a> · <a href="Y_Opening_Audit.csv">Seven layout checks</a> ·
<a href="Mode_Review/M0/Mode_Shapes.csv">M0 modes</a> · <a href="Mode_Review/M0/Modal_Section.csv">Force recovery</a> ·
<a href="Mode_Review/M0/Modal_Profiles.csv">Profiles</a> · <a href="Recovery.html">Live timing</a></p>
<article><h3>M0 reaches __Y40__% Y mass by mode 40. Mode 66 brings it to __Y66__%.</h3>
<p>All 25 intervening modes peak vertically at the slab edges beside the two shafts. The next Y sway mode contributes
<strong>__DY__ percentage points</strong>. The 90% crossing depends on the order of the frequencies.
Floor inertia in Y already excites the building strongly in modes 1, 4 and 7.</p></article>
<section><article><h3>Mode 40 · slab bending</h3><small>Storey 6, elevation 22.8 m · plan in metres · north is +Y</small>"""
    body = (
        body.replace("__Y40__", f"{at40:.4f}")
        .replace("__Y66__", f"{at66:.4f}")
        .replace("__DY__", f"{delta66:.4f}")
    )
    mode = np.load(dest / "phi_40.npy")
    ids = slab[np.isclose(xyz[slab, 2], 22.8)]
    vmax = max(abs(mode[:, 2]))
    body += '<svg viewBox="0 0 490 300" font-size="12"><rect x="20" y="37" width="450" height="225" fill="#f6f9fb"/>'
    for x in [6, 16]:
        body += (
            f'<rect x="{95 + 12.5 * x}" y="112" width="25" height="75" fill="#dfebf0"/>'
        )
    for x in [6, 12, 18]:
        u = 95 + 12.5 * x
        body += f'<path d="M{u},112 v75" stroke="#047364" stroke-width="4"/><text x="{u - 5}" y="286">{x}</text>'
    for y in [112, 187]:
        body += f'<path d="M170,{y} h25 m25,0 h50 m25,0 h25" stroke="#213e56" stroke-width="4"/>'
    for i in ids:
        x, y = xyz[i, :2]
        v = mode[i, 2] / vmax
        colour = "#ed8531" if v > 0 else "#365ec2"
        body += f'<circle cx="{95 + 12.5 * x}" cy="{262 - 12.5 * y}" r="{1.5 + 4.2 * abs(v)}" fill="{colour}" opacity="{0.19 + 0.81 * abs(v)}"><title>({x:g}, {y:g})   Uz / peak = {v:.5f}</title></circle>'
    for x in (8, 16):
        u = 95 + x * 12.5
        body += f'<circle cx="{u}" cy="149.5" r="8" fill="none" stroke="#122b44" stroke-width="1.5"/><path d="M{u},141 V25" stroke="#193449" stroke-dasharray="3 3"/><text x="{u - 18}" y="19">({x}, 9)</text>'
    body += "</svg><p>Circles show normalized vertical displacement. Blue and orange show opposite signs. Rings mark the two edge midpoints. Dark horizontal lines mark X wall piers, green lines mark solid Y walls. Hover over a joint to read it.</p>"
    body += f"<p>At least {zmin:.4f}% of the mass-weighted squared displacement in each mode 41–65 is vertical on slab nodes away from wall lines.</p></article>"
    body += '<article><h3>Global Y shapes · modes 1, 4, 7, 66</h3><small>Storey centres · signed Y displacement, each profile normalized separately</small><svg viewBox="0 0 420 338" font-size="12">'
    for n in range(0, 26, 5):
        body += f'<path d="M25,{305 - 10.4 * n} h392" stroke="#d3e1e7"/><text x="3" y="{310 - 10.4 * n}">{n}</text>'
    for i, j in enumerate((1, 4, 7, 66)):
        y = np.load(dest / f"phi_{j}.npy")[order, 1]
        y = y / np.max(abs(y)) * np.sign(y[-1])
        x = 73 + 96 * i
        pts = " ".join(
            f"{x + 39 * v:.3f},{305 - 10.4 * h}" for h, v in enumerate([0, *y])
        )
        body += f'<text x="{x}" y="24" text-anchor="middle">Mode {j}</text><path d="M{x} 45V305" stroke="#7994a7" stroke-dasharray="3 3"/>'
        body += f'<polyline points="{pts}" fill="none" stroke="#087369" stroke-width="2.7"/><text x="{x}" y="329" text-anchor="middle">{float(modes[j - 1]["Y_pct"]):.3f}%</text>'
    body += "</svg><p>Y mass per mode appears below each profile. Modal signs are arbitrary. Roof motion is drawn positive. Profiles illustrate the elastic eigenproblem, without earthquake amplitudes.</p></article></section>"
    body += "<article><h3>Which elements carry modal base shear?</h3><table><tr><th>Mode</th><th>Direction</th><th>Opening walls ∥ X</th><th>Solid walls ∥ Y</th><th>Frame</th></tr>"
    for j, axis in [(1, "Y"), (2, "X"), (4, "Y"), (7, "Y"), (66, "Y")]:
        (r,) = [r for r in cuts if int(r["mode"]) == j and r["axis"] == axis]
        body += (
            f"<tr><td>{j}</td><td>{axis}</td>"
            + "".join(
                f"<td>{100 * float(r[a]) / float(r['input_kN']):.2f}%</td>"
                for a in ["X_opening", "Y_solid", "frame"]
            )
            + "</tr>"
        )
    body += "</table><p>Each static recovery applied λMφ, with the maximum translational component set to 1 mm, then summed signed global element end forces at the base. Shares describe that mode only. Near-zero resultant directions are excluded from the percentages.</p>"
    body += f"<p>Maximum normalized displacement mismatch {max(float(r['shape_error']) for r in cuts):.3g}. Maximum base imbalance divided by total absolute applied force {max(float(r['error_fraction']) for r in cuts):.3g}. The 1,025 wall and slab interface nodes share tags. Rigid-plane mismatch over all 70 modes is {max(float(r['diaphragm_gap_over_peak']) for r in modes):.3g} of peak motion.</p></article>"
    body += "<article><h3>All layouts · directional mass and source geometry</h3><table><tr><th>Layout</th><th>Y at 40</th><th>First ≥90%</th><th>Modes 6.70–6.75 Hz</th><th>Next large Y mode</th><th>Gain (pp)</th><th>Y at 96</th></tr>"
    for r in table:
        body += f"""<tr><td>{r["layout"]}</td><td>{float(r["Y_40"]):.4f}%</td><td>{r["first_90"]}</td><td>{r["band_count_6p70_to_6p75"]}</td><td>{r["next_peak"]}</td><td>{float(r["gain_pp"]):.4f}</td><td>{float(r["Y_96"]):.4f}%</td></tr>"""
    body += """</table><p>The saved floor polygons show 50 exposed edges at X = 8 and 16 m, between Y = 6 and 12 m. Each has six mesh segments. Across M0–M6 the source has no beam or wall running along these edges. Each layout retains 250 interior edge nodes. Check the source detail if an edge beam or stair landing was intended.</p>
<p>All layouts have verified mass and geometry tables. The illustrated shape and force tests use M0. These checks do not establish nonlinear hinge performance, full-record convergence, as-built connectivity or design adequacy. The elastic reference uses ShellMITC4 floors. The queued dynamic study uses ShellDKGQ floors. An in-plane rigid diaphragm still permits vertical plate deformation.</p>
<p><a href="https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html">OpenSeesPy participation</a> ·
<a href="https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html">Rigid plane</a> ·
<a href="https://openseespydoc.readthedocs.io/en/latest/src/nodeEigenvector.html">Eigenvectors</a> ·
<a href="https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63">NBC 105:2025 §7</a></p></article></html>"""
    audit = home / "Mode_Audit.html"
    if audit.is_file():
        page = audit.read_text(encoding="utf8")
        if 'href="Y_Mode_Review.html"' not in page:
            page = page.replace(
                '<p><a href="Mode_Audit.csv">',
                '<p><a href="Y_Mode_Review.html">Inspect Y mode shapes and wall shares</a> &middot; <a href="Mode_Audit.csv">',
                1,
            )
            audit.write_text(page, encoding="utf8")
    (home / "Y_Mode_Review.html").write_text(body, encoding="utf-8")


if __name__ == "__main__":
    render(Path(sys.argv[1]))
