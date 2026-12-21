"""Read private local stress checks without starting a solver. [REF stress_review.py.md]"""

import argparse
import csv
import json
import math
from html import escape
from itertools import pairwise
from pathlib import Path

from . import core_probe, sequence_inputs, sequence_probe, wall_runtime
from .m6_wall_audit import digest, require
from .stress_tab import nodal_file, nodal_status, reversal_file

ERRORS = (
    OSError,
    ValueError,
    KeyError,
    IndexError,
    TypeError,
    AttributeError,
    csv.Error,
)


def link(root, path, label):
    if not (root / path).is_file():
        return label
    return f'<a href="{path}">{label}</a>'


def checked_scans(folder, times, core=True, *, use_wall_limit=False, through=None):
    """Check simultaneous wall and beam observations, including preload."""
    from .wall_scan import LIMIT_KPA

    panels, nodes, beams, ends = (4250, 4662, 100, 1000) if core else (100, 132, 2, 20)
    if core:
        with (folder / "Scan_Nodes.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        require(
            len({int(r["node"]) for r in rows}) == len(rows) == 5062
            and sum(bool(r["wall_elements"]) for r in rows) == nodes
            and sum(bool(r["opening_ids"]) for r in rows) == ends,
            "Node inventory",
        )
    stress = force = moment = 0.0
    with (
        (folder / "Wall_Scan.csv").open(newline="") as w,
        (folder / "Coupling_Scan.csv").open(newline="") as b,
    ):
        walls, beam_rows = csv.DictReader(w), csv.DictReader(b)
        if through is not None:
            require(times[-1] == through, "Prefix clock")
            walls, beam_rows = prefix(walls, through), prefix(beam_rows, through)
        for t, x, y in zip(times, walls, beam_rows, strict=True):
            require(
                abs(float(x["time_s"]) - t) < 1e-8 and x["time_s"] == y["time_s"],
                "Scan clock",
            )
            require(
                int(x["wall_panels"]) == panels
                and int(x["wall_nodes"]) == nodes
                and int(x["vectors"]) == 28 * panels
                and int(y["openings"]) == beams
                and int(y["elements"]) == 9 * beams
                and int(y["nodes"]) == ends,
                "Scan coverage",
            )
            a = float(x["max_stress_change_kPa"])
            f = float(y["max_force_change_kN"])
            m = float(y["max_moment_change_kNm"])
            require(
                x["passed"] == y["balanced"] == "True"
                and float(x["max_strain_change"]) == 0
                and 0 <= a <= (LIMIT_KPA if use_wall_limit else 0)
                and 0 <= int(x["changed_vectors"]) <= 28 * panels
                and (a == 0) == (int(x["changed_vectors"]) == 0)
                and y["events"] in ("0", "[]")
                and int(y["changed"]) == 0
                and f
                == m
                == float(y["max_slip_change_m"])
                == float(y["max_rotation_change_rad"])
                == float(y["max_displacement_change"])
                == 0,
                f"Review needed at {t:g} s · wall {a:g} kPa · coupling {f:g} kN / {m:g} kN·m",
            )
            stress, force, moment = max(stress, a), max(force, f), max(moment, m)
    return stress, force, moment


def prefix(reader, end):
    """Read through a frozen committed time, ignoring a newer live step."""
    for row in reader:
        t = float(row["time_s"])
        require(math.isfinite(t), "Nonfinite scan time")
        if t > end + 1e-9:
            break
        yield row


