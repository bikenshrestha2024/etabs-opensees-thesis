"""Offline Kobe batch comparison. [REF layout_batch_view.py.md]"""

import csv
import json
import math
from collections import Counter
from functools import lru_cache
from html import escape
from pathlib import Path

if __package__:
    from . import m6_fitted_review as review
else:
    import m6_fitted_review as review

TARGET = 40.94
EPS = 1.0e-9
CASES = tuple((f"M{n}", a) for n in range(7) for a in ("XY", "YX"))
STATUS = {
    "complete": "Complete",
    "running": "Running",
    "starting": "Starting",
    "held": "Held",
    "waiting": "Waiting",
}
TOP_LINKS = (
    ("Cube.html", "M6 response plots"),
    ("../Joint_Review/CutRecovery/Report.json", "Joint replay"),
    ("../Joint_Review/CornerTangent/Report.json", "Corner stiffness"),
    ("../Joint_Review/MassFinish/Report.json", "Mass study · balance failed"),
    ("../Joint_Review/ReformForce/Report.json", "Stress change at node 3967"),
    ("../Layouts_Study/Mesh.html", "Mesh check"),
    ("Wall_Basis.xlsx", "Wall inputs · Excel"),
    ("Wall_Basis.docx", "Wall inputs · Word"),
    ("Batch.json", "Batch data"),
)
FILES = (
    *review.HISTORIES,
    "Progress.json",
    "FVD_Sizing.json",
    "Native_Device_Assignment.json",
    "Member_Index.json",
    "Native_Panel_405.csv.gz",
    "Kobe_Checkpoints.json",
    "Wall_Balance.csv",
    "Kobe_History_Synchronization.json",
    "Last_Rejected_Step.json",
)


@lru_cache(maxsize=32)
def _peaks(path, end, stamp):
    """Cache only six peak/time pairs and a count, invalidating on file changes."""
    points = review.series(path, end)
    return len(points), tuple(
        max(((p[i], p[0]) for p in points), key=lambda pair: abs(pair[0]))
        for i in range(1, 7)
    )


def _response(folder, layout, axis, end, completed):
    p = json.loads((folder / "Progress.json").read_bytes())
    if not (
        p["layout"] == layout
        and p["orientation"] == axis
        and p["target_s"] == TARGET
        and end - EPS <= p["accepted_s"] <= TARGET + EPS
    ):
        raise ValueError("Case receipt differs")
    if p.get("status") in ("FAILED", "INTERRUPTED"):
        raise ValueError("Unverified recorder tail")
    if completed and not (
        abs(end - TARGET) <= EPS
        and p["status"] == "FULL SOLVER COMPLETE"
        and p["full_record"] is True
    ):
        raise ValueError("Completion receipt missing")
    path = folder / "Building_History.csv"
    info = path.stat()
    count, pairs = _peaks(path, end, (info.st_size, info.st_mtime_ns))
    if abs(end - p["accepted_s"]) <= EPS and count != p["accepted_states"]:
        raise ValueError("Building history length differs")
    return pairs


def _links(root, items):
    return "".join(
        f'<a href="{url}" target="_blank" rel="noopener">{escape(label)}</a>'
        for url, label in items
        if (root / url).is_file()
    )


def _case_files(root, rel, layout, axis):
    parent = rel.rsplit("/", 1)[0]
    items = [
        (rel + "/" + name, name)
        for name in (*FILES, f"{layout}_Coupling_Research_Demand.json")
    ]
    items.extend(
        (f"{parent}/{axis}_{name}.csv", name.capitalize())
        for name in ("attempts", "steps", "dual")
    )
    links = _links(root, items)
    if not links:
        return ""
    return f'<section id="{layout}{axis}"><h3>{layout} · {axis}</h3><div class="links">{links}</div></section>'


def _number(raw):
    try:
        x = float(raw)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return x if math.isfinite(x) and x >= 0 else 0.0


