"""Live, read-only stress and pilot monitor. [REF stress_tab.py.md]"""

import csv
import hashlib
import json
import math
import os
import time

if __package__:
    from .m6_fitted_review import local_report
else:
    from m6_fitted_review import local_report


def reversal_file(root):
    return local_report(root / "Reversal/Review.html")


def nodal_file(root):
    return local_report(root / "NodePhases/Review.html")


def _phase_line(folder):
    """Read small receipts only. Phase inventories overlap, so show separate counts."""
    names = ("Openings", "Walls", "Building")
    if (folder / "CaptureFailure.json").is_file():
        return "Review capture"
    report = folder / "Report.json"
    final = report.is_file()
    if final:
        data = read(report)
        stages = data["phases"]
        if "active_fvds" in data:
            devices = data["active_fvds"]
        else:
            # The first audit kept device tags in the digest-checked capture.
            raw = (folder / "Capture.json").read_bytes()
            if hashlib.sha256(raw).hexdigest() != data["capture_sha256"]:
                raise ValueError("Changed capture")
            tags = json.loads(raw)["scope"]["active_fvd_tags"]
            if len(set(tags)) != len(tags) or any(type(t) is not int for t in tags):
                raise ValueError("Invalid FVD list")
            devices = len(tags)
        if len(stages) != len(names) or type(devices) is not int or devices <= 0:
            raise ValueError("Invalid preload receipt")
    else:
        stages = []
        for j, name in enumerate(names, 1):
            path = folder / f"{j}_{name}.json"
            if not path.is_file():
                break
            stages.append(read(path))
    counts = []
    for j, row in enumerate(stages, 1):
        if (
            row["phase"] != j
            or row["name"] != names[j - 1]
            or type(row["nodes"]) is not int
            or row["nodes"] <= 0
            or type(row["failures"]) is not int
            or not 0 <= row["failures"] <= row["nodes"]
        ):
            raise ValueError("Invalid phase receipt")
        label = ("opening nodes", "wall nodes", "building nodes")[j - 1]
        counts.append(f"{row['nodes']:,} {label}")
    if not counts:
        return "Waiting for phases"
    if any(row["failures"] for row in stages) or (
        final and data["status"] != "SCREEN_COMPLETE"
    ):
        state = "Review"
    else:
        state = "Screened" if final else "Pending"
    text = f"{state} {len(stages)}/3 · " + " · ".join(counts)
    return text + (f" · {devices} FVDs" if final else "")


def nodal_status(root):
    """Report each preload study independently, even during a partial write."""
    lines = []
    key_active = (
        "InvertedCommon"
        if (root / "NodePhases/InvertedCommon").is_dir()
        else "Inverted"
    )
    apex = (root / "NodePhases" / key_active).is_dir()
    for key in (key_active,) if apex else ("Audit", "Selected"):
        path = root / "NodePhases" / key
        try:
            if not path.is_dir():
                continue
            if path.resolve() != path.absolute():
                raise ValueError("Unexpected study path")
            status = _phase_line(path)
        except (OSError, KeyError, ValueError, TypeError, RuntimeError):
            status = "Check files"
        lines.append(f"{key} · {status}")
    if apex:
        clocks = []
        for axis in ("XY", "YX"):
            folder = root / "NodePhases" / (key_active + "Dynamic1") / axis
            report = folder / "Report.json"
            try:
                if report.is_file():
                    doc = read(report)
                    if (
                        doc["changed"]
                        or doc["axis"] != axis
                        or doc["selection"]["selected"] != "Inverted"
                        or doc["full_record"]
                        or len(doc["rows"]) != 3
                    ):
                        raise ValueError("Check pilot")
                    state = f"{float(doc['rows'][-1]['t']):.3f} s"
                else:
                    state = "pending"
            except (ValueError, KeyError, OSError, TypeError):
                state = "review"
            clocks.append(f"{axis} {state}")
        lines.append(
            "Inverted V tower pilots · "
            + " · ".join(clocks)
            + " · Full histories unverified"
        )
    return "\n".join(lines) or "Waiting for nodal preload checks"


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    if not path.is_file():
        return []
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def last_scan(path):
    """Read the last newline-terminated wall station, even during a partial append."""
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        header = stream.readline()
        start = stream.tell()
        end = stream.seek(0, os.SEEK_END)
        stream.seek(max(start, end - 4096))
        tail = stream.read().rsplit(b"\n", 1)
    if len(tail) < 2 or not tail[0]:
        return None
    line = tail[0].splitlines()[-1]
    scan = next(csv.DictReader([header.decode(), line.decode()]))
    t = float(scan["time_s"])
    if t < 0 or not math.isfinite(t):
        raise ValueError("Invalid scan clock")
    return t, scan["passed"] == "True"


