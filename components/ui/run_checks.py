"""Every member check of all finished runs in one table, with filters for each column and the clause of each check.

The tabs "Interaction and joints" and "Dampers" of the run form are this table with another start group. It reads ``Checks.csv``, which the publisher
renews after every finished run, and starts nothing. A D/C ratio of 1.00 is the limit.
[REF docs/source/components/ui/run_checks.py.md] [REF docs/validation/20261231_FINAL_RUNS/README.md]
"""
from __future__ import annotations

import csv
import hashlib
import io
import json

from components.ui import size_results, table_filters
from components.validation import check_sources

COLUMNS = {"Layout": 54, "Earthquake": 92, "Direction": 66, "Part": 40, "Bars": 72, "Member": 108, "Check": 270, "D/C": 82, "Result": 100, "Decided by": 304, "Storey": 52, "Element": 130, "Code or source": 480}
REVIEW = "Saved review"
STRENGTH = "Strength paths"
# Trial 3 material and check definitions. [REF docs/validation/20261231_FINAL_RUNS/README.md]
PATHS = {
    "column_core": ("Column core proxy", "Corner bar", "Corner-bar compression / confined limit. See Native strains for recorded concrete. Concrete04 core 56.4–62.6 MPa. Strain limit depends on the cage. Cover stays at 36 MPa."),
    "both_axes_use": ("Column N, My, Mz", "Confined core", "Concurrent sampled axial load and biaxial bending at both ends. Confined core, plain cover and installed bars."),
    "axial_use": ("Column compression", "Gross axial limit", "Sampled N / (0.80 P0). P0 = 0.85 × 36 × (Ag − As) + 550 × As in N with areas in mm²."),
    "beam_core": ("Beam core proxy", "Corner bar", "Corner-bar compression / confined limit. See Native strains for recorded concrete. Confined beam core with the installed hoops. Earlier, Line bars and Paired schedules differ. Cover stays at 36 MPa."),
    "wall_core": ("Wall concrete index", "End and web", "Web governs the combined ratio. See Native strains for separate limits. " "Confined ends 51.4–62.1 MPa. Wall web and cover use 36 MPa."),
    "wall_shear_pier": ("Pier shear", "Separate paths", "Factored pier shear against plate or concrete capacity separately. The two strengths are never added."),
    "wall_shear_storey": ("Storey shear", "Separate paths", "Concurrent shear along one axis. Check the wall-to-plate load path separately."),
    "wall_concrete_share": ("Residual wall shear", "RC and jambs", "Shear remaining after plate action at the same step. The net RC comparison excludes jamb links."),
    "plate_strain": ("Plate strain", "Deformation", "Vertical strain against the adopted wall strain limits. Check plate anchorage and interface forces separately."),
    "plate_shear": ("Plate shear", "Strength", "Shear carried by the plate. Combined N-M-V at first yield is a separate reference."),
    "brace_shortening": ("Brace shortening", "Deformation", "Post-buckling shortening. Check gussets, lateral restraint and receiver forces separately."),
    "brace_extension": ("Brace extension", "Deformation", "Extension beyond yield. Connection and cyclic fracture checks are separate."),
    "coupling_turn": ("Coupling rotation", "Deformation", "Hinge rotation. Diagonal development, shear and force transfer into the wall need separate verification."),
}
STRENGTH_NOTE = ("Trial 3 uses M45 throughout. The model takes 45 MPa cube strength as 36 MPa unconfined cylinder strength. "
                 "Only confined regions use higher peaks. Each row gives an independent project maximum.")
EVIDENCE = size_results.FOLDER.parents[1] / "Evidence"
REVIEW_COLS = {"Finding": 134, "Matched check": 262, "Matched D/C": 100, "Net RC": 76, "Transfer": 81, "Peak s": 85}
FILTERS = "Layout", "Earthquake", "Direction", "Bars", "Member", "Check", "Storey", "Result", "Finding"
GROUPS = {
    "Interaction and joints": ("both_axes_use", "axial_use", "joint_shear", "wall_core", "wall_shear_pier", "plate_use", "plate_strain"),
    "Dampers": ("damper_force", "damper_stroke"),
    "Published references": (),
    STRENGTH: tuple(PATHS),
    REVIEW: (),
    "All members": (),
}
WORDS = {"Interaction and joints": "Axial force with bending, joints, and the walls with their steel plates", "Dampers": "Force and stroke with their margins", "All members": "Every check"}
WORDS["Published references"] = "References from individual run pages"