def _row(root, layout, axis, item):
    name = f"{layout} {axis}"
    status = item.get("status", "waiting")
    reason = str(item.get("reason") or "")
    end = _number(item.get("accepted_s"))
    retries = int(_number(item.get("failed_attempts")))
    elapsed = _number(item.get("elapsed_dynamic_s"))
    rel = f"Cube/{axis}" if layout == "M6" else f"Layouts/{layout}/{axis}"
    folder = root / rel
    links = ""
    pairs = None
    warning = ""
    if (
        status not in STATUS
        or str(item.get("directory", rel)).replace("\\", "/") != rel
        or folder.resolve() != folder.absolute()
        or end > TARGET + EPS
    ):
        status, warning = "held", "Check case path or clock"
    else:
        links = _case_files(root, rel, layout, axis)
        if (end or status == "complete") and (status != "held" or item.get("stopped")):
            try:
                pairs = _response(folder, layout, axis, end, status == "complete")
            except (
                OSError,
                ValueError,
                TypeError,
                ArithmeticError,
                KeyError,
                csv.Error,
            ):
                warning = "Check history and accepted clock"
                if status == "complete":
                    status = "held"
    if links:
        name = f'<a href="#{layout}{axis}" title="Open recorder files">{name}</a>'
    state = "Stopped" if status == "held" and item.get("stopped") else STATUS[status]
    if pairs and status != "complete":
        state += " · Partial"
    values = '<td colspan="6" class="missing">' + (warning or "—") + "</td>"
    if pairs:
        values = "".join(
            f'<td class="{color}" title="At {t:.6f} s">{v:,.{places}f}</td>'
            for (v, t), color, places in zip(
                pairs, ("x", "y") * 3, (2, 2, 0, 0, 4, 4), strict=True
            )
        )
    speed = f"{0.01 * elapsed / end:.2f}" if end and elapsed else "—"
    duration = f"{elapsed / 3600:.2f}" if elapsed else "—"
    number = f"{end:.6f}".rstrip("0").rstrip(".") if end else "0"
    tr = f"""<tr class="case {status}"><th scope="row">{name}</th>
    <td class="state">{state}</td>
    <td><progress aria-label="{layout} {axis} accepted seconds" max="{TARGET}" value="{min(TARGET, end)}"></progress> {number}</td>
    <td>{retries if end or retries else "—"}</td><td>{duration}</td><td>{speed}</td>{values}</tr>"""
    if reason and (status != "running" or reason != "DYNAMIC"):
        tr += f'<tr><td colspan="12" class="reason"><b>{layout} · {axis}</b> &nbsp; {escape(reason)}</td></tr>'
    return status, tr, links


def render(data: dict, root: Path) -> str:
    """Build a self-contained page for the batch publisher without writes or solver imports."""
    root = Path(root).resolve()
    indexed = {}
    for item in data.get("cases", []):
        key = item.get("layout"), item.get("orientation")
        if key in CASES:
            indexed[key] = (
                item
                if key not in indexed
                else {"status": "held", "reason": "Duplicate case in batch"}
            )
    rows = [_row(root, *key, indexed.get(key, {})) for key in CASES]
    priority = {"held": 0, "running": 1, "starting": 1, "complete": 2, "waiting": 3}
    rows.sort(key=lambda row: priority[row[0]])
    counts = Counter(status for status, _, _ in rows)
    complete = counts["complete"]
    running = counts["running"] + counts["starting"]
    links = TOP_LINKS
    if review.stress_file(root):
        links = ((review.STRESS_LINK, "Stress checks"), *links)
    nav = _links(root, links)
    recorders = "".join(links for _, _, links in rows)
    moment = escape(str(data.get("updated", "")).replace("T", " ", 1))
    msg = escape(str(data.get("message") or ""))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kobe · M0–M6 nonlinear histories</title><style>{STYLE}</style></head>
