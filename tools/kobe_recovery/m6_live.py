"""Monitor two M6 OpenSeesPy histories. No solver launches or modifications to accepted steps."""

import argparse
import csv
import hashlib
import html
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .m6_checks import rejected_count
else:
    from m6_checks import rejected_count

NPT = timezone(timedelta(hours=5, minutes=45))
HOME = Path(__file__).resolve().parent / "M6_Edge_Kobe"
TARGET = 40.94
REVISED = {"SharedPair", "PeakPair", "FallbackPair"}
PEAK_LAW = "COMPRESSION_PEAK_FIT"


def read(path):
    return json.loads(path.read_bytes())


def write(path, text):
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report_root(home, shared=False, peak=False, fallback=False):
    if sum(map(bool, (shared, peak, fallback))) > 1:
        raise ValueError("Choose one M6 trial")
    if fallback:
        return home / "Load_Path/FallbackPair"
    if shared or peak:
        return home / "Load_Path" / ("PeakPair" if peak else "SharedPair")
    return home


def wall_binding(root):
    if root.name != "PeakPair":
        return {}
    return {"wall_control": PEAK_LAW, "wall_fit_sha256": sha(root / "Wall_Fit.json")}


def fallback_binding():
    return {
        "diagnostic_only": True,
        "input_study": "SharedPair",
        "primary_algorithm": "Newton",
        "primary_algorithm_args": ["Newton"],
        "fallback_algorithm": "NewtonInitialThenCurrent",
        "fallback_algorithm_args": ["Newton", "-initialThenCurrent"],
    }


def check_recovery(root, record):
    if root.name == "FallbackPair":
        expected = fallback_binding()
        if record.get("fallback_algorithm_args") == ["Newton", "-intialThenCurrent"]:
            expected["fallback_algorithm_args"] = record["fallback_algorithm_args"]
        if any(record.get(k) != v for k, v in expected.items()):
            raise ValueError("Wrong reversal recovery profile")
    elif (
        "fallback_algorithm" in record
        or record.get("primary_algorithm") == "NewtonInitialThenCurrent"
    ):
        raise ValueError("Reversal diagnostic cannot replace original evidence")


def check_wall(root, record):
    check_recovery(root, record)
    if root.name == "PeakPair":
        if any(record.get(key) != value for key, value in wall_binding(root).items()):
            raise ValueError("Different compression peak fit")
    elif record.get("wall_control") == PEAK_LAW or record.get("wall_fit_sha256"):
        raise ValueError("Compression peak fit belongs only in PeakPair")


def report_metadata(root):
    if root.name == "FallbackPair":
        return {
            **fallback_binding(),
            "engineering_acceptance": False,
            "header_attachment": "SHARED_NODES",
        }
    if root.name == "PeakPair":
        return {
            **wall_binding(root),
            "header_attachment": "SHARED_NODES",
            "engineering_acceptance": False,
        }
    return {}


def trial_title(root):
    if root.name == "FallbackPair":
        return "FallbackPair · Newton recovery at slab openings"
    if root.name == "PeakPair":
        return "PeakPair · Shared joints with an alternate wall law"
    if root.name == "SharedPair":
        return "SharedPair · Shared joints"
    return "Original trial · Four interpolated attachments per opening"


def trial_note(root):
    text = "FSAM force residuals can jump during cracking. Review force balance after each accepted step."
    if root.name == "PeakPair":
        text = (
            "Diagnostic only. The alternate wall law fits monotonic compression peaks. "
            "Cyclic behaviour is unverified. No engineering acceptance. "
            "In the original and SharedPair trials, " + text
        )
    if root.name == "FallbackPair":
        text = (
            "Conditional retry of a failed shared-joint run. Same materials and tolerance. "
            + text
        )
    return text


