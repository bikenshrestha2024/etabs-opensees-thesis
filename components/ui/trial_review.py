"""Read indexed reviews for the exact completed trial chosen in Studio.

[REF docs/source/components/ui/trial_review.py.md]
"""
import csv
import hashlib
import math
import os
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from components.ui import plate_comparison as catalog, trial_t3_reports as t3

_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, csv.Error)
_B21_IDENTITY = "491554e12702f4e7b0484351ef4a05695126ebd33450f743a5be02dc70b10ad0"
_NAMES = {"REVIEW": "Ref. > 1", "REFERENCE": "Ref. ≤ 1", "WITHIN": "Within screen",
          "OVER": "Over screen", "NA": "Not installed", "SAMPLED": "Sampled PMM",
          "GAP": "Missing data", "ROUND": "1.000 rounded"}


def _report_root():
    return Path(__file__).resolve().parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"


def _sources(root):
    """Keep the original eight receipts reproducible for the Review 51 exporter."""
    result = {}
    for number, file, digest in sorted(catalog._catalogue(root / "REVIEW_40", "TrialSources.csv")):
        for entry in catalog._verified(file, digest):
            if entry["job"] in result:
                raise ValueError("Duplicate trial binding")
            result[entry["job"]] = dict(entry, review=number)
    folder = root / "T1_INTERACTION"
    if folder.is_dir():
        from components.ui.damper_review import _index
        pins = _index(folder)
        grouped = {}
        for row in catalog._verified(folder / "ClosedChecks.csv", pins["ClosedChecks.csv"]):
            grouped.setdefault(row["job"], []).append(row)
        for entry in catalog._verified(folder / "ClosedRuns.csv", pins["ClosedRuns.csv"]):
            job = entry["job"]
            if job in result:
                raise ValueError("Conflicting review for this job")
            checks = _closed_checks(entry, grouped.pop(job))
            result[job] = dict(entry, closed=checks)
        if grouped:
            raise ValueError("Unbound member review")
    return result


def _current_sources(root):
    """Add the separately reviewed brace trial. Never substitute either other M5 receipt."""
    from components.ui.damper_review import _index

    result = _sources(root)
    folder = root / "REVIEW_52"
    if not folder.is_dir():
        return result
    pins = _index(folder)
    entry, = catalog._verified(folder / "ClosedRuns.csv", pins["ClosedRuns.csv"])
    run = "M5_Gorkha_XY_ULS_1"
    job = "OutriggerBeamsB21_" + run
    if (job in result or (entry["job"], entry["run"], entry["variant"], entry["layout"],
                          entry["event"], entry["axis"]) != (job, run, "B21", "M5", "Gorkha", "XY")
            or entry["identity_sha256"] != _B21_IDENTITY):
        raise ValueError("Unexpected B21 identity")
    records = list(catalog._verified(folder / "ClosedChecks.csv", pins["ClosedChecks.csv"]))
    if any(r["job"] != job for r in records):
        raise ValueError("Unbound B21 member review")
    checks = _closed_checks(entry, records)
    for field, key in (("plate", "plate_NMV"), ("pmm", "column_pmm_sample")):
        ratio, = [r["ratio"] for r in records if r["key"] == key]
        if not math.isclose(float(entry[field]), float(ratio)):
            raise ValueError("B21 summary differs from member checks")
    result[job] = dict(entry, closed=checks)
    return result


def _b21_report(ext):
    root = _report_root()
    if _current_sources(root)["OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"]["variant"] != "B21":
        raise ValueError("B21 review missing")
    return catalog._review_report(root / "REVIEW_40", 52, ext)


