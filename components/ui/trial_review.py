"""Read indexed reviews for the exact completed trial chosen in Studio.

[REF docs/source/components/ui/trial_review.py.md]
"""
import hashlib
import math
import os
from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from components.ui import plate_comparison as catalog

_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError)
_NAMES = {"REVIEW": "Ref. > 1", "REFERENCE": "Ref. ≤ 1", "WITHIN": "Within screen",
          "OVER": "Over screen", "NA": "Not installed", "SAMPLED": "Sampled PMM"}


def _report_root():
    return Path(__file__).resolve().parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"


def _sources(root):
    result = {}
    for number, file, digest in sorted(catalog._catalogue(root / "REVIEW_40", "TrialSources.csv")):
        for entry in catalog._verified(file, digest):
            if entry["job"] in result:
                raise ValueError("Duplicate trial binding")
            result[entry["job"]] = dict(entry, review=number)
    return result


def _matches(saved, entry):
    folder = saved["folder"]
    if (folder.parent.name, folder.name) != (entry["job"], entry["run"]):
        return False
    for path in (folder.parent / "Finished.json", folder.parent / "Identity.json",
                 folder / "Inputs.json", folder / "Completed.json"):
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry[path.stem.lower() + "_sha256"]:
            return False
    return True


def _checks(root, source):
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
        try:
            stamp = self.path.stat().st_mtime_ns
            if self.version != stamp:
                self.sources = _sources(_report_root())
                self.version = stamp
            entry = self.sources.get(folder.parent.name)
            if not entry:
                return "Awaiting review"
            if not _matches(saved, entry):
                return "Check receipt"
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
    try:
        source = _sources(root).get(folder.parent.name)
        if not source:
            return messagebox.showinfo(title, "No indexed member review for this trial yet.", parent=parent)
        if not _matches(saved, source) or (folder / "Failed.json").exists():
            raise ValueError("The run differs from the published receipt.")
        rows, pmm = _checks(root, source)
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
            file = catalog._review_report(root / "REVIEW_40", int(source["column_review"]), ext)
            os.startfile(str(file))
        except (_ERRORS + (AttributeError,)) as exc:
            messagebox.showerror("Review report", str(exc), parent=child)

    for label, ext in (("Word", "docx"), ("Excel", "xlsx")):
        ttk.Button(top, text=label, command=lambda e=ext: open_report(e)).pack(side="right", padx=4)
    flags = tk.BooleanVar(child, True)
    counts = [sum(r["status"] == status for r in rows) for status in ("WITHIN", "OVER", "REVIEW")]
    ttk.Label(box, text=f"Short interval   ·   {counts[0]} within screen   ·   {counts[1]} over screen   ·   "
                        f"{counts[2]} references above 1   ·   Column interaction is listed separately.",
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
            tag = "over" if over else "review" if status == "REVIEW" else ""
            if flags.get() and not tag:
                continue
            value = f"{float(r['ratio']):.6f}" if r["ratio"] else "—"
            grid.insert("", "end", iid=str(i), tags=(tag,), values=(
                r["member"], r["check"], _NAMES[status], value, r["location"]))
        if grid.get_children():
            grid.selection_set(grid.get_children()[0])
            detail()
        else:
            basis.configure(text="No flagged rows in this view.")

    grid.bind("<<TreeviewSelect>>", detail)
    ttk.Checkbutton(top, text="Above 1 only", variable=flags, command=populate).pack(side="right", padx=10)
    ttk.Label(box, text=f"Sampled column interaction   ·   {pmm['sampled']} of {pmm['states']} steps   ·   "
                        "Check the report for coverage limits. No whole-building approval.",
              foreground="#09576b").pack(anchor="w", pady=(6, 0))
    populate()
    return child
