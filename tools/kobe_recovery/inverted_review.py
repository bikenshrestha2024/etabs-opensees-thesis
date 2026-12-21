"""Active inverted V designs, local observations and separate tower pilots. [REF inverted_review.py.md]"""

import csv
import json
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

from .apex_capacity import MISSING, screen
from .inverted_design import (
    COMMON,
    GRID,
    check,
    choose,
    rating,
    read,
    reserve_force,
    schedule,
    sha,
    study,
)
from .nodal_review import LINK, STYLE, link, table, unchanged


def sizes(home):
    plans = []
    tests = []
    for m in GRID:
        folder = study(home, m)
        doc = schedule(m, home)
        row = choose(doc["trials"], layout=m)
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
        url = f"../../../Layouts_Study/{folder.name}/{m}/"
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
                    f"{reserve_force(point):,.1f}",
                    "Selected"
                    if point == row
                    else (
                        "Over limit"
                        if not point["eligible"]
                        else "Reserve short"
                        if reserve_force(point) > rating.FORCE_LIMIT
                        else "Within"
                    ),
                )
            )
    return plans, tests


def tower(root, selected):
    entries = []
    folder = root / "InvertedCommon"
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
                    link("InvertedCommon/" + phase["csv"], phase["name"]),
                    f"{phase['nodes']:,}",
                    "Gravity",
                    f"{phase['max_force_kN']:.3g}",
                    f"{phase['max_moment_kNm']:.3g}",
                    "Unchanged",
                )
            )
    for axis in ("XY", "YX"):
        p = root / "InvertedCommonDynamic1" / axis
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
                link(f"InvertedCommonDynamic1/{axis}/Report.json", axis),
                link(f"InvertedCommonDynamic1/{axis}/Nodes.csv", "Nodes"),
                f"{r['rows'][-1]['t']:.3f} s",
                f"{max(x['force_kN'] for x in r['rows']):.3g}",
                f"{max(x['moment_kNm'] for x in r['rows']):.3g}",
                "Unchanged",
            )
        )
    return entries