def _closed_checks(entry, records):
    """Verify classifications before showing a progress count or any member detail."""
    if (len(records) != int(entry["checks"]) or len({r["key"] for r in records}) != len(records)
            or not 0 < int(entry["samples"]) < int(entry["states"])):
        raise ValueError("Inconsistent trial coverage")
    rows = []
    for r in records:
        role, status = r["role"], r["status"]
        if role == "Coverage":
            if status not in ("GAP", "NA") or r["ratio"]:
                raise ValueError("Invalid gap or absence")
        else:
            ratio = float(r["ratio"])
            if not math.isfinite(ratio) or ratio < 0 or role not in ("Comparison", "Screen"):
                raise ValueError("Invalid member ratio")
            high = "REVIEW" if role == "Comparison" else "OVER"
            if status != (high if ratio > 1 else "WITHIN"):
                raise ValueError("Status and ratio disagree")
            if role == "Comparison" and status == "WITHIN":
                status = "REFERENCE"
        location = f"S{r['storey']} / {r['object']}" if r["storey"] else "—"
        if r["record_s"]:
            location += f" at {float(r['record_s']):.4f} s"
        rows.append(dict(member=r["family"], check=r["check"], status=status,
                         ratio=r["ratio"], location=location, basis=r["coverage"]))
    for field, codes in (("references_above", ("REVIEW",)), ("over", ("OVER",)),
                         ("screens", ("WITHIN", "OVER")), ("gaps", ("GAP",))):
        if sum(r["status"] in codes for r in rows) != int(entry[field]):
            raise ValueError("Summary count differs from the detailed checks")
    return rows


def _matches(saved, entry):
    folder = saved["folder"]
    if folder.parents[2].match("OutriggerBeams/T1/Critical") and entry.get("variant") != "Critical":
        return False
    if "variant" in entry:
        # The original and common T1 M5 trials can reuse the same job and run names.
        place = {"Original": "OutriggerBeams/T1/Nonlinear", "Common": "OutriggerBeams/T1/Nonlinear_M0_M6",
                 "B21": "OutriggerBeams/B21/Nonlinear",
                 "Critical": "OutriggerBeams/T1/Critical", "L5R40": "Study42/Trials"}[entry["variant"]]
        if not folder.parents[2].match(place):
            return False
    if (folder.parent.name, folder.name) != (entry["job"], entry["run"]):
        return False
    for path in (folder.parent / "Finished.json", folder.parent / "Identity.json",
                 folder / "Inputs.json", folder / "Completed.json"):
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry[path.stem.lower() + "_sha256"]:
            return False
    return True


def _checks(root, source):
    if "closed" in source:
        return list(source["closed"]), None

    def data(number, filename):
        expected = root / f"REVIEW_{number}" / filename
        digest, = [d for n, p, d in catalog._catalogue(root / "REVIEW_40", filename)
                   if n == int(number) and p == expected]
        return catalog._verified(expected, digest)

    identity = ("study", "layout", "event", "axis", "part")
    rows = [r for r in data(source["impact_review"], "Impact.csv")
            if r["method"] == "NLTHA" and all(r[k] == source[k] for k in identity)]
    if (len(rows) != int(source["checks"]) or len({(r["member"], r["check"]) for r in rows}) != len(rows)
            or sum(r["status"] == "REVIEW" for r in rows) != int(source["references_above"])):
        raise ValueError("Incomplete or mismatched member review")
    for r in rows:
        state = r["status"]
        if state == "NA" and not r["ratio"]:
            continue
        ratio = float(r["ratio"])
        if (state not in ("REVIEW", "OVER", "WITHIN", "REFERENCE") or not math.isfinite(ratio)
                or ratio < 0 or (ratio > 1) != (state in ("REVIEW", "OVER"))):
            raise ValueError("Invalid check classification")
    pmm, = [r for r in data(source["column_review"], "ColumnSummary.csv") if r["variant"] == source["study"]]
    if (pmm["states"] != source["states"] or not math.isfinite(float(pmm["peak_PMM"]))
            or int(pmm["sampled"]) + int(pmm["missing_states"]) != int(pmm["states"])
            or int(pmm["unresolved_samples"]) or int(pmm["samples"]) != 2 * int(pmm["columns"]) * int(pmm["sampled"])):
        raise ValueError("Incomplete sampled column record")
    return rows, pmm


def _has_gorkha_comparison(folder):
    """Only the four original comparison roots have a dedicated M5 view."""
    from components.ui.trial_gorkha import _CASES, _RUN

    return (folder.name == _RUN and (folder.parent / "Finished.json").is_file()
            and any(folder.parents[2].match(place) and folder.parent.name == study + "_" + _RUN
                    for place, study in _CASES.values()))