def _bars(run, row):
    if not run or any(str(run.get(k)) != str(row[k]) for k in ("layout", "event", "direction", "part")):
        return "—"
    bars = (run.get("bars") or "").strip()
    return size_results.bar_name(bars) if bars in size_results.SETS else "—"


def rows(data):
    """One row per check and run, the highest ratio first. [REF docs/source/components/ui/run_checks.py.md]"""
    out = []
    runs = size_results._unique_responses(data)
    for r in data["Checks"]:
        use = size_results._ratio(r)
        out.append({"key": r["check"], "run": r["run"], "use": -1 if use is None else use, "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Part": r["part"],
                    "Bars": _bars(runs.get(r["run"]), r), "Member": r["member"], "Check": size_results.PLAIN.get(r["check"], r["compared"]),
                    "D/C": "—" if use is None else f"{use:.5f}" if abs(use - 1) < 0.005 else f"{use:.2f}",
                    "Result": "Open" if use is None else "FAIL" if use > 1 else "PASS", "Decided by": "this check", "Storey": r["storey"], "Element": r["place"],
                    "Basis": PATHS.get(r["check"], ("", "", ""))[1],
                    "Code or source": check_sources.short(r["check"]) if r["check"] in check_sources.SOURCES else ""})
    return sorted(out, key=lambda r: -r["use"])


def _pages(source):
    if source.name == "Sizes":
        return source.parent / "Runs"
    local = source.parent / "Site" / "docs/validation/20261231_FINAL_RUNS/QuickResults/Runs"
    return local if local.is_dir() else size_results.FOLDER.parent / "Runs"


def reference_text(use):
    """Keep near-unity excesses visible. [REF docs/source/components/ui/run_checks.py.md]"""
    if use is None or use < 0:
        return "—"
    if use != 1 and round(use, 5) == 1:
        return str(use)
    return f"{use:.5f}"


def _verified(name, folder=None):
    """The reviewed tables are a snapshot. Never mix data and manifests from different publications."""
    folder = folder or EVIDENCE
    try:
        manifest = json.loads((folder / "Manifest.json").read_bytes())
        raw = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        if manifest["version"] == 1 and hashlib.sha256(raw).hexdigest() == manifest["files"][name]:
            return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    except (OSError, KeyError, ValueError, TypeError, csv.Error):
        pass
    return []


def column_evidence(data, *, recorded=None):
    """Match the fine axial histories to a unique published sample, installation and interval. [REF docs/source/components/ui/run_checks.py.md]"""
    runs = size_results._unique_responses(data)
    samples, saved = {}, {}
    for group, items in ((samples, (r for r in data["Checks"] if r["check"] == "axial_use")),
                         (saved, _verified("Columns.csv") if recorded is None else recorded)):
        for row in items:
            key = row.get("run")
            group[key] = row if key not in group else None
    for key, r in saved.items():
        run, c = runs.get(key), samples.get(key)
        if not r or not run or not c:
            continue
        try:
            if (any(str(r[k]) != str(run[k]) or str(c[k]) != str(run[k]) for k in ("layout", "event", "direction", "part"))
                    or r["bars"] != run["bars"] or r["sample_column"] != str(c["place"])
                    or r["sample_storey"] != str(c["storey"]) or float(r["published_axial_use"]) != size_results._ratio(c)
                    or r["n_columns"] != "450" or r["core"] != "Concrete04" or r["cover"] != "Concrete01"):
                continue
            if all(0 <= float(r[p + "_local_s"]) <= float(run["length_s"]) + 1e-6 and
                   abs(float(r[p + "_record_s"]) - float(run["start_s"]) - float(r[p + "_local_s"])) < 2e-6
                   for p in ("sample", "fine", "reference")):
                yield r
        except (KeyError, ValueError, TypeError):
            continue


