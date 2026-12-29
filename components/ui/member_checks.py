"""Read the indexed member checks for completed Depth650 windows.
[REF docs/source/components/ui/member_checks.py.md]
"""
import csv
import hashlib
import io
import math
import re
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from components.validation import report_folder

LEGACY = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_CHECKS/MemberChecks.csv"
DATA = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_M0_FVD/MethodChecks.csv"
COMPOSITE = "STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_28/CompositeWindows.csv"
METHODS = ("NLTHA", "ESM", "MRSM", "Gravity", "Frame 25%")
TITLES = {"OVER": "FAIL screen", "REVIEW": "Review ref.", "NO DATA": "Missing data",
          "WITHIN": "PASS screen", "N/A": "Not installed"}
ORDER = tuple(TITLES)
FIELDS = dict(method=("Method", 83), state=("State", 52), layout=("Case", 50), member=("Member", 108),
              status=("Result", 118), ratio=("Screen D/C", 93), ref_ratio=("Ref. ratio", 87),
              storey=("Storey", 63), object=("Object / pier / device", 206), check=("Governing check", 195),
              earthquake=("Earthquake", 103), direction=("Dir", 44), part=("Part", 45), time_s=("Record s", 78),
              demand=("Demand", 94), capacity=("Limit / ref.", 100), unit=("Unit", 150), role=("Basis", 100))
FILTERS = dict(member=("Member", 14), layout=("Case", 4), state=("State", 5), earthquake=("Motion", 12),
               direction=("Dir", 4), status=("Result", 15), role=("Basis", 11))


def _composite_notes(root, index):
    """Optional summary, stored beside the historical index. Reject unverified supplements."""
    path = root / COMPOSITE
    if not path.is_file():
        return {}
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != index.get(COMPOSITE, {}).get("sha256"):
        raise ValueError("Composite table differs from its index. Refresh after publication.")
    result = {}
    for item in csv.DictReader(io.StringIO(content.decode("utf-8-sig"))):
        key = (item["model_sha256"], item["run"])
        if key in result:
            raise ValueError("Duplicate composite window.")
        result[key] = item
    return result


def _cut_note(row, cut):
    """Match the precise pier and window before displaying simultaneous forces."""
    if not cut:
        return ""
    if (any(row[k] != cut[k] for k in ("run", "model_sha256", "layout", "earthquake", "part", "direction", "storey"))
            or row["object"].split(",")[0] != cut["pier"]
            or not math.isclose(float(row["ratio"]), float(cut["screen_ratio"]), rel_tol=1e-7)):
        return "Composite sample does not match this pier or screen."
    total, plate, rest = (float(cut[k]) for k in ("total_kN", "plate_kN", "residual_kN"))
    if not all(map(math.isfinite, (total, plate, rest))) or not math.isclose(total, plate + rest, abs_tol=1e-5):
        raise ValueError("Unbalanced composite sample.")
    if cut["status"] == "RC_RESOLVED":
        rc, link = float(cut["rc_kN"]), float(cut["link_kN"])
        if not math.isclose(rest, rc + link, abs_tol=1e-5):
            raise ValueError("Unbalanced concrete and link sample.")
        parts = f"RC {rc:,.1f}, link {link:,.1f}"
    else:
        parts = f"RC + link {rest:,.1f} combined"
    fraction = f" ({plate / total:.2%})" if total else ""
    return (f'Cut at {cut["z_m"]} m, sampled {cut["record_s"]} s in kN. Total {total:,.1f}, plate {plate:,.1f}{fraction}, {parts}. '
            f'All-step peak |V| {float(cut["all_step_total_abs_kN"]):,.1f} kN at {cut["all_step_record_s"]} s.')