def final_status(r, group):
    replay = group.endswith("Replay") or "replay_identical" in r
    if r["complete"] is not True or r.get("failure"):
        return "Replay stopped" if replay else "Review"
    if r["balanced"] is not True or abs(r["accepted_s"] - r["through_s"]) >= 1e-9:
        return "Review"
    if not replay:
        return "Local complete"
    source = r.get("replay_source_sha256")
    if (
        not source
        or len(source) != 64
        or not r.get("sha256")
        or "replay_identical" not in r
    ):
        return "Review"
    if r["replay_identical"] is True and source == r.get("sha256"):
        return "Hash matches"
    return "Hash differs"


def reversal_case(folder, axis, divisions):
    report = folder / "Report.json"
    progress = folder / "Progress.json"
    final = report.is_file()
    if not final and not progress.is_file():
        scan = last_scan(folder / "Wall_Scan.csv")
        if not scan:
            return ("Waiting", "—", "—", "—", "—")
        return (
            "Scan only" if scan[1] else "Review",
            f"{scan[0]:.8g} / —",
            "—",
            "—",
            "—",
        )
    r = read(report if final else progress)
    if (
        r["axis"] != axis
        or r["divisions"] != divisions
        or r.get("dt_s", 0.01 / divisions) != 0.01 / divisions
    ):
        raise ValueError("Mismatched case")
    t, target = r["accepted_s"], r["through_s"]
    if final:
        state = final_status(r, folder.parent.name)
    else:
        state = {"DYNAMIC": "Dynamic", "GRAVITY": "Gravity", "STOPPED": "Review"}.get(
            r["status"], "Check files"
        )
        scan = last_scan(folder / "Wall_Scan.csv")
        if scan:
            t = max(t, scan[0])
            if not scan[1]:
                state = "Review"
        # The last writer may have exited before it could publish a final report.
        updated = progress.stat().st_mtime
        if scan:
            updated = max(updated, (folder / "Wall_Scan.csv").stat().st_mtime)
        if state in ("Dynamic", "Gravity") and time.time() - updated > 120:
            state = "No update >2 min"
    if not (
        target > 0
        and t <= target + 1e-9
        and all(
            math.isfinite(v) and v >= 0
            for v in (t, target, r["peak_drift_pct"], r["elapsed_s"], r["retries"])
        )
    ):
        raise ValueError("Invalid local results")
    return (
        state,
        f"{t:.8g} / {target:g}",
        f"{r['peak_drift_pct']:.4f}",
        r["retries"],
        f"{r['elapsed_s']:.1f}",
    )


def reversal_rows(root):
    """Latest group first. A missing or malformed receipt cannot hide other cases."""
    records = []
    groups = sorted(
        (root / "KobeReversal").glob("*/"),
        key=lambda p: p.stat().st_mtime_ns,
        reverse=True,
    )
    for group in groups:
        archived = (root / "KobeReversal/Corrected").is_dir() and group.name not in {
            "Corrected",
            "MotionBoth",
            "MotionRepeat",
        }
        for divisions in (64, 32, 16, 8, 4, 2, 1):
            for axis in ("XY", "YX"):
                folder = group / f"{axis}_{divisions}"
                if not folder.is_dir() or folder.resolve() != folder.absolute():
                    continue
                try:
                    result = reversal_case(folder, axis, divisions)
                except (
                    OSError,
                    KeyError,
                    IndexError,
                    TypeError,
                    ValueError,
                    csv.Error,
                    StopIteration,
                ):
                    result = ("Check files", "—", "—", "—", "—")
                records.append(
                    (
                        (
                            ("Old · " if archived else "") + group.name,
                            f"{axis} · {10 / divisions:g}",
                            *result,
                        ),
                        folder,
                    )
                )
    return records