class Catalogue:
    """Cache the small receipt list until the report index changes. [REF docs/source/components/ui/trial_review.py.md]"""

    def __init__(self):
        self.path = next(p for p in _report_root().parents if p.name == "REPORTS") / "INDEX.csv"
        self.version = None
        self.sources = {}

    def label(self, saved):
        """Offer a count only for published final cases. [REF docs/source/components/ui/trial_review.py.md]"""
        folder = saved["folder"]
        if (folder / "Failed.json").exists():
            return "Incomplete"
        if not (folder / "Completed.json").exists():
            return "After completion"
        if t3.applies(folder):
            try:
                result = t3.read(folder)
                if not result["screens"]:
                    return result["summary"]
                return (f"Local · {result['over']} over · {result['refs']} refs · "
                        f"{result['near']} ≈1 · {result['gaps']} gaps")
            except t3.Pending as exc:
                return str(exc)
            except _ERRORS:
                return "Check T3 report"
        try:
            stamp = self.path.stat().st_mtime_ns
            if self.version != stamp:
                self.sources = _current_sources(_report_root())
                self.version = stamp
            entry = self.sources.get(folder.parent.name)
            if not entry:
                if _has_gorkha_comparison(folder):
                    return "Open M5 checks"
                return "No indexed review"
            if not _matches(saved, entry):
                return "Check receipt"
            if "closed" in entry:
                return f"{entry['over']} over · {entry['references_above']} refs · {entry['gaps']} gaps"
            return f"{entry['references_above']} refs > 1"
        except _ERRORS:
            return "Check index"