def review_links(root):
    """Use the original load-path reviews only as labelled references for the diagnostic."""
    shared = root.name in REVISED
    base = "../" if shared else "Load_Path/"
    links = [
        (base + "Joint_Review.html", "Load paths"),
        (base + "Corner_2434.html", "Joint 2434 (SharedPair only)"),
    ]
    if shared:
        links.append(("../../Progress.html", "Original trials"))
    if root.name == "FallbackPair":
        links.append(("Controls.json", "Local reversal checks"))
        if (root / "Dispatch.json").exists():
            links.append(("Dispatch.json", "Admission reasons"))
    elif (root / base / "FallbackPair/Progress.html").is_file():
        links.append((base + "FallbackPair/Progress.html", "Reversal retry"))
    if root.name != "SharedPair":
        links.append((base + "SharedPair/Progress.html", "Shared joint run"))
    if root.name != "PeakPair":
        links.append((base + "PeakPair/Progress.html", "PeakPair diagnostic"))
    else:
        links.append(("Wall_Fit.json", "Wall inputs"))
        if (root / "End_Transfer").is_dir():
            links.append(("End_Transfer/", "PeakPair member end forces"))
    return [(path, label) for path, label in links if (root / path).exists()]


def estimate(samples, now, accepted, age, status, elapsed):
    if (
        status != "DYNAMIC"
        or accepted < 0.05
        or age > 180
        or not 0 < accepted < TARGET
        or elapsed <= 0
    ):
        return None
    recent = [(t, a) for t, a in samples if 0 <= now - t <= 1800 and a < accepted]
    rate = elapsed / accepted
    if recent:
        t, a = recent[0]
        if now - t >= 300 and accepted - a >= 0.10:
            rate = 0.6 * rate + 0.4 * (now - t) / (accepted - a)
    return (TARGET - accepted) * rate


def worker_matches(pid, folder):
    import psutil

    try:
        args = psutil.Process(pid).cmdline()
        return (
            any(Path(s).name in ("edge_history.py", "history.py") for s in args)
            and "--edge" in args
            and any(Path(s) == folder for s in args)
        )
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return False
    except psutil.AccessDenied:
        return None


def read_pair(root):
    pair = read(root / "Pair.json")
    if set(pair) != {"XY", "YX"}:
        raise ValueError("Two orientations required")
    import re

    for axis, name in pair.items():
        if (
            not re.fullmatch(axis + r"(?:_[0-9]+)?", name)
            or (root / name).resolve() != root / name
        ):
            raise ValueError("Expected a direct M6 attempt directory")
    return pair