def _attach(refs, saved):
    """Join only the original comparison on the same installed bars, evidence page and release archive."""
    records = {}
    for row in saved:
        key = row.get("run"), row.get("key")
        records[key] = row if key not in records else None
    for r in refs:
        if r["use"] <= 1:
            continue
        for field in ("review", *REVIEW_COLS):
            r.pop(field, None)
        r["Finding"] = "No match"
        entry = records.get((r["run"], r["key"]))
        if not entry or not r.get("archive") or r["Bars"] == "—" or any(
                entry.get(k) != str(r[k]) for k in ("archive", "model", "page", "Element", "Storey", "Bars", "use")):
            continue
        ratio, rc, peak = (size_results.number(entry.get(k)) for k in ("ratio", "rc_ratio", "time_s"))
        wall = r["key"].startswith("wall_shear")
        if (ratio is None or ratio < 0 or peak is None or not 0 <= peak <= r["length"] + 1e-7
                or (wall and (rc is None or rc < 0))
                or any(not entry.get(k) for k in ("check", "evidence", "action", "source"))):
            continue
        transfer = size_results.number(entry.get("transfer_ratio"))
        interaction = size_results.number(entry.get("interaction"))
        if r["key"] == "coupling_shear" and (transfer is None or transfer < 0):
            continue
        if r["key"] == "plate_use" and (interaction is None or interaction + 1e-6 < r["use"]):
            continue
        finding = "Within screen"
        if ratio > 1:
            finding = "Check >1"
        elif wall and rc > 1:
            finding = "RC >1"
        elif r["key"] == "plate_use" and interaction > 1:
            finding = "N-M-V >1"
        elif r["key"] == "coupling_shear" and transfer > 1:
            finding = "Transfer >1"
        r.update({"review": entry, "Finding": finding, "Matched check": entry["check"], "Matched D/C": reference_text(ratio),
                  "Net RC": reference_text(rc), "Transfer": reference_text(transfer), "Peak s": f"{peak:.5f}"})
    return refs


def _members(above, file, member, count):
    """Keep only complete interval sets with a matching page and archived response."""
    linked = {r["run"]: r for r in above if "review" in r}
    matched = {}
    for row in _verified(file):
        if row.get("run") in linked:
            matched.setdefault(row["run"], []).append(row)
    return [dict(row, layout=linked[name]["Layout"], event=linked[name]["Earthquake"],
                 direction=linked[name]["Direction"], part=linked[name]["Part"], bars_used=linked[name]["Bars"])
            for name, group in sorted(matched.items())
            if len(group) == count and len({r[member] for r in group}) == count
            for row in group]


def decided(key, index):
    """(D/C, check) of the highest deciding check that belongs to a comparison in the same run. None when one is missing. [REF docs/source/components/ui/run_checks.py.md]"""
    keys = check_sources.DECIDED_BY.get(key, ())
    found = [(index.get(k), k) for k in keys]
    return max(found) if found and all(use is not None for use, _ in found) else None


def decided_text(found):
    """PASS or FAIL, the ratio and the name of the deciding check. [REF docs/source/components/ui/run_checks.py.md]"""
    return f"{'FAIL' if found[0] > 1 else 'PASS'} {found[0]:.2f} · {size_results.PLAIN[found[1]]}" if found else "Not checked"


