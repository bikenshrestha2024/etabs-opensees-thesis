"""Depth650 Studio plate tab and standalone local comparison window."""
import csv
import math
import json
import re
import hashlib
import io
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk

from components.ui import plate_batch as batch

TEAL = "#15576b"
NAVY = "#22384b"
MUTED = "#536676"
PINS = {
    "CaseStoreys.csv": "b18e5a55dc64080d25bb6a1ad197e87ffa95f9439e5ff4cd3e11bb5b4652f610",
    "M5.csv": "b2554de5a822cbe2fa197dae1f7a23c659ef5aa73e92f494828057baa9a587c5",
    "Native.csv": "4fa1e0367ae5bb378fb267587c0caf1e6a3c5fcee27456de858c76ebb9c6e6f3",
}
NAMES = {"L5R40": "55 on 1–5", "U55R39": "55 throughout", "C36R40": "36 throughout"}


def rows(folder, name):
    """One table of Review 40, checked against its SHA-256. [REF docs/source/components/ui/plate_comparison.py.md]"""
    raw = (folder / name).read_bytes()
    if hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() != PINS[name]:
        raise ValueError("Unmatched Review 40 table  ·  " + name)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def plate_windows(folder):
    """Keep the frozen 42-window archive distinct from each subsequent release. [REF docs/source/components/ui/plate_comparison.py.md]"""
    initial = rows(folder, "CaseStoreys.csv")
    extra = folder.parent / "REVIEW_41/KocaeliXY.csv"
    raw = extra.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != "f6316ea0f25fb762d03c051df9de35ce6e807b7a35495835d76bb3a04138ec0a":
        raise ValueError("Mismatched M0 Kocaeli XY result")
    added = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    if len(added) != 25 or {(r["layout"], r["event"], r["axis"], int(r["storey"])) for r in added} != {
            ("M0", "Kocaeli", "XY", i) for i in range(1, 26)}:
        raise ValueError("Incomplete M0 Kocaeli XY result")
    records = initial + added
    if not any(a.name == "REPORTS" for a in folder.parents):
        return records
    seen = {(r["layout"], r["event"], r["axis"]) for r in records}
    for _, path, digest in sorted(_catalogue(folder, "KocaeliDelta.csv")):
        by_case = {}
        for r in _verified(path, digest):
            key = r["layout"], r["event"], r["axis"]
            if (key in seen or key[1] != "Kocaeli" or key[0] not in {f"M{i}" for i in range(7)}
                    or key[2] not in {"XY", "YX"}):
                raise ValueError("Duplicate or invalid Kocaeli result")
            by_case.setdefault(key, []).append(int(r["storey"]))
            records.append(r)
        if any(sorted(z) != list(range(1, 26)) for z in by_case.values()):
            raise ValueError("Incomplete Kocaeli storeys")
        seen.update(by_case)
    return records