def inspect_run(root, axis, name, identity, samples):
    folder = root / name
    path = folder / "Progress.json"
    if root.name in REVISED and not path.exists():
        queued = root / "Queued.json"
        waiting = queued.is_file() and read(queued).get(axis) == name
        status = (
            "STARTING"
            if folder.exists()
            else "WAITING FOR SLOT"
            if waiting
            else "NOT STARTED"
        )
        if root.name == "FallbackPair":
            dispatch = root / "Dispatch.json"
            slot = read(dispatch)["cases"][axis] if dispatch.exists() else {}
            state = slot.get("status", "Waiting")
            status = {
                "Skipped": "SKIPPED · PRIOR SUCCESS",
                "Blocked": "BLOCKED",
                "Startup failed": "STARTUP FAILED",
                "Exited": "NO SOLVER RECEIPT",
                "Launched": "STARTING",
                "Waiting": "CONDITIONAL WAIT",
            }.get(state, status)
        return {
            "axis": axis,
            "folder": name,
            "accepted": 0.0,
            "stage": status,
            "pid": 0,
            "finish": "—",
            "remaining": "—",
            "retries": 0,
            "age_s": 0,
            "data": {},
        }
    p = read(path)
    current = time.time()
    age = max(0, current - path.stat().st_mtime)
    x = p["accepted_s"]
    status = p["status"]
    scope = p.get("scope", {})
    if (
        p["layout"] != "M6"
        or p["orientation"] != axis
        or p["target_s"] != TARGET
        or not 0 <= x <= TARGET + 1e-8
    ):
        raise ValueError("Wrong case or clock")
    if (
        not scope
        and root.name in {"PeakPair", "FallbackPair"}
        and (x > 0 or status in ("DYNAMIC", "FULL SOLVER COMPLETE"))
    ):
        raise ValueError("Missing diagnostic assembly identity")
    if scope:
        check_wall(root, scope)
        if (
            (root.name in REVISED) != (scope.get("header_attachment") == "SHARED_NODES")
            or scope["model_sha256"] != identity["model"]
            or len(scope["physical_supports"]) != 32
            or len(set(scope["physical_supports"])) != 32
            or len(scope["active_fvd_tags"]) != 40
            or len(set(scope["active_fvd_tags"])) != 40
            or sha(folder / "FVD_Sizing.json") != identity["screen"]
            or scope.get("edge_members") != 50
        ):
            raise ValueError("Assembly or damper schedule mismatch")
    if status == "FULL SOLVER COMPLETE":
        if __package__:
            from .m6_checks import terminal
        else:
            from m6_checks import terminal
        checks = folder / "Kobe_Checkpoints.json"
        if (
            (folder / "Residual_Review.json").exists()
            or not checks.is_file()
            or not terminal(p, list(read(checks).values()))
        ):
            status = "TERMINAL REVIEW"
    elif status != "FAILED":
        live = worker_matches(p["worker_pid"], folder)
        if live is False:
            status = "INTERRUPTED"
        elif live is None:
            status = "PID UNVERIFIED"
        elif age > 180:
            status = "AWAITING STEP"
    eta = estimate(samples, current, x, age, status, p.get("elapsed_dynamic_s", 0))
    if not samples or x != samples[-1][1]:
        samples.append((path.stat().st_mtime, x))
        samples[:] = samples[-200:]
    finish = (
        (datetime.fromtimestamp(current, NPT) + timedelta(seconds=eta)).strftime(
            "%d %b %H:%M"
        )
        if eta
        else ("Measuring" if status == "DYNAMIC" else "—")
    )
    left = f"{int(eta // 3600)} h {int(eta % 3600 // 60):02} min" if eta else "—"
    return {
        "axis": axis,
        "folder": name,
        "accepted": x,
        "stage": status,
        "pid": p["worker_pid"],
        "finish": finish,
        "remaining": left,
        "retries": rejected_count(folder, p),
        "age_s": int(age),
        "data": p,
    }


def sample(root, series):
    import psutil

    studio = read(root / "Studio.json")
    check_wall(root, studio)
    now = datetime.now(NPT).strftime("%d %b %Y %H:%M:%S")
    return dict(
        updated=now,
        **report_metadata(root),
        runs=[
            inspect_run(root, a, n, studio, series.setdefault(n, []))
            for a, n in read_pair(root).items()
        ],
        available_gib=round(psutil.virtual_memory().available / 2**30, 1),
    )