def show(parent, name, saved):
    """Open checks on demand without reading active histories. [REF docs/source/components/ui/trial_review.py.md]"""
    folder = saved["folder"]
    root = _report_root()
    plan = saved["card"]["plan"]
    title = f"{name}   ·   {plan['event']} {plan.get('orientation', '')}"
    if not (folder / "Completed.json").is_file():
        return messagebox.showinfo(title, "No completed interval. Member checks require a verified final record.", parent=parent)
    local = t3.applies(folder)
    try:
        source = t3.read(folder) if local else _current_sources(root).get(folder.parent.name)
        if not source:
            if (_has_gorkha_comparison(folder)
                    and not (folder / "Failed.json").exists() and hasattr(parent, "show_gorkha_checks")):
                return parent.show_gorkha_checks()
            return messagebox.showinfo(title, "No indexed member review for this trial yet.", parent=parent)
        if local:
            rows, pmm = source["rows"], None
        elif not _matches(saved, source) or (folder / "Failed.json").exists():
            raise ValueError("The run differs from the published receipt.")
        else:
            rows, pmm = _checks(root, source)
    except t3.Pending as exc:
        return messagebox.showinfo(title, str(exc), parent=parent)
    except _ERRORS as exc:
        return messagebox.showerror(title, f"Could not verify the selected review. {exc}", parent=parent)

    child = tk.Toplevel(parent)
    child.title(f"OpenSees Studio   |   {title}   ·   Member checks")
    child.geometry(f"{min(1150, child.winfo_screenwidth()-60)}x{min(590, child.winfo_screenheight()-100)}")
    box = ttk.Frame(child, padding=12)
    box.pack(fill="both", expand=True)
    top = ttk.Frame(box)
    top.pack(fill="x")
    ttk.Label(top, text=title, font=("Segoe UI", 12, "bold"), foreground="#09576b").pack(side="left")

    def open_report(ext):
        try:
            if local:
                file = t3.office(folder, ext)
            elif source.get("variant") == "B21":
                file = _b21_report(ext)
            elif "closed" in source:
                from components.ui.damper_review import _index
                file = root / "T1_INTERACTION" / ("T1_INTERACTION." + ext)
                if hashlib.sha256(file.read_bytes()).hexdigest() != _index(file.parent)[file.name]:
                    raise ValueError("Report differs from the published copy")
            else:
                file = catalog._review_report(root / "REVIEW_40", int(source["column_review"]), ext)
            os.startfile(str(file))
        except (_ERRORS + (AttributeError,)) as exc:
            messagebox.showerror("Review report", str(exc), parent=child)

    for label, ext in (("Word", "docx"), ("Excel", "xlsx")):
        state = "disabled" if local and ext not in source["files"] else "normal"
        ttk.Button(top, text=label, command=lambda e=ext: open_report(e), state=state).pack(side="right", padx=4)
    flags = tk.BooleanVar(child, True)
    counts = [sum(r["status"] == status for r in rows) for status in ("WITHIN", "OVER", "REVIEW")]
    detail_note = ("Column interaction is listed separately." if pmm else
                   f"{source['gaps']} gaps   ·   Column interaction included.")
    if local:
        detail_note = (f"{source['near']} rounded to 1.000   ·   {source['gaps']} gaps   ·   "
                       f"Local summary   ·   Plate {source.get('plate_basis') or 'basis unavailable'}")
    ttk.Label(box, text=f"Short interval   ·   {counts[0]} within screen   ·   {counts[1]} over screen   ·   "
                        f"{counts[2]} references above 1   ·   {detail_note}",
              foreground="#09576b").pack(anchor="w", pady=(8, 4))
    columns = ("Member", "Check", "Result", "Ratio", "Location")
    panel = ttk.Frame(box)
    panel.pack(fill="both", expand=True)
    grid = ttk.Treeview(panel, columns=columns, show="headings", selectmode="browse")
    for col, size in zip(columns, (134, 315, 131, 98, 228)):
        grid.heading(col, text=col)
        grid.column(col, width=size, minwidth=80)
    scroll = ttk.Scrollbar(panel, command=grid.yview)
    scroll.pack(side="right", fill="y")
    grid.configure(yscrollcommand=scroll.set)
    grid.pack(fill="both", expand=True)
    grid.tag_configure("review", background="#fff0cb", foreground="#754000")
    grid.tag_configure("over", background="#fce1dd", foreground="#8d2316")
    basis = ttk.Label(box, wraplength=955)
    basis.pack(anchor="w", pady=(8, 0))
    if pmm:
        rows.append(dict(member="Column", check="Concurrent axial force and biaxial bending", status="SAMPLED",
                     ratio=pmm["peak_PMM"], location=f"S{pmm['storey']} / {pmm['column']} {pmm['end']} at {float(pmm['record_s']):.4f} s",
                     basis=f"{pmm['above_one_samples']} sampled ends and times above 1. Moments available at "
                           f"{pmm['sampled']} of {pmm['states']} steps. The peak between samples is unknown."))

    def detail(event=None):
        if grid.selection():
            basis.configure(text=rows[int(grid.selection()[0])]["basis"])

    def populate():
        grid.delete(*grid.get_children())
        for i, r in enumerate(rows):
            status = r["status"]
            over = status == "OVER" or (status == "SAMPLED" and float(r["ratio"]) > 1)
            tag = "over" if over else "review" if status in ("REVIEW", "GAP", "ROUND") else ""
            if flags.get() and not tag:
                continue
            value = r["ratio"] or "—"
            if not local and r["ratio"]:
                value = f"{float(r['ratio']):.6f}"
            grid.insert("", "end", iid=str(i), tags=(tag,), values=(
                r["member"], r["check"], _NAMES[status], value, r["location"]))
        if grid.get_children():
            grid.selection_set(grid.get_children()[0])
            detail()
        else:
            basis.configure(text="No flagged rows in this view.")

    grid.bind("<<TreeviewSelect>>", detail)
    ttk.Checkbutton(top, text="Flags or gaps" if local else "Above 1 or missing", variable=flags,
                    command=populate).pack(side="right", padx=10)
    if local:
        foot = (f"{source['states']} accepted states   ·   Local T3 maxima rounded to three decimals. "
                "1.000 needs review. Column interaction and joints remain open. No indexed review or design approval.")
    else:
        sampled, states = (pmm["sampled"], pmm["states"]) if pmm else (source["samples"], source["states"])
        foot = (f"Sampled column interaction   ·   {sampled} of {states} steps   ·   "
                "Check the report for coverage limits. No whole-building approval.")
    ttk.Label(box, text=foot, foreground="#09576b", wraplength=1060).pack(anchor="w", pady=(6, 0))
    populate()
    return child