def _wall_display(row, cut=None):
    """Clarify archived P36 checks after verifying the source. Keep legacy values in its audit note."""
    key = row.get("key")
    if row["method"] != "NLTHA" or not key or not key.startswith("wall_"):
        return row
    archived = {"Bar fallback", "RC bar fallback", "RC bars, extrapolation", "RC only, horizontal bars"}
    if key in ("wall_bars_concrete", "wall_bars") and row["check"] in archived and row["ratio"]:
        note = f'Archived {row["check"]} ratio {float(row["ratio"]):.6g} excluded. {row["remark"]}'
        return dict(row, check="RC area unavailable", role="Coverage", status="NO DATA", ratio="", demand="", capacity="",
                    basis="NBC 105:2025 Annex A §5.2(4) requires a valid RC stress range. The archived bar extrapolation cannot establish composite resistance.",
                    remark=note.strip())
    if key in ("wall_shear", "wall_shear_storey_concrete", "wall_shear_pier_concrete"):
        title = {"wall_shear": "Solid RC stress ref.", "wall_shear_storey_concrete": "Solid RC storey ref.",
                 "wall_shear_pier_concrete": "Solid RC pier ref."}[key]
        return dict(row, check=title, basis="Hypothetical gross RC wall under total shear. Actual RC and plate forces require a simultaneous cut. " + row["basis"])
    if key == "wall_bars" and row["check"] == "Horizontal steel area":
        return dict(row, check="Minimum web bars", basis="Minimum detailing only. Verify the separate pier shear and force transfer. " + row["basis"])
    if key == "wall_shear_pier":
        note = _cut_note(row, cut) if row["ratio"] else ""
        return dict(row, check="Whole pier shear", object=row.get("object", "").replace(", plate alone", ", plate ref."),
                    basis=(note + " Project screen of full pier demand against separate resistance. " + row["basis"]).strip())
    return row


def _reviewed(roots):
    """Prefer the newest reviewed rows across both Studio roots. Never silently downgrade."""
    prefix = Path(DATA).parents[1].as_posix()
    pattern = re.compile(re.escape(prefix) + r"/REVIEW_([0-9]+)/ReviewChecks\.csv")
    candidates = []
    for root in roots:
        index = root / "INDEX.csv"
        digests = {}
        if index.is_file():
            with index.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if pattern.fullmatch(row["file"]):
                        digests.setdefault(row["file"], []).append(row["sha256"])
        keys = set(digests)
        keys.update(p.relative_to(root).as_posix() for p in (root / prefix).glob("REVIEW_*/ReviewChecks.csv"))
        for key in keys:
            match = pattern.fullmatch(key)
            if match:
                candidates.append((int(match[1]), root, key, digests.get(key)))
    if not candidates:
        return None
    latest = max(n for n, *_ in candidates)
    result = None
    for n, root, key, expected in candidates:
        if n != latest:
            continue
        path = root / key
        if not path.is_file():
            raise ValueError("Newest reviewed member table is missing.")
        raw = path.read_bytes()
        if expected != [hashlib.sha256(raw).hexdigest()] or (result and result[1] != raw):
            raise ValueError("Reviewed member table differs from its index or another Studio copy.")
        result = (key, raw)
    return result


def _indexed(roots, identities):
    roots = list(dict.fromkeys(roots))
    reviewed = _reviewed(roots)
    if reviewed:
        # A separately exported case can have a different identity from every
        # model in the shared numbered archive. Preserve its own local index.
        snapshots = csv.DictReader(io.StringIO(reviewed[1].decode("utf-8-sig")))
        if not any(identities.get(r["layout"]) == r["model_sha256"] for r in snapshots):
            reviewed = None
    for root in roots:
        if reviewed:
            key, raw = reviewed
            composites = {}
        else:
            key = DATA if (root / DATA).is_file() else LEGACY
            path = root / key
            if not path.is_file():
                continue
            raw = path.read_bytes()
            index = report_folder.index_rows(root)
            if index.get(key, {}).get("sha256") != hashlib.sha256(raw).hexdigest():
                raise ValueError("Member table differs from the report index. Refresh after publication.")
            composites = _composite_notes(root, index)
        seen = set()
        rows = []
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if row["layout"] not in identities or identities[row["layout"]] != row["model_sha256"]:
                continue
            if key == LEGACY:
                row.update(method="NLTHA", state="ULS")
            if row.get("method") not in METHODS or row.get("state") not in ("ULS", "SLS"):
                raise ValueError("Unknown analysis method or limit state.")
            if row["method"] != "NLTHA" and (row["earthquake"] or row["part"] or row["time_s"]):
                raise ValueError("An elastic result cannot carry earthquake window details.")
            if not row["source"] or not row["run"] or row["status"] not in TITLES:
                raise ValueError("Incomplete source or check status.")
            if row["status"] not in ("NO DATA", "N/A"):
                r = float(row["ratio"])
                if not math.isfinite(r) or r < 0 or (r > 1) != (row["status"] in ("OVER", "REVIEW")):
                    raise ValueError("Inconsistent ratio or status.")
                if row["role"] not in ("Screen", "Comparison") or (r > 1 and
                        row["status"] != ("OVER" if row["role"] == "Screen" else "REVIEW")):
                    raise ValueError("A reference must stay separate from a screen.")
            elif row["ratio"]:
                raise ValueError("Missing data cannot carry a result.")
            if reviewed:
                # ReviewChecks already includes the signed cut note and exclusions.
                identity = tuple(row[k] for k in ("layout", "method", "state", "run", "member",
                                                  "key", "check", "object", "storey"))
                if identity in seen:
                    raise ValueError("Duplicate reviewed member check.")
                seen.add(identity)
                if row["method"] == "NLTHA" and row["ratio"] and (
                    row["key"] == "wall_bars_concrete" or
                    (row["key"] == "wall_bars" and row["check"] != "Minimum web bars")
                ):
                    raise ValueError("Unreviewed wall bar extrapolation.")
                rows.append(row)
            else:
                rows.append(_wall_display(row, composites.get((row["model_sha256"], row["run"]))))
        return sorted(rows, key=lambda r: (METHODS.index(r["method"]), r["layout"], r["earthquake"],
                                           r["direction"], int(r["part"] or 0), r["state"] != "ULS",
                                           r["member"], ORDER.index(r["status"]), -float(r["ratio"] or 0)))
    raise ValueError("Awaiting the indexed member report for this study.")