def _catalogue(folder, filename):
    root = next(a for a in folder.parents if a.name == "REPORTS")
    entries = {}
    with (root / "INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        for r in csv.DictReader(stream):
            path = root / r["file"]
            n = path.parent.name
            if (path.name == filename and path.parent.parent == folder.parent
                    and n.startswith("REVIEW_") and n[7:].isdigit()):
                number = int(n[7:])
                if number in entries:
                    raise ValueError("Duplicate review entry")
                entries[number] = (number, path, r["sha256"])
    return list(entries.values())


def _verified(path, digest):
    raw = path.read_bytes()
    if digest not in {hashlib.sha256(b).hexdigest() for b in (raw, raw.replace(b"\r\n", b"\n"))}:
        raise ValueError(f"{path.name} differs from its catalogue")
    data = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    if not data:
        raise ValueError(f"Empty {path.name}")
    return data


def floors(records, case="All", event="All", axis="All", flagged=False):
    """Maximize each check separately, with the controlling combined-action location. [REF docs/source/components/ui/plate_comparison.py.md]"""
    for z in range(1, 26):
        selected = [r for r in records if int(r["storey"]) == z and
                    all(choice in ("All", r[k]) for choice, k in
                        [(case, "layout"), (event, "event"), (axis, "axis")])]
        if not selected:
            continue
        known = [r for r in selected if r["ref36"] and r["ref55"]]
        old = max(known, key=lambda r: float(r["ref36"]), default=None)
        v = max(float(r["whole36"]) for r in selected)
        plate = max(float(r["web36"]) for r in selected)
        w = 55 if z <= 5 else 36
        a = float(old["ref36"]) if old else None
        b = max((float(r["ref55"]) for r in known), default=None)
        tag = "over" if v > 1 or plate > 1 else "missing" if not old else "ref" if a > 1 else "normal"
        if flagged and tag == "normal" and len(known) == len(selected):
            continue
        location = "No simultaneous plate actions" if old is None else "  ".join(
            old[k] for k in ("layout", "event", "axis", "ref36_cut"))
        fmt = lambda x: "—" if x is None else f"{x:.5f}"
        yield tag, (z, w, fmt(v), fmt(plate), fmt(a), fmt(b if z <= 5 else a), fmt(b),
                    fmt(v * 36 / w), f"{len(known)}/{len(selected)}", location)


def _trial_publications(folder, jobs):
    """Validate published L5 receipts for workstations without the solver directory."""
    catalog = _catalogue(folder, "L5Published.csv")
    expected = {j["id"]: j for j in jobs}
    result = {}
    for number, path, digest in sorted(catalog):
        for rec in _verified(path, digest):
            name = rec["id"]
            job = expected.get(name)
            if (not job or name in result
                    or any(job[k] != rec[k] for k in ("job_sha256", "model_sha256"))
                    or not all(re.fullmatch(r"[0-9a-f]{64}", rec[k]) for k in
                               ("completed_sha256", "signed_sha256", "archive_sha256"))
                    or rec["status"] != "TRUNCATED_DIAGNOSTIC"
                    or int(rec["states"]) < 2 or int(rec["cuts"]) != 375
                    or int(rec["relaxed"]) != 0
                    or not math.isclose(float(rec["elapsed_s"]), float(job["duration_s"]),
                                        abs_tol=1e-8, rel_tol=0.0)):
                raise ValueError(f"Invalid or duplicate L5 publication in review {number}")
            result[name] = rec
    return result


def signed_cuts(folder, name):
    """Read the published signed forces at each peak total shear for one trial. [REF docs/source/components/ui/plate_comparison.py.md]"""
    _, register, digest = max(_catalogue(folder, "TrialWindows.csv"))
    jobs = _verified(register, digest)
    publication = _trial_publications(folder, jobs).get(name)
    if not publication:
        raise ValueError("Select a published L5 trial")
    job, = [j for j in jobs if j["id"] == name]
    def series(filename):
        return {n: (p, h) for n, p, h in _catalogue(folder, filename)}

    for number, (path, sig) in series("L5CutSummary.csv").items():
        summary, = _verified(path, sig)
        if summary["job"] != name:
            continue
        if any(summary[k] != publication[k] for k in ("model_sha256", "states", "cuts")):
            raise ValueError("Signed cut summary differs from the selected trial")
        records = _verified(*series("L5Cuts.csv")[number])
        if len(records) != 375 or len({r["cut"] for r in records}) != 375:
            raise ValueError("Missing or duplicate cuts")
        output = []
        for r in records:
            level = int(r["storey"])
            times = [float(r[k]) for k in ("total_record_s", "plate_record_s", "NMV_record_s", "rc_record_s")]
            forces = [float(r[p + "_V_kN"]) for p in ("total", "plate", "rc", "link")]
            ratios = [float(r[k]) for k in ("pier_screen", "plate_screen", "NMV_reference", "RC_stress_reference")]
            if (not 1 <= level <= 25 or float(r["plate_mm"]) != (55 if level <= 5 else 36)
                    or not all(float(job["start_s"]) - 1e-8 <= t <= float(job["end_s"]) + 1e-8 for t in times)
                    or not all(map(math.isfinite, forces))
                    or not all(math.isfinite(v) and v >= 0 for v in ratios)
                    or not math.isclose(forces[0], math.fsum(forces[1:]), abs_tol=1e-7, rel_tol=0)):
                raise ValueError("Invalid signed forces or ratios for " + r["cut"])
            tag = "over" if max(ratios[:2]) > 1 else "ref" if ratios[2] > 1 or ratios[3] >= 1 else "normal"
            output.append((tag, (r["cut"], level, int(float(r["plate_mm"])), f"{times[0]:.6f}",
                                 *(f"{v:,.2f}" for v in forces), *(f"{v:.5f}" for v in ratios),
                                 *(f"{t:.6f}" for t in times[1:]))))
        return sorted(output, key=lambda x: ({"over": 0, "ref": 1, "normal": 2}[x[0]], x[1][1], x[1][0]))
    raise ValueError("No published cuts for this window")


def trial_rows(folder, study=None):
    """Read only the trial register, completion receipts and a bounded log tail.

    [REF tools/preview50_wall/README.md]
    """
    entries = _catalogue(folder, "TrialWindows.csv")
    if not entries:
        raise ValueError("No published L5 trial register")
    _, path, digest = max(entries)
    jobs = _verified(path, digest)
    if (len(jobs) != 133 or len({j["id"] for j in jobs}) != 133
            or len({j["event"] for j in jobs}) != 8):
        raise ValueError("Incomplete L5 trial register")
    published = _trial_publications(folder, jobs)
    local = study.parent / "Study42/Trials" if study else None
    for j in jobs:
        duration = float(j["duration_s"])
        name = j["id"]
        if (not re.fullmatch(r"L5R40_M[0-6]_[A-Za-z-]+_(XY|YX)_ULS_[12]", name)
                or name != f"L5R40_{j['layout']}_{j['event'].replace(' ', '-')}_{j['axis']}_ULS_{j['part']}"):
            raise ValueError("Mismatched trial ID")
        status, tag, clock = "Planned", "normal", ""
        if local:
            target = local / "Runs" / name
            if (target / "Finished.json").is_file():
                item = batch.read(target / "Finished.json")
                ident = batch.read(target / "Identity.json")
                gate = item["gate"]
                completed = target / item["run"] / "Completed.json"
                if (completed.resolve().parent.parent != target.resolve()
                        or item["completed_sha256"] != batch.digest(completed)
                        or item["identity_sha256"] != batch.digest(target / "Identity.json")
                        or not gate["time_monotonic"] or not gate["accepted_channels_finite"]
                        or gate["full_record_completed"] or gate["accepted_states"] < 1
                        or item["signed"]["states"] != gate["accepted_states"]
                        or not math.isfinite(gate["achieved_time_s"])
                        or ident["binding"]["job_sha256"] != j["job_sha256"]
                        or item["signed"]["peak_matches"] != 375
                        or item["gate"]["status"] != "TRUNCATED_DIAGNOSTIC"
                        or abs(item["gate"]["achieved_time_s"] - duration) > 1e-8):
                    raise ValueError("Unmatched completion receipt " + name)
                status, tag, clock = "Interval done", "live", f"{duration:g}"
            elif target.exists() or any((local / sub / name / "Identity.json").is_file()
                                        for sub in ("InspectedV2", "OtherInspected")):
                sub = "InspectedV2" if j["layout"] == "M5" else "OtherInspected"
                identity = (target if target.exists() else local / sub / name) / "Identity.json"
                if identity.is_file() and batch.read(identity)["binding"]["job_sha256"] != j["job_sha256"]:
                    raise ValueError("Unmatched trial inspection " + name)
                status = "Reserved" if target.exists() else "Inspected"
                log = max((local / "Logs").glob(name + "_*.log"), default=None)
                if log:
                    with log.open("rb") as stream:
                        stream.seek(max(0, log.stat().st_size - 16384))
                        tail = stream.read().decode("utf-8", "replace")
                    times = re.findall(r"t=([0-9.]+)/[0-9.]+s", tail)
                    if times:
                        status, clock = "Last accepted", times[-1]
                    elif "[GRAVITY" in tail:
                        status = "Gravity log"
                    elif "Resources " in tail:
                        status = "Resource check"
                    if "Traceback (" in tail:
                        status, tag = "Check log", "over"
        if name in published:
            rec = published[name]
            if local and target.exists() and (
                    status != "Interval done" or item["completed_sha256"] != rec["completed_sha256"]
                    or gate["accepted_states"] != int(rec["states"])):
                raise ValueError("Local trial differs from reviewed L5 result " + name)
            status, tag, clock = "Published", "live", f"{duration:g}"
        yield tag, (j["layout"], j["event"], j["axis"], j["part"], j["start_s"], j["end_s"],
                    clock, status, "20" if j["layout"] in {"M2", "M4"} else
                    "40" if j["layout"] == "M6" else "0", j["model_sha256"][:12])


def impact_rows(records, *, study="All", layout="All", method="All", axis="All", member="All", event="All"):
    """Keep numerical screens separate from reference comparisons and missing results.

    [REF tools/preview50_wall/README.md]
    """
    selections = dict(study=study, layout=layout, method=method, axis=axis, member=member, event=event)
    colors = {"OVER": "over", "WITHIN": "live", "PENDING": "missing", "MISSING": "missing",
              "NA": "normal", "REVIEW": "ref", "REFERENCE": "normal"}
    for r in records:
        status = r["status"]
        ratio = float(r["ratio"]) if r["ratio"] else None
        if status not in colors or (ratio is None) != (status in {"PENDING", "MISSING", "NA"}):
            raise ValueError("Missing or incompatible ratio and status")
        if ratio is not None and (not math.isfinite(ratio) or ratio < 0
                                  or (ratio > 1) != (status in {"OVER", "REVIEW"})):
            raise ValueError("Check the unrounded ratio and its basis")
        if any(v != "All" and r.get(k) != v for k, v in selections.items()):
            continue
        yield colors[status], (
            r["study"], r["layout"], r["method"], r.get("event") or "—", r["axis"] or "—",
            r.get("part") or "—", r["member"], r["check"],
            status, "—" if ratio is None else f"{ratio:.6f}", r["location"], r["basis"])


def impact_data(folder):
    """Read the newest catalogued, hash-verified member table. [REF tools/preview50_wall/README.md]"""
    entries = _catalogue(folder, "Impact.csv")
    if not entries:
        raise ValueError("No published impact table here")
    number, path, digest = max(entries)
    return number, _verified(path, digest)


SIZING_FIELDS = ("model", "case", "member", "check", "assigned", "trial",
                 "baseline", "proposed", "status", "basis")
SIZING_TAGS = {"OVER": "over", "REFERENCE": "ref", "WITHIN": "normal",
               "MISSING": "missing", "PENDING": "missing"}


def sizing_trials(folder):
    """Load a single indexed sizing review without changing any solver assignments. [REF docs/source/components/ui/plate_comparison.py.md]"""
    entries = _catalogue(folder, "SizingTrials.csv")
    if not entries:
        raise ValueError("No published sizing trials")
    number, path, digest = max(entries)
    if path != folder.parent / f"REVIEW_{number}/SizingTrials.csv":
        raise ValueError("Unexpected sizing trial folder")
    records = _verified(path, digest)
    seen = set()
    for r in records:
        if (set(r) != set(SIZING_FIELDS) or None in r.values()
                or any(not r[k].strip() for k in ("model", "case", "member", "check", "basis"))
                or r["status"] not in SIZING_TAGS):
            raise ValueError("Incomplete sizing trial or unknown status")
        key = tuple(r[k] for k in SIZING_FIELDS)
        if key in seen:
            raise ValueError("Duplicate sizing trial")
        seen.add(key)
        values = [float(r[k]) for k in ("baseline", "proposed") if r[k]]
        if (any(not math.isfinite(v) or v < 0 for v in values)
                or (r["status"] == "WITHIN" and (not values or values[-1] > 1))
                or (r["status"] == "OVER" and not any(v > 1 for v in values))):
            raise ValueError("Check sizing ratios and status")
    return number, sorted(records, key=lambda r: (r["member"], r["model"], r["case"], r["check"]))


def sizing_rows(records, *, model="All", case="All", member="All", status="All"):
    """Retain the published status and show each over-limit ratio, including the baseline. [REF docs/source/components/ui/plate_comparison.py.md]"""
    filters = dict(model=model, case=case, member=member, status=status)
    for r in records:
        if any(v != "All" and r[k] != v for k, v in filters.items()):
            continue
        values = []
        for k in SIZING_FIELDS:
            value = r[k]
            if k in ("baseline", "proposed") and value:
                number = float(value)
                label = f"{number:.6f}"
                if float(label) == 0 or (float(label) > 1) != (number > 1):
                    label = value
                value = ("↑ " if number > 1 else "") + label
            values.append(value or "—")
        yield SIZING_TAGS[r["status"]], tuple(values)


def _review_report(folder, number, extension):
    if extension not in ("xlsx", "docx"):
        raise ValueError("Unknown review format")
    name = f"Depth650_Review_{number}.{extension}"
    path = folder.parent / f"REVIEW_{number}" / name
    refs = [sig for n, p, sig in _catalogue(folder, name) if n == number and p == path]
    if len(refs) != 1 or refs[0] != batch.digest(path):
        raise ValueError("Check report digest")
    return path


def axial_pair(folder):
    """Load the two P36 sensitivity runs without adding a new reference window. [REF docs/source/components/ui/plate_comparison.py.md]"""
    files = ("AxialRunsYX.csv", "MemberYX.csv")
    sources = {}
    for filename in files:
        items = _catalogue(folder, filename)
        if not items:
            raise ValueError("M6 comparison unavailable")
        number, path, digest = max(items)
        if path != folder.parent / f"REVIEW_{number}" / filename:
            raise ValueError("Unexpected comparison folder")
        sources[filename] = number, _verified(path, digest)
    n, runs = sources[files[0]]
    m, data = sources[files[1]]
    if (n != m or len(runs) != 2 or len({r["run"] for r in runs}) != 2
            or len({r["model_sha256"] for r in runs}) != 1
            or len({r["design_sha256"] for r in runs}) != 1
            or {float(r["beam_EA"]) for r in runs} != {1e-5, 1.0}):
        raise ValueError("Mismatched M6 controls")
    identity = {r["run"]: (float(r["beam_EA"]), r["model_sha256"]) for r in runs}
    sides = {1e-5: {}, 1.0: {}}
    for r in data:
        ea = float(r["EA"])
        if (ea not in sides or identity.get(r["run"]) != (ea, r["model_sha256"])
                or (r["layout"], r["earthquake"], r["direction"]) != ("M6", "Loma Prieta", "YX")
                or r["key"] in sides[ea]):
            raise ValueError("Wrong or duplicate M6 result")
        if r["status"] == "NO DATA":
            if r["ratio"] or r["role"] != "Coverage":
                raise ValueError("Unexpected M6 coverage")
        else:
            value = float(r["ratio"])
            if not math.isfinite(value) or value < 0 or r["role"] not in ("Screen", "Comparison"):
                raise ValueError("Invalid M6 ratio")
            expected = "WITHIN" if value <= 1 else "OVER" if r["role"] == "Screen" else "REVIEW"
            if r["status"] != expected:
                raise ValueError("Inconsistent M6 status")
        sides[ea][r["key"]] = r
    left, right = sides.values()
    if len(left) != 32 or left.keys() != right.keys():
        raise ValueError("Incomplete M6 comparison")
    rank = {"OVER": 0, "NO DATA": 1, "REVIEW": 2, "WITHIN": 3}
    return n, sorted(((left[k], right[k]) for k in left),
                     key=lambda pair: (rank[pair[1]["status"]], pair[1]["member"], pair[1]["key"]))


def table(parent, schema, height, grow=False):
    """A table with fixed column widths. [REF docs/source/components/ui/plate_comparison.py.md]"""
    frame = ttk.Frame(parent)
    frame.pack(fill="both" if grow else "x", expand=grow)
    tree = ttk.Treeview(frame, columns=[str(i) for i in range(len(schema))],
                        show="headings", height=height, selectmode="browse")
    for i, (label, size) in enumerate(schema):
        anchor = "w" if i in (0, len(schema) - 1) else "center"
        tree.heading(str(i), text=label, anchor=anchor)
        tree.column(str(i), width=size, minwidth=size, stretch=True, anchor=anchor)
    for tag, colour in (("over", "#f9dbd6"), ("ref", "#fff0ca"), ("missing", "#ede6f9"),
                        ("normal", "#f1f7f9"), ("live", "#d7f0ea")):
        tree.tag_configure(tag, background=colour, foreground=NAVY)
    x = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    x.pack(side="bottom", fill="x")
    y = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    y.pack(side="right", fill="y")
    tree.configure(xscrollcommand=x.set, yscrollcommand=y.set)
    tree.pack(fill="both", expand=True)
    return tree


class PlateTab:
    """Tab 16 of the Depth650 Studio form. [REF docs/source/components/ui/plate_comparison.py.md]"""
    def __init__(self, book, root, *, standalone=False):
        self.book, self.study = book, batch.locate()
        page = self.page = ttk.Frame(book, padding=6)
        book.add(page, text="16   Plate comparison")
        self.folder = next((f / batch.REPORT for f in [batch.CODE, Path(root), Path(root).parent]
                            if (f / batch.REPORT / "CaseStoreys.csv").is_file()), batch.CODE / batch.REPORT)
        top = ttk.Frame(page)
        top.pack(fill="x")
        ttk.Label(top, text="M5   /   600 mm wall", foreground=TEAL,
                  font=("Segoe UI", 11, "bold")).pack(side="left", padx=(2, 12))
        self.run = ttk.Button(top, text="Run isolated ESM + MRSM", command=self.start)
        self.run.pack(side="left")
        self.pause = ttk.Button(top, text="Pause after model", command=self.hold)
        self.pause.pack(side="left", padx=5)
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="left")
        ttk.Button(top, text="L5 trials", command=self.trials).pack(side="left", padx=4)
        ttk.Button(top, text="Member impact", command=self.impact).pack(side="left", padx=4)
        ttk.Button(top, text="Sizing trials", command=self.sizing).pack(side="left", padx=4)
        ttk.Button(top, text="Coupling beams", command=self.beams).pack(side="left", padx=4)
        for label, ext in [("Word", "docx"), ("Excel", "xlsx"), ("Results", "")]:
            ttk.Button(top, text=label, width=8, command=lambda t=ext: self.open(t)).pack(side="right")
        info = ttk.Frame(page)
        info.pack(fill="x", pady=3)
        if standalone and self.study:
            from components.ui import trial_runs
            from components.ui.studio_hibernate import add_hibernate_button
            add_hibernate_button(info).pack(side="right")
            ttk.Button(info, text="Live trials", command=lambda: trial_runs.monitor(page, self.study.parent)).pack(side="right", padx=5)
        self.message = ttk.Label(info, text="", foreground=TEAL, width=1)
        self.message.pack(side="left", fill="x", expand=True)
        self.summary = table(page, [("Plate mm", 124), ("Steel m³", 76), ("Added kN", 86),
                                    ("T1 s", 72), ("Mass X %", 83), ("Mass Y %", 83),
                                    ("Gravity", 83), ("TBI peak", 104), ("ULS progress", 128)], 3)
        self.detail = ttk.Label(page, width=1, foreground=MUTED)
        self.detail.pack(fill="x", pady=3)
        self.summary.bind("<<TreeviewSelect>>", self.show_results)
        self.filters = []
        line = ttk.Frame(page)
        line.pack(fill="x", pady=(4, 5))
        ttk.Label(line, text="P36 histories", foreground=TEAL, font=("Segoe UI", 10, "bold")).pack(side="left")
        for title, values, width in (("Case", [f"M{i}" for i in range(7)], 6),
                                     ("Motion", ["Gorkha", "Chi-Chi", "Loma Prieta", "Kocaeli"], 13),
                                     ("Axis", ["XY", "YX"], 6)):
            ttk.Label(line, text=title).pack(side="left", padx=(9, 3))
            box = ttk.Combobox(line, values=["All"] + values, state="readonly", width=width)
            box.current(0)
            box.bind("<<ComboboxSelected>>", self.filter)
            box.pack(side="left")
            self.filters.append(box)
        self.flagged = tk.BooleanVar(page)
        ttk.Checkbutton(line, text="Flags or gaps", variable=self.flagged, command=self.filter).pack(side="left", padx=7)
        self.count = ttk.Label(line, foreground=TEAL)
        self.count.pack(side="left")
        self.foot = ttk.Label(page, text="Red = shear screen over 1    •    Gold = combined reference above 1"
                              "    •    Coverage = windows with N, M and V. Revised ratios hold P36 forces fixed.",
                              foreground=MUTED, width=1)
        self.foot.pack(side="bottom", fill="x", pady=(4, 0))
        self.grid = table(page, [("Floor", 52), ("L5 mm", 57), ("P36 pier", 75), ("P36 steel", 80),
                                 ("P36 N-M-V", 90), ("L5 N-M-V", 85), ("U55 N-M-V", 96),
                                 ("L5 pier", 73), ("Coverage", 78), ("P36 combined reference location", 267)], 6, True)
        self.records, self.jobs = [], {}
        self.timer = None
        book.bind("<<NotebookTabChanged>>", self.visible, add="+")
        page.bind("<Destroy>", self.close, add="+")
        if standalone:
            book.select(page)
            self.refresh()

    def close(self, event):
        if event.widget is self.page and self.timer:
            self.page.after_cancel(self.timer)
            self.timer = None

    def visible(self, _):
        if self.book.select() == str(self.page) and not self.timer:
            self.refresh()

    def filter(self, *_):
        data = list(floors(self.records, *(b.get() for b in self.filters), self.flagged.get()))
        self.grid.delete(*self.grid.get_children())
        for tag, values in data:
            self.grid.insert("", "end", values=values, tags=(tag,))
        self.count.configure(text=f"{len(data)} floors  ·  fixed forces only")

    def refresh(self):
        try:
            self.records = plate_windows(self.folder)
            self.info = rows(self.folder, "M5.csv")
            self.filter()
            self.tick()
        except (OSError, ValueError, KeyError) as exc:
            self.run.configure(state="disabled")
            self.message.configure(text=str(exc))

    def tick(self):
        if self.timer:
            self.page.after_cancel(self.timer)
            self.timer = None
        if self.book.select() != str(self.page):
            return
        self.run.configure(state="disabled")
        self.pause.configure(state="disabled")
        try:
            pending = False
            for r in self.info:
                k = r["study"]
                head, stage, self.jobs[k] = batch.snapshot(self.study, k)
                pending |= stage == "Waiting"
                values = [NAMES[k], *[f"{float(r[f]):,.{d}f}" for f, d in
                          (("volume_m3", 2), ("added_kN", 1), ("T1_s", 4), ("X_pct", 2), ("Y_pct", 2))],
                          "6 / 6", head, stage]
                if not self.summary.exists(k):
                    self.summary.insert("", "end", iid=k)
                self.summary.item(k, values=values, tags=("normal" if stage in ("Waiting", "Offline") else "live",))
            if not self.summary.selection():
                self.summary.selection_set("L5R40")
            self.show_results()
            text = "Archive view  ·  Run on the analysis PC for current progress"
            if self.study:
                local = self.study / "Studio"
                running = (local / "Batch.lock").exists()
                if pending and not running:
                    self.run.configure(state="normal")
                if running:
                    self.pause.configure(state="normal")
                text = "Ready for isolated elastic checks"
                if (local / "Status.json").is_file():
                    text = batch.read(local / "Status.json")["message"]
                if (local / "Pause").exists():
                    text = "Pause requested after the current model"
                text += "    ·    1 worker    ·    P36 dispatch separate    ·    L5 trials separate"
            self.message.configure(text=text)
        except (OSError, KeyError, ValueError, TypeError) as exc:
            self.message.configure(text=f"Check study files  ·  {exc}")
        self.timer = self.page.after(10000, self.tick)

    def trials(self):
        """Read-only L5 progress. [REF tools/preview50_wall/README.md]"""
        win = tk.Toplevel(self.page)
        win.title("OpenSees Studio   •   55 mm on 1–5   •   NLTHA trials")
        win.geometry("1040x590")
        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")
        status = ttk.Label(win, foreground=TEAL, padding=8)
        status.pack(fill="x")
        grid = table(win, [("Case", 60), ("Earthquake", 140), ("Axis", 52), ("Part", 52),
                           ("Start s", 76), ("End s", 76), ("Elapsed s", 93), ("Last report", 145),
                           ("FVD", 60), ("Model hash", 150)], 14, True)
        filters = {}

        def update(*_):
            grid.delete(*grid.get_children())
            try:
                rows = list(trial_rows(self.folder, self.study))
                for i, box in filters.items():
                    box["values"] = ["All"] + sorted({r[i] for _, r in rows})
                chosen = [(tag, r) for tag, r in rows if all(
                    box.get() in ("All", r[i]) for i, box in filters.items())]
                for tag, values in chosen:
                    grid.insert("", "end", values=values, tags=(tag,))
                done = sum(tag == "live" for tag, _ in chosen)
                status.configure(text=f"{done} of {len(chosen)} diagnostic windows complete    ·    "
                                 "Elapsed time starts at the window start. See Member impact for reviewed checks.")
            except (ValueError, OSError, KeyError, TypeError, csv.Error) as exc:
                status.configure(text=f"Check trial data    ·    {exc}")

        for i, title, width in ((0, "Case", 6), (1, "Earthquake", 17), (2, "Axis", 6)):
            ttk.Label(bar, text=title).pack(side="left", padx=6)
            box = filters[i] = ttk.Combobox(bar, width=width, values=["All"], state="readonly")
            box.set("All")
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", update)
        ttk.Button(bar, text="Refresh", command=update).pack(side="left", padx=8)
        def open_report(ext):
            try:
                latest = max(_catalogue(self.folder, "L5Published.csv"))[0]
                os.startfile(str(_review_report(self.folder, latest, ext)))
            except (ValueError, OSError, KeyError) as exc:
                status.configure(text=f"No verified L5 report available   ·   {exc}")

        for name, suffix in (("Word", "docx"), ("Excel", "xlsx")):
            ttk.Button(bar, text=name, command=lambda e=suffix: open_report(e)).pack(side="right")
        ttk.Button(bar, text="Member impact", command=self.impact).pack(side="right", padx=5)

        def open_cuts(*_):
            chosen = grid.selection()
            if not chosen:
                status.configure(text="Select a published L5 trial to view its wall cuts.")
                return
            layout, event, axis, part = grid.item(chosen[0], "values")[:4]
            name = f"L5R40_{layout}_{event.replace(' ', '-')}_{axis}_ULS_{part}"
            try:
                data = signed_cuts(self.folder, name)
            except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
                status.configure(text=f"Wall cuts unavailable    ·    {exc}")
                return
            view = tk.Toplevel(win)
            view.title(f"Signed wall cuts    •    {layout} {event} {axis}    •    part {part}")
            view.geometry("1250x600")
            ttk.Label(view, padding=8, foreground=TEAL, text=(
                "Signed forces in kN at peak total shear for each cut. Ratios use their own peak times. "
                "Red marks a screen above one. Gold marks a reference flag.")).pack(anchor="w")
            cuts = table(view, [("Cut", 204), ("Floor", 48), ("Plate mm", 72), ("Record s", 88),
                                ("Total", 92), ("Plate", 92), ("Net RC", 92), ("Link", 80),
                                ("Pier D/C", 85), ("Plate D/C", 85), ("N–M–V ref.", 97), ("RC ref.", 80),
                                ("Plate s", 88), ("N–M–V s", 88), ("RC s", 88)], 18, True)
            for tag, values in data:
                cuts.insert("", "end", values=values, tags=(tag,))

        ttk.Button(bar, text="Wall cuts", command=open_cuts).pack(side="right")
        grid.bind("<Double-1>", open_cuts)

        def tick():
            viewport = grid.yview()
            update()
            if viewport:
                grid.yview_moveto(viewport[0])
            win.timer = win.after(30000, tick)

        def cancel(event):
            if event.widget is win and getattr(win, "timer", None):
                win.after_cancel(win.timer)

        win.bind("<Destroy>", cancel, add="+")
        tick()

    def impact(self):
        """Compare member screens in the completed models. [REF tools/preview50_wall/README.md]"""
        win = tk.Toplevel(self.page)
        win.title("OpenSees Studio   •   Member impact   •   Earthquake windows and elastic checks")
        win.geometry("1250x580")
        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")
        status = ttk.Label(win, foreground=TEAL, padding=(8, 4), wraplength=1210)
        status.pack(fill="x")
        detail = ttk.Label(win, foreground=NAVY, padding=8, wraplength=1170)
        detail.pack(side="bottom", fill="x")
        grid = table(win, [("Model", 85), ("Case", 48), ("Method", 80), ("Motion", 102), ("Dir", 42), ("Part", 45),
                           ("Member", 108), ("Check", 181), ("Result", 105), ("Ratio", 82),
                           ("Location", 135), ("Basis", 342)], 14, True)

        def describe(*_):
            values = grid.item(grid.focus(), "values") if grid.focus() else ()
            detail.configure(text="   ·   ".join(values) if values else "")

        grid.bind("<<TreeviewSelect>>", describe)
        filters = {}

        def update(*_):
            grid.delete(*grid.get_children())
            detail.configure(text="")
            try:
                n, records = impact_data(self.folder)
                for key, box in filters.items():
                    box["values"] = ["All"] + sorted({r[key] for r in records if r.get(key)})
                found = list(impact_rows(records, **{k: v.get() for k, v in filters.items()}))
                for color, values in found:
                    grid.insert("", "end", tags=(color,), values=values)
                status.configure(text=f"Review {n}   ·   {len(found)} rows   ·   "
                                 f"{sum(tag == 'over' for tag, _ in found)} over limit   ·   "
                                 f"{sum(tag == 'missing' for tag, _ in found)} missing or pending   ·   "
                                 f"{sum(tag == 'ref' for tag, _ in found)} references above 1 (gold). "
                                 "NA means the layout has no such component.")
            except (ValueError, KeyError, OSError, TypeError, csv.Error) as exc:
                status.configure(text=f"Check report data   ·   {exc}")

        for key, title, width in (("study", "Model", 10), ("layout", "Case", 5), ("method", "Method", 9),
                                  ("event", "Motion", 12), ("axis", "Dir", 5), ("member", "Member", 16)):
            ttk.Label(bar, text=title).pack(side="left", padx=(7, 3))
            box = filters[key] = ttk.Combobox(bar, width=width, values=["All"], state="readonly")
            box.set("All")
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", update)
        ttk.Button(bar, text="Refresh", command=update).pack(side="left", padx=8)
        ttk.Button(bar, text="M6 axial stiffness", command=self.axial).pack(side="right")
        update()

    def sizing(self):
        """Read-only member sizing comparisons for the tab and standalone Studio."""
        win = tk.Toplevel(self.page)
        win.title("OpenSees Studio   •   Sizing trials")
        win.geometry(f"{min(1390, win.winfo_screenwidth() - 60)}x595")
        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")
        status = ttk.Label(win, foreground=TEAL, padding=(8, 3))
        status.pack(fill="x")
        ttk.Label(win, foreground=MUTED, padding=(8, 4), text=(
            "Matched A/B use new elastic forces. See Basis for saved forces and sensitivities. ↑ marks a ratio above 1. "
            "Assignments unchanged. No member approval.")).pack(fill="x")
        detail = ttk.Label(win, foreground=NAVY, padding=8, wraplength=1000)
        detail.pack(side="bottom", fill="x")
        grid = table(win, [("Model", 100), ("Case", 130), ("Member", 118), ("Check", 177),
                           ("Assigned", 147), ("Trial", 147), ("Baseline ratio", 106), ("Trial ratio", 106),
                           ("Status", 95), ("Basis", 280)], 15, True)
        try:
            number, records = sizing_trials(self.folder)
        except (ValueError, KeyError, OSError, TypeError, csv.Error) as exc:
            status.configure(text=f"Check sizing data   ·   {exc}")
            return
        filters = {}

        def describe(*_):
            if grid.selection():
                r = grid.item(grid.selection()[0], "values")
                detail.configure(text=f"{r[2]}   ·   {r[3]}   ·   Assigned {r[4]}   ·   Trial {r[5]}\n{r[9]}")

        def update(*_):
            grid.delete(*grid.get_children())
            found = list(sizing_rows(records, **{k: v.get() for k, v in filters.items()}))
            for tag, values in found:
                grid.insert("", "end", tags=(tag,), values=values)
            status.configure(text=f"Review {number}   ·   {len(found)} rows   ·   "
                             f"{sum(t == 'over' for t, _ in found)} over limit   ·   "
                             f"{sum(t == 'ref' for t, _ in found)} references   ·   "
                             f"{sum(t == 'missing' for t, _ in found)} missing or pending")
            detail.configure(text="Select a row to read its full sizing basis." if found else "No matching trials.")

        def show(ext):
            try:
                os.startfile(str(_review_report(self.folder, number, ext)))
            except (ValueError, KeyError, OSError, csv.Error) as exc:
                detail.configure(text=f"Check sizing report   ·   {exc}")

        for key, label, width in (("member", "Member", 17), ("model", "Model", 14),
                                  ("case", "Case", 19), ("status", "Status", 12)):
            ttk.Label(bar, text=label).pack(side="left", padx=(7, 3))
            options = ["All"] + sorted({r[key] for r in records})
            box = filters[key] = ttk.Combobox(bar, values=options, state="readonly", width=width)
            box.current(0)
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", update)
        for label, ext in (("Word", "docx"), ("Excel", "xlsx")):
            ttk.Button(bar, text=label, command=lambda e=ext: show(e)).pack(side="right")
        grid.bind("<<TreeviewSelect>>", describe)
        update()

    def axial(self):
        """Show the paired M6 trial independently of Kocaeli and L5 results."""
        win = tk.Toplevel(self.page)
        win.title("OpenSees Studio   •   M6   •   P36   •   Loma Prieta YX")
        win.geometry("1100x620")
        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")
        status = ttk.Label(bar, foreground=TEAL, wraplength=800)
        status.pack(side="left")
        detail = ttk.Label(win, padding=8, foreground=NAVY, wraplength=990,
                           text="Select a row for the basis and governing locations. Both runs are short P36 diagnostics.")
        detail.pack(side="bottom", fill="x")
        grid = table(win, [("Member", 110), ("Check", 200), ("Basis", 90),
                           ("EA × 0.00001", 110), ("State", 85), ("EA × 1", 100),
                           ("State", 85), ("EA × 1 location", 175)], 19, True)
        try:
            number, pairs = axial_pair(self.folder)
            flags = sum(b["status"] == "OVER" for _, b in pairs)
            status.configure(text=f"Review {number}   ·   4.355–11.855 s   ·   {flags} full EA screens over limit   ·   "
                             "Gold marks comparison flags. Purple marks missing checks.")
        except (KeyError, TypeError, OSError, csv.Error, ValueError) as exc:
            status.configure(text=f"Check M6 evidence   ·   {exc}")
            return

        def show(extension):
            try:
                os.startfile(str(_review_report(self.folder, number, extension)))
            except (KeyError, OSError, csv.Error, ValueError) as exc:
                detail.configure(text=f"Check report   ·   {exc}")

        for label, ext in (("Word", "docx"), ("Excel", "xlsx")):
            ttk.Button(bar, text=label, command=lambda e=ext: show(e)).pack(side="right")

        def location(r):
            return f"S{r['storey']} / {r['object']}" if r["storey"] else r["object"]

        def ratio(r):
            return f"{float(r['ratio']):.6f}" if r["ratio"] else "—"

        for i, (a, b) in enumerate(pairs):
            color = {"OVER": "over", "REVIEW": "ref", "NO DATA": "missing"}.get(b["status"], "normal")
            grid.insert("", "end", iid=str(i), tags=(color,), values=(
                b["member"], b["check"], b["role"], ratio(a), a["status"], ratio(b), b["status"], location(b)))

        def describe(*_):
            if grid.selection():
                a, b = pairs[int(grid.selection()[0])]
                detail.configure(text=f"Reduced EA   {location(a)}     ·     Full EA   {location(b)}\n"
                                      f"{b['basis']}   {b['remark']}")

        grid.bind("<<TreeviewSelect>>", describe)

    def beams(self):
        """Compare completed CQC inputs. Refresh explicitly to avoid polling hidden windows."""
        win = tk.Toplevel(self.page)
        win.title("M5   •   Coupling beams   •   ULS CQC inputs")
        win.geometry("995x590")
        bar = ttk.Frame(win, padding=8)
        bar.pack(fill="x")
        status = ttk.Label(bar, foreground=TEAL)
        status.pack(side="left")
        ttk.Label(win, text="600 × 1,500 mm   ·   2 m clear   ·   Shear in kN   ·   Unscaled, gravity removed"
                  "   ·   No P–Δ or accidental eccentricity   ·   No capacity decision",
                  foreground=MUTED, padding=8).pack(side="bottom", fill="x")
        grid = table(win, [("Plate mm", 130), ("Storey", 70), ("Bay", 68), ("Beam", 70),
                           ("X kN", 105), ("Y kN", 105), ("Axis", 65), ("Peak kN", 105)], 16, True)

        def update():
            grid.delete(*grid.get_children())
            try:
                checks = [(k, batch.coupling_rows(self.study, k)) for k in batch.MODELS]
                n = 0
                for k, records in checks:
                    if not records:
                        continue
                    n += 1
                    for i, r in enumerate(records):
                        grid.insert("", "end", tags=("live" if i == 0 else "normal",), values=(
                            NAMES[k], r["story"].removeprefix("Story"), r["bay"], r["object"],
                            f"{r['v_X_kN']:,.2f}", f"{r['v_Y_kN']:,.2f}", r["governing_axis"],
                            f"{r['vu_kN']:,.2f}"))
                status.configure(text=f"{n} of 3 inputs available   ·   {100*n} beams   ·   Highest shear first within each model")
            except (OSError, KeyError, TypeError, ValueError) as exc:
                status.configure(text=f"Review coupling inputs   ·   {exc}")

        ttk.Button(bar, text="Refresh", command=update).pack(side="right")
        update()

    def show_results(self, *_):
        for key in self.summary.selection():
            jobs = self.jobs.get(key, {})
            result = [s.replace("[RESULT] ", "") for k in ("DRIFT_ULS", "MRSM_ULS")
                      for s in jobs.get(k, {}).get("results", [])]
            self.detail.configure(text="   ·   ".join(result[-2:]) if result else
                                  "96 modes  ·  32 supports  ·  TBI is a coupling-beam input. Select a model for solved drift results.")

    def start(self):
        try:
            batch.start(self.study)
            self.message.configure(text="Starting isolated validation…")
            self.run.configure(state="disabled")
        except (ValueError, OSError) as exc:
            self.message.configure(text=str(exc))

    def hold(self):
        if self.study and (self.study / "Studio/Batch.lock").exists():
            (self.study / "Studio/Pause").touch()
            self.tick()

    def open(self, extension):
        try:
            entries = _catalogue(self.folder, "Impact.csv")
            number = max(entries)[0] if entries else 40
            folder = self.folder.parent / f"REVIEW_{number}"
            file = folder / f"Depth650_Review_{number}.{extension}" if extension else folder
            os.startfile(str(file))
        except (OSError, ValueError, KeyError) as exc:
            self.message.configure(text=str(exc))


def main():
    """Open the comparison in its own window. [REF docs/source/components/ui/plate_comparison.py.md]"""
    win = tk.Tk()
    win.title("OpenSees Studio   |   Depth650    •    Plate comparison    •    M5")
    w, h = min(1360, win.winfo_screenwidth() - 60), min(846, win.winfo_screenheight() - 105)
    win.geometry(f"{w}x{h}")
    win.minsize(min(w, 850), min(h, 520))
    book = ttk.Notebook(win)
    book.pack(fill="both", expand=True, padx=6, pady=6)
    panel = PlateTab(book, batch.CODE, standalone=True)
    if sys.argv[1:] == ["--trials"]:
        win.after_idle(panel.trials)
    if sys.argv[1:] == ["--run"] and str(panel.run.cget("state")) == "normal":
        panel.start()
    win.mainloop()


if __name__ == "__main__":
    main()