def cell(root, path, case):
    folder = root / path
    label = link(root, path + "/Report.json", "Report")
    if not (folder / "Report.json").is_file():
        return '<td class="warn">Missing</td>', False
    try:
        r = json.loads((folder / "Report.json").read_bytes())
        scope = path.split("/")[0]
        core = scope == "Core"
        status = r["status"]
        if status != ("CORE_CHECK_COMPLETE" if core else "LOCAL_CHECK_COMPLETE"):
            return (
                f'<td class="warn">{escape(str(status))} · {label}<small>{escape(str(r.get("failure", "")))}</small></td>',
                False,
            )
        require(
            r["input"] == json.loads(json.dumps(case.metadata()))
            and r["runtime"]["upstream"] == wall_runtime.REVISION,
            "Source mismatch",
        )
        require(
            r["scope"]
            == {
                "Core": "isolated_core_peak",
                "Window": "local_peak_window",
                "Patch": "node_3967_patch",
            }[scope],
            "Scope mismatch",
        )
        if core:
            first, peak, last = core_probe.bounds(case)
            require(peak == r["peak_knot"], "Peak mismatch")
        else:
            first, last = sequence_probe.extent(case, scope == "Patch")
        count = last - first
        require(
            (first, last, count)
            == (r["first_knot"], r["last_knot"], r["verified_steps"]),
            "Incomplete interval",
        )
        require(
            0 <= r["force_kN"] <= 1e-4
            and 0 <= r["moment_kNm"] <= 1e-3
            and 0 <= r["elapsed_s"] < math.inf,
            "Equilibrium or timing",
        )
        suffix = ""
        if core:
            a, f, m = checked_scans(folder, [k * case.dt_s for k in range(5)])
            wall = link(root, path + "/Wall_Scan.csv", f"{a:g} kPa")
            beam = link(root, path + "/Coupling_Scan.csv", f"{f:g} kN · {m:g} kN·m")
            suffix = f"<td>{wall}<br>{beam}</td><td>{r['force_kN']:.3g}<br>{r['moment_kNm']:.3g}</td>"
        else:
            require(
                r["changed_layers"] == r["jump_kPa"] == 0
                and (r["wall_nodes"], r["vectors"], r.get("coupling_nodes", 0))
                == ((9, 112, 0) if scope == "Patch" else (132, 2800, 20)),
                "Local check",
            )
        details = link(
            root, path + "/Report.json", f"{count:,} steps · {r['elapsed_s']:.1f} s"
        )
        return (
            f"<td>{details}<small>{first * case.dt_s:g}–{last * case.dt_s:g} s</small></td>"
            + suffix,
            True,
        )
    except ERRORS as e:
        return (
            f'<td class="warn">{label} · Review needed<small>{escape(str(e))}</small></td>',
            False,
        )


def controls(root):
    points = []
    for path, title in (
        ("ReferencePoint", "Original"),
        ("RepairedReaction", "Research build"),
    ):
        p = path + "/Report.json"
        doc = json.loads((root / p).read_bytes())
        x = doc["results"][-1]
        require(
            abs(x["t"] - 0.8325) < 1e-8 and x["first"]["max_strain_change"] == 0,
            "Reference state",
        )
        points.append(
            f"<tr><th>{link(root, p, title)}</th><td>{x['first']['max_stress_change_kPa'] / 1000:.6g}</td><td>{x['reaction'][1]:.6g}</td><td>{x['reaction'][2]:.6g}</td></tr>"
        )
        if path == "ReferencePoint":
            require(
                x["first"]["layer"] == [106048, 4, 1]
                and x["first"]["max_stress_change_kPa"] > 0,
                "Unmatched reference",
            )
            ref = doc
        else:
            require(
                all(ref[k] == doc[k] for k in ("model_sha256", "history_sha256")),
                "Mismatched histories",
            )
    lines = []
    for name, key, title in (
        ("ReversalScan10", "stress10", "10 ms"),
        ("ReversalScan25", "stress2p5", "2.5 ms"),
    ):
        folder = root / name
        r = json.loads((folder / "Report.json").read_bytes())
        c = r["cases"][key]
        require(
            r["model_sha256"] == ref["model_sha256"]
            and c["complete"]
            and c["balanced"]
            and digest(folder / (key + ".csv")) == c["sha256"]
            and all(
                digest(folder / key / k) == c["scans"][k]
                for k in ("Wall_Scan.csv", "Coupling_Scan.csv")
            ),
            "Unverified reversal",
        )
        times = []
        shear = math.nan
        with (folder / (key + ".csv")).open(newline="") as stream:
            for row in csv.DictReader(stream):
                times.append(float(row["t"]))
                if abs(times[-1] - 0.4) < 1e-8:
                    shear = float(row["h462_kN"])
        require(
            len(times) == c["replay_attempts"] + 1
            and math.isfinite(shear)
            and all(a < b for a, b in pairwise(times))
            and times[0] == 0
            and abs(times[-1] - 1.6) < 1e-8,
            "Reversal clock",
        )
        checked_scans(folder / key, times, False)
        source = link(root, name + "/Report.json", title)
        data = link(root, f"{name}/{key}.csv", f"{shear:+.2f}")
        lines.append(
            f"<tr><th>{source}</th><td>{len(times) - 1:,}</td><td>{c['response']['peak_abs']['shear_kN']:,.2f}</td><td>{data}</td></tr>"
        )
    return f"""<h2>Node 3967 at 0.8325 s</h2>
    <p>The original replay changed stress at fixed strain in shell 106048, point 4, layer 1. Each row compares the state immediately before and after reaction assembly within that solver.</p>
    <table><tr><th>Solver</th><th>Max change · MPa</th><th>Y residual · kN</th><th>Z residual · kN</th></tr>{"".join(points)}</table>
    <h2>High drift still needs review</h2><p>At 0.30% prescribed drift, both adaptive replays through 1.6 s kept wall stress and coupling action unchanged during each refresh. Opening 462 still gives different signed forces at the same time on two input grids. Resolve this sensitivity before a full comparison.</p>
    <table><tr><th>Input grid</th><th>Steps</th><th>Peak cut shear · kN</th><th>Opening 462 at 0.40 s · kN</th></tr>{"".join(lines)}</table>"""


