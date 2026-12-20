"""One Excel workbook that lists every review item found in the repository, for item-by-item human review.

[REF docs/source/tools/build_master_review_workbook.py.md (software rule; no external source)]
Usage: python tools/build_master_review_workbook.py OUT.xlsx
Discovery and layout only: every Decision starts PENDING, Reviewer and date stay blank, nothing is approved, and an existing file is never overwritten.
Sheets: Start here, Review index (every ID links to its row), one sheet per domain (ETABS side, Conversion, OpenSees side, Input data, Process and tools),
Damped NLTHA inputs, Literature sources, Lots and proposals, Agent edits. Domains come from a fixed group table, not keyword guessing.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECISIONS = ("PENDING", "ACCEPT", "ACCEPT WITH CHANGE", "REJECT", "NEEDS DATA")
REVIEW_COLS = ("Decision", "Reviewer (full name)", "Reviewed on (YYYY-MM-DD)", "Reviewer comment")
ETABS = "ETABS (source model)"
CONVERSION = "CONVERSION (ETABS to OpenSees)"
OPENSEES = "OPENSEES (after conversion)"
INPUT = "INPUT DATA (drawings, literature, records)"
PROCESS = "PROCESS AND TOOLS"
DOMAIN_SHEETS = {ETABS: "ETABS side", CONVERSION: "Conversion", OPENSEES: "OpenSees side", INPUT: "Input data", PROCESS: "Process and tools"}
# fixed mapping, no keyword guessing: unknown groups land in PROCESS and are visible there
GROUP_DOMAIN = {"FVD": OPENSEES, "Run setup": OPENSEES, "Results": OPENSEES, "NLTHA": OPENSEES, "Materials": CONVERSION,
                "Records": INPUT, "Literature": INPUT, "Governance": PROCESS, "Code": PROCESS, "Open input": INPUT}
OPEN_ITEM_DOMAIN = {"Lintel reinforcement": ETABS, "Wall boundary-zone lengths": ETABS, "Project wall and frame material calibration": ETABS,
                    "Brace steel grade": ETABS, "Storey-13 outrigger Windows conversion and run": CONVERSION,
                    "FVD temperature and fatigue data": INPUT, "Human approval (approved_for_nltha)": PROCESS}
RESEARCH_ITEMS = (
    ("FVD", "FVD lot: storey 13, 12 dampers per diagonal, alpha 0.5 (inactive)",
     "fvd_lot2_setup.candidate_lot2_nonlinear; per diagonal Cd 5.3e4 (X) / 4.7e4 (Y), K 3.6e5 / 3.1e5; peak force per damper 1868 / 1318 kN against 2000 kN rating",
     "Proxy-geometry analytic screen with storey-3 periods; superseded by the Codex storey-13 case (X 1.596 s, Y 2.224 s, Cd 23,447 / 40,847, 3.46 / 7.48 MN per link); no temperature or fatigue; needs a named reviewer", "docs/source/components/sections/fvd_nonlinear_resize.py.md"),
    ("FVD", "Choice of 12 dampers per diagonal and alpha 0.5", "User choice 2026-12-12 inside the L115 bracket 0.3-1.0",
     "Margin to the rating is 7 percent (X); confirm count and exponent or a higher-rated damper", "docs/source/components/sections/fvd_nonlinear_resize.py.md"),
    ("NLTHA", "Newton stall culprit ranking (storey 3 proxy)", "Lintel-type 1.0x1.5 m panels at y = 6 m (tags 110317-110323); 0.4x2.3 m wall panels (tags 111887 and neighbours)",
     "Interim: replays did not finish; storey-13 proxy replay running", "docs/validation/NLTHA_NEWTON_STALL_CAUSE_SEARCH_20261212.md"),
    ("NLTHA", "Storey-13 proxy model (V156 with storey-13 brace nodes)", "Rebuilt with tools/run_nltha_headless.py rebuild; identity OUTRIGGER_STOREY_13_OF_25",
     "Walls, lintels and floors are V156, not the storey-13 case; the Codex local storey-13 case is the proper basis (engineering/proposals/fvd_storey13_exterior_diagonals)", "engineering/agent_edits/20261212_fvd_nonlinear_resize.md"),
)


def _sha16(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


# Review packages read for the review sheets. A newly built package goes to
# TO_BE_REVIEWED/ (tools/build_review_package.py). The 2026-12-11 package was
# archived unreviewed on 2026-12-20 (archive/review_packages/README.md); its
# items stay listed so they can still be reviewed.
REVIEW_PACKAGES = ("TO_BE_REVIEWED", "archive/review_packages/20261211_TO_BE_REVIEWED")


def collect_items(root: Path = ROOT) -> list[dict]:
    """Rows for the Review items sheet: package items, open items and research items."""
    rows = []
    for package in REVIEW_PACKAGES:
        idx = root / package / "REVIEW_INDEX.json"
        if not idx.is_file():
            continue
        for it in json.loads(idx.read_text(encoding="utf-8-sig")).get("items", []):
            rows.append(dict(source=f"{package}/REVIEW_INDEX.json", group=it.get("group", ""), domain=GROUP_DOMAIN.get(it.get("group", ""), PROCESS), item=it.get("name", ""), detail=it.get("values", ""),
                                 check=it.get("check", ""), file=it.get("file", ""), prior=it.get("decision", "PENDING")))
    try:
        sys.path.insert(0, str(root))
        from components.model.readiness_workbook import OPEN_ITEMS
        for name, why, who in OPEN_ITEMS:
            rows.append(dict(source="readiness_workbook.OPEN_ITEMS", group="Open input", domain=OPEN_ITEM_DOMAIN.get(name, INPUT), item=name, detail=why, check="Needed from: " + who, file="", prior="PENDING"))
    except Exception:
        pass
    for grp, item, detail, check, f in RESEARCH_ITEMS:
        rows.append(dict(source="session 2026-12-12", group=grp, domain=(CONVERSION if "proxy model" in item else GROUP_DOMAIN.get(grp, PROCESS)), item=item, detail=detail, check=check, file=f, prior="PENDING"))
    return rows


def collect_register(root: Path = ROOT) -> list[dict]:
    sys.path.insert(0, str(root))
    from components.nonlinear_time_history.damped_nltha_input_register import build_register
    return list(build_register())


def collect_sources(root: Path = ROOT) -> list[dict]:
    sys.path.insert(0, str(root))
    from components.sections import verified_source_values as v
    by = collections.defaultdict(list)
    for k in v.keys():
        by[v.get(k).source].append(k)
    return [dict(source=s, count=len(ks), examples="; ".join(ks[:4])) for s, ks in sorted(by.items())]


def collect_files(root: Path = ROOT) -> list[dict]:
    out = []
    for base in ("engineering/lot_scenarios", "engineering/proposals", *REVIEW_PACKAGES):
        for p in sorted((root / base).rglob("*")):
            if p.is_file() and p.suffix.lower() in (".json", ".md", ".csv", ".py"):
                out.append(dict(path=p.relative_to(root).as_posix(), sha16=_sha16(p), size=p.stat().st_size))
    return out


def collect_edits(root: Path = ROOT) -> list[dict]:
    p = root / "engineering" / "agent_edits" / "INDEX.csv"
    if not p.is_file():
        return []
    return list(csv.DictReader(p.open(encoding="utf-8-sig")))


def _link(cell, sheet_name: str, ref: str = "A1") -> None:
    """Internal workbook link (location form, which Excel and LibreOffice both follow)."""
    from openpyxl.worksheet.hyperlink import Hyperlink
    cell.hyperlink = Hyperlink(ref=cell.coordinate, location=f"'{sheet_name}'!{ref}", display=str(cell.value))
    cell.style = "Hyperlink"


def build(output: Path, root: Path = ROOT) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    output = Path(output)
    if output.exists():
        raise FileExistsError("refusing to overwrite " + str(output))
    wb = Workbook()
    head = PatternFill("solid", fgColor="DDE6F0")

    def sheet(title, header, rows, review=True, widths=None):
        ws = wb.create_sheet(title)
        cols = list(header) + (list(REVIEW_COLS) if review else [])
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = head
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append(list(r) + (["PENDING", "", "", ""] if review else []))
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[ws.cell(1, i).column_letter].width = (widths or {}).get(c, 38 if len(c) > 12 else 18)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        if review and rows:
            col = len(header) + 1
            dv = DataValidation(type="list", formula1='"' + ",".join(DECISIONS) + '"', allow_blank=False)
            ws.add_data_validation(dv)
            L = ws.cell(1, col).column_letter
            dv.add(f"{L}2:{L}{len(rows) + 1}")
        return ws

    items = collect_items(root)
    reg = collect_register(root)
    srcs = collect_sources(root)
    files = collect_files(root)
    edits = collect_edits(root)
    start = wb.active
    start.title = "Start here"
    for line in (
        "MASTER REVIEW WORKBOOK: every item to check, in one place. Nothing here is approved.",
        "Work through the Review index and the domain sheets (ETABS side, Conversion, OpenSees side) first, then the Damped NLTHA inputs, Literature sources, Lots and proposals, and Agent edits sheets.",
        "Set Decision from the drop-down; enter your full name and the date. Placeholders such as initials do not count as a review.",
        "The workbook never sets approved_for_nltha and never signs a lot; a named human does that in the project, with evidence files.",
        "Solver PASS is not engineering acceptance. Research screens are not calibrations.",
        f"Review items: {len(items)}   Damped NLTHA inputs: {len(reg)}   Literature sources: {len(srcs)}   Files: {len(files)}   Agent edits: {len(edits)}",
    ):
        start.append([line])
    start.column_dimensions["A"].width = 150
    start["A1"].font = Font(bold=True)
    for n, r in enumerate(items, 1):
        r["id"] = f"R-{n:03d}"
    by_dom = collections.OrderedDict((d, [r for r in items if r["domain"] == d]) for d in DOMAIN_SHEETS)
    where = {}
    for d, rs in by_dom.items():
        if not rs:
            continue
        ws = sheet(DOMAIN_SHEETS[d], ["ID", "Source", "Group", "Item", "Detail / values", "What to check", "File", "Same file or group", "Earlier decision", "Back"],
                   [[r["id"], r["source"], r["group"], r["item"], r["detail"], r["check"], r["file"],
                     ", ".join(o["id"] for o in items if o is not r and ((o["file"] and o["file"] == r["file"]) or o["group"] == r["group"]))[:200], r["prior"], "Index"]
                    for r in rs], widths={"Item": 44, "Detail / values": 60, "What to check": 60, "Same file or group": 30})
        for i, r in enumerate(rs, 2):
            where[r["id"]] = (DOMAIN_SHEETS[d], i)
            _link(ws.cell(i, 10), "Review index")
    ix = sheet("Review index", ["ID", "Domain", "Group", "Item", "Open in"], [[r["id"], r["domain"], r["group"], r["item"], where[r["id"]][0]] for r in items], review=False,
               widths={"Domain": 40, "Item": 70})
    for i, r in enumerate(items, 2):
        sh, row = where[r["id"]]
        _link(ix.cell(i, 1), sh, f"A{row}")
        _link(ix.cell(i, 5), sh, f"A{row}")
    sheet("Damped NLTHA inputs", ["Group", "Input", "Value", "Unit", "Register keys", "Status", "Note"],
          [[r.get("group"), r.get("input"), str(r.get("value")), r.get("unit"), str(r.get("register_keys")), r.get("status"), r.get("note")] for r in reg])
    sheet("Literature sources", ["Source ID", "Values in registry", "Example keys"], [[s["source"], s["count"], s["examples"]] for s in srcs],
          widths={"Example keys": 90})
    sheet("Lots and proposals", ["Path", "sha256 (first 16)", "Bytes"], [[f["path"], f["sha16"], f["size"]] for f in files], widths={"Path": 90})
    sheet("Agent edits", ["Date", "Editor", "Model", "Title", "Path"], [[e.get("Date"), e.get("Editor"), e.get("Model"), e.get("Title"), e.get("Path")] for e in edits],
          widths={"Title": 70, "Path": 70})
    order = ["Start here", "Review index"] + [DOMAIN_SHEETS[d] for d in DOMAIN_SHEETS if by_dom[d]] + ["Damped NLTHA inputs", "Literature sources", "Lots and proposals", "Agent edits"]
    wb._sheets = [wb[n] for n in order]
    start.append([])
    start.append(["Go to sheet (click):"])
    for n in order[1:]:
        start.append([n])
        _link(start.cell(start.max_row, 1), n)
    start.append([])
    start.append(["Separation: ETABS side = source model and drawings; Conversion = ETABS to OpenSees mapping; OpenSees side = everything after conversion."])
    wb.save(output)
    return output


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 1:
        raise SystemExit(__doc__.split("\n")[0] + "\nUsage: python tools/build_master_review_workbook.py OUT.xlsx")
    print(build(Path(a[0])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