def floor_plan(root):
    links = read(root / "Sizing" / "Plan.json")["links"]
    result = [
        '<section><h2>Damper locations at storeys 13 and 25</h2><p>At each level, 8 X devices (teal) and 12 Y devices (orange) form crossed pairs. Each line shows the plan projection of one pair. Hover for the link tags.</p><svg viewBox="0 0 760 274" style="max-height:330px;width:100%" role="img" aria-label="Damper pairs on the B to G and 2 to 5 grid">'
    ]
    for k, z in enumerate([13, 25]):
        x = 46 + 380 * k
        result.append(
            f'<text x="{x}" y="18" font-size="15" font-weight="bold">Storey {z}</text>'
        )
        for i, label in enumerate("BCDFG"):
            a = x + i * 74
            result.append(
                f'<path d="M{a},51v183" stroke="#b0c0cd" stroke-dasharray="5 3"/><text x="{a}" y="41" text-anchor="middle">{label}</text>'
            )
        for i in range(4):
            y = 234 - i * 61
            result.append(
                f'<path d="M{x},{y}h296" stroke="#b0c0cd" stroke-dasharray="5 3"/><text x="{x - 18}" y="{y + 5}">{i + 2}</text>'
            )
        result.append(
            f'<rect x="{x + 74}" y="112" width="148" height="61" fill="#dde7ee"/><text x="{x + 148}" y="148" text-anchor="middle">Core</text>'
        )
        for bay in sorted({r["bay"] for r in links if r["level"] == z}):
            pair = [r for r in links if r["level"] == z and r["bay"] == bay]
            if len(pair) != 2:
                raise ValueError("Damper pair changed")
            (a, b), (c, d) = pair[0]["plan_chord"]
            color = "#0c776a" if pair[0]["axis"] == "X" else "#b14d1b"
            title = html.escape(bay) + " " + ", ".join(str(int(r["tag"])) for r in pair)
            result.append(
                f'<line x1="{x + a * 74 / 6}" x2="{x + c * 74 / 6}" y1="{234 - b * 61 / 6}" y2="{234 - d * 61 / 6}" stroke="{color}" stroke-width="6"><title>{title}</title></line>'
            )
    result.append("</svg></section>")
    return "".join(result)


def plot(root, run):
    with (root / run["folder"] / "Building_History.csv").open(encoding="utf8") as f:
        data = [
            (
                float(r["time_s"]),
                float(r["roof_X_m"]) * 1000,
                float(r["roof_Y_m"]) * 1000,
            )
            for r in csv.DictReader(f)
            if float(r["time_s"]) <= run["accepted"]
        ]
    if len(data) < 2 or run["accepted"] == 0:
        return ""
    height = max(0.001, max(max(abs(x), abs(y)) for t, x, y in data))
    lines = [
        f'<svg viewBox="0 0 900 176" style="width:100%;max-height:198px" role="img" aria-label="Roof displacement, X in teal and Y in orange"><path d="M85,78H881" stroke="#a3b6c0"/><text x="8" y="20">{height:.2f}</text><text x="8" y="145">{-height:.2f}</text><text x="85" y="169">0 s</text><text x="815" y="169">{data[-1][0]:.4f} s</text>'
    ]
    for i, c in ((1, "#0b7668"), (2, "#b84f21")):
        coords = " ".join(
            "{:.2f},{:.2f}".format(
                85 + 795 * r[0] / run["accepted"], 78 - 65 * r[i] / height
            )
            for r in data
        )
        lines.append(
            f'<polyline points="{coords}" stroke="{c}" stroke-width="1.8" fill="none"/>'
        )
    return (
        "<p>Roof displacement (mm). X in teal and Y in orange.</p>"
        + "".join(lines)
        + "</svg>"
    )


def load_path_info(root, case):
    """Only show trace metadata for the current case, never as a terminal conclusion."""
    f = root / "Load_Path" / "Locations.json"
    if not f.is_file():
        return ""
    try:
        rows = read(f)
        matches = [
            r
            for r in rows
            if r["folder"] == case["folder"]
            and r["axis"] == case["axis"]
            and r["model"] == case["data"]["scope"]["model_sha256"]
            and r["through_s"] <= case["accepted"] + 1e-8
        ]
        if len(matches) != 1 or not matches[0]["last"]:
            return ""
        r = matches[0]
        t = r["last"]
        return (
            f"<p>Trace through {r['through_s']:.7g} s. Reached {r['targets_recovered']} of {r['scans']} rejected target times. "
            f"Last large correction at node {int(t['node'])} ({html.escape(t['dof'])}) from {t['start_s']:.7g} s toward {t['target_s']:.7g} s. "
            f"{html.escape(t['attached'])}. This identifies a location to investigate.</p>"
        )
    except (OSError, ValueError, KeyError, TypeError):
        return "<p>Trace unavailable for this case.</p>"


