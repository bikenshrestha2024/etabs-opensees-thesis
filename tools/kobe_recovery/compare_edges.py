"""Compare native free-edge and added-beam modes on the same refined slab grid."""

import csv, html, json, math, sys
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def metrics(rows, axis):
    increments = [float(r[axis + "_pct"]) for r in rows[:70]]
    if (
        len(increments) != 70
        or any(not math.isfinite(x) or x < 0 for x in increments)
        or sum(increments) > 100.000001
    ):
        raise ValueError("Invalid modal mass")
    cumulative = [math.fsum(increments[: i + 1]) for i in range(70)]
    return dict(
        first90=next((i + 1 for i, v in enumerate(cumulative) if v >= 90), ">70"),
        at_9=cumulative[8],
        at_14=cumulative[13],
        at_40=cumulative[39],
        at_66=cumulative[65],
        at_70=cumulative[69],
    )


def sway_plot(home, free, out):
    """Show the mass crossing and verify Y sway independently at the shared floor masters."""
    import numpy as np

    graphs = []
    for path in (home / free / "M0", out / "M0"):
        rows = read(path / "Mode_Shapes.csv")[:70]
        y = np.cumsum([float(r["Y_pct"]) for r in rows])
        crossing = next((j for j in range(len(rows)) if y[j] >= 90), None)
        if crossing is None:
            return ""
        with np.load(path / "Node_Map.npz") as data:
            idx = data["masters"]
            idx = idx[np.argsort(data["xyz"][idx, 2])]
            z = data["xyz"][idx, 2]
        profile = np.load(path / f"phi_{crossing + 1}.npy")[idx, 1]
        count = sum(float(r["z_slab_off_wall_pct"]) > 99 for r in rows[:crossing])
        graphs.append((y, crossing + 1, profile, count, float(rows[crossing]["Hz"]), z))
    (a, i, u, n, f, z), (b, j, v, m, g, w) = graphs
    if not np.array_equal(z, w):
        raise ValueError("Different storey heights")
    mac = float((u @ v) ** 2 / ((u @ u) * (v @ v)))
    if not math.isfinite(mac):
        raise ValueError("Degenerate comparison")
    body = "<h2>M0 · Cumulative Y mass from mode 9</h2>"
    body += f"<p>Free edges reach 90% at mode {i} ({f:.4f} Hz). Edge beams reach it at mode {j} ({g:.4f} Hz). The two Y profiles at the 25 storey centres have a modal assurance criterion of {mac:.8f}. A value near 1 indicates proportional shapes.</p>"
    body += f"<p>Vertical slab modes before the crossing decrease from {n} to {m}. At 70 modes, the Y total changes by {b[-1] - a[-1]:+.4f} percentage points.</p>"
    body += '<svg viewBox="0 0 900 271" role="img" aria-label="Cumulative Y mass for both M0 models" style="width:100%;max-width:960px">'

    def X(k):
        return 70 + (k - 9) * 13

    def Y(k):
        return 226 - (k - 89) * 42

    for val in (89, 90, 91, 92, 93):
        y = Y(val)
        colour = "#b45126" if val == 90 else "#d7e4ec"
        body += f'<text x="8" y="{y + 5}">{val}%</text><path d="M62 {y} H868" stroke="{colour}" stroke-dasharray="5 4"/>'
    for k in (9, 16, 25, 40, 55, 66, 70):
        body += f'<text x="{X(k)}" y="251" text-anchor="middle">{k}</text>'
    for vals, left, name, color in (
        (a, 75, "Free edges", "#365798"),
        (b, 315, "With beams", "#007762"),
    ):
        body += (
            f'<text x="{left}" y="24" fill="{color}" font-weight="bold">{name}</text>'
        )
        points = " ".join(f"H{X(k)} V{Y(vals[k - 1])}" for k in range(10, 71))
        body += f'<path d="M70 {Y(vals[8])} {points}" stroke="{color}" fill="none" stroke-width="3"/>'
    return body + "</svg>"


