"""One folder for every report: Excel, Word, PDF, web pages, tables and figures of M0 to M6.

    python -m components.validation.report_folder "<folder that holds M0 to M6, or one case>"

The folder is called REPORTS and stands beside the cases. New reports of the nonlinear runs and new layout comparisons are written into it.
The other stages keep their files where the programs read them, and ``collect`` copies the newest report of each stage. An original is never moved
or changed. INDEX.csv names the origin and the SHA-256 of every file. Nothing is calculated here, and a report is not a design approval.

[REF docs/source/components/validation/report_folder.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
from typing import NamedTuple

NAME = "REPORTS"
INDEX, README = "INDEX.csv", "README.md"
COLUMNS = ("layout", "stage", "report", "basis", "file", "saved", "size_kB", "state", "sha256", "source")
NONLINEAR = Path("07_NONLINEAR_TIME_HISTORY") / "DAMPED_OUTRIGGER"
RUNS, ELASTIC, TRIALS, TOGETHER = "6_NONLINEAR", "6_ELASTIC_BUILDING", "6_NONLINEAR_TRIALS", "ALL_LAYOUTS"
RUN_FOLDERS = (RUNS, ELASTIC, TRIALS)
COMPARISONS = f"{TOGETHER}/LAYOUT_COMPARISON"
RECORDS = f"{TOGETHER}/EARTHQUAKE_RECORDS"
DAMPERS = f"{TOGETHER}/FVD_SIZING"
BARS = f"{TOGETHER}/COMMON_BARS"
STUDIES = "STUDIES"     # public copies of further studies, each with the same folders as above
KINDS = {".xlsx": "Excel report", ".docx": "Word report", ".pdf": "PDF report", ".html": "Web page", ".csv": "Table", ".png": "Figure", ".md": "Note"}
SCOPE = "Research output, not a design approval."


class Stage(NamedTuple):
    """One stage of a case: where its reports are saved and which files count as reports. [REF docs/source/components/validation/report_folder.py.md]"""
    folder: str
    title: str
    runs: str           # pattern of the run folders inside the case
    group: int | None   # part of the path above the run that names the group, None for no group
    files: tuple


PUBLISHED = ("03_EXCEL/*.xlsx", "04_FIGURES/*.pdf", "04_FIGURES/*.png")
STAGES = (
    Stage("1_GRAVITY", "Gravity 1.0D + 1.0L", "02_GRAVITY/RUNS/*/*/PHYSICAL_32/*/*", -2, tuple(f"Gravity_*_{name}.csv" for name in (
        "Load_Path_Summary", "Storey_Family_Actions", "Floor_Load_Path", "Diaphragm_Transfer", "Member_Action_Peaks", "Wall_Pier_Actions",
        "Coupling_Beam_Actions", "Brace_Damper_Demand"))),
    Stage("2_STATIC", "Equivalent static method", "03_ESM/RUNS/*/*/*", -3, ("02_RESULTS/ESM_*.csv", *PUBLISHED)),
    Stage("3_MODAL", "Modal analysis", "04_MODAL/RUNS/*/*", -2, PUBLISHED),
    Stage("4_SPECTRUM", "Response spectrum method", "05_MRSM/RUNS/*/*", -2, PUBLISHED),
    Stage("5_LINEAR_HISTORY", "Linear time history", "06_LINEAR_TIME_HISTORY/RUNS/*/*", -2, PUBLISHED),
    Stage("7_STEEL_DESIGN", "Designed steel, NBC 105:2025", "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/*", None, ("*.csv", "*.png")),
    Stage("8_CODE_CHECK", "Code check table, NBC 105:2025", "09_SOFTWARE_DIAGNOSTICS/CODE_CHECK/*", None, ("*.csv",)),
    Stage("8_LOAD_COMBINATIONS", "Load combinations, NBC 105:2025", "09_SOFTWARE_DIAGNOSTICS/COMBINATION_CHECK/*", None, ("*.csv",)),
    Stage("8_STIFFNESS", "How the stiffness is calculated", "09_SOFTWARE_DIAGNOSTICS/RUNS/*/STOREY_STIFFNESS/*", None, ("02_RESULTS/Stiffness_Basis.*", "02_RESULTS/Stiffness_*.png")),
    Stage("9_MODEL_CHECKS", "Model check", ".", None, ("*.xlsx", "OpenSees_ID_Lookup.html")),
)
BESIDE = (      # reviews of all layouts, saved beside the cases
    Stage("LINEAR_REVIEW", "Linear review of all layouts", "Linear_review/*", None, ("*.xlsx", "*.docx", "*.html", "*.csv")),
    Stage("SIZING_SCHEDULE", "Sizes and code checks of all layouts", "Sizing_schedule/*", None, ("*.xlsx", "*.docx")),
    Stage("STIFFNESS", "How the stiffness is calculated", "Stiffness_Basis", None, ("*.xlsx", "*.docx", "*.png")),
    Stage("OUTRIGGER_STOREY_STUDY", "Outrigger storey study", "Outrigger_Storey_Study", None, ("*.csv", "*.md", "*.png")),
)


class Item(NamedTuple):
    """One report: where it was saved, and where it belongs inside the folder. [REF docs/source/components/validation/report_folder.py.md]"""
    layout: str
    stage: str
    report: str
    basis: str
    source: Path
    file: str


def study(case):
    """The folder that holds the cases. A case that is not called M0, M1 and so on stands alone. [REF docs/source/components/validation/report_folder.py.md]"""
    case = Path(case).resolve()
    return case.parent if re.fullmatch(r"M\d+", case.name) else case


def reports_root(case):
    """The REPORTS folder of a case. [REF docs/source/components/validation/report_folder.py.md]"""
    return study(case) / NAME


def run_basis(run):
    """How the floor beams were modelled and whether the record was finished. [REF docs/source/components/validation/report_folder.py.md]"""
    run = Path(run)
    plan = json.loads((run / "Inputs.json").read_text(encoding="utf-8")).get("plan", {})
    basis = "Released beams" if plan.get("beam_axial", 1.) < 1 else "Beams held by the rigid floor"
    if plan.get("level") == "ELASTIC_TOWER":
        basis = "Elastic building, only the dampers are nonlinear"
    if not (run / "Completed.json").is_file():
        return basis + ", record not finished"
    return basis + (f", {plan['duration_s']:g} s trial" if plan.get("duration_s") else "")


def run_title(run):
    """Record, direction and limit state from the name of a run folder. [REF docs/source/components/validation/report_folder.py.md]"""
    words = Path(run).name.split("_")
    return " ".join(words[1:-2] if len(words) > 3 else words)


def _shelf(run):
    basis = run_basis(run)
    return TRIALS if re.search("trial|not finished", basis) else ELASTIC if basis.startswith("Elastic") else RUNS


def home(run):
    """Folder that receives the reports of one nonlinear run. A run outside a case keeps them beside its data.

    [REF docs/source/components/validation/report_folder.py.md]
    """
    run = Path(run).resolve()
    if run.parent.name != NONLINEAR.name or run.parents[1].name != NONLINEAR.parts[0]:
        return run
    case = run.parents[2]
    return reports_root(case) / case.name / _shelf(run) / run.name


def comparison(case, place=COMPARISONS, name="Comparison"):
    """A new, still empty name for a comparison of layouts or of earthquake records. [REF docs/source/components/validation/report_folder.py.md]"""
    first, number = reports_root(case) / place / time.strftime(f"{name}_%Y%m%d_%H%M%S"), 1
    target = first
    while target.exists():
        number += 1
        target = first.with_name(f"{first.name}_{number}")
    return target


def refresh(run):
    """Bring the index up to date after a report of this run was written. A run outside a case has no index.

    [REF docs/source/components/validation/report_folder.py.md]
    """
    place = home(run)
    if place != Path(run).resolve():
        write_index(reports_root(Path(run).resolve().parents[2]))


def _newest(folders):
    return max(folders, default=None, key=lambda p: (max((f.stat().st_mtime for f in p.rglob("*") if f.is_file()), default=0), p.name))


def _describe(stage, path, group):
    return " · ".join(filter(None, (KINDS[path.suffix.lower()], stage.title, group, path.stem.replace("_", " "))))


def _stage_items(base, layout, stages, prefix):
    for stage in stages:
        groups = {}
        for run in [base] if stage.runs == "." else (p for p in base.glob(stage.runs) if p.is_dir()):
            found = [f for pattern in stage.files for f in sorted(run.glob(pattern)) if f.is_file()]
            if found:
                groups.setdefault(run.parent, []).append((max(f.stat().st_mtime for f in found), run.name, run, found))
        for runs in groups.values():
            _, _, run, found = max(runs, key=lambda r: r[:2])
            group = "" if stage.group is None else run.parts[stage.group]
            for path in found:
                yield Item(layout, stage.title, _describe(stage, path, group), "Newest saved run", path, "/".join(filter(None, (prefix, stage.folder, group, path.name))))


def _report_name(path, run):
    title = path.stem.replace("_", " ") if path.suffix == ".png" or path.name not in ("Run_Report.docx", "Run_Report.xlsx") else ""
    return " · ".join(filter(None, (KINDS.get(path.suffix.lower(), "File"), title, run_title(run))))


def _run_items(case):
    root = reports_root(case)
    rows = index_rows(root)
    for card in sorted((case / NONLINEAR).glob("*/Inputs.json")):
        run, target = card.parent, home(card.parent)
        place = target.relative_to(root).as_posix()
        for kind, wanted in (("RUN_REPORT", "Run_Report.*"), ("RESULT_BOOK", "Result_Book.pdf")):
            report = _newest(p for p in run.glob(f"{kind}*") if any(p.glob(wanted)))
            # A report that was written straight into the folder is newer than one beside the data.
            if report is None or any(not rows.get(p.relative_to(root).as_posix(), {}).get("source") and not _same(report / p.name, p)
                                     for p in target.glob(f"{kind}*/{wanted}")):
                continue
            for path in sorted(p for p in report.rglob("*") if p.suffix.lower() in (*KINDS, ".json")):
                yield Item(case.name, "Nonlinear time history", _report_name(path, run), run_basis(run), path, f"{place}/{report.name}/{path.relative_to(report).as_posix()}")
        for path in sorted(run.glob("NONLINEAR_RC/*/*_Checks.csv")):
            yield Item(case.name, "Nonlinear time history", _report_name(path, run), run_basis(run), path, f"{place}/CHECK_TABLES/{path.name}")


def items(case):
    """Every report of the study, with its place in the folder. [REF docs/source/components/validation/report_folder.py.md]"""
    base = study(case)
    folders = [p for p in sorted(base.iterdir()) if p.is_dir() and re.fullmatch(r"M\d+", p.name)] or [base]
    found = []
    for folder in folders:
        found += _stage_items(folder, folder.name, STAGES, folder.name)
        found += _run_items(folder)
    if folders != [base]:
        found += _stage_items(base, "M0–M6", BESIDE, TOGETHER)
        books = {p.parent for place in (base, *(f / NONLINEAR for f in folders)) for p in place.glob("*/Layout_Comparison.csv") if place / NAME != p.parent}
        for book in sorted(books):
            found += [Item("M0–M6", "Layout comparison", f"{KINDS[p.suffix.lower()]} · {p.stem.replace('_', ' ')} · {book.name}", "Layouts side by side", p, f"{COMPARISONS}/{book.name}/{p.name}")
                      for p in sorted(book.iterdir()) if p.suffix.lower() in KINDS]
    return found


def index_rows(root):
    """Rows of INDEX.csv by file name. [REF docs/source/components/validation/report_folder.py.md]"""
    index = Path(root) / INDEX
    if not index.is_file():
        return {}
    with index.open(encoding="utf-8-sig", newline="") as stream:
        return {r["file"]: r for r in csv.DictReader(stream)}


def _hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _same(one, other):
    if not (one.is_file() and other.is_file()):
        return False
    a, b = one.stat(), other.stat()
    return a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 2


def _copy(item, root, rows):
    """Copy one report. A file that the reader changed stays, and the fresh copy gets the next free name."""
    first, number = root / item.file, 1
    while True:
        target = first if number == 1 else first.with_name(f"{first.stem}_{number}{first.suffix}")
        if _same(item.source, target):
            return target, False
        held = rows.get(target.relative_to(root).as_posix())
        if not target.exists() or (held and held["sha256"] == _hash(target)):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item.source, target)
            return target, True
        number += 1


def _guess(path, root):
    """Layout, stage, name and model of a report that was written straight into the folder."""
    parts = path.relative_to(root).parts
    if len(parts) > 3 and parts[1] in RUN_FOLDERS:
        run = study_run(root, parts[0], parts[2])
        return parts[0], "Nonlinear time history", _report_name(path, parts[2]), run_basis(run) if run else ""
    title = f"{KINDS.get(path.suffix.lower(), 'File')} · {path.stem.replace('_', ' ')}"
    if path.relative_to(root).as_posix().startswith(COMPARISONS):
        return "M0–M6", "Layout comparison", f"{title} · {parts[2]}", "Layouts side by side"
    if path.relative_to(root).as_posix().startswith(RECORDS):
        return "M0–M6", "Earthquake records", f"{title} · {parts[2]}", "Largest use of the members over all records"
    if path.relative_to(root).as_posix().startswith(BARS):
        return "M0–M6", "Common bars", f"{title} · {parts[2]}", "Same sizes and bars in all layouts, gravity to elastic time history"
    if path.relative_to(root).as_posix().startswith(DAMPERS):
        return "M0–M6", "Damper sizing", f"{title} · {parts[2]}", "Damper size of M2, M4 and M6 with the response of all layouts"
    return parts[0] if len(parts) > 1 else "", "", title, ""


def study_run(root, layout, name):
    """Data folder of a nonlinear run that has reports here, or None when it is on another computer. [REF docs/source/components/validation/report_folder.py.md]"""
    base = Path(root).parent
    return next((run for run in (base / layout / NONLINEAR / name, base / NONLINEAR / name) if (run / "Inputs.json").is_file()), None)


def write_index(root, copied=None):
    """List every file of the folder with its origin and hash, and write the reading guide.

    [REF docs/source/components/validation/report_folder.py.md]
    """
    root, old = Path(root), index_rows(root)
    copied, rows = copied or {}, []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name not in (INDEX, README) and p.suffix != ".tmp"):
        file, stat = path.relative_to(root).as_posix(), path.stat()
        saved, size = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)), f"{stat.st_size / 1000:.1f}"
        row = dict(old.get(file) or {})
        if file in copied:
            item = copied[file]
            row = dict(layout=item.layout, stage=item.stage, report=item.report, basis=item.basis, state="copy", sha256=_hash(path),
                       source=item.source.relative_to(root.parent).as_posix())
        elif not row:
            row = dict(zip(("layout", "stage", "report", "basis"), _guess(path, root)), state="written here", sha256=_hash(path), source="")
        elif (row["saved"], row["size_kB"]) != (saved, size):
            if row["source"] and _hash(path) != row["sha256"]:
                row["state"] = "changed by the reader"
            elif not row["source"]:
                row["sha256"] = _hash(path)
        rows.append({**row, "file": file, "saved": saved, "size_kB": size})
    save_index(root, rows)
    return rows


def add_file(root, file, *, layout, stage, report, basis):
    """Add one published file to INDEX.csv, or renew its line. Every other line keeps its bytes.

    [REF docs/source/components/validation/report_folder.py.md]
    """
    root = Path(root)
    path, index = root / file, root / INDEX
    stat, line = path.stat(), io.StringIO()
    csv.writer(line, lineterminator="\n").writerow((layout, stage, report, basis, file, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)), f"{stat.st_size / 1000:.1f}",
                                                    "public copy", _hash(path), ""))
    lines = index.read_bytes().splitlines(keepends=True)
    kept = [held for held in lines if f",{file},".encode() not in held]
    if not kept[-1].endswith(b"\n"):
        kept[-1] += b"\n"
    partial = root / f"{INDEX}.{os.getpid()}.tmp"
    partial.write_bytes(b"".join(kept) + line.getvalue().encode())
    os.replace(partial, index)


def save_index(root, rows, note=""):
    """Write INDEX.csv and README.md of a folder. [REF docs/source/components/validation/report_folder.py.md]"""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    partial = root / f"{INDEX}.{os.getpid()}.tmp"
    with partial.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(partial, root / INDEX)
    (root / README).write_text(guide(rows, note), encoding="utf-8", newline="\n")


def guide(rows, note=""):
    """Text of the README in the folder. [REF docs/source/components/validation/report_folder.py.md]"""
    content = [*((f"<layout>/{s.folder}", s.title) for s in STAGES[:5]),
               (f"<layout>/{RUNS}", "Nonlinear time history, one folder for each full record: Excel, Word, result book and check tables"),
               (f"<layout>/{ELASTIC}", "Time history with an elastic building, where only the dampers are nonlinear. No yielding of beams, columns or walls"),
               (f"<layout>/{TRIALS}", "Short trials and records that were stopped. Do not use them as results"),
               *((f"<layout>/{s.folder}", s.title) for s in STAGES[5:]),
               (COMPARISONS, "Finished runs of several layouts side by side"),
               (RECORDS, "Largest use of every kind of member over the earthquake records, beside its size"),
               (BARS, "The bars that M0 to M6 share, with every check from gravity to the elastic time history"),
               (DAMPERS, "Size of the dampers in M2, M4 and M6, the response of all layouts and the state of the nonlinear runs"), *((f"{TOGETHER}/{s.folder}", s.title) for s in BESIDE)]
    held = {part for r in rows for part in Path(r["file"]).parts[1:2]}
    content += [(f"{STUDIES}/{name}", "The same folders for another set of member sizes") for name in sorted(
        {Path(r["file"]).parts[1] for r in rows if r["file"].startswith(f"{STUDIES}/")})]
    full = [r for r in rows if f"/{RUNS}/" in r["file"] and Path(r["file"]).suffix in (".docx", ".xlsx", ".pdf")]
    return "\n".join(["# Reports", "", f"Every Excel, Word, PDF, web and table report in one place. {SCOPE}", *(["", note] if note else []), "", "| Folder | Content |", "|---|---|",
                      *(f"| `{place}` | {text} |" for place, text in content if place.split("/")[1] in held), "",
                      f"[{INDEX}]({INDEX}) lists every file with its layout, model basis, origin and SHA-256.", "", "## Full nonlinear records", "",
                      "| Layout | Report | Model basis |", "|---|---|---|",
                      *([f"| {r['layout']} | [{r['report']}](<{r['file']}>) | {r['basis']} |" for r in full] or ["| – | None saved yet | – |"]), "",
                      "\"Beams held by the rigid floor\" means that the floor stopped the beams from changing length, which adds axial force and strength to them. "
                      "Those runs are for comparison only.", ""])


def collect(case):
    """Copy the newest report of every stage into the folder and write the index. Returns the folder and what was done.

    [REF docs/source/components/validation/report_folder.py.md]
    """
    root = reports_root(case)
    rows, copied, problems, new = index_rows(root), {}, [], 0
    wanted = items(case)
    places = {item.source.relative_to(root.parent).as_posix(): item.file for item in wanted}
    for file, row in rows.items():      # a copy that belongs in another folder now. Its original stays, and so does a file that the reader changed.
        old = root / file
        if places.get(row["source"], file) != file and (Path(file).parent != Path(places[row["source"]]).parent) and old.is_file() and _hash(old) == row["sha256"]:
            old.unlink()
            for empty in old.parents:
                if empty == root or any(empty.iterdir()):
                    break
                empty.rmdir()
    for item in wanted:
        try:
            target, fresh = _copy(item, root, rows)
        except PermissionError:
            problems.append(f"{item.file} is open in another program. Close it and collect again.")
            continue
        new += fresh
        file = target.relative_to(root).as_posix()
        if fresh or file not in rows:
            copied[file] = item
    return dict(folder=root, copied=new, files=len(write_index(root, copied)), problems=problems)


def main(argv=None):
    """[REF docs/source/components/validation/report_folder.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", type=Path, help="Folder that holds M0 to M6, or one case")
    args = parser.parse_args(argv)
    done = collect(args.study)
    for problem in done["problems"]:
        print(f"[REPORTS] {problem}", flush=True)
    print(f"[REPORTS] {done['copied']} new, {done['files']} in the folder.", flush=True)
    print(f"[OUTPUT] {done['folder']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
