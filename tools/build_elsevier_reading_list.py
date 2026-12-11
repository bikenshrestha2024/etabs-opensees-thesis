"""Elsevier / ScienceDirect reading list for the thesis: CSV, JSON, Excel workbook and a searchable GUI.

[REF docs/source/tools/build_elsevier_reading_list.py.md]
[REF LITERATURE/MASTER_LITERATURE_INDEX.csv]
Joins only repo-held metadata: the master index (DOI prefix 10.1016 = Elsevier), the remaining-verification list
(read status), the literature code map (code usage) and the gap plan candidates. No network, no PDF is opened, and no
bibliographic datum is invented. ``Priority`` is a reading-order aid, not evidence about any model value.
Outputs: LITERATURE/ELSEVIER_READING_LIST.{csv,json,html} (tracked), ``--xlsx PATH`` (local workbook, untracked by policy),
``--gui`` (tkinter viewer on the user's Windows machine).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIT = ROOT / "LITERATURE"
FIELDS = ["Priority", "Action", "ID", "Topic", "Needed_for", "Title", "Authors", "Journal", "Date", "DOI",
          "ScienceDirect_link", "Code_status", "Code_files", "Access_note", "Reading_note"]
CANDIDATES = {"L005", "L018", "L027", "L030", "L059"}  # docs/validation/20261211_LITERATURE_GAP_PLAN.md
# Topics the thesis still needs but for which the repo holds no Elsevier source: search targets, not citations.
OPEN_TOPICS = [
    ("FVD temperature dependence of damper force", "FVD qualification (ASCE 7 ch.18 / EN 15129 vendor test)", "fluid viscous damper temperature viscosity force ScienceDirect"),
    ("FVD fatigue / wear life under cyclic loading", "FVD qualification", "fluid viscous damper fatigue life cyclic test"),
    ("RC wall boundary-element length and confinement (Phi25@200 fallback)", "Wall boundary reinforcement schedule", "RC structural wall boundary element length confinement Engineering Structures"),
    ("Brace steel grade of 350x350x16 SHS (Fe345 vs yield)", "Brace material basis", "hollow section brace yield strength Fe345 IS 4923"),
]


def _csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _clean(s: str, n: int = 400) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def build(root: Path = ROOT) -> list[dict]:
    lit = root / "LITERATURE"
    master = _csv(lit / "MASTER_LITERATURE_INDEX.csv")
    pending = {r["ID"]: r for r in _csv(lit / "REMAINING_VERIFICATION_LIST.csv")}
    codemap = {}
    cm = root / "docs" / "validation" / "LITERATURE_CODE_MAP.csv"
    if cm.exists():
        for r in _csv(cm):
            for key in (r.get("also_listed_as") or "").split(";") + [r["reference_id"]]:
                if key.strip():
                    codemap[key.strip()] = r
    rows = []
    for m in master:
        doi = (m.get("DOI") or "").strip()
        if not doi.startswith("10.1016"):
            continue
        pid = m["ID"]
        pend = pending.get(pid)
        cmr = codemap.get(pid, {})
        status = cmr.get("status", "UNKNOWN")
        if pend is None:
            prio, act = "LOW", "ALREADY READ - cite from repo notes"
        elif pid in CANDIDATES or (status == "UNIMPLEMENTED" and not m["Thesis_relevance"].startswith("BACKGROUND_ONLY")):
            prio, act = "HIGH", "READ FULL TEXT (implementation candidate)"
        else:
            prio, act = "MEDIUM", "READ FULL TEXT"
        files = [f for f in (cmr.get("citing_code_files") or "").split(";") if f]
        rows.append({
            "Priority": prio, "Action": act, "ID": pid, "Topic": m["Category"],
            "Needed_for": _clean(pend["Needed_for"], 160) if pend else _clean(m["Thesis_relevance"].split("|")[0], 160),
            "Title": m["Title"], "Authors": m["Authors"], "Journal": m["Journal_or_report"],
            "Date": m["Publication_date_or_status"], "DOI": doi, "ScienceDirect_link": "https://doi.org/" + doi,
            "Code_status": status, "Code_files": ";".join(files[:6]) + (";…" if len(files) > 6 else ""),
            "Access_note": _clean(m["PDF_access_and_license"], 200),
            "Reading_note": _clean(m["PDF_inventory"], 300),
        })
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    rows.sort(key=lambda r: (order[r["Priority"]], r["Topic"], r["ID"]))
    return rows


def write_csv_json(rows, out: Path):
    with (out / "ELSEVIER_READING_LIST.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    payload = {"rows": rows, "open_topics": [dict(zip(("topic", "needed_for", "search_hint"), t)) for t in OPEN_TOPICS]}
    (out / "ELSEVIER_READING_LIST.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def write_html(rows, out: Path):
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    topics = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(map(html.escape, t)) for t in OPEN_TOPICS)
    page = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Elsevier reading list</title>
<style>body{font:14px Segoe UI,Arial;margin:12px}input,select{margin:2px 6px 8px 0;padding:4px}table{border-collapse:collapse;width:100%}
th,td{border:1px solid #bbb;padding:4px 6px;vertical-align:top}th{background:#eef;cursor:pointer;position:sticky;top:0}
.HIGH{background:#fdd}.MEDIUM{background:#ffd}.LOW{background:#dfd}small{color:#555}</style></head><body>
<h2>Elsevier / ScienceDirect papers for the thesis</h2>
<small>Built from repo metadata only (DOI prefix 10.1016). Priority is a reading-order aid, not evidence about any model value. Links open via doi.org.</small><br>
<input id=q placeholder="search any text"> <select id=p><option value="">all priorities</option><option>HIGH</option><option>MEDIUM</option><option>LOW</option></select>
<select id=t><option value="">all topics</option></select> <span id=n></span>
<table id=tb><thead><tr></tr></thead><tbody></tbody></table>
<h3>Open topics with no Elsevier source in the repo (search targets, not citations)</h3>
<table><tr><th>Topic</th><th>Needed for</th><th>Search hint</th></tr>""" + topics + """</table>
<script>const D=%s,C=["Priority","Action","ID","Topic","Needed_for","Title","Authors","Journal","Date","DOI","Code_status"];let s=null,asc=1;
const $=i=>document.getElementById(i);$("tb").tHead.rows[0].innerHTML=C.map(c=>"<th data-c="+c+">"+c+"</th>").join("");
[...new Set(D.map(r=>r.Topic))].sort().forEach(t=>$("t").add(new Option(t)));
function R(){const q=$("q").value.toLowerCase(),p=$("p").value,t=$("t").value;let r=D.filter(x=>(!p||x.Priority==p)&&(!t||x.Topic==t)&&(!q||JSON.stringify(x).toLowerCase().includes(q)));
if(s)r.sort((a,b)=>String(a[s]).localeCompare(String(b[s]))*asc);$("n").textContent=r.length+" of "+D.length;
$("tb").tBodies[0].innerHTML=r.map(x=>"<tr class="+x.Priority+">"+C.map(c=>"<td>"+(c=="DOI"?"<a href="+x.ScienceDirect_link+" target=_blank>"+x.DOI+"</a>":String(x[c]).replace(/&/g,"&amp;").replace(/</g,"&lt;"))+"</td>").join("")+"</tr>").join("")}
["q","p","t"].forEach(i=>$(i).oninput=R);$("tb").tHead.onclick=e=>{const c=e.target.dataset.c;if(c){asc=s==c?-asc:1;s=c;R()}};R();</script></body></html>""" % data
    (out / "ELSEVIER_READING_LIST.html").write_text(page, encoding="utf-8")


