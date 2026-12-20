"""Live, read-only stress and pilot monitor. [REF stress_tab.py.md]"""

import csv
import json
import os
import time


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    if not path.is_file():
        return []
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def active(pid, axis, count):
    import psutil

    try:
        args = psutil.Process(int(pid)).cmdline()
        i = args.index("layout_native")
        return args[i + 1 : i + 5] == ["M6", axis, "--pilot-steps", str(count)]
    except (psutil.Error, TypeError, ValueError):
        return False


def pilot(path):
    p = read(path / "Progress.json")
    trial = read(path / "Trial.json")
    axis = p["orientation"]
    count = trial["bounded_intervals"]
    state = p["status"]
    stopped = path / "Runtime_Stop.json"
    if stopped.is_file():
        state = read(stopped)["status"]
    elif state == "BOUNDED SOLVER COMPLETE":
        state = "Pilot complete"
    elif state != "FAILED" and not active(p.get("worker_pid"), axis, count):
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
    return (
        axis,
        path.parents[1].name.replace("_", " "),
        state,
        f"{p['accepted_s']:.4f} / {count / 100:.3f}",
        scanned or "—",
        f"{jump:.4g}" if jump is not None else "—",
        p.get("failed_attempts", "—"),
    )


def snapshot(fitted):
    data = fitted.parent / "Joint_Review/Consistency"
    sha = read(data / "PatchedQuad.json")["native_module_sha256"]
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("Invalid build")
    pilots = sorted(
        (fitted / "Verification" / sha).glob("*/Cube/*/Progress.json"),
        key=lambda p: p.stat().st_mtime_ns,
        reverse=True,
    )
    trials = [
        (pilot(p.parent), p.parent)
        for p in pilots
        if (p.parent / "Trial.json").is_file()
    ]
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
    title = ttk.Label(frame, font=("Segoe UI", 12, "bold"), foreground="#164863")
    title.pack(anchor="w")

    def grid(head, widths, height):
        table = ttk.Treeview(
            frame, columns=head, show="headings", height=height, selectmode="browse"
        )
        for c, w in zip(head, widths, strict=True):
            table.heading(c, text=c)
            table.column(c, width=w, anchor="center")
        table.tag_configure("ok", background="#e1f5f1")
        table.tag_configure("review", background="#fff1dc")
        table.pack(fill="x", pady=4)
        return table

    tower = grid(
        (
            "Case",
            "Step plan",
            "Full tower pilot",
            "Accepted / target s",
            "Scans¹",
            "Jump kPa",
            "Retries",
        ),
        (56, 106, 205, 132, 70, 94, 62),
        7,
    )
    ttk.Label(
        frame,
        text="¹ Includes gravity. A dash means no full scan yet. Earlier pilots monitored only the junction. Double-click any row for files.",
    ).pack(anchor="w")
    status = ttk.Label(frame, font=("Segoe UI", 11, "bold"))
    status.pack(anchor="w", pady=(9, 0))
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
        6,
    )
    scroll = ttk.Scrollbar(frame, orient="vertical", command=core.yview)
    core.configure(yscrollcommand=scroll.set)
    scroll.place(in_=core, relx=1, rely=0, relheight=1, anchor="ne")
    lookup = ttk.Frame(frame)
    lookup.pack(fill="x", pady=4)
    ttk.Label(lookup, text="Node").pack(side="left")
    node = tk.StringVar(value="3967")
    entry = ttk.Entry(lookup, textvariable=node, width=8)
    entry.pack(side="left", padx=6)
    details = ttk.Label(lookup)

    def find(*_):
        result = "Outside the core inventory"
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
        text="Core windows cover four steps near peak acceleration. Wall jump is the change in layer stress at fixed strain.",
    ).pack(anchor="w")
    ttk.Label(
        frame,
        foreground="#88410b",
        text="M0–M6 full histories on hold. Opening forces at high drift remain sensitive to time step.",
    ).pack(anchor="w")
    bar = ttk.Frame(frame)
    bar.pack(fill="x", pady=6)

    def open_report():
        report = resolve()
        if report:
            os.startfile(report)

    button = ttk.Button(bar, text="Stress report", command=open_report)
    button.pack(side="left")
    ttk.Button(bar, text="All evidence", command=lambda: os.startfile(data)).pack(
        side="left", padx=6
    )
    updated = ttk.Label(bar)
    updated.pack(side="right")

    def render(table, records):
        view = table.yview()[0]
        table.delete(*table.get_children())
        for row, _ in records:
            tag = "ok" if row[2] in {"Checked", "Pilot complete"} else "review"
            table.insert("", "end", values=row, tags=(tag,))
        table.yview_moveto(view)

        def open_row(event):
            iid = table.identify_row(event.y)
            if iid:
                os.startfile(records[table.index(iid)][1])

        table.bind("<Double-1>", open_row)

    def tick():
        try:
            trials, cases = snapshot(fitted)
            title.config(
                text="M6 Kobe   ·   Research solver   ·   Full tower verification"
            )
            render(tower, trials)
            render(core, cases)
            count = sum(r[2] == "Checked" for r, _ in cases)
            status.config(
                text=f"{count} / 16 core checks passed   ·   4,662 wall nodes   ·   1,000 coupling nodes   ·   100 openings"
            )
            button.config(state="normal" if resolve() else "disabled")
            updated.config(text=time.strftime("Updated %H:%M:%S   ·   every 5 s"))
        except (OSError, KeyError, TypeError, ValueError, csv.Error):
            updated.config(text="Waiting for complete evidence files")
        frame.after(5000, tick)

    tick()
    return frame