<body id="top"><header><div>
<small>OPENSEESPY &nbsp; / &nbsp; KOBE &nbsp; / &nbsp; RESEARCH</small>
<h1>Nonlinear response · M0–M6</h1>
<div class="spread"><span>XY and YX · 40.94 s each · 25 storeys · 32 supports</span>
<span>Updated {moment} &nbsp; <label><input id="refresh" type="checkbox" {"checked" if running or data.get("dispatch") else ""}> Refresh every 30 s</label></span></div>
</div></header>
<main><div class="spread"><div class="counts"><b>{complete} / 14 complete</b>
<span>{running} active</span><span>{counts["waiting"]} waiting</span><span>{counts["held"]} held</span></div>
<nav class="links">{nav}</nav></div>
{f'<p class="notice">{msg}</p>' if msg else ""}
<h2>Peak response through each accepted time</h2>
<p>Partial peaks can change. Compare completed cases under the same orientation. Select a case to see its files.</p>
<div class="scroll"><table aria-label="Native Kobe history progress and peaks">
<thead><tr><th rowspan="2">Case</th><th rowspan="2" class="state">Status</th>
<th rowspan="2">Accepted · s</th><th rowspan="2">Retries</th><th rowspan="2">Run · h</th>
<th rowspan="2">s / 10 ms</th><th colspan="2">Roof · mm</th><th colspan="2">Base shear · kN</th>
<th colspan="2">Centre drift · %</th></tr>
<tr>{'<th class="x">X</th><th class="y">Y</th>' * 3}</tr></thead>
<tbody>{"".join(tr for _, tr, _ in rows)}</tbody></table></div>
<p>Roof and base values retain the sign at the largest absolute response in each direction.
Base shear sums physical support reactions. Drift is the largest absolute interstorey ratio at the floor centres.
Hover over a peak for its time.</p>
<p>Run hours cover the dynamic stage. The rate gives elapsed seconds per 10 ms of accepted motion,
including retries. It can change during strong shaking.</p>
<h2>Recorder files</h2>
<p>Use matching times for shear versus displacement. Examine opening slip and member or device response before inferring yielding.
The wall input assumes a 36 MPa cylinder strength for the M45 cube grade.</p>
{recorders or "<p>Links appear as each case writes its files.</p>"}
<a class="back" href="#top">Back to cases ↑</a></main>
<script>const control=document.getElementById("refresh");
setInterval(()=>{{if(control.checked && !document.hidden) location.reload()}},30000)</script>
</body></html>"""


STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#f3f7f9;color:#173247;font:15px/1.42 "Segoe UI",sans-serif}
header{background:#133149;color:white}
header>div,main{max-width:1400px;margin:auto;padding:18px 3vw}
small{font-weight:650;letter-spacing:2px;color:#a3e5d8}
h1,h3,p{margin:.24em 0}
h1{font-size:clamp(23px,3vw,32px)}
h2{font-size:21px;margin:18px 0 4px}
h3{font-size:16px}
.spread,.links,.counts{display:flex;align-items:center;flex-wrap:wrap;gap:6px 17px}
.spread{justify-content:space-between}
.counts b{font-size:18px;color:#07665b}
.links{font-size:14px}
a{color:#00655e;text-underline-offset:3px;overflow-wrap:anywhere}
p{color:#445d70;max-width:112ch}
.notice,.reason{background:#fff2df;color:#733809;border-left:4px solid #b2480c;padding:8px 12px;margin:12px 0;max-width:none;overflow-wrap:anywhere}
.scroll,section{background:white;margin:12px 0;border:1px solid #cfdee4;border-radius:9px}
.scroll{overflow:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}
th,td{padding:7px 10px;text-align:right;white-space:nowrap}
thead{background:#1c3b54;color:white}
thead tr+tr{background:#274c64}
thead .x{color:#a2e6d4}
thead .y{color:#ffd4ab}
.x{color:#00655e}
.y{color:#9a430e}
th:first-child,.state,.reason{text-align:left}
thead tr+tr th:first-child{text-align:right}
td.reason{white-space:normal;font-size:13px}
.case{border-bottom:1px solid #dae5e9}
.case:hover{background:#edf3f7}
progress{width:66px;height:10px;accent-color:#08796d;vertical-align:middle;float:left;margin:5px 8px 0 0}
.state{font-weight:600}
.waiting,.missing{color:#607687}
.missing{text-align:center}
.running,.starting{background:#e6f6f2}
.running .state,.complete .state{color:#026357}
.held .state{color:#9b4008}
section{padding:10px 16px}
section:target{border:2px solid #08796d}
.back{display:block;text-align:right}
@media(max-width:760px){header>div,main{padding:14px}.case th{position:sticky;left:0;background:#fff}th,td{padding:6px}progress{display:none}}
@media print{header,thead,thead tr+tr{background:white;color:black}thead .x,thead .y{color:black}table{font-size:9pt}th,td{padding:3px}.scroll{overflow:visible}label,progress,.links,section,.back{display:none}}
"""