def _references(data, folder, *, matched_pages=None):
    """Join individual published side values by run, motion, interval and part. Never add them to governing checks."""
    runs = size_results._unique_responses(data)
    indexes, ambiguous = {}, set()
    for r in data["Checks"]:
        key = r["run"]
        run = runs.get(key)
        index = indexes.setdefault(key, {})
        if r["check"] in index or not run or any(
            str(run.get(k)) != str(r.get(k)) for k in ("layout", "event", "direction", "part")
        ):
            ambiguous.add(key)
        index[r["check"]] = size_results._ratio(r)
    found, seen = {}, set()
    for file in folder.glob("*/Values.json"):
        try:
            v = json.loads(file.read_bytes())
            key = f"OutriggerBeamsT3_{v['layout']}_{v['event'].replace(' ', '-')}_{v['direction']}_ULS_{v['part']}"
            run = runs.get(key)
            if key in ambiguous or not run or v["full_record"] is not False or any(str(v[k]) != str(run[k]) for k in ("layout", "event", "direction", "part")):
                continue
            if any(float(v[k]) != float(run[k]) for k in ("start_s", "length_s")):
                continue
            if key in seen:
                found.pop(key, None)  # Reject both editions, even when the first page was incomplete.
                if matched_pages is not None:
                    matched_pages.pop(key, None)
                continue
            seen.add(key)
            raw = (file.parent / "Checks.csv").read_bytes().replace(b"\r\n", b"\n")
            page = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
            digest = hashlib.sha256(raw).hexdigest()
            # Some page comparisons (e.g. residual wall shear) now also
            # govern the summary. Match shared ratios at CSV precision.
            index = indexes.get(key, {})
            shared = [r for r in page if r["check"] in index]
            if not shared or len({r["check"] for r in page}) != len(page):
                continue
            if any(index[r["check"]] is None or size_results._ratio(r) is None or
                   abs(index[r["check"]] - float(r["use"])) > 0.00000501 for r in shared):
                continue
            entries = []
            for row in page:
                if row["counts"] != "side value" or row["check"] in index:
                    continue
                use, rule = size_results._ratio(row), decided(row["check"], index)
                entries.append({"reference": True, "decided": rule, "Decided by": decided_text(rule), "key": row["check"], "run": key, "use": -1 if use is None else use,
                                "demand": row.get("demand"), "limit": row.get("limit"), "unit": row.get("unit"),
                                "model": v.get("model_sha256"), "archive": v.get("archive", {}).get("sha256"), "page": digest,
                                "start": float(v["start_s"]), "length": float(v["length_s"]),
                                "Layout": v["layout"], "Earthquake": v["event"], "Direction": v["direction"], "Part": str(v["part"]),
                                "Bars": _bars(run, v), "Member": row["member_kind"], "Check": row["title"], "D/C": reference_text(use),
                                "Result": "Open" if use is None else "Review >1" if use > 1 else "Reference",
                                "Storey": row["storey"], "Element": row["member"], "Code or source": row["basis"]})
            found[key] = entries
            if matched_pages is not None:
                # The archived label says net area. aci_wall_shear.rows expresses both
                # full-pier and storey demand and capacity per gross wall area.
                matched_pages[key] = {
                    r["check"]: dict(r, unit="MPa on gross wall area") if
                    r["check"] in ("wall_shear_pier", "wall_shear_storey")
                    and r.get("unit") == "MPa on the net area" else r for r in shared}
        except (OSError, KeyError, TypeError, AttributeError, ValueError, csv.Error):
            continue
    refs = sorted((r for entries in found.values() for r in entries), key=lambda r: -r["use"])
    return _attach(refs, _verified("Reviewed.csv"))


def reference_summary(refs):
    """Maxima by comparison and installed beam bars. [REF docs/source/components/ui/run_checks.py.md]"""
    groups = {}
    for row in refs:
        groups.setdefault((row["Bars"], row["key"]), []).append(row)
    for (bars, key), group_rows in sorted(groups.items()):
        valid = [r for r in group_rows if r["use"] >= 0]
        top = max(valid, key=lambda r: r["use"], default=None)
        label = group_rows[0]
        location = "—"
        if top:
            location = f"{top['Layout']} {top['Earthquake']} {top['Direction']} part {top['Part']}"
        rules = [r["decided"] for r in group_rows if r.get("decided")]
        rule = max(rules, default=None) if len(rules) == len(group_rows) else None
        yield dict(decided_use=rule and rule[0], decided_by=size_results.PLAIN[rule[1]] if rule else "Not checked", bars=bars, key=key, member=label["Member"], check=label["Check"],
                   valid=len(valid), above=sum(r["use"] > 1 for r in valid), gaps=len(group_rows) - len(valid),
                   use=top["use"] if top else None, location=location,
                   storey=top["Storey"] if top else "—", element=top["Element"] if top else "—")