def joints(home, root):
    data = []
    summary = []
    for model in GRID:
        report = screen(home, model, study(home, model))
        summary.append(
            (
                model,
                len(report["nodes"]),
                f"{report['peak_horizontal_kN']:,.1f}",
                f"{report['peak_vertical_kN']:,.1f}",
                f"{report['max_one_face_ratio']:.2f}",
                f"{report['max_both_faces_ratio']:.2f}",
                report["status"],
            )
        )
        for n in report["nodes"]:
            info = {
                "model": model,
                "C": report["nominal"],
                "status": report["status"],
                "schedule_sha256": report["schedule_sha256"],
            }
            for key, val in n.items():
                if isinstance(val, dict):
                    info.update({f"{key}_{k}": v for k, v in val.items()})
                else:
                    info[key] = val
            data.append(info)
    with NamedTemporaryFile(
        "w", encoding="utf-8-sig", newline="", dir=root, delete=False
    ) as out:
        writer = csv.DictWriter(out, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    Path(out.name).replace(root / "Joint_demands.csv")
    needs = "".join(f"<li>{escape(x)}</li>" for x in MISSING)
    return f"""<h2>Beam midpoint demands</h2>
    {table("Layout|Joints|Peak H kN|Peak vertical kN|One face|Both faces|Capacity", summary)}
    <p>Each peak uses the two concurrent leg forces. The largest horizontal and vertical components can occur at different times. The <a href="Joint_demands.csv">joint register</a> gives the other component at each peak, the event, the beam ID and both device tags.</p>
    <aside>All {len(data)} beam joints require review. Ratios compare peak horizontal force to the nominal tensile yield of six 32 mm trial bars at 500 MPa on one face ({report["face_yield_kN"]:,.1f} kN) or both faces combined. Neither calculation establishes a developed tie or accounts for existing flexure. The pin model in the register is a separate, static reference.</aside>
    <details><summary>Missing capacity evidence</summary><ul>{needs}</ul><a href="{LINK}apex_capacity.py.md">Joint model and references</a></details>"""


def stiffness(root, selected):
    path = root / "Condition.json"
    if not path.exists():
        return "<p>Preload conditioning data pending.</p>"
    doc = read(path)
    receipt = read(root / "InvertedCommon/Report.json")
    check(
        doc["selection"] == selected
        and doc["capture_sha256"] == receipt["capture_sha256"]
        and doc["matrix_sha256"] == sha(root / "InvertedCommon/K.npz")
        and all(
            doc["dynamic"][axis]["nodes_sha256"]
            == sha(root / "InvertedCommonDynamic1" / axis / "Nodes.csv")
            for axis in ("XY", "YX")
        ),
        "Rebuild phase diagnostics",
    )
    rows = []
    for r, p in zip(doc["phases"], receipt["phases"], strict=True):
        check(
            r["csv_sha256"] == p["csv_sha256"] and r["phase"] == p["name"],
            "Stale phase",
        )
        key = max(r["spread"], key=r["spread"].get)
        rows.append(
            (
                r["phase"],
                f"{r['equations']:,}",
                f"{key} × {r['spread'][key]:.3g}",
                f"{r['raw']['condition_1_lower']:.3g}",
                f"{r['scaled']['condition_1_lower']:.3g}",
                f"{r['scaled']['backward_error_inf']:.3g}",
            )
        )
    return f"""<h2>Gravity stiffness and conditioning</h2>
    {table("Phase|Equations|Largest diagonal ratio|Raw κ₁ estimate|Scaled κ₁ estimate|Scaled solve error", rows)}
    <p>Each subset holds excluded equations fixed. The estimates are lower bounds. Diagonal scaling changes numerical units for this check only. A small backward error for one load vector cannot establish response accuracy or rule out softening during shaking. See the <a href="Condition.json">matrix and node checks</a> and <a href="{LINK}phase_tangent.py.md">method</a>.</p>"""


def common_peaks(rows, modal):
    """Compare vertical pair forces at the same 701 recorder times in absolute kN."""
    import math

    clock = {}
    for row in rows:
        t = float(row["t"])
        i = round(t * 100)
        if abs(t - i / 100) > 1e-8:
            continue
        f = float(row["apex_Fz_kN"])
        expected = (
            -3.8
            / math.hypot(3, 3.8)
            * (float(row["link105009_kN"]) + float(row["link105010_kN"]))
        )
        check(
            i not in clock
            and math.isfinite(f)
            and math.isclose(f, expected, abs_tol=1.0e-6),
            "Check apex sign or time",
        )
        clock[i] = f
    check(
        set(clock) == set(range(701))
        and len(modal) == 701
        and all(map(math.isfinite, modal)),
        "Missing matched recorder times",
    )
    return (
        max(map(abs, modal)),
        max(map(abs, clock.values())),
        max(abs(clock[i] - f) for i, f in enumerate(modal)),
    )


def transfer_gap(home, root, selected):
    report = root / "Common_cut.json"
    if not report.is_file():
        return ""
    import numpy as np

    doc = read(report)
    check(
        doc["schedule"] == selected
        and doc["group"] == "Corrected"
        and doc["live_factor"] == 0.3,
        "Superseded cut",
    )
    folder = study(home, "M6")
    legs = read(folder / "Selected/M6.json")["links"]
    idx = [i for i, r in enumerate(legs) if r["node_j"] == 4860]
    check(
        sorted(legs[i]["tag"] for i in idx) == [105009, 105010],
        "Expected pair at node 4860",
    )
    rows = []
    for axis in ("XY", "YX"):
        n = max(
            (n for n in (2, 4, 8, 16, 32) if f"{axis}_{n}" in doc["cases"]),
            default=None,
        )
        if n is None:
            continue
        key = f"{axis}_{n}"
        sub = root.parent / "KobeReversal/Corrected" / key / "History.csv"
        case = folder / "M6" / f"M6_Kobe_{axis}"
        file = case / "History.npz"
        check(
            sha(file) == read(case / "Complete.json")["artifacts"]["History.npz"]
            and sha(sub) == doc["cases"][key]["hashes"]["History.csv"],
            "Changed pair history",
        )
        with np.load(file, allow_pickle=False) as history:
            check(
                np.allclose(
                    history["time_s"][:701], np.arange(701) / 100, atol=1e-8, rtol=0
                ),
                "Wrong screen clock",
            )
            modal = -3.8 / np.hypot(3, 3.8) * history["force_kN"][:701, idx].sum(axis=1)
        with sub.open(newline="") as stream:
            result = common_peaks(csv.DictReader(stream), modal)
        rows.append((axis, 10 / n, *(f"{x:.2f}" for x in result)))
    if not rows:
        return ""
    return f"""<aside><strong>Open issue at node 4860.</strong> Compare the local and modal vertical demands before relying on the screening envelope. Both legs act together. Force cancellation changes when the local beam, slab and wall move differently. Keep both demands visible and verify full-tower response before selecting connection capacity.</aside>
    {table("Kobe|Local step ms|Modal peak kN|Local peak kN|Largest signed-history gap kN", rows)}
    <p>Both peaks use the same 701 times from 0 to 7 s at C = 5,200. The last column is the largest absolute difference of simultaneous signed actions. Internal step peaks in the opening report can be larger. <a href="Attachments.html">Trace joint and member forces</a>.</p>"""


def kobe(home):
    curves = {}
    rows = []
    reference = None
    for i in range(7):
        name = f"M{i}"
        parent = study(home, name) if name in GRID else home / "Layouts_Study/Runs"
        for axis in ("XY", "YX"):
            folder = parent / name if name in GRID else parent
            case = folder / f"{name}_Kobe_{axis}"
            doc = read(case / "Complete.json")
            d = doc["identity"]
            signature = (d["x_sha256"], d["y_sha256"])[:: 1 if axis == "XY" else -1] + (
                d["engine"],
                d["kernel"],
            )
            if reference is None:
                reference = signature
            check(
                d["layout"] == name
                and d["assignment"] == axis
                and d["event"] == "Kobe"
                and d["dt_s"] == 0.01
                and d["duration_s"] == 40.94
                and signature == reference
                and all(
                    doc["artifacts"][f] == sha(case / f)
                    for f in ("Response.csv", "Storeys.csv")
                )
                and (name not in GRID or doc["cd"] == COMMON),
                "Kobe reference mismatch",
            )
            with (case / "Response.csv").open(newline="") as f:
                items = list(csv.DictReader(f))
            check(
                len(items) == 4095
                and all(
                    abs(float(r["time_s"]) - j / 100) < 1.0e-8
                    for j, r in enumerate(items)
                ),
                "Invalid sampled clock",
            )
            path = "../../../" + case.relative_to(home).as_posix() + "/"
            values = []
            for direction in "XY":
                columns = [
                    f"roof_{direction}_mm",
                    f"base_{direction}_kN",
                    f"max_abs_drift_{direction}_pct",
                    f"story13_{direction}_deformation_mm",
                ]
                numbers = [[float(r[key]) for r in items] for key in columns]
                curves[name + axis + direction] = [
                    [round(n, 6) for n in series] for series in numbers
                ]
                values.append([max(map(abs, series)) for series in numbers])
            roof, base, drift, deform = [
                max(a, b) for a, b in zip(*values, strict=True)
            ]
            rows.append(
                (
                    name,
                    link(path + "Response.csv", axis),
                    f"{roof:.2f}",
                    f"{base:,.0f}",
                    link(path + "Storeys.csv", f"{drift:.4f}"),
                    f"{deform:.2f}",
                )
            )
    template = (
        Path(__file__).with_name("inverted_curves.html").read_text(encoding="utf8")
    )
    return template.replace(
        "<!--table-->", table("Model|Record|Roof mm|Base kN|Drift %|Storey 13 mm", rows)
    ).replace("/*curves*/", json.dumps(curves, allow_nan=False, separators=(",", ":")))


def main(home):
    root = home / "Joint_Review/Consistency/NodePhases"
    plans, tests = sizes(home)
    from .inverted_design import match_grids

    matched = match_grids({m: schedule(m, home)["links"] for m in GRID})
    with NamedTemporaryFile(
        "w", encoding="utf-8-sig", newline="", dir=root, delete=False
    ) as f:
        w = csv.writer(f)
        w.writerow(
            [
                "storey",
                "axis",
                "bay",
                "foot",
                "apex",
                "M2_C",
                "M4_C",
                "M6_C",
                "K_kN_m",
                "alpha",
            ]
        )
        for k, group in sorted(matched.items()):
            w.writerow(
                [
                    *k,
                    *(group[m]["Cd"] if m in group else "" for m in GRID),
                    group["M6"]["K"],
                    group["M6"]["alpha"],
                ]
            )
    Path(f.name).replace(root / "Grid_match.csv")
    selected = sha(home / "Layouts_Study/Common/Selected/M6.json")
    files = " ".join(
        link(f, x)
        for f, x in (
            ("Mirrored/index.html", "Mirrored singles"),
            ("Sensitivity.html", "Kobe sensitivity"),
            ("Interface.html", "4860 and stiffness"),
            ("Device_check.html", "Device verification"),
            ("Common_cut.html", "7 s openings"),
            ("Attachments.html", "Load paths"),
            ("Joint_Kobe.xlsx", "Excel"),
            ("Attachment_Nodes.xlsx", "Joints and nodes"),
            ("Joint_Kobe.docx", "Word"),
        )
        if (root / f).is_file()
    )
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inverted V · Design trials</title><style>{STYLE}</style>
<header><small>M0–M6 &nbsp; / &nbsp; RESEARCH STUDY</small><h1>Inverted V dampers</h1>
<nav><a href="Layouts.html">3D layouts</a><a href="#response">M0–M6 response</a><a href="#apex">Beam forces</a><a href="#tower">M6 tower</a><a href="../Review.html">Stress checks</a><a href="Review.html">Earlier layouts</a><a href="{LINK}inverted_design.py.md">Sources</a>{files}</nav></header>
<main><section><h2>One device specification across three configurations</h2>
<p>Two inclined dampers connect separate lower corners to the upper beam midpoint. Each leg spans 3.0 m horizontally and rises 3.8 m. Steel X bays remain intact. M0, M1, M3 and M5 have no damper substitutions.</p>
{table("3D|Leg list|C per leg|Drift %|Bound kN/leg|Travel mm|Peak Fz kN|Kobe XY|Kobe YX", plans)}
<p>Select a model to rotate the geometry, a leg count for its schedule, a force for per-device peaks or XY and YX for the Kobe response. Peak Fz is the maximum absolute vertical midpoint force over all sampled times and property trials. The device force and travel are separate envelopes.</p>
<aside><strong>Screening only.</strong> Eight record pairs in two assignments use 96 elastic modes with nonlinear Maxwell links. Confirm physical stiffness, weight, piston limits, pin details, vertical transfer and cyclic beam capacity before design use. Full nonlinear histories remain unverified.</aside>
</section><section><h2>Coefficient and capacity checks</h2>
<p>C is in kN/(m/s)⁰·⁴ per leg. Choose one common setting with the lowest worst centre drift across the three layouts among tested sizes meeting the provisional 3,000 kN and 125 mm limits. The force bound uses the greater of peak force and 1.15 C times peak piston speed raised to 0.4. The checks cover ±15% in C and an extra 10 mm of travel. Axial stiffness remains an assumed 362,478 kN/m per leg.</p>
{table("Model|C|Drift %|Roof mm|Base kN|Nominal kN/leg|Bound kN/leg|1.30× speed kN|Trial", tests)}
<p><a href="Grid_match.csv">All grids</a> use the same C, axial stiffness and exponent in M2, M4 and M6. Each coefficient must pass all three layouts. At 5,471, M2 exceeds the 3,000 kN trial rating under the additional piston-speed check. Raising only estimated speed by 30% is a sensitivity inspired by <a href="https://www.wbdg.org/FFC/DHS/fema_p_1051_pt1and2_2015.pdf#page=126">NEHRP §18.2.4.6</a>. Its redundancy conditions and hazard level have not been established for this project.</p>
</section><section id="response">{kobe(home)}</section><section id="apex">{transfer_gap(home, root, selected)}{joints(home, root)}</section><section><h2>M6 opening and beam transfer</h2>
<p>The <a href="Common_cut.html">opening study</a> imposes the M6 storey 13 Kobe deformation at bay 3–BC. Compare 462, 710 and both legs at upper node 4860 on matching clocks. The report separates incomplete steps and identifies changes under time refinement. The boundary motion comes from the reduced model.</p>
</section><section id="tower"><h2>M6 full tower checks</h2>
<p>Preload phases overlap. The final column checks for a change after reassembly at a fixed state. Residuals are unbalanced free-equation components. The initial three increments cannot establish high-drift accuracy.</p>
{table("Check|Coverage|Through|Max kN|Max kN·m|Refresh", tower(root, selected))}
<p>Checks cover all 20,755 nodes for reactions, including 25 diaphragm masters. Element stress samples belong to the attached elements. Slabs report section resultants. See the linked files for channel coverage.</p></section><section>{stiffness(root, selected)}</section></main></html>"""
    with NamedTemporaryFile("w", dir=root, encoding="utf8", delete=False) as out:
        out.write(html)
    Path(out.name).replace(root / "Inverted.html")


if __name__ == "__main__":
    main(Path.cwd())