def compare(home, free):
    out = home / "Edge_Beams"
    audits = read(home / "Mode_Audit.csv")
    rows = []
    for i in range(7):
        label = "M" + str(i)
        base = home / free / label
        edge = out / label
        if not all((p / "Shapes.json").is_file() for p in (base, edge)):
            continue
        before, after = [
            json.loads((p / "Shapes.json").read_bytes()) for p in (base, edge)
        ]
        beam = json.loads((edge / "Edge_Beams.json").read_bytes())
        mass = float(beam["added_mass_t"])
        if not (
            before["mesh"] == "refined_core"
            and after["mesh"] == "edge_beams"
            and after["layout"] == label
            and beam["members"] == 50
            and beam["segments"] == 600
            and math.isclose(mass, after["added_beam_mass_t"])
            and all(
                before[k] == after[k]
                for k in (
                    "layout",
                    "devices",
                    "source_modes",
                    "model_sha256",
                    "config_sha256",
                    "diaphragm",
                    "wall_floor",
                    "opening_plane_floor",
                )
            )
        ):
            raise ValueError("Unmatched layout or mesh")
        left, right = [read(p / "Mode_Shapes.csv") for p in (base, edge)]
        for data in (left, right):
            if [int(r["mode"]) for r in data[:70]] != list(range(1, 71)) or any(
                float(r["diaphragm_gap_over_peak"]) > 1.0e-7 for r in data
            ):
                raise ValueError("Mode order or diaphragm mismatch")
        for i, axis in enumerate("XY"):
            (audit,) = [
                r
                for r in audits
                if r["layout"] == label and r["basis"] == "layout" and r["axis"] == axis
            ]
            m = float(audit["project_mass_t"])
            if (
                not math.isclose(m + mass, after["project_mass_t"][i], abs_tol=1.0e-6)
                or audit["modes_sha256"] != before["source_modes"]
            ):
                raise ValueError("Mass denominator or source mismatch")
            for kind, data, den in [("Free", left, m), ("Beam", right, m + mass)]:
                if any(
                    not math.isclose(
                        float(r[axis + "_pct"]),
                        100 * float(r[axis + "_t"]) / den,
                        abs_tol=1.0e-9,
                    )
                    for r in data
                ):
                    raise ValueError(
                        "Participation failed independent denominator check"
                    )
                freq = max(data[:70], key=lambda r: float(r[axis + "_t"]))
                rows.append(
                    dict(
                        layout=label,
                        axis=axis,
                        edge=kind,
                        fvds=after["devices"],
                        project_mass_t=den,
                        **metrics(data, axis),
                        major_mode=freq["mode"],
                        major_Hz=float(freq["Hz"]),
                        major_pct=float(freq[axis + "_pct"]),
                        vertical_slab_modes_1_70=sum(
                            float(x["z_slab_off_wall_pct"]) > 99 for x in data[:70]
                        ),
                    )
                )
    if not rows:
        raise ValueError("No matched complete trials")
    with (out / "Edge_Comparison.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    body = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Kobe study | Core edge beams</title><style>
body{font:16px/1.55 system-ui;margin:32px auto;max-width:1120px;color:#18364b;padding:0 16px}a{color:#006354}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:8px;text-align:right;border-bottom:1px solid #cddbde;white-space:nowrap}th{background:#15364b;color:white}tr.beam{background:#e4f3ef}div{overflow:auto}
p{max-width:940px}header{border-left:5px solid #057b70;padding:1px 18px;background:#f2f6f8}small{color:#476172}</style>
<h1>Core slab · 600 × 800 mm edge-beam trial</h1>
<p>Two 6 m edge beams per floor along X = 8 and 16 m from Y = 6 to 12 m. The two variants share the same local 0.5 m slab refinement, wall joints and 32 supports. Each beam follows the original ULS frame model with 35% flexural inertia and the original torsion constant. Both beam ends connect to existing wall joints.</p>"""
    body += f"<header><p><b>{len(rows) // 4} of 7 layouts compared</b> · 70 elastic modes each. Added gross member mass {mass:.3f} t. No change to the source floors or running Kobe analyses.</p></header>"
    if rows[0]["layout"] == "M0":
        body += sway_plot(home, free, out)
    body += "<h2>Where does cumulative mass reach 90%?</h2><p>Compare percentages at the same mode count as well as the crossing. The X and Y columns are the two directions of a single set of modes. The last column counts modes dominated by vertical slab motion off the walls (over 99% of mass-weighted motion, first 70 modes).</p>"
    body += "<div><table><tr><th>Layout</th><th>Edges</th><th>90% X</th><th>90% Y</th><th>X at 40</th><th>Y at 40</th><th>X at 70</th><th>Y at 70</th><th>Vertical</th></tr>"
    for i in range(0, len(rows), 4):
        for j in (0, 1):
            x, y = rows[i + j], rows[i + 2 + j]
            body += f'<tr class="{x["edge"].lower()}"><td>{x["layout"]}</td><td>{x["edge"]}</td><td>{x["first90"]}</td><td>{y["first90"]}</td><td>{x["at_40"]:.4f}%</td><td>{y["at_40"]:.4f}%</td><td>{x["at_70"]:.4f}%</td><td>{y["at_70"]:.4f}%</td><td>{x["vertical_slab_modes_1_70"]}</td></tr>'
    body += (
        '</table></div><p><a href="Edge_Comparison.csv">Download directional results</a> · <a href="../'
        + html.escape(free)
        + '/M0/Core_Review.html">Free-edge checks</a> · <a href="../Y_Mode_Review.html">Mode shapes</a></p>'
    )
    body += "<h2>Evidence by layout</h2>"
    for label in sorted({r["layout"] for r in rows}):
        body += f'<p>{label} · <a href="{label}/Edge_Beams.json">Section and node tags</a> · <a href="{label}/Mode_Shapes.csv">Modal results</a> · <a href="{label}/Patch.json">Floor mass audit</a></p>'
    body += "<p>These are first-order unloaded modal sensitivity tests. An added beam changes stiffness and mass. Its gravity transfer, reinforcement, constructability and nonlinear response require separate verification. The original export has free edges.</p></html>"
    if (out / "Gravity/Gravity.html").is_file():
        body = body.replace(
            "</h1>",
            '</h1><p><a href="Gravity/Gravity.html">Gravity, self-weight and load paths for M0–M6</a></p>',
            1,
        )
    (out / "Edge_Review.html").write_text(body, encoding="utf-8")
    for file in (home / "Y_Mode_Review.html", home / "Mode_Audit.html"):
        if file.exists():
            text = file.read_text(encoding="utf-8")
            if 'href="Edge_Beams/Edge_Review.html"' not in text and "</h1>" in text:
                file.write_text(
                    text.replace(
                        "</h1>",
                        '</h1><p><a href="Edge_Beams/Edge_Review.html">Compare the 600 × 800 mm edge-beam alternative</a></p>',
                        1,
                    ),
                    encoding="utf-8",
                )
    return rows


if __name__ == "__main__":
    rows = compare(
        Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "Refined_Core"
    )
    print(len(rows) // 4, "layouts")