def section_text(rows, row):
    """What the whole section gives in the run of a marked plate or coupling beam comparison. [REF docs/source/components/ui/run_checks.py.md]"""
    found = next((r for r in rows if r["run"] == row["run"] and size_results.SECTIONS[r["check"]][2] == row["key"]), None)
    if not found:
        return ""
    value = f"{float(found['use']):.2f} at storey {found['storey']}, {found['place'].split('@')[0]}"
    if row["key"] == "plate_use":
        if found.get("use_345"):
            value = (f"{float(found['use_345']):.2f} with the plate at 345 MPa as in the model, storey {found['storey_345']}, {found['place_345'].split('@')[0]}. "
                     f"{float(found['use']):.2f} at its expected 379.5 MPa")
        return f"\nWhole wall section with concrete, bars and plate: {value}. Above 1 the pier yields there, and the strain of the plate decides."
    return f"\nWith only tensile N added to shear and bending, the peak is {value}. Confirm the compression path, diagonal anchorage and rotation separately."


def explain(name, found):
    """What the group "Interaction and joints" means, in plain words and with its highest values. [REF docs/source/components/ui/run_checks.py.md]"""
    if name == STRENGTH:
        return STRENGTH_NOTE
    if name == REVIEW:
        return ("Decided by gives the project peak in the same run. Its location may differ. Matched D/C follows the reported object. "
                "Net RC, transfer and first yield are diagnostics. Peak s is local to the interval. Choose Strength paths for confinement.")
    if name == "Published references":
        return ("These side comparisons use different limits. Decided by shows the linked project maximum for this run. "
                "It can occur on a different member. Review >1 shows local evidence.\n"
                "The count above 1 uses unrounded values. Use the Bars filter to compare matching reinforcement. Missing evidence stays open.")
    if name != "Interaction and joints":
        return ""

    def peak(key, label):
        value = max((r["use"] for r in found if r["key"] == key and r["use"] >= 0), default=None)
        if value is None:
            return f"no {label} ratio shown"
        return f"{label} D/C {value:.5f}" + (" (FAIL)" if value > 1 else "")

    above = sum(r["key"] == "plate_use" and r["Result"] == "Review >1" for r in found)
    return ("Interaction combines axial force and bending. A joint is where a beam crosses a column. "
            f"Visible maxima · {peak('joint_shear', 'joint shear')} · {peak('plate_strain', 'strain')}\n"
            f"{above} plate reference{'s' if above != 1 else ''} above 1. "
            "The force comparison alone cannot establish yielding. Review force transfer and anchorage separately.")


def group(found, name):
    """The rows of one group of checks. The deciding checks stand before the comparisons. [REF docs/source/components/ui/run_checks.py.md]"""
    if name == REVIEW:
        return [r for r in found if r.get("reference") and r["use"] > 1]
    mine = [r for r in found if (bool(r.get("reference")) == (name == "Published references")
                                 or name == "Interaction and joints" and r["key"] == "plate_use")
            and (not GROUPS[name] or r["key"] in GROUPS[name])]
    return sorted(mine, key=lambda r: bool(r.get("reference")))


