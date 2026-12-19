"""Compare the first-order M0 model with a separately refined free-edge domain."""

import csv, json, sys, math, html
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def layouts(home, folder):
    """Only compare complete refined records against their own source fingerprints."""
    audits = read(home / "Mode_Audit.csv")
    rows = []
    for i in range(7):
        layout = f"M{i}"
        path = folder / layout
        if not (path / "Shapes.json").exists():
            continue
        info = json.loads((path / "Shapes.json").read_bytes())
        modes = read(path / "Mode_Shapes.csv")
        if (
            info.get("mesh") != "refined_core"
            or info["layout"] != layout
            or info["diaphragm"] != 16675
            or info["wall_floor"] != 1025
            or len(modes) != info["modes"]
            or len(modes) < 70
            or [int(r["mode"]) for r in modes] != list(range(1, len(modes) + 1))
        ):
            raise ValueError("Incomplete refined record")
        for axis in "XY":
            (audit,) = [
                r
                for r in audits
                if r["layout"] == layout
                and r["basis"] == "layout"
                and r["axis"] == axis
            ]
            if (
                info["source_modes"] != audit["modes_sha256"]
                or info["model_sha256"] != audit["model_sha256"]
                or info["devices"] != int(audit["FVDs"])
            ):
                raise ValueError("Mismatch in baseline evidence")
            vals = [float(r[axis + "_pct"]) for r in modes[:70]]
            if (
                not all(math.isfinite(v) and v >= 0 for v in vals)
                or sum(vals) > 100.00001
            ):
                raise ValueError("Invalid refined modal mass")
            crossing = next((j for j in range(1, 71) if sum(vals[:j]) >= 90), ">70")
            rows.append(
                dict(
                    layout=layout,
                    axis=axis,
                    FVDs=info["devices"],
                    original_first90=audit["first_90"],
                    refined_first90=crossing,
                    original_40=float(audit["at_40"]),
                    refined_40=sum(vals[:40]),
                    original_66=float(audit["at_66"]),
                    refined_66=sum(vals[:66]),
                    refined_70=sum(vals),
                )
            )
    if rows:
        with (folder / "Layout_Comparison.csv").open("w", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return rows


def compare(home, refined):
    import numpy as np

    baseline = home / "Mode_Review/M0"
    datasets = []
    for path in (baseline, refined):
        info = json.loads((path / "Shapes.json").read_bytes())
        rows = read(path / "Mode_Shapes.csv")
        if (
            info["layout"] != "M0"
            or len(rows) != info["modes"]
            or info["devices"]
            or len(rows) < 66
        ):
            raise ValueError("Missing M0 modes")
        with np.load(path / "Node_Map.npz") as data:
            idx = data["masters"]
            idx = idx[np.argsort(data["xyz"][idx, 2])]
            masses = data["mass"].sum(0)
            elevations = data["xyz"][idx, 2]
        uy = np.asarray(
            [
                np.load(path / f"phi_{i}.npy", mmap_mode="r")[idx, 1]
                for i in range(1, len(rows) + 1)
            ]
        )
        if not np.isfinite(uy).all():
            raise ValueError("Invalid floor vectors")
        datasets.append((info, rows, uy, masses, elevations))
    (base, old, u, m0, z0), (new, rows, v, m1, z1) = datasets
    if (
        any(
            new[k] != base[k]
            for k in (
                "model_sha256",
                "config_sha256",
                "source_modes",
                "wall_floor",
                "opening_plane_floor",
            )
        )
        or new.get("mesh") != "refined_core"
    ):
        raise ValueError("Incompatible modal sources")
    if not np.array_equal(z0, z1) or not np.allclose(m0, m1, atol=1.0e-7, rtol=0):
        raise ValueError("Elevations or translational mass changed")
    if new["diaphragm"] - base["diaphragm"] != 2950:
        raise ValueError("Invalid added nodes")
    # Match global shapes at the 25 common masters. Omit near-zero Y responses.
    candidates = [i for i, r in enumerate(rows) if float(r["Y_pct"]) > 0.1]
    matches = []
    for mode in (1, 4, 7, 66):
        a = u[mode - 1]
        mac = [(a @ v[j]) ** 2 / ((a @ a) * (v[j] @ v[j])) for j in candidates]
        j = candidates[int(np.argmax(mac))]
        f, g = float(old[mode - 1]["Hz"]), float(rows[j]["Hz"])
        matches.append(
            dict(
                original=mode,
                refined=j + 1,
                original_Hz=f,
                refined_Hz=g,
                change_pct=100 * (g / f - 1),
                MAC=max(mac),
                original_Y_pct=float(old[mode - 1]["Y_pct"]),
                refined_Y_pct=float(rows[j]["Y_pct"]),
            )
        )
    if len({r["refined"] for r in matches}) != len(matches):
        raise ValueError("Ambiguous Y mode match")
    with (refined / "Y_Comparison.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(matches[0]))
        w.writeheader()
        w.writerows(matches)
    lines = []
    for label, r in [("1 m", old), ("Local refinement", rows)]:
        y = np.cumsum([float(x["Y_pct"]) for x in r])
        crossing = next((j + 1 for j, n in enumerate(y) if n >= 90), "—")
        band = [
            x
            for x in r[40:65]
            if float(x["z_slab_off_wall_pct"]) > 99
            and x["x"] in ("8.0", "16.0")
            and x["y"] == "9.0"
        ]
        lines.append([label, f"{y[39]:.5f}%", crossing, f"{y[69]:.5f}%", len(band)])

    def table(header, values):
        return (
            "<table><tr>"
            + "".join(f"<th>{s}</th>" for s in header)
            + "</tr>"
            + "".join(
                "<tr>"
                + "".join(f"<td>{html.escape(str(x))}</td>" for x in row)
                + "</tr>"
                for row in values
            )
            + "</table>"
        )

    slab = read(home / "Core_Slab_Convergence.csv")
    differences = []
    for row in slab:
        if row["pitch_m"] != "local":
            continue
        ref = next(
            x
            for x in slab
            if x["pitch_m"] == "0.125"
            and all(x[k] == row[k] for k in ("shell", "line_rotation"))
        )
        delta = [
            100 * (float(row[k]) / float(ref[k]) - 1)
            for k in ("f1_Hz", "f2_Hz", "left_mm")
        ]
        if not math.isclose(
            float(row["load_kN"]), float(row["recovered_kN"]), abs_tol=1.0e-6
        ):
            raise ValueError("Load imbalance")
        differences.append(
            [row["shell"], row["line_rotation"].replace("rotation_", "")]
            + [f"{v:+.3f}%" for v in delta]
        )
    if len(differences) != 4:
        raise ValueError("Missing plate comparison")
    path = refined / "Core_Review.html"
    body = """<!doctype html><html lang="en"><meta charset="utf-8"><title>M0 | Free-edge slab sensitivity</title>
<style>body{margin:36px auto;padding:0 24px;max-width:990px;font:17px/1.55 system-ui;color:#17334a}h2{margin:32px 0 10px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:9px;border-bottom:1px solid #cddddd}th{background:#17334a;color:white}td:first-child,th:first-child{text-align:left}tr:nth-child(odd){background:#eff7f5}a{color:#006457}</style>
<h1>M0 · Free-edge slab sensitivity</h1>
<p>25 floors · 32 supports · no dampers · no added beams. The slab spans X = 8–16 m and Y = 6–12 m. Both sides remain free between the opening walls. A 0.5 m local mesh meets the original wall joints with transition panels. All 2,950 new joints follow the existing floors in plane. The total mass is unchanged.</p>
<h2>How much Y mass participates?</h2>"""
    body += table(["Mesh", "40 modes", "First ≥90%", "70 modes", "Edge modes*"], lines)
    body += "<p>*Count within modes 41–65 with more than 99% vertical mass-weighted motion off wall lines and peak vertical motion at either free-edge midpoint.</p><h2>Matched Y sway</h2>"
    body += table(
        [
            "Original",
            "Refined",
            "Original Hz",
            "Refined Hz",
            "Change",
            "Shape MAC",
            "Y share before",
            "Y share after",
        ],
        [
            [
                r["original"],
                r["refined"],
                f"{r['original_Hz']:.6f}",
                f"{r['refined_Hz']:.6f}",
                f"{r['change_pct']:+.4f}%",
                f"{r['MAC']:.8f}",
                f"{r['original_Y_pct']:.4f}%",
                f"{r['refined_Y_pct']:.4f}%",
            ]
            for r in matches
        ],
    )
    body += "<p>MAC compares the signed Y displacement profiles at the 25 floor centres up to a common scale and sign. A value of 1 indicates proportional profiles. Candidates have more than 0.1% Y mass.</p><h2>Isolated slab vs 0.125 m reference</h2>"
    body += table(
        [
            "Shell",
            "Line rotations",
            "First frequency",
            "Second frequency",
            "Edge deflection",
        ],
        differences,
    )
    all_rows = layouts(home, refined.parent)
    if all_rows:
        body += '<h2>Directional mass by layout</h2><p>Completed checks only. The full table includes both axes. <a href="../Layout_Comparison.csv">Download the comparison</a></p>'
        body += table(
            [
                "Layout",
                "FVDs",
                "First ≥90% before",
                "After",
                "40 before",
                "After",
                "66 before",
                "After",
            ],
            [
                [
                    r["layout"] + " " + r["axis"],
                    r["FVDs"],
                    r["original_first90"],
                    r["refined_first90"],
                ]
                + [
                    f"{r[k]:.4f}%"
                    for k in ("original_40", "refined_40", "original_66", "refined_66")
                ]
                for r in all_rows
            ],
        )
    body += "<h2>Scope</h2>"
    body += '<p>Uniform diagnostic load of 381.547 kN. The two line-rotation cases bracket slab behavior under idealized support assumptions. The building comparison uses unloaded elastic modes. Nonlinear performance and structural acceptance remain unverified.</p><p><a href="Y_Comparison.csv">Matched modes</a> · <a href="Mode_Shapes.csv">Refined vectors summary</a> · <a href="Patch.json">Mass by floor</a> · <a href="../../Core_Slab_Convergence.csv">Slab convergence</a> · <a href="../../Y_Mode_Review.html">Original mode review</a></p></html>'
    path.write_text(body, encoding="utf-8")
    source = home / "Y_Mode_Review.html"
    if source.is_file():
        original = source.read_text(encoding="utf-8")
        link = path.relative_to(home).as_posix()
        if link not in original and '<a href="Mode_Audit.html">' in original:
            source.write_text(
                original.replace(
                    '<a href="Mode_Audit.html">',
                    f'<a href="{html.escape(link)}">Free-edge refinement comparison</a> · <a href="Mode_Audit.html">',
                    1,
                ),
                encoding="utf-8",
            )
    print(
        lines,
        matches[-1],
        max(abs(r["change_pct"]) for r in matches),
        min(r["MAC"] for r in matches),
    )
    return path


if __name__ == "__main__":
    parent = Path(sys.argv[1])
    compare(
        parent, parent / (sys.argv[2] if len(sys.argv) > 2 else "Refined_Core") / "M0"
    )