def active(pid, axis, count, *, layout="M6", inverted=False, half=False, midpoint=None):
    import psutil

    try:
        args = psutil.Process(int(pid)).cmdline()
        i = args.index("layout_native")
        tail = args[i + 1 :]
        flags = {
            "--inverted": inverted,
            "--pilot-half": half,
            "--terminal-audit": midpoint is not None,
            "--upper-arm-release": midpoint is True,
        }
        if any(tail.count(flag) != int(present) for flag, present in flags.items()):
            return False
        remaining = [arg for arg in tail if arg not in flags]
        return remaining == [layout, axis, "--pilot-steps", str(count)]
    except (psutil.Error, TypeError, ValueError):
        return False


def pilot(path, *, inverted=False, layout="M6"):
    p = read(path / "Progress.json")
    trial = read(path / "Trial.json")
    axis = p["orientation"]
    count = trial["bounded_intervals"]
    plan = path.parents[1 if layout == "M6" else 2].name
    suffix = ""
    midpoint = None
    if "midpoint" in trial:
        midpoint = trial["midpoint"]["released"]
        if type(midpoint) is not bool or not inverted or layout != "M6":
            raise ValueError("Invalid midpoint pilot")
        suffix = "_ReleasedUpperArm" if midpoint else "_UpperArmControl"
    if (
        axis != path.name
        or axis not in ("XY", "YX")
        or trial.get("scope", "M6") != layout
        or (trial.get("device_layout") == "Inverted") != inverted
        or plan not in {f"Adaptive_{count}{suffix}", f"Half_{count}{suffix}"}
    ):
        raise ValueError("Mismatched tower pilot")
    state = p["status"]
    stopped = path / "Runtime_Stop.json"
    if stopped.is_file():
        state = read(stopped)["status"]
    elif state == "BOUNDED SOLVER COMPLETE":
        state = "Pilot complete"
        if midpoint is not None:
            result = read(path / "Terminal/Report.json")
            if (
                result["released"] is not midpoint
                or result["nodes"] != 20755
                or result["equations"] != 74100
                or not math.isclose(
                    result["time_s"], p["accepted_s"], rel_tol=0, abs_tol=1e-9
                )
            ):
                raise ValueError("Unmatched terminal audit")
    elif state != "FAILED" and not active(
        p.get("worker_pid"),
        axis,
        count,
        layout=layout,
        inverted=inverted,
        half=plan.startswith("Half_"),
        midpoint=midpoint,
    ):
        state = "Inactive · check log"
    walls = rows(path / "Wall_Scan.csv")
    beams = rows(path / "Coupling_Scan.csv")
    scanned = min(len(walls), len(beams))
    if any(r["passed"] != "True" for r in walls) or any(
        r["balanced"] != "True" for r in beams
    ):
        state = "Review scan"
    elif (
        state == "Pilot complete"
        and trial.get("wall_coupling_scan")
        and not (
            len(walls) == len(beams) == p["accepted_states"]
            and all(
                w["time_s"] == b["time_s"]
                and int(w["vectors"]) == 119000
                and int(b["openings"]) == 100
                for w, b in zip(walls, beams, strict=True)
            )
        )
    ):
        state = "Incomplete scan"
    jump = max((float(w["max_stress_change_kPa"]) for w in walls), default=None)
    label = "Inverted V / " if inverted else ""
    if inverted and trial.get("nominal"):
        cd = trial["nominal"]
        from .inverted_design import COMMON

        label = f"{'Earlier' if cd != COMMON else 'IV'} C{cd} / "
    return (
        f"{layout} {axis}" if inverted else axis,
        label + plan.replace("_", " "),
        state,
        f"{p['accepted_s']:.4f} / {count / 100:.3f}",
        scanned or "—",
        f"{jump:.4g}" if jump is not None else "—",
        p.get("failed_attempts", "—"),
    )