def _values(row):
    def display(key):
        if key in ("ratio", "ref_ratio"):
            if (key == "ref_ratio") != (row["role"] == "Comparison"):
                return "—"
            return f'{float(row["ratio"]):.6f}' if row["ratio"] else "—"
        val = row[key]
        if key == "status":
            if val == "WITHIN" and row["role"] == "Comparison":
                return "Below/at ref."
            return TITLES[val]
        if val and key in ("demand", "capacity", "ratio", "time_s"):
            return f"{float(val):,.6g}"
        return val or "—"
    return tuple(display(key) for key in FIELDS)


class Panel:
    """Filter project screens and reference comparisons in Studio. [REF docs/source/components/ui/member_checks.py.md]"""

    def __init__(self, parent, cases):
        self.frame, self.cases = parent, cases
        self.data, self.source, self.controls = [], None, {}
        methods = ttk.Frame(parent)
        methods.pack(fill="x")
        self.method = tk.StringVar(parent, value="NLTHA")
        for value in METHODS:
            ttk.Radiobutton(methods, text=value, value=value, variable=self.method,
                            command=self._switch).pack(side="left", padx=4)
        ttk.Label(methods, text="   P36   ·   Screen D/C above 1 fails that check. Ref. ratio above 1 needs review. Missing checks stay open.").pack(side="left")
        top = ttk.Frame(parent)
        top.pack(fill="x")
        for key, (label, width) in FILTERS.items():
            ttk.Label(top, text=label).pack(side="left", padx=(4, 2))
            box = ttk.Combobox(top, width=width, state="readonly", values=("All",))
            box.pack(side="left")
            box.set("All")
            box.bind("<<ComboboxSelected>>", self._filter)
            self.controls[key] = box
        ttk.Button(top, text="Clear filters", command=self._reset).pack(side="left", padx=6)
        ttk.Button(top, text="Refresh", command=lambda: self.load(self.source)).pack(side="left")
        self.counts = tk.StringVar(parent)
        self.note = tk.StringVar(parent)
        ttk.Label(parent, textvariable=self.counts, foreground="#145769").pack(anchor="w")
        detail = ttk.Label(parent, textvariable=self.note, justify="left", wraplength=1080)
        detail.pack(side="bottom", anchor="w", fill="x", pady=3)
        parent.bind("<Configure>", lambda e: detail.configure(wraplength=max(320, e.width - 28)), add="+")
        grid = ttk.Frame(parent)
        grid.pack(expand=True, fill="both")
        grid.rowconfigure(0, weight=1)
        grid.columnconfigure(0, weight=1)
        self.table = t = ttk.Treeview(grid, columns=tuple(FIELDS), show="headings", height=6, selectmode="browse")
        for key, (label, width) in FIELDS.items():
            t.heading(key, text=label)
            t.column(key, width=width, stretch=False, anchor="w" if width >= 100 else "center")
        for tag, colors in {"OVER": ("#fce2e2", "#941818"), "REVIEW": ("#fff0cf", "#834305"),
                            "WITHIN": ("#dff4ec", "#155946"), "NO DATA": ("#eee7ff", "#573186"),
                            "N/A": ("#eef2f6", "#495468"), "comparison": ("#ecf3fc", "#274871")}.items():
            t.tag_configure(tag, background=colors[0], foreground=colors[1])
        vert = ttk.Scrollbar(grid, orient="vertical", command=t.yview)
        horiz = ttk.Scrollbar(grid, orient="horizontal", command=t.xview)
        t.configure(xscrollcommand=horiz.set, yscrollcommand=vert.set)
        t.grid(row=0, column=0, sticky="nsew")
        vert.grid(row=0, column=1, sticky="ns")
        horiz.grid(row=1, column=0, sticky="ew")
        t.bind("<<TreeviewSelect>>", self._show)

    def load(self, source):
        """Read only matching model digests, optionally one exact run. [REF docs/source/components/ui/member_checks.py.md]"""
        self.source, self.data = source, []
        try:
            cases = self.cases()
            ids = {name: digest for name, _, digest in cases}
            roots = [Path(root).parent / "REPORTS" for _, root, _ in cases]
            roots.append(Path(__file__).resolve().parents[2] / "REPORTS")
            data = _indexed(dict.fromkeys(roots), ids)
            if source is not None:
                self.method.set("NLTHA")
            self.data = [r for r in data if r["method"] == self.method.get()
                         and (source is None or r["run"] == source)]
            for key, box in self.controls.items():
                box["values"] = ("All", *sorted({self._choice(r, key) for r in self.data if r[key]}))
                if box.get() not in box["values"] or source is not None:
                    box.set("All")
            self._filter()
        except (OSError, ValueError, KeyError, csv.Error, TypeError) as exc:
            self.data = []
            self._filter()
            self.note.set(f"Cannot verify member checks. {exc}")

    def _switch(self):
        keep = {k: self.controls[k].get() for k in ("layout", "member", "state")}
        self._reset()
        for k, v in keep.items():
            if v in self.controls[k]["values"]:
                self.controls[k].set(v)
        if self.data:
            self._filter()

    def _reset(self):
        for box in self.controls.values():
            box.set("All")
        self.load(None)

    @staticmethod
    def _choice(row, key):
        if key == "status":
            return "Below/at ref." if row[key] == "WITHIN" and row["role"] == "Comparison" else TITLES[row[key]]
        return row[key]

    def _filter(self, event=None):
        self.table.delete(*self.table.get_children())
        self.note.set("")
        active = {k: b.get() for k, b in self.controls.items() if b.get() != "All"}
        found, windows = Counter(), set()
        for n, row in enumerate(self.data):
            if any(self._choice(row, k) != v for k, v in active.items()):
                continue
            status = row["status"]
            found["below" if status == "WITHIN" and row["role"] == "Comparison" else status] += 1
            windows.add(row["run"])
            tag = "comparison" if status == "WITHIN" and row["role"] == "Comparison" else status
            self.table.insert("", "end", iid=str(n), values=_values(row), tags=(tag,))
        label = "windows" if self.method.get() == "NLTHA" else "sources"
        self.counts.set(f"{self.method.get()}  ·  {len(windows)} {label}  ·  {sum(found.values())} rows"
                        f"  ·  Screens   {found['WITHIN']} pass / {found['OVER']} over limit"
                        f"  ·  References   {found['below']} within / {found['REVIEW']} above"
                        f"  ·  {found['NO DATA']} missing  ·  {found['N/A']} absent")
        items = self.table.get_children()
        if items:
            self.table.selection_set(items[0])
            self.table.yview_moveto(0)
            self.table.xview_moveto(0)
            self._show()
        elif self.data:
            self.note.set("No records match these filters.")
        else:
            self.note.set("No verified checks for this selection yet. Running and unreviewed windows have no verdict.")

    def _show(self, event=None):
        selected = self.table.selection()
        if selected:
            r = self.data[int(selected[0])]
            self.note.set("   ·   ".join(s for s in (r["basis"], r["remark"], r["run"]) if s))