def publish(root, state):
    esc = html.escape
    head = """<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="refresh" content="30">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>M6 Kobe nonlinear time history</title>
    <style>body{margin:16px auto;padding:0 15px;max-width:1100px;font:15px 'Segoe UI',sans-serif;color:#183247;background:#f6f8fa}
    h1{font-size:22px;margin:0}h2{font-size:17px}small,p{color:#425568}section{padding:12px;background:white;margin:14px 0;border-radius:9px;overflow:auto;border:1px solid #d7e1ea}
    table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:8px;white-space:nowrap;border-bottom:1px solid #e0e8ee}th{color:#465d6d;font-weight:600}
    td:first-child,th:first-child{text-align:left}a{color:#145c81;margin-right:17px}progress{accent-color:#087565;max-width:110px}strong{color:#833920}</style>
    <h1>M6 damped outrigger building under Kobe</h1>"""
    check_wall(root, state)
    head = head.replace(
        "M6 Kobe nonlinear time history</title>",
        f"M6 Kobe · {trial_title(root)}</title>",
    )
    head += f"<p>{trial_title(root)}</p><p><strong>{trial_note(root)}</strong></p>"
    head += f"<p>{state['updated']} NPT. Free RAM {state['available_gib']} GiB. Check this timestamp if progress stops.</p>"
    head += "<section><table><tr><th>Run</th><th>Stage</th><th>Accepted / 40.94 s</th><th>Progress</th><th>Retries</th><th>Remaining</th><th>Finish NPT</th></tr>"
    detail = ""
    for r in state["runs"]:
        x = r["accepted"]
        p = r["data"]
        row_label = (
            f'<a href="{r["folder"]}/">{r["axis"]}</a>'
            if (root / r["folder"]).is_dir()
            else r["axis"]
        )
        head += f"""<tr><td>{row_label}</td><td>{esc(r["stage"])}</td><td>{x:.6f}</td>
        <td><progress value="{x}" max="{TARGET}"></progress> {x / TARGET:.2%}</td><td>{r["retries"]}</td><td>{r["remaining"]}</td><td>{r["finish"]}</td></tr>"""
        detail += f"<section><h2>{r['axis']} at {x:.6f} s</h2>"
        detail += load_path_info(root, r)
        if p.get("failure"):
            detail += f"<strong>{esc(p['failure'])}</strong>"
        if "building" in p:
            g = p["gauge"]
            b = p["building"]
            e = p["energy_sample"]
            detail += f"""<p>Roof X / Y {b["roof_X_m"] * 1000:.3f} / {b["roof_Y_m"] * 1000:.3f} mm. Maximum drift X / Y {b["max_drift_X"]:.4%} / {b["max_drift_Y"]:.4%}.</p>
            <p>Wall 405 base Fz {g["WALL_405_BOTTOM_CUT/405/Fz_kN"]:,.2f} kN. Lower jamb strain {g["WALL_405_STRAIN_GAUGE/lower_jamb/vertical_strain"]:.5g}. Largest absolute FVD force now {p["peak_current_fvd_force_kN"]:,.3f} kN.</p>
            <p>Force residual L2 {g["ASSEMBLED_EQUILIBRIUM/0/l2_force_kN"]:.4g} kN. Current energy imbalance {e["error_kJ"]:.5g} kJ. Device work {e["device_kJ"]:.5g} kJ.</p>"""
            detail += plot(root, r)
        for f, label in [
            ("Progress.json", "Receipt"),
            ("Native_Assembly_And_Gravity.json", "Gravity"),
            ("Building_History.csv", "Building"),
            ("Failure_Window_405_474.csv", "Wall and hinge"),
            ("Native_Device_History.csv", "Dampers"),
            ("Accepted_Energy.csv", "Energy"),
            ("Committed_Iterations.csv", "Steps"),
            ("Joint_Actions.csv", "Joint forces"),
            ("Opening_Shears.csv", "100 opening histories"),
            ("Accepted_Algorithms.csv", "Accepting methods"),
            ("Residual_Review.json", "Extreme force requiring review"),
            ("Kobe_Checkpoints.json", "Checkpoints"),
        ]:
            if (root / r["folder"] / f).is_file():
                detail += f"""<a href="{r["folder"]}/{f}">{label}</a>"""
        detail += "</section>"
    extra = review_links(root)
    if root.name in REVISED:
        extra += [
            ("../SharedSizing/Comparison.json", "Revised sizing"),
            ("../SharedModal/All_Cyclic_Checks.csv", "Cyclic tests"),
        ]
    for f, t in [
        ("Load_Path/Rejections.csv", "Rejected targets"),
        ("Load_Path/Corrections.csv", "All recorded corrections"),
        ("M6_Kobe.xlsx", "Excel"),
        ("M6_Kobe.docx", "Word"),
        ("Sizing/Selected/Link_Screen.csv", "Sizing trials"),
        ("Modal_96/Hinge_474_Cyclic_Summary.json", "Hinge test"),
        ("../Edge_Beams/Gravity/Gravity.html", "Gravity study"),
    ]:
        if (root / f).is_file():
            extra.append((f, t))
    links = "".join(f'<a href="{f}">{t}</a>' for f, t in extra if (root / f).exists())
    write(root / "Live.json", json.dumps(state, allow_nan=False))
    write(
        root / "Progress.html",
        head
        + "</table><p>Estimates use accepted steps. Retries and stronger shaking can change the finish time.</p>"
        + links
        + "</section><p>25 storeys, 32 supports, 40 Maxwell devices. Both orientations require terminal checks. A completed solver run does not establish engineering acceptance.</p>"
        + detail
        + floor_plan(root)
        + "<p>Research model. Device qualification and connection design remain open.</p></html>",
    )