class RunChecks:
    """Group, filters, table and the full source of the marked check. [REF docs/source/components/ui/run_checks.py.md]"""

    def __init__(self, book, outputs, start, earlier=None):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.rows, self.seen, self.opener, self.drawn = outputs, [], None, None, []
        self.box = box = ttk.Frame(book, name=f"run_checks_{start.split()[0].lower()}", padding=(0, 6))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(2, 4))
        self.show = tk.StringVar(box, start)
        ttk.Label(bar, text="Show").pack(side="left", padx=(0, 3))
        pick = ttk.Combobox(bar, textvariable=self.show, values=tuple(GROUPS), state="readonly", width=22)
        pick.pack(side="left", padx=(0, 9))
        pick.bind("<<ComboboxSelected>>", lambda e: self.fill())
        ttk.Button(bar, text="Review >1", command=self._review).pack(side="left", padx=(0, 8))
        if earlier:                                                            # (words of the button, what it opens)
            ttk.Button(bar, text=earlier[0], command=earlier[1]).pack(side="right")
        ttk.Button(bar, text="All checks of this run", command=self.checks).pack(side="right", padx=4)
        self.count = ttk.Label(bar, foreground="#09576b")
        self.count.pack(side="left")
        self.filters = table_filters.Filters(box, FILTERS, self.fill)
        self.filters.box.pack(fill="x", pady=(0, 4))
        self.words = ttk.Label(box, foreground="#0b5563", wraplength=1440, justify="left")
        self.words.pack(fill="x", pady=(0, 4))
        self.source = ttk.Label(box, foreground="#09576b", wraplength=1400, justify="left")
        self.source.pack(side="bottom", fill="x", pady=(4, 0))
        frame = ttk.Frame(box)
        frame.pack(fill="both", expand=True)
        self.grid = ttk.Treeview(frame, columns=tuple(COLUMNS) + tuple(REVIEW_COLS) + ("Basis",), displaycolumns=tuple(COLUMNS),
                                 show="headings", height=18, selectmode="browse")
        for name, width in (COLUMNS | REVIEW_COLS | {"Basis": 148}).items():
            words = name in ("Member", "Check", "Element", "Code or source")
            self.grid.heading(name, text=name, anchor="w" if words else "center")
            self.grid.column(name, width=width, minwidth=width, anchor="w" if words else "center", stretch=name == "Code or source")
        for way, side, fill, view in (("horizontal", "bottom", "x", self.grid.xview), ("vertical", "right", "y", self.grid.yview)):
            scroll = ttk.Scrollbar(frame, orient=way, command=view)
            scroll.pack(side=side, fill=fill)
            self.grid.configure(**{fill + "scrollcommand": scroll.set})
        self.grid.pack(fill="both", expand=True)
        self.grid.tag_configure("FAIL", background="#fbd9d4", foreground="#782717")
        self.grid.tag_configure("review", background="#fff0cc", foreground="#784000")
        self.grid.tag_configure("recorded", background="#e4eff6", foreground="#1f455c")
        self.grid.tag_configure("odd", background="#edf5f8")
        self.grid.bind("<<TreeviewSelect>>", lambda e: self.describe())
        self.grid.bind("<Double-1>", lambda e: self.grid.identify_row(e.y) and self.checks())
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the table when the tab is seen, and again when a run was added. [REF docs/source/components/ui/run_checks.py.md]"""
        file = size_results.folder(self.outputs) / "Checks.csv"
        published = _pages(file.parent)
        response = file.with_name("Response.csv")
        stamp = tuple((p, p.stat().st_mtime_ns if p.exists() else 0) for p in
                      (file, response, published, EVIDENCE / "Manifest.json", EVIDENCE / "Reviewed.csv", EVIDENCE / "Columns.csv"))
        if stamp != self.seen:
            data = size_results.read(file.parent)
            self.total = len(data["Response"])
            self.rows = sorted(rows(data) + _references(data, published), key=lambda r: -r["use"])
            self.columns = {c["run"]: c for c in column_evidence(data)}
            self.sections = data.get("Sections", ())
            self.seen = stamp
            self.fill()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/run_checks.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def _review(self):
        self.show.set(REVIEW)
        self.filters.clear()

    def fill(self):
        """Show the rows that fit the group and the filters. [REF docs/source/components/ui/run_checks.py.md]"""
        mine = group(self.rows, self.show.get())
        matched = self.show.get() == REVIEW
        display = tuple(COLUMNS)
        if matched:
            display = ("Layout", "Earthquake", "Direction", "Part", "Bars", "Member", "Storey",
                       "Element", "D/C", "Decided by", *REVIEW_COLS, "Check")
        elif self.show.get() == STRENGTH:
            display = ("Layout", "Earthquake", "Direction", "Part", "Bars", "Member", "Basis", "Check", "D/C",
                       "Result", "Storey", "Element", "Code or source")
        self.grid.configure(displaycolumns=display)
        self.filters.offer(mine)
        self.drawn = self.filters.keep(mine)
        self.words.configure(text=explain(self.show.get(), self.drawn))
        self.grid.delete(*self.grid.get_children())
        for k, r in enumerate(self.drawn):
            tag = {"FAIL": "FAIL", "Review >1": "review", "Open": "review"}.get(r["Result"])
            if matched and r.get("Finding") == "Within screen":
                tag = "recorded"
            self.grid.insert("", "end", iid=str(k), values=[table_filters.display(c, r.get(c, "—")) for c in (*COLUMNS, *REVIEW_COLS, "Basis")], tags=(tag,) if tag else ("odd",) if k % 2 else ())
        over, runs = sum(r["Result"] == "FAIL" for r in self.drawn), len({r["run"] for r in self.drawn})
        review = sum(r["Result"] == "Review >1" for r in self.drawn)
        gaps = sum(r["Result"] == "Open" for r in self.drawn)
        counts = f"{len(self.drawn)} of {len(mine)} rows in {runs} runs · {over} failures · {review} references above 1 · {gaps} open"
        if matched:
            linked = sum("review" in r for r in self.drawn)
            passed = sum(bool(r.get("decided")) and r["decided"][0] <= 1 for r in self.drawn)
            counts = (f"{len(self.drawn)}/{len(mine)} flagged · {passed} within linked limits · {linked} matched · {len(self.drawn) - linked} missing"
                      f" · {sum(r.get('Finding', '').endswith('>1') for r in self.drawn)} diagnostics >1")
        if self.show.get() in ("Interaction and joints", "Published references"):
            counts += f" · Reference pages for {len({r['run'] for r in mine if r.get('reference')})}/{self.total} runs"
        self.count.configure(text=counts, foreground="#b42318" if over else "#865600" if review or gaps else "#09576b")
        if self.drawn:
            self.grid.selection_set("0")
        self.describe()

    def _marked(self):
        picked = self.grid.selection()
        return self.drawn[int(picked[0])] if picked else None

    def chosen(self):
        """The run of the marked row, or None. [REF docs/source/components/ui/run_checks.py.md]"""
        row = self._marked()
        return row and row["run"]

    def describe(self):
        """The limit, the clause and the documents of the marked check. [REF docs/source/components/ui/run_checks.py.md]"""
        row = self._marked()
        if row and row["key"] in ("column_axial", "axial_use") and row["run"] in self.columns:
            c = self.columns[row["run"]]
            self.source.configure(text=(
                f"0.80 P0 uses 0.85 × 36 MPa on net concrete and Fe550 steel. Confined strength applies to the core strain and biaxial checks.\n"
                f"Sampled S{c['sample_storey']} #{c['sample_column']} · {float(c['sample_axial_use']):.5f}   |   "
                f"All steps S{c['fine_storey']} #{c['fine_column']} · {float(c['fine_axial_use']):.5f} at {c['fine_local_s']} s · "
                f"{c['fine_bars']} · core {float(c['fine_fcc_MPa']):.2f} MPa\n"
                f"0.40 fck Ag reference S{c['reference_storey']} #{c['reference_column']} · {float(c['reference_reference_use']):.5f} "
                f"at {c['reference_local_s']} s · same force / 0.80 P0 = {float(c['reference_axial_use']):.5f}. "
                f"Times start at interval. {check_sources.short(row['key'])}"))
            return
        if row and row.get("review"):
            v = row["review"]
            self.source.configure(text=f"{row['Check']} · {row['Element']} at S{row['Storey']} · {row['D/C']} · "
                                       f"record {row['start'] + float(v['time_s']):.5f} s\n"
                                       f"{v['evidence']} {v['action']}\n{v['source']}" + section_text(self.sections, row))
        elif row and row.get("reference"):
            self.source.configure(text="Reference comparison only. " + (row["Code or source"] or "Basis missing") + f"\nDecided by: {row.get('Decided by', 'Not checked')}." + section_text(self.sections, row))
        else:
            basis = PATHS[row["key"]][2] + "\n" if row and row["key"] in PATHS else ""
            self.source.configure(text=basis + (check_sources.text(row["key"]) if row and row["key"] in check_sources.SOURCES else ""))

    def checks(self):
        """Open every check of the run of the marked row. [REF docs/source/components/ui/run_checks.py.md]"""
        run = self.chosen()
        if run and self.opener:
            self.opener(run)