def write_xlsx(rows, path: Path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = "Elsevier papers"
    ws.append(FIELDS)
    for r in rows:
        ws.append([r[f] for f in FIELDS])
        ws.cell(ws.max_row, FIELDS.index("ScienceDirect_link") + 1).hyperlink = r["ScienceDirect_link"]
        ws.cell(ws.max_row, 1).fill = PatternFill("solid", fgColor={"HIGH": "F8CBAD", "MEDIUM": "FFE699", "LOW": "C6E0B4"}[r["Priority"]])
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "D2"; ws.auto_filter.ref = ws.dimensions
    for i, f in enumerate(FIELDS, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = {"Title": 60, "Authors": 40, "Reading_note": 50, "Code_files": 40}.get(f, 18)
    w2 = wb.create_sheet("Open topics")
    w2.append(["Topic", "Needed for", "Search hint (not a citation)"])
    for t in OPEN_TOPICS:
        w2.append(list(t))
    wb.save(path)


def run_gui(rows):  # pragma: no cover - needs a display
    import tkinter as tk
    from tkinter import ttk
    import webbrowser
    root = tk.Tk(); root.title("Elsevier reading list")
    q = tk.StringVar(); ttk.Entry(root, textvariable=q, width=50).pack(fill="x")
    cols = ("Priority", "ID", "Topic", "Title", "Journal", "DOI", "Code_status")
    tv = ttk.Treeview(root, columns=cols, show="headings", height=30)
    for c in cols:
        tv.heading(c, text=c); tv.column(c, width=120 if c != "Title" else 420)
    tv.pack(fill="both", expand=True)

    def refill(*_):
        tv.delete(*tv.get_children())
        for r in rows:
            if q.get().lower() in json.dumps(r).lower():
                tv.insert("", "end", values=[r[c] for c in cols], tags=(r["Priority"],))
    tv.tag_configure("HIGH", background="#fdd"); tv.tag_configure("MEDIUM", background="#ffd")
    tv.bind("<Double-1>", lambda e: webbrowser.open("https://doi.org/" + tv.item(tv.focus())["values"][5]))
    q.trace_add("write", refill); refill(); root.mainloop()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--xlsx", type=Path)
    ap.add_argument("--gui", action="store_true")
    a = ap.parse_args(argv)
    rows = build(a.root)
    out = a.root / "LITERATURE"
    write_csv_json(rows, out); write_html(rows, out)
    if a.xlsx:
        write_xlsx(rows, a.xlsx)
    print(f"{len(rows)} Elsevier rows; HIGH {sum(r['Priority']=='HIGH' for r in rows)}, MEDIUM {sum(r['Priority']=='MEDIUM' for r in rows)}, LOW {sum(r['Priority']=='LOW' for r in rows)}")
    if a.gui:
        run_gui(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