def apex_line(folder, report):
    """Latest common 10 ms knot, excluding any rows beyond the accepted clock."""
    trial = read(folder / "Trial.json")
    progress = read(folder / "Progress.json")
    axis = folder.name
    if not (
        trial["scope"] == "M6"
        and trial["device_layout"] == "Inverted"
        and trial["selection_sha256"] == report["schedule"]
        and trial["model_sha256"] == report["model"]
        and progress["orientation"] == axis
    ):
        raise ValueError("Different pilot")
    clock = float(progress["accepted_s"])
    if not 0 <= clock <= 7.00000001:
        raise ValueError("Invalid pilot time")
    idx = math.floor(clock * 100 + 1e-7)
    t = idx / 100
    matches = [
        r for r in rows(folder / "Apex4860.csv") if abs(float(r["time_s"]) - t) < 1e-9
    ]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate apex knot")
    row = matches[0]
    force = float(row["apex_Fz_kN"])
    vertical = (
        -sum(float(row[f"{tag}_F_kN"]) for tag in (105009, 105010))
        * 3.8
        / math.hypot(3, 3.8)
    )
    local = float(report["cases"][axis]["signed_kN"][idx][2])
    if not (abs(force - vertical) < 1e-7 and math.isfinite(local)):
        raise ValueError("Unverified vertical action")
    return f"{axis} {t:.2f} s   {force:+.2f} / {local:+.2f}"


def apex_summary(trials, data):
    path = data / "NodePhases/Interface.json"
    if not path.is_file():
        return ""
    try:
        report = read(path)
        lines = [
            apex_line(folder, report)
            for _, folder in trials
            if folder.parents[1].name == "Adaptive_700"
            and folder.parents[4].name == "Inverted"
            and (folder / "Apex4860.csv").is_file()
        ]
        return (
            "4860   ·   Tower / moving cut (kN)      " + "      ".join(sorted(lines))
            if lines
            else ""
        )
    except (IndexError, KeyError, TypeError, ValueError, OSError, csv.Error):
        return "4860   ·   Check pilot receipts and common times"


def snapshot(fitted):
    data = fitted.parent / "Joint_Review/Consistency"
    sha = read(data / "PatchedQuad.json")["native_module_sha256"]
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("Invalid build")
    pilots = []
    for inverted, group in ((True, fitted / "Inverted"), (False, fitted)):
        root = group / "Verification" / sha
        for layout in ("M2", "M4", "M6") if inverted else ("M6",):
            kind = "Cube" if layout == "M6" else f"Layouts/{layout}"
            for p in root.glob(f"*/{kind}/*/Progress.json"):
                if (p.parent / "Trial.json").is_file() and p.resolve() == p.absolute():
                    pilots.append((p.stat().st_mtime_ns, p.parent, layout, inverted))
    trials = []
    for _, folder, layout, inverted in sorted(pilots, reverse=True):
        try:
            result = pilot(folder, layout=layout, inverted=inverted)
        except (OSError, KeyError, TypeError, ValueError, csv.Error):
            result = (
                f"{layout} {folder.name}",
                "Inverted V" if inverted else "Earlier",
                "Check files",
                "-",
                "-",
                "-",
                "-",
            )
        trials.append((result, folder))
    cases = []
    for p in sorted((data / "Core").glob("*/Report.json")):
        r = read(p)
        w, b = rows(p.parent / "Wall_Scan.csv"), rows(p.parent / "Coupling_Scan.csv")
        valid = (
            r["status"] == "CORE_CHECK_COMPLETE"
            and r["verified_steps"] == 4
            and r["runtime"]["pyd_sha256"] == sha
            and len(w) == len(b) == 5
            and all(
                x["passed"] == y["balanced"] == "True"
                and x["time_s"] == y["time_s"]
                and int(x["wall_nodes"]) == 4662
                and int(x["vectors"]) == 119000
                and int(y["openings"]) == 100
                and int(y["nodes"]) == 1000
                for x, y in zip(w, b, strict=True)
            )
        )
        info = r["input"]
        cases.append(
            (
                (
                    info["event"],
                    info["orientation"],
                    "Checked" if valid else "Review",
                    f"{info['dt_s'] * r['peak_knot']:.3f}",
                    r["verified_steps"],
                    f"{max(float(x['max_stress_change_kPa']) for x in w):.3g}"
                    if w
                    else "—",
                    f"{r['force_kN']:.3g}",
                    f"{r['elapsed_s']:.1f}",
                ),
                p.parent,
            )
        )
    return trials, cases