def tower(root):
    from . import layout_native, stress_tab

    try:
        records, _ = stress_tab.snapshot(root.parents[1] / "Fitted_Kobe")
    except ERRORS:
        return '<p class="warn">No verified tower receipts available here.</p>'
    entries = []
    for row, folder in records:
        trial = read_json(folder / "Trial.json")
        if not trial.get("wall_coupling_scan"):
            continue
        axis, plan, status, clock, scans, jump, retries = row
        if status == "Pilot complete":
            try:
                layout_native.verify_wall_balance(
                    folder, read_json(folder / "Progress.json")
                )
            except ERRORS:
                status = "Review coverage"
        path = "../../" + folder.relative_to(root.parents[1]).as_posix() + "/"
        if not all(
            part.replace("_", "").isalnum()
            for part in folder.relative_to(root.parents[1]).parts
        ):
            raise ValueError("Unrecognized tower path")
        source = link(
            root,
            path
            + (
                "Runtime_Stop.json"
                if (folder / "Runtime_Stop.json").is_file()
                else "Progress.json"
            ),
            escape(status),
        )
        walls = link(root, path + "Wall_Scan.csv", escape(str(jump)))
        beams = link(root, path + "Coupling_Scan.csv", escape(str(scans)))
        entries.append(
            f"<tr><th>{escape(axis)} · {escape(plan)}</th><td>{source}</td><td>{clock}</td><td>{beams}</td><td>{walls}</td><td>{retries}</td></tr>"
        )
    if not entries:
        return ""
    return f"""<h2>M6 Kobe · earlier full tower pilots</h2>
    <p>These short runs start at gravity and use the full assembly. Scans include gravity. A stopped process does not provide a completed earthquake history. The desktop tab checks live progress every five seconds.</p>
    <table><tr><th>Case</th><th>Worker</th><th>Accepted / target · s</th><th>Scans</th><th>Wall jump · kPa</th><th>Retries</th></tr>{"".join(entries)}</table>"""


def read_json(path):
    return json.loads(path.read_bytes())


def spring(root):
    path = root / "Opening462/Replay.json"
    if not path.is_file():
        return ""
    values = read_json(path)["comparison"]
    rows = []
    for factor in ("200", "100", "50"):
        case = values[factor]
        rows.append(
            f"<tr><th>{factor}</th><td>{case['max_difference_kN']:.2f}</td><td>{case['at_s']:.8f}</td></tr>"
        )
    return f"""<h2>Opening 462 · sensitivity to initial spring stiffness</h2>
    <p>Two prescribed slip histories give different shear near unloading. The reference factor is 200 times the beam stiffness. The other factors are diagnostic choices. Lowering this factor does not consistently reduce the difference. The tower model is unchanged.</p>
    <table><tr><th>Factor</th><th>Max shear difference · kN</th><th>At s</th></tr>{"".join(rows)}</table>
    <p>{link(root, "Opening462/Replay.json", "Spring inputs and results")} · {link(root, "Opening462/Forces.csv", "Force histories")}</p>"""


