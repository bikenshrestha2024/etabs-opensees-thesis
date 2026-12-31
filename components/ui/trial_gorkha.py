"""Matched M5 Gorkha XY inputs, sampled peaks and completed member screens.

[REF docs/source/components/ui/trial_gorkha.py.md]
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import csv
from functools import lru_cache
from itertools import accumulate, zip_longest
import hashlib
import json
import math
from pathlib import Path

from components.ui.trial_comparison import _read_column, _rows
from components.ui.trial_sizes import (_Item, _frame_rows, _geometry, _pair, _read, _require,
                                       _signature, _stamp, _wall_rows)

# The same job name occurs in the two T1 roots, with different reinforcement.
_CASES = {
    "B21": ("OutriggerBeams/B21/Nonlinear", "OutriggerBeamsB21"),
    "Trial 1 common": ("OutriggerBeams/T1/Nonlinear_M0_M6", "OutriggerBeamsT1"),
    "Trial 1 original": ("OutriggerBeams/T1/Nonlinear", "OutriggerBeamsT1"),
    "L5R40": ("Study42/Trials", "L5R40"),
}
_RUN = "M5_Gorkha_XY_ULS_1"
# The same model, configuration and table pins as the isolated B21 launcher.
_MODEL = "5d52dca209503f73f5ff8f20e510065f00cc3ffe87cb03da9346dbb63222b8b9"
_CONFIG = "bf711390a3fab04f43e93810acf04ef829ed36c5ca5b1068377a474e4a0cadbf"
_TABLE = "ed82f5b1d3daaa2df5a14a8b35141e2ae0b21262de6c74ae5bb18cca0b4b605f"
# Absolute component envelopes. Retain segment/end and cut identities for each governing reading.
_METRICS = (
    ("Beam", "Shear · kN", "BEAM", ("VY", "VZ")),
    ("Beam", "End moment · kNm", "BEAM", ("MY_I", "MZ_I", "MY_J", "MZ_J")),
    ("Column", "Axial · kN", "COLUMN", ("N",)),
    ("Column", "Shear · kN", "COLUMN", ("VY", "VZ")),
    ("Column", "End moment · kNm", "COLUMN", ("MY_I", "MZ_I", "MY_J", "MZ_J")),
    ("Shear wall", "Pier shear · kN", "PIER", ("V_kN",)),
    ("Shear wall", "Vertical strain", "WALL", ("first_vertical_strain", "last_vertical_strain")),
    ("Steel plate", "Shear · kN", "PIER", ("V_PLATE_kN",)),
    ("Steel plate", "Axial · kN", "PIER", ("N_PLATE_kN",)),
    ("Steel plate", "Moment · kNm", "PIER", ("M_PLATE_kNm",)),
    ("Coupling beam", "Shear · kN", "COUPLING BEAM", ("V_kN",)),
    ("Coupling beam", "Slip · m", "COUPLING BEAM", ("slip_m",)),
    ("Brace", "Axial · kN", "BRACE", ("N",)),
)
_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError, RuntimeError, AttributeError)
_MODES = ("Common time", "Latest per trial", "Assigned sizes", "Completed checks")
_FAMILY = tuple(dict.fromkeys(m[0] for m in _METRICS))
_COUNTS = {"BEAM": 3300, "COLUMN": 450, "WALL": 3200, "COUPLING BEAM": 100, "BRACE": 112, "PIER": 375}
_T3_REGISTER = (Path(__file__).resolve().parents[2] /
                "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_57/T3_Inputs57.csv")
_T3_DIGEST = "fc843310c55a41c30ae8625fda00becb54e24153706d292c6ea7ca75de2fc20c"


def _b21_progress(outputs):
    """Read the separate B21 supervisor note. [REF docs/source/components/ui/trial_gorkha.py.md]"""
    try:
        record = json.loads((outputs / "OutriggerBeams/B21/Progress.json").read_bytes())
        parts = [str(record.get(k, "")).strip() for k in ("status", "message")]
        return "B21 · " + " · ".join(" ".join(s.split()) for s in parts if s)[:128] if any(parts) else ""
    except FileNotFoundError:
        return ""
    except _ERRORS:
        return "B21 · Check progress file"


def _t3_jobs():
    """Use the immutable Review 57 register, independent of the controller snapshot."""
    raw = _T3_REGISTER.read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == _T3_DIGEST, "T3 register")
    rows = csv.DictReader(raw.decode("utf-8-sig").splitlines())
    jobs = sorted((row["layout"], row["job"], row["identity_sha256"]) for row in rows)
    _require([layout for layout, _, _ in jobs] == [f"M{i}" for i in range(7)], "T3 layouts")
    return jobs


@lru_cache(maxsize=32)
def _t3_receipt(folder, identity, stamps):
    """Recheck changed files only. Office contents are verified separately on opening."""
    from components.ui import trial_t3_reports as t3

    end = json.loads((folder.parent / "Finished.json").read_bytes())
    gate = end["gate"]
    _require(end["identity_sha256"] == identity and gate["time_monotonic"] is True
             and gate["accepted_channels_finite"] is True and type(gate["accepted_states"]) is int,
             "T3 identity and accepted states")
    t3._finished(folder)
    if not all(stamps[-4:]):
        return "local report pending"
    try:
        report = t3.read(folder)
        if set(report["files"]) != {"xlsx", "docx"}:
            return "local report pending"
        return "local report"
    except t3.Pending:
        return "local report pending"
    except _ERRORS + (csv.Error,):
        return "check report"


def _t3_status(folder, identity):
    from components.ui import trial_t3_reports as t3

    parent = folder.parent
    if any((base / name).exists() for base in (parent, folder) for name in ("Failed.json", "Error.json")):
        return "failure marker"
    if not (parent / "Finished.json").is_file():
        return "no receipt"
    files = (parent / "Finished.json", parent / "Identity.json", folder / "Completed.json",
             folder / "Inputs.json", folder.parents[2] / "Setup.json", *t3.report_files(folder))
    stamps = tuple(_stamp(p) if p.is_file() else None for p in files)
    return _t3_receipt(folder, identity, stamps)


def _t3_progress(outputs):
    root = outputs / "OutriggerBeams/T3/Critical"
    if not root.is_dir():
        return ""
    groups = {}
    for layout, job, identity in _t3_jobs():
        folder = root / "Runs" / job / job.removeprefix("OutriggerBeamsT3_")
        try:
            status = _t3_status(folder, identity)
        except _ERRORS + (csv.Error,):
            status = "check receipt"
        groups.setdefault(status, []).append(layout)
    count = sum(len(groups.get(k, ())) for k in ("local report", "local report pending", "check report"))
    parts = [f"T3 final receipts {count}/7", f"local reports {len(groups.pop('local report', []))}"]
    parts.extend(f"{status} {', '.join(layouts)}" for status, layouts in groups.items())
    return " · ".join([*parts, "T3 queue is a snapshot"])


def progress(outputs):
    """Report B21 and independent T3 evidence. [REF docs/source/components/ui/trial_gorkha.py.md]"""
    try:
        t3 = _t3_progress(outputs)
    except _ERRORS + (csv.Error,):
        t3 = "T3 · Check Review 57 input register"
    return "\n".join(filter(None, (_b21_progress(outputs), t3)))


def _folder(outputs, label):
    location, study = _CASES[label]
    for phase in ("Runs", "Prepared"):
        parent = outputs / location / phase / (study + "_" + _RUN)
        if parent.exists():
            return parent / _RUN
    return None


def _identity(path, label):
    job = json.loads((path.parent / "Identity.json").read_bytes())["job"]
    p = job["plan"]
    if (job["study"] != _CASES[label][1] or job["layout"] != "M5" or
            (p["event"], p["orientation"], p["limit_state"], p["peak_part"], p["start_s"], p["duration_s"])
            != ("Gorkha", "XY", "ULS", 1, 41.785, 7.5)):
        raise ValueError("Mismatched M5 window")
    return p, job["motion_x_sha256"], job["motion_y_sha256"]


def _links(items):
    """Storey 25 receiver zones, excluding the two typical beams."""
    return [(r.member, r.zone) for r in items if r.family == "Beam" and r.floor == 25
            and r.size == "950 × 1150" and r.detail.endswith(" @ 75")]


def _link_label(items):
    links = _links(items)
    return f"{len(links)} zones · {len({m for m, z in links})} beams"


def _receiver_label(items):
    counts = [len({r.member for r in items if r.family == "Beam" and r.floor == level and r.size == "950 × 1150"})
              for level in (13, 25)]
    return f"{counts[0]} / {counts[1]} beams"


def _brace_label(items):
    counts = Counter(r.size for r in items if r.family == "Brace")
    return " · ".join(f"{size} ({n})" for size, n in counts.items()) or "Unavailable"


def _built(outputs):
    """Show verified sections before header analysis or creation of a solver input card."""
    base = outputs / "OutriggerBeams/B21"
    case, tables = base / "Cases/M5", base / "Nonlinear/Adapter/Tables"
    b = json.loads((base / "Built.json").read_bytes())
    expected = dict(trial="B21", study=_CASES["B21"][1], layout="M5", steel_legs=112, dampers=0, beams=56,
                    width_mm=950, depth_mm=1150, brace_mm=[406.4, 21], model_sha256=_MODEL, config_sha256=_CONFIG)
    _require(all(b[k] == v for k, v in expected.items()), "B21 model identity")
    cfg = _read(case / "OpenSees_Complete_Model_Config_V118.json", _CONFIG)
    model = case / "OpenSees_Complete_Model_Data_V118.json"
    frames, _, plates, headers = _geometry(model, _MODEL, _CONFIG, _stamp(model), with_headers=True)
    digest = _read(tables / "Digest.json", _TABLE)

    def table(name):
        raw = (tables / name).read_bytes()
        _require(hashlib.sha256(raw).hexdigest() == digest[name], name)
        return list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))

    bars = _read(tables / "WallAndHeader.json", digest["WallAndHeader.json"])
    bars.update(frame_map=table("Map.csv"), sections={r["id"]: r for r in table("Sections.csv")},
                plate_schedule_mm=cfg["core_trial"]["plate_schedule_mm"])
    levels = list(accumulate(cfg["storey_heights_mm"], initial=0))
    def floor(z):
        return bisect_left(levels, z)
    for wall in bars["walls"]:
        t = bars["plate_schedule_mm"][levels.index(round(wall["z_m"] * 1000))]
        wall.update(plate_mm=t, net_mm=wall["thickness_mm"] - t)
    dimensions = set()
    for points in headers.values():
        x, z, widths = zip(*points)
        dimensions.update((w, round(max(z)-min(z), 5), round(max(x)-min(x), 5)) for w in widths)
    _require(len(headers) == len(bars["coupling_beams"]) == 100 and dimensions == {(.6, 1.5, 2.)},
             "B21 coupling geometry")
    (tw, depth, span), = dimensions
    header = dict(geometry=dict(tw_m=tw, depth_m=depth, ln_m=span))
    items = list(_frame_rows(bars, frames, floor, cfg))
    items.extend(_wall_rows(bars, header, plates, floor, levels))
    legs = [_Item(floor(z), "Brace", member, "CHS " + _pair(*size))
            for (kind, member), (z, size) in frames.items() if kind == "BRACE"]
    _require(len(legs) == 112 and all(r.size == "CHS 406.4 × 21" for r in legs), "B21 braces")
    receivers = {(r.floor, r.member) for r in items if r.family == "Beam" and r.size == "950 × 1150"}
    _require(len(receivers) == 56 and {s for s, m in receivers} == {13, 25}, "B21 receivers")
    affected = {(r["member"], r["zone"]) for r in bars["frame_map"] if r["source"] == "B21"}
    _require(len(affected) == 74 and len({m for m, z in affected}) == 26
             and affected == set(_links(items)), "B21 link assignments")
    return items + legs


def _receipt(path, data):
    end = json.loads((path.parent / "Finished.json").read_bytes())
    gate = end["gate"]
    if ((path / "Failed.json").exists() or end["run"] != _RUN or gate["time_monotonic"] is not True
            or gate["accepted_channels_finite"] is not True or gate["status"] != "TRUNCATED_DIAGNOSTIC"
            or gate["first_time_s"] != 0 or gate["requested_duration_s"] != 7.5
            or not math.isclose(gate["achieved_time_s"], 7.5, abs_tol=1e-8)):
        raise ValueError("Invalid interval receipt")
    for file, key in ((path / "Completed.json", "completed_sha256"),
                      (path.parent / "Identity.json", "identity_sha256"),
                      (data / "Member_History.f32", "member_sha256")):
        with file.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != end[key]:
                raise ValueError(f"Changed {file.name}")


def _checks(path, data, outputs):
    """Keep recorder calculations and Review 49's temporary model bindings out of Studio."""
    import subprocess
    import sys

    _receipt(path, data)
    repo = Path(__file__).resolve().parents[2]
    script = repo / "docs/validation/20261230_OUTRIGGER_BEAMS/brace21_checks.py"
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":
        python = python.with_name("python.exe")
    result = subprocess.run([python, "-B", "-X", "utf8", script, outputs, path], cwd=repo,
                            stdin=subprocess.DEVNULL, capture_output=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        reason = result.stderr.decode("utf8", "replace").strip().splitlines()
        raise ValueError(reason[-1] if reason else "Member review unavailable")
    payload = json.loads(result.stdout)
    _require(len(payload) == 33, "Missing checks in detailed review")
    return _ratios(payload)


def _indexed_summary(path):
    """Use the closed interval review for all checks, including gaps and the sampled column ratio."""
    from components.ui import trial_review

    root = trial_review._report_root()
    entry = trial_review._current_sources(root).get(path.parent.name)
    if not entry or "closed" not in entry or path.parents[2].match(_CASES["Trial 1 common"][0]):
        return None
    _require(trial_review._matches({"folder": path}, entry), "Check trial receipt")
    values = {}
    for row in entry["closed"]:
        status = row["status"]
        key = (row["member"], row["check"])
        _require(key not in values, "Duplicate indexed check")
        value = {"WITHIN": "Within", "OVER": "OVER", "REVIEW": "Review", "REFERENCE": "Ref.",
                 "GAP": "Missing data", "NA": "Not installed"}[status]
        if row["ratio"]:
            value += f" {float(row['ratio']):.5f} · {row['location']}"
        values[key] = value
    return dict(values=values, scope="Reviewed · indexed", empty="Unavailable")


def _ratios(payload):
    """Show one maximum per check and retain the available locations for each family."""
    result = {"All": {}, **{k: {} for k in _FAMILY}}
    for item in payload.values():
        family, reference = item["family"], item["reference"]
        title = ("Reference" if reference else "Screen") + " · " + item["title"]
        best = -1.
        for floor, member, ratio in item["samples"]:
            if not math.isfinite(ratio) or ratio < 0:
                raise ValueError(f"Invalid {title}")
            flag = ("Review" if reference else "OVER") if ratio > 1 else "Within"
            cell = f"{flag} {ratio:.5f}"
            if ratio > best:
                result["All"][family, title] = f"{cell} · S{floor} · {member}"
                best = ratio
            if family in _FAMILY:
                key = f"S{floor} · {member}", title
                _require(key not in result[family], "Repeated member result")
                result[family][key] = cell
        _require(best >= 0, "Empty member result")
    _require(len(result["All"]) == len(payload), "Duplicated check")
    return result


class _History:
    """Append-only scan. Close the file after each block, keep extrema only."""
    def __init__(self, data):
        self.path = data / "Member_History.f32"
        index = json.loads((data / "Member_History_Index.json").read_bytes())
        self.columns = index["columns"]
        self.groups = {g["category"]: g for g in index["groups"]}
        if (index["number"] != "float32, little endian, one row per sample" or len(self.groups) != len(index["groups"]) or index["data"] != self.path.name
                or index["step_s"] != .02 or index["first_column"] != "time_s"
                or {k: len(g["members"]) for k, g in self.groups.items()} != _COUNTS):
            raise ValueError("Unexpected member inventory")
        first = 0
        for g in index["groups"]:
            if g["first"] != first or len(set(g["channels"])) != len(g["channels"]):
                raise ValueError("Ambiguous history index")
            first += len(g["channels"]) * len(g["members"])
        if first+1 != self.columns:
            raise ValueError("Wrong history width")
        for key, count in _COUNTS.items():
            ids = self.groups[key]["tags" if key == "WALL" else "members"]
            if len(ids) != count or len(set(ids)) != (750 if key == "BEAM" else count):
                raise ValueError("Incomplete member IDs")
        self.offset = 0
        self.peak = self.at = None
        self.until = None

    def clock(self):
        import numpy as np
        with self.path.open("rb") as f:
            n = f.seek(0, 2) // (4*self.columns)
            if not n:
                return None
            f.seek((n-1)*4*self.columns)
            t = float(np.fromfile(f, "<f4", count=1)[0])
        if not math.isfinite(t) or not 0 <= t <= 7.50001:
            raise ValueError("Invalid history time")
        return t

    def through(self, stop):
        import numpy as np
        if self.until is not None and stop < self.until:
            self.offset, self.peak, self.at, self.until = 0, None, None, None
        with self.path.open("rb") as f:
            f.seek(self.offset)
            while self.until is None or self.until < stop - 1e-6:
                block = np.fromfile(f, "<f4", count=8*self.columns)
                block = block[:len(block)//self.columns*self.columns].reshape(-1, self.columns)
                block = block[block[:, 0] <= stop + 1e-6]
                if not len(block):
                    break
                times = block[:, 0]
                delta = np.diff(times, prepend=self.until if self.until is not None else -.02)
                if (not np.isfinite(block).all() or np.any(delta <= 0) or np.any(delta > .023)
                        or (self.until is None and times[0] != 0)):
                    raise ValueError("Invalid member samples")
                values = np.abs(block[:, 1:])
                indices = values.argmax(axis=0)
                maxima = values.max(axis=0)
                if self.peak is None:
                    self.peak, self.at = maxima, times[indices]
                else:
                    higher = maxima > self.peak
                    self.peak[higher] = maxima[higher]
                    self.at[higher] = times[indices[higher]]
                self.until = float(times[-1])
                self.offset += len(block)*self.columns*4
                if len(block) < 8:
                    break
        if self.until is None:
            raise ValueError("No complete sample")

    def values(self, selected):
        """Absolute peaks grouped by physical frame member or by pier cut."""
        import numpy as np
        out = {}
        for family, title, group, names in _METRICS:
            if selected != "All" and family != selected:
                continue
            g = self.groups[group]
            width = len(g["channels"])
            indices = np.array([g["channels"].index(name) for name in names])
            locations = g["first"] + width*np.arange(len(g["members"]))[:, None] + indices
            peaks = self.peak[locations]
            if selected == "All":
                best = int(peaks.argmax()) // len(names)
                members = [(best, g["members"][best])]
            else:
                winners = {}
                for i, member in enumerate(g["members"]):
                    if member not in winners or peaks[i].max() > peaks[winners[member]].max():
                        winners[member] = i
                members = [(i, m) for m, i in winners.items()]
            for i, member in members:
                index = int(locations[i, peaks[i].argmax()])
                tag = str(g["tags"][i]) if group == "WALL" else str(member)
                key = family, title if selected == "All" else f"{tag} · {title}"
                out[key] = f"{self.peak[index]:,.5g} · {tag} · {self.at[index]:.3f} s"
        return out


class _Reader:
    """All heavy reads on the monitor's single background thread, only for the visible tab."""

    def __init__(self, outputs):
        self.outputs = Path(outputs)
        self.cache = {}

    def _inputs(self, path, label):
        sig = _signature(path)
        old = self.cache.get(label, {})
        if sig != old.get("sig"):
            key = _identity(path, label)
            items = _read_column(path, self.outputs, sig)
            if any(r.family == "FVD" for r in items):
                raise ValueError("Unexpected FVD assignment on M5")
            self.cache[label] = dict(sig=sig, key=key, items=items)
        return self.cache[label]

    def _results(self, path, cache, mode, selected):
        data = path / "NONLINEAR_RC/XY"
        record = data / "Member_History.f32"
        index = data / "Member_History_Index.json"
        if (path / "Failed.json").exists():
            raise ValueError("Incomplete trial")
        if mode == "Completed checks":
            if not (path.parent / "Finished.json").exists():
                return {}
            if selected == "All":
                summary = _indexed_summary(path)
                if summary is not None:
                    return summary
            files = (path.parent / "Finished.json", path / "Completed.json", index, record,
                     path / "SignedCuts/Receipt.json", path / "SignedCuts/Actions.f64")
            stamps = tuple(map(_stamp, files))
            if cache.get("final") != stamps:
                if cache.get("failed") == stamps:
                    raise ValueError(cache["reason"])
                try:
                    checks = _checks(path, data, self.outputs)
                except _ERRORS as exc:
                    cache.update(failed=stamps, reason=str(exc))
                    raise
                if _signature(path) != cache["sig"] or tuple(map(_stamp, files)) != stamps:
                    raise ValueError("Changed during review")
                cache.update(final=stamps, checks=checks)
            return dict(values=cache["checks"][selected], scope="Completed interval", empty="Unavailable")
        if not record.is_file() or not index.is_file():
            return {}
        # A growing file is normal. A replacement, truncation or new index needs a fresh scan.
        version = (_stamp(index), record.stat().st_ino)
        if version != cache.get("version") or record.stat().st_size < cache["history"].offset:
            cache.update(version=version, history=_History(data))
        history = cache["history"]
        return dict(history=history, clock=history.clock())

    def read(self, states, mode, selected, force=False):
        if force:
            self.cache.clear()
        columns, issues, keys = [], [], []
        for label in _CASES:
            col = {"name": label, "state": "Waiting", "empty": "Pending"}
            columns.append(col)
            try:
                path = _folder(self.outputs, label)
                if path is None:
                    if label == "B21" and (self.outputs / "OutriggerBeams/B21/Built.json").is_file():
                        col.update(state="Built · Awaiting setup", items=_built(self.outputs))
                    continue
                prepared = path.parents[1].name == "Prepared"
                col["state"] = "Prepared" if prepared else states.get(path, "Status unknown")
                cache = self._inputs(path, label)
                col["items"] = cache["items"]
                keys.append(cache["key"])
                if not prepared and mode != "Assigned sizes":
                    col.update(self._results(path, cache, mode, selected))
            except _ERRORS as e:
                issues.append(f"{label} · {str(e)[:90]}")
                col["empty"] = "Unavailable"
        if any(k != keys[0] for k in keys):
            issues.append("Different plans or motion files. Response comparison blocked.")
            for col in columns:
                col.update(clock=None, values={}, scope="Mismatch", empty="Check inputs")
        clocks = [col["clock"] for col in columns if col.get("clock") is not None]
        for col in columns:
            if col.get("clock") is None:
                continue
            h = col["history"]
            try:
                h.through(min(clocks) if mode == "Common time" else col["clock"])
                col["values"] = h.values(selected)
                label = "Partial" if h.until < 7.49999 else "Sampled"
                col["scope"] = f"{label} · {h.until:.3f} / 7.500 s"
            except _ERRORS as e:
                issues.append(f"{col['name']} · {str(e)[:90]}")
                col["empty"] = "Unavailable"
        rows = [("Trial status", *(c["state"] for c in columns))]
        if mode != "Assigned sizes":
            rows.append(("Comparison", *(c.get("scope", c["empty"]) for c in columns)))
        rows.append(("S25 · 950 × 1150 zones @ 75 mm", *(
            _link_label(c["items"]) if "items" in c else c["empty"] for c in columns)))
        if mode == "Assigned sizes":
            for row in _rows([c.get("items") for c in columns]):
                lines = [(value or c["empty"]).splitlines() for c, value in zip(columns, row.values)]
                for i, cells in enumerate(zip_longest(*lines, fillvalue="")):
                    rows.append(("" if i else f"{row.family} · {row.where}", *cells))
        else:
            rows.append(("FVD", *("Not installed" if "items" in c else c["empty"] for c in columns)))
            for title, describe in (("S13 / S25 · 950 × 1150", _receiver_label), ("Brace · Total", _brace_label)):
                rows.append((title, *(describe(c["items"]) if "items" in c else c["empty"] for c in columns)))
            metrics = dict.fromkeys(k for c in columns for k in c.get("values", {}))
            if selected == "All" and mode in _MODES[:2]:
                metrics.update(((family, title), None) for family, title, *_ in _METRICS)
            for k in metrics:
                rows.append((" · ".join(k), *(c["values"].get(k, "Unavailable") if c.get("values")
                                               else c["empty"] for c in columns)))
        return rows, "   |   ".join(issues)


_NOTES = {
    "Common time": "Shortest available elapsed history, excluding pending cases. Absolute component peak · member or cut · elapsed time. Samples can miss peaks.",
    "Latest per trial": "Each available history ends at its own time. Absolute component peak · member or cut · elapsed time. Samples can miss peaks.",
    "Assigned sizes": "Section dimensions in mm with counts per storey. Links count reinforcement zones on 950 × 1150 receivers only.",
    "Completed checks": "All includes the indexed reviews and gaps. Select a family for recorded ratios by storey and member. OVER marks a screen above 1. Review marks a reference above 1.",
}


def _pair_report(extension):
    """Bind the archived pair to the existing closed checks, without reading live run folders."""
    from components.ui import damper_review, plate_comparison, trial_review

    root = trial_review._report_root()
    folder = root / "REVIEW_50"
    pair = _read(folder / "GorkhaXY.json", damper_review._index(folder)["GorkhaXY.json"])
    variants = {"L5R40": "L5R40", "OutriggerBeamsT1": "Original"}
    _require(pair["status"] == "DIAGNOSTIC_COMPARED" and pair["pending"] == []
             and sorted(pair["jobs"]) == sorted(study + "_" + _RUN for study in variants)
             and set(pair["inputs"]) == set(pair["runs"]) == set(variants), "Review 50 comparison")
    sources = trial_review._sources(root)
    for study, variant in variants.items():
        job = study + "_" + _RUN
        entry, card, run = sources[job], pair["inputs"][study], pair["runs"][study]
        _require("closed" in entry and entry["variant"] == variant and entry["run"] == _RUN
                 and card["job"] == run["job"] == job and run["relaxed_steps"] == 0
                 and (card["event"], card["start_s"], card["duration_s"]) == ("Gorkha", 41.785, 7.5)
                 and all(card[k] == entry[k] for k in ("identity_sha256", "inputs_sha256", "model_sha256"))
                 and all(run[k] == entry[k] for k in ("identity_sha256", "finished_sha256", "completed_sha256",
                                                      "model_sha256", "member_sha256"))
                 and all(run[k] == int(entry[k]) for k in ("states", "samples")), f"{variant} pair receipt")
    return plate_comparison._review_report(root / "REVIEW_40", 50, extension)


def _open_pair_report(parent, extension):
    import os
    from tkinter import messagebox

    title = "Review 50 · M5 Gorkha XY"
    try:
        path = _pair_report(extension)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        return messagebox.showerror(title, f"The paired report is missing or could not be verified.\n"
                                    f"Check the Review 50 files and REPORTS/INDEX.csv.\n\n{exc}", parent=parent)
    try:
        os.startfile(str(path))
    except (OSError, AttributeError) as exc:
        messagebox.showerror(title, f"Could not open the verified report.\n{path}\n\n{exc}", parent=parent)


def _open_b21_report(parent, extension):
    import os
    from tkinter import messagebox
    from components.ui import trial_review

    try:
        os.startfile(str(trial_review._b21_report(extension)))
    except (OSError, AttributeError, ValueError, KeyError, TypeError, csv.Error) as exc:
        messagebox.showerror("Review 52 · M5 B21", f"Check the indexed B21 report.\n{exc}", parent=parent)


class Members:
    """Compare M5 cases without launching or controlling them. [REF docs/source/components/ui/trial_gorkha.py.md]"""

    def __init__(self, book, outputs, pool):
        from tkinter import ttk
        self.reader = _Reader(outputs)
        self.book, self.pool, self.states = book, pool, {}
        self.poll = self.future = None
        self.displayed = []
        self.box = box = ttk.Frame(book, padding=5)
        tools = ttk.Frame(box)
        tools.pack(fill="x", pady=(0, 4))
        ttk.Label(tools, text="Gorkha XY · M5 · 41.785–49.285 s", foreground="#09576b").pack(side="left")
        self.mode = ttk.Combobox(tools, values=_MODES, state="readonly", width=20)
        self.mode.current(0)
        self.mode.pack(side="left", padx=12)
        self.family = ttk.Combobox(tools, values=("All", *_FAMILY),
                                   state="readonly", width=17)
        self.family.current(0)
        self.family.pack(side="left")
        for control in (self.family, self.mode):
            control.bind("<<ComboboxSelected>>", self._change)
        self.status = ttk.Label(tools, foreground="#09576b")
        self.status.pack(side="left", padx=10)
        self.hold = ttk.Label(tools, foreground="#8d4100")
        self.hold.pack(side="right")
        pair = ttk.Frame(box)
        pair.pack(fill="x", pady=(0, 4))
        ttk.Label(pair, text="Review 50 · L5R40 and Trial 1 original only", foreground="#09576b").pack(side="left")
        for label, ext in (("Pair Excel", "xlsx"), ("Pair Word", "docx")):
            ttk.Button(pair, text=label, command=lambda e=ext: _open_pair_report(box, e)).pack(side="left", padx=4)
        ttk.Label(pair, text="Review 52 · B21 separately", foreground="#09576b").pack(side="left", padx=6)
        for label, ext in (("B21 Excel", "xlsx"), ("B21 Word", "docx")):
            ttk.Button(pair, text=label, command=lambda e=ext: _open_b21_report(box, e)).pack(side="left", padx=4)
        ttk.Label(box, text="B21 needs a completed Trial 1 common run to isolate the brace and link changes. "
                  "Original and L5R40 use different reinforcement.", foreground="#8d4100").pack(anchor="w")
        self.warning = ttk.Label(box, foreground="#8d4100", wraplength=1140)
        self.warning.pack(fill="x")
        self.note = ttk.Label(box, wraplength=1140)
        self.note.pack(side="bottom", fill="x", pady=(4, 0))
        self.detail = ttk.Label(box, foreground="#09576b", wraplength=1140)
        self.detail.pack(side="bottom", fill="x", pady=(4, 0))
        self.grid = grid = ttk.Treeview(box, columns=("Member", *_CASES), show="headings")
        for c in grid["columns"]:
            grid.heading(c, text="Member / check" if c == "Member" else c)
            grid.column(c, width=320 if c == "Member" else 250, minwidth=145,
                        anchor="w" if c == "Member" else "center")
        for tag, bg in (("over", "#fbd9d4"), ("review", "#fff0cb"), ("stripe", "#edf5f9"), ("info", "#dcedf3")):
            grid.tag_configure(tag, background=bg)
        for side, axis, view in (("bottom", "x", grid.xview), ("right", "y", grid.yview)):
            bar = ttk.Scrollbar(box, orient="horizontal" if axis == "x" else "vertical", command=view)
            bar.pack(side=side, fill=axis)
            grid.configure(**{axis+"scrollcommand": bar.set})
        grid.pack(fill="both", expand=True)
        grid.bind("<<TreeviewSelect>>", self._describe)
        box.bind("<Destroy>", self._close, add="+")
        book.bind("<<NotebookTabChanged>>", lambda e: self.follow(self.states), add="+")

    def checks(self):
        """Show the completed column summaries. [REF docs/source/components/ui/trial_gorkha.py.md]"""
        self.mode.set("Completed checks")
        self.family.set("All")
        self._change()

    def _change(self, event=None):
        self.grid.delete(*self.grid.get_children())
        self.displayed = []
        self.detail.configure(text="")
        self.follow(self.states)

    def _describe(self, event=None):
        chosen = self.grid.selection()
        if not chosen:
            return self.detail.configure(text="")
        title, *cells = self.grid.item(chosen[0], "values")
        self.detail.configure(text=title + "   |   " + "   ·   ".join(
            f"{name} {value}" for name, value in zip(_CASES, cells) if value))

    def follow(self, states, force=False):
        """Recheck only the selected panel. [REF docs/source/components/ui/trial_gorkha.py.md]"""
        self.states = states
        if self.book.select() != str(self.box):
            return
        held = (self.reader.outputs / "Study42/Trials/PAUSE_STARTS").is_file()
        self.hold.configure(text="L5R40 · New starts held" if held else "")
        mode = self.mode.get()
        self.note.configure(text=_NOTES[mode])
        self.family.configure(state="disabled" if mode == "Assigned sizes" else "readonly")
        if self.future is None:
            self.status.configure(text="Reading saved files…")
            key = mode, self.family.get()
            self.future = self.pool.submit(self.reader.read, states, *key, force)
            self._collect(key)

    def _collect(self, key):
        if not self.future.done():
            self.poll = self.box.after(200, self._collect, key)
            return
        job, self.future, self.poll = self.future, None, None
        if key != (self.mode.get(), self.family.get()):
            self.follow(self.states)
            return
        try:
            rows, warning = job.result()
        except _ERRORS as e:
            rows, warning = [], f"Comparison unavailable · {e}"
        self.warning.configure(text=warning)
        self.status.configure(text=f"{len(rows)} rows")
        grid = self.grid
        for j, row in enumerate(rows):
            if j < len(self.displayed) and self.displayed[j] == row:
                continue
            tag = "info" if j < 3 else "stripe" if j % 2 else ""
            if any(v.startswith("OVER ") for v in row[1:]):
                tag = "over"
            elif any(v.startswith(("Review ", "Missing data")) for v in row[1:]):
                tag = "review"
            if j >= len(self.displayed):
                grid.insert("", "end", iid=str(j), values=row, tags=(tag,))
            else:
                grid.item(str(j), values=row, tags=(tag,))
        for j in range(len(rows), len(self.displayed)):
            grid.delete(str(j))
        self.displayed = rows
        self._describe()

    def _close(self, event):
        if event.widget is self.box:
            if self.poll:
                self.box.after_cancel(self.poll)
            if self.future:
                self.future.cancel()