def stress_tab(tabs, fitted, resolve):
    import tkinter as tk
    from tkinter import ttk

    data = fitted.parent / "Joint_Review/Consistency"
    frame = ttk.Frame(tabs, padding=10)
    tabs.add(frame, text="  Live stress checks  ")
    tabs.select(frame)
    heading = ttk.Frame(frame)
    heading.pack(fill="x")
    ttk.Label(
        heading,
        text="M6 Kobe   ·   Prescribed storey 13 drift   ·   Local wall and beams",
        font=("Segoe UI", 12, "bold"),
        foreground="#164863",
    ).pack(side="left")
    group = ttk.Combobox(heading, width=20, state="readonly")
    group.pack(side="right")
    groups_all = "All groups"
    group.set(groups_all)
    total = ttk.Label(heading)
    total.pack(side="right", padx=6)
    folders = {}

    preload = ttk.Frame(frame)
    preload.pack(fill="x", pady=(3, 2))

    def open_nodes():
        report = nodal_file(data)
        if report:
            os.startfile(report)

    nodes = ttk.Button(
        preload, text="Nodes + FVDs", command=open_nodes, state="disabled"
    )
    nodes.pack(side="left", padx=(0, 8))

    def open_layouts():
        page = local_report(data / "NodePhases/Layouts.html")
        if page:
            os.startfile(page)

    layouts = ttk.Button(
        preload, text="3D layouts", command=open_layouts, state="disabled"
    )
    layouts.pack(side="left", padx=(0, 8))

    def open_inverted():
        report = local_report(data / "NodePhases/Inverted.html")
        if report:
            os.startfile(report)

    inverted = ttk.Button(
        preload, text="FVD sizing and joints", command=open_inverted, state="disabled"
    )
    inverted.pack(side="left", padx=(0, 8))
    phases = ttk.Label(preload, foreground="#164863", justify="left")
    phases.pack(side="left")

    def grid(head, widths, height):
        area = ttk.Frame(frame)
        area.pack(fill="x", pady=3)
        table = ttk.Treeview(
            area, columns=head, show="headings", height=height, selectmode="browse"
        )
        for c, w in zip(head, widths, strict=True):
            table.heading(c, text=c)
            table.column(c, width=w, anchor="center")
        table.tag_configure("ok", background="#e1f5f1")
        table.tag_configure("review", background="#fff1dc")
        scroll = ttk.Scrollbar(area, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(side="left", fill="x", expand=True)

        def open_row(event):
            iid = table.identify_row(event.y)
            if iid:
                os.startfile(folders[table][table.index(iid)])

        table.bind("<Double-1>", open_row)
        return table

    local = grid(
        (
            "Group",
            "Axis · max ms",
            "Last report",
            "Last / target s",
            "Peak drift %",
            "Retries",
            "Elapsed s",
        ),
        (135, 106, 132, 148, 110, 68, 88),
        4,
    )
    ttk.Label(
        frame,
        text="MotionRepeat repeats MotionBoth with moving cut boundaries. Corrected holds the feet fixed. Double-click a row for its files.",
    ).pack(anchor="w")
    tower = grid(
        (
            "Case",
            "Step plan",
            "Tower pilot",
            "Accepted / target s",
            "Scans¹",
            "Jump kPa",
            "Retries",
        ),
        (75, 176, 175, 132, 70, 94, 62),
        3,
    )
    ttk.Label(
        frame,
        text="¹ Tower scans include gravity. Check accepted time before comparing with a local model. Pilots cover only part of Kobe.",
    ).pack(anchor="w")
    apex_display = ttk.Label(frame, foreground="#164863", font=("Segoe UI", 10, "bold"))
    apex_display.pack(anchor="w")
    status = ttk.Label(frame, font=("Segoe UI", 11, "bold"))
    status.pack(anchor="w", pady=(4, 0))
    core = grid(
        (
            "Event",
            "Case",
            "Core only",
            "Peak s",
            "Steps",
            "Jump kPa",
            "Residual kN",
            "Run s",
        ),
        (138, 60, 105, 83, 54, 94, 100, 60),
        4,
    )
    lookup = ttk.Frame(frame)
    lookup.pack(fill="x", pady=4)
    ttk.Label(lookup, text="Node").pack(side="left")
    node = tk.StringVar(value="3967")
    entry = ttk.Entry(lookup, textvariable=node, width=8)
    entry.pack(side="left", padx=6)
    details = ttk.Label(lookup)

    def find(*_):
        result = "Outside the core inventory"
        if node.get().strip() in {"4860", "1204", "1208"}:
            details.config(
                text="3–BC   ·   Feet 1204 and 1208   ·   Beam 4860   ·   FVDs 105009 / 105010"
            )
            return
        for r in rows(data / "Core/06_XY/Scan_Nodes.csv"):
            if r["node"] == node.get().strip():
                result = f"Wall elements   {r['wall_elements'] or '—'}      Coupling openings   {r['opening_ids'] or '—'}"
                break
        details.config(text=result)

    entry.bind("<Return>", find)
    ttk.Button(lookup, text="Find connections", command=find).pack(side="left")
    details.pack(side="left", padx=10)
    find()
    ttk.Label(
        frame,
        foreground="#88410b",
        text="Core checks cover four steps. Wall jump measures stress change at fixed strain. Tower accuracy remains unverified.",
    ).pack(anchor="w")
    bar = ttk.Frame(frame)
    bar.pack(fill="x", pady=6)

    def open_report():
        report = resolve()
        if report:
            os.startfile(report)

    button = ttk.Button(bar, text="Stress report", command=open_report)
    button.pack(side="left")

    def open_reversal():
        opening = reversal_file(data)
        if opening:
            os.startfile(opening)

    reversal = ttk.Button(
        bar, text="Opening 462", command=open_reversal, state="disabled"
    )
    reversal.pack(side="left", padx=(6, 0))

    def open_interface():
        page = local_report(data / "NodePhases/Interface.html")
        if page:
            os.startfile(page)

    interface = ttk.Button(
        bar, text="4860 and stiffness", command=open_interface, state="disabled"
    )
    interface.pack(side="left", padx=(6, 0))
    ttk.Button(bar, text="All evidence", command=lambda: os.startfile(data)).pack(
        side="left", padx=6
    )
    updated = ttk.Label(bar)
    updated.pack(side="right")

    def render(table, records):
        view = table.yview()[0]
        table.delete(*table.get_children())
        folders[table] = [path for _, path in records]
        for row, _ in records:
            tag = (
                "ok"
                if row[2]
                in {"Checked", "Pilot complete", "Local complete", "Hash matches"}
                else "review"
            )
            table.insert("", "end", values=row, tags=(tag,))
        table.yview_moveto(view)

    def show_local(event=None):
        selected = group.get()
        visible = [
            (row, path)
            for row, path in records
            if selected == groups_all or row[0] == selected
        ]
        total.config(text=f"{len(visible)} cases")
        render(local, visible)
        if event:
            local.yview_moveto(0)

    records = []
    group.bind("<<ComboboxSelected>>", show_local)

    def tick():
        nonlocal records
        interface.config(
            state="normal"
            if local_report(data / "NodePhases/Interface.html")
            else "disabled"
        )
        layouts.config(
            state="normal"
            if local_report(data / "NodePhases/Layouts.html")
            else "disabled"
        )
        inverted.config(
            state="normal"
            if local_report(data / "NodePhases/Inverted.html")
            else "disabled"
        )
        nodes.config(
            state="normal" if nodal_file(data) else "disabled",
            text="Earlier trials"
            if (data / "NodePhases/Inverted.html").is_file()
            else "Nodes + FVDs",
        )
        phases.config(text=nodal_status(data))
        try:
            reversal.config(state="normal" if reversal_file(data) else "disabled")
            records = reversal_rows(data)
        except OSError:
            records = []
        choices = tuple(dict.fromkeys([groups_all, *(row[0] for row, _ in records)]))
        if group.get() not in choices:
            group.set(groups_all)
        group.config(values=choices)
        show_local()
        try:
            trials, cases = snapshot(fitted)
            apex_display.config(text=apex_summary(trials, data))
            render(tower, trials)
            render(core, cases)
            count = sum(r[2] == "Checked" for r, _ in cases)
            status.config(
                text=f"{count} / 16 core checks passed   ·   4,662 wall nodes   ·   1,000 coupling nodes   ·   100 openings"
            )
            button.config(state="normal" if resolve() else "disabled")
            updated.config(text=time.strftime("Updated %H:%M:%S   ·   every 5 s"))
        except (OSError, KeyError, TypeError, ValueError, csv.Error):
            apex_display.config(text="")
            updated.config(text="Waiting for complete evidence files")
        frame.after(5000, tick)

    tick()
    return frame