def follow(root):
    series = {}
    trace_at = None
    while True:
        try:
            s = sample(root, series)
            key = tuple(
                (r["folder"], r["retries"], r["stage"], int(r["accepted"] * 10))
                for r in s["runs"]
            )
            if key != trace_at and all(r["accepted"] > 0 for r in s["runs"]):
                try:
                    if __package__:
                        from .m6_locations import run
                    else:
                        from m6_locations import run
                    receipts = run(root)
                    if all(r["journal_rows"] == r["scans"] for r in receipts):
                        trace_at = key
                except (
                    OSError,
                    KeyError,
                    ValueError,
                    TypeError,
                    ImportError,
                    EOFError,
                ) as exc:
                    print("Load path review pending", exc, flush=True)
            publish(root, s)
            if all(
                r["stage"]
                in ("INTERRUPTED", "FAILED", "FULL SOLVER COMPLETE", "TERMINAL REVIEW")
                for r in s["runs"]
            ):
                return
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(datetime.now(NPT), e, flush=True)
        time.sleep(15)


def window(root):
    import tkinter as tk
    from tkinter import ttk

    app = tk.Tk()
    app.title("OpenSeesPy    M6 Kobe nonlinear time history")
    main = ttk.Frame(app, padding=18)
    main.pack(fill="both", expand=True)
    ttk.Label(
        main,
        text="M6 Kobe · " + trial_title(root),
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        main,
        text="25 storeys    32 supports    40 FVDs    50 edge beams    40.94 s per orientation",
    ).pack(anchor="w", pady=6)
    ttk.Label(main, text=trial_note(root), wraplength=900).pack(anchor="w", pady=4)
    names = [
        "Case",
        "Stage",
        "Accepted (s)",
        "Progress",
        "Retries",
        "Time left",
        "Finish NPT",
    ]
    grid = ttk.Treeview(main, columns=names, show="headings", height=2)
    for key, width in zip(names, [62, 213, 105, 95, 82, 112, 122]):
        grid.heading(key, text=key)
        grid.column(key, width=width, anchor="center")
    grid.pack(fill="x", pady=7)
    msg = ttk.Label(main)
    msg.pack(anchor="w", pady=6)
    row = ttk.Frame(main)
    row.pack(fill="x")

    def button(label, path):
        ttk.Button(row, text=label, command=lambda: os.startfile(path)).pack(
            side="left", padx=3
        )

    button("Live details", root / "Progress.html")
    button("Files", root)
    for f, label in review_links(root):
        if f.endswith("Joint_Review.html"):
            button("Joints", root / f)
    studio = read(root / "Studio.json")
    check_wall(root, studio)
    hint = ttk.Label(main)
    hint.pack(anchor="w", pady=3)

    def studio_open(ext):
        from kobe_gui import installed, portable

        info = studio["projects"][ext]
        path = Path(info["file"])
        if (
            path.suffix != ext
            or not path.resolve().is_relative_to(root)
            or sha(path) != info["sha256"]
        ):
            hint.config(text="Studio file changed. Check the saved binding.")
            return
        exe = installed if ext == ".ospj" else portable
        args = [str(exe)]
        if ext == ".ospj":
            args += ["--open", str(path)]
        else:
            app.clipboard_clear()
            app.clipboard_append(str(path))
            hint.config(
                text="Portable Studio path copied. Press Ctrl+O, then Ctrl+V and Enter."
            )
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("PYTHONPATH", "PYTHONHOME", "MPLBACKEND")
        }
        subprocess.Popen(args, cwd=exe.parent, env=env)

    for ext, label in (
        (".ospj", "Installed Studio"),
        (".osmodel", "Portable Studio (copy path)"),
    ):
        ttk.Button(
            row, text=label, command=lambda suffix=ext: studio_open(suffix)
        ).pack(side="left", padx=3)
    for f, label in [("M6_Kobe.xlsx", "Excel"), ("M6_Kobe.docx", "Word")]:
        if (root / f).is_file():
            button(label, root / f)
    button("Linked results", Path(studio["shared_page"]))

    def tick():
        try:
            s = read(root / "Live.json")
            check_wall(root, s)
            old = time.time() - (root / "Live.json").stat().st_mtime > 60 and any(
                r["stage"] in ("DYNAMIC", "GRAVITY", "ASSEMBLY", "AWAITING STEP")
                for r in s["runs"]
            )
            for r in s["runs"]:
                v = [
                    r["axis"],
                    "CHECK TIMESTAMP" if old else r["stage"],
                    f"{r['accepted']:.6f}",
                    f"{r['accepted'] / TARGET:.2%}",
                    r["retries"],
                    "—" if old else r["remaining"],
                    "—" if old else r["finish"],
                ]
                if grid.exists(v[0]):
                    grid.item(v[0], values=v)
                else:
                    grid.insert("", "end", iid=v[0], values=v)
            msg.config(
                text=f"Updated {s['updated']} NPT. Available RAM {s['available_gib']} GiB. Closing this window leaves both workers alone."
            )
        except (OSError, ValueError) as e:
            msg.config(text=str(e))
        app.after(5000, tick)

    tick()
    app.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--watch", action="store_true")
    revision = parser.add_mutually_exclusive_group()
    revision.add_argument("--shared", action="store_true")
    revision.add_argument(
        "--peak",
        action="store_true",
        help="Shared joints and compression peak fit, diagnostic only",
    )
    revision.add_argument(
        "--fallback",
        action="store_true",
        help="Conditional reversal recovery diagnostic",
    )
    opts = parser.parse_args()
    if opts.fallback and HOME.parent.name == "FallbackDriver":
        HOME = HOME.parent.parent / "M6_Edge_Kobe"
    HOME = report_root(HOME, opts.shared, opts.peak, opts.fallback)
    if opts.gui:
        window(HOME)
    elif opts.watch:
        follow(HOME)
    else:
        publish(HOME, sample(HOME, {}))