def render(root):
    rows = []
    counts = [0, 0, 0]
    scopes = ("Patch", "Window", "Core")
    cases = sequence_inputs.load_cases()
    require(len(cases) == 16, "Missing motions")
    for index, case in enumerate(cases):
        cells = []
        for j, scope in enumerate(scopes):
            html, valid = cell(root, f"{scope}/{index:02d}_{case.orientation}", case)
            counts[j] += valid
            cells.append(
                html if valid or j != 2 else html.replace("<td ", '<td colspan="3" ')
            )
        rows.append(
            f"<tr><th>{escape(case.event)} · {case.orientation}<small>{case.duration_s:g} s shared</small></th>{''.join(cells)}</tr>"
        )
    try:
        detail = controls(root)
    except ERRORS:
        detail = (
            '<p class="warn">Review needed for the reference or reversal evidence.</p>'
        )
    nodes = ""
    if nodal_file(root):
        status = escape(nodal_status(root)).replace("\n", "<br>")
        viewer = (
            link(root, "NodePhases/Layouts.html", "3D layouts")
            if (root / "NodePhases/Layouts.html").is_file()
            else ""
        )
        active = (root / "NodePhases/Inverted.html").is_file()
        current = (
            link(root, "NodePhases/Inverted.html", "Inverted V sizing and joint checks")
            if active
            else ""
        )
        earlier = "Earlier trials" if active else "Nodes + FVDs"
        nodes = f"""<p><strong>{current} {viewer}</strong> {link(root, "NodePhases/Review.html", earlier)}
        · M6 preload checks and local damper forces.<br>{status}</p>"""
    reversal = ""
    if reversal_file(root):
        reversal = f"""<p><strong>{link(root, "Reversal/Review.html", "Opening 462")}</strong>
        · Compare the local shear at reversal and the paired Kobe checks.
        The local model uses prescribed storey 13 drift from the M6 screening runs.
        The earlier full tower pilots appear below.</p>"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>M6 · Stress and connection checks</title><style>
    body{{font:16px/1.5 system-ui;color:#17344c;background:#f3f7f9;margin:auto;padding:3% 4%;max-width:1280px}}
    h1,h2{{line-height:1.15;margin-bottom:.4em}}h2{{margin-top:1.7em}}p{{max-width:96ch}}strong,a{{color:#00695f}}
    table{{border-collapse:collapse;background:white;min-width:65%;font-variant-numeric:tabular-nums;font-size:14px}}
    th,td{{padding:10px 14px;text-align:left;border-bottom:1px solid #d9e4ec}}thead th,table>tbody>tr:first-child:has(th+th){{background:#183d57;color:white}}
    small{{display:block;color:#496476}}tr:hover{{background:#e4f5f2}}section{{overflow:auto}}.warn{{background:#fff0d6;color:#8c3507}}
    </style><main><strong>M6 · RESEARCH DIAGNOSTICS</strong><h1>Wall stress and coupling checks</h1>
    {nodes}{reversal}
    <p>Local cases passing all listed checks &nbsp; <strong>Patch {counts[0]}/16 · Joint {counts[1]}/16 · Core {counts[2]}/16</strong></p>
    <p>The four-panel patch covers the common record near node 3967. The connected cut includes 100 wall panels and two openings around the strongest horizontal acceleration. The isolated 25-storey core checks gravity and four peak-window steps. Both windows start from rest and omit earlier damage. Full-building histories remain separate.</p>
    <p>The core covers 4,250 panels at 4,662 wall nodes and 900 elements at 1,000 coupling nodes. Shared nodes overlap. Each refresh compares 119,000 wall layer vectors and all beam connections. {link(root, "Core/06_XY/Scan_Nodes.csv", "Kobe XY node map")}</p>
    <section><table style="width:100%"><thead><tr><th>Motion</th><th>Patch</th><th>Joint</th><th>Core</th><th>Core changes</th><th>Free residual<br>kN / kN·m</th></tr></thead>
    <tbody>{"".join(rows)}</tbody></table></section>
    <p>Links show solver steps and elapsed seconds. The second line shows original motion time. Core changes are maximum absolute differences after recomputing reactions at unchanged displacement. The isolated core clamps 37 base nodes and omits the outer frame, slabs and devices. These timings cannot predict tower runtime.</p>
    <p>Gorkha processing provenance remains open. The Loma Prieta comparison stops at the common end and excludes the last 5 ms of component B.</p>
    {tower(root)}{detail}{spring(root)}</main></html>"""


def publish(root):
    root = Path(root)
    path = root / "Review.html"
    html = render(root)
    temp = path.with_suffix(".html.tmp")
    temp.write_text(html, encoding="utf-8")
    temp.replace(path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(publish(parser.parse_args().root))
