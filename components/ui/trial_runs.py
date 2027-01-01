"""Nonlinear runs of trial buildings. Their folders lie outside the case folders of M0 to M6, so the run form lists them from here.

The form shows them in the same table as the other runs. The command line prints the same list:

    python -m components.ui.trial_runs <outputs folder>

[REF docs/source/components/ui/trial_runs.py.md]
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from components.nonlinear_time_history import damped_outrigger as runner, run_health
from components.nonlinear_time_history.pilot_control import read_status

CRITICAL = "OutriggerBeams/T1/Critical"
T3_CRITICAL = "OutriggerBeams/T3/Critical"
_CRITICAL_SCRIPT = Path(__file__).resolve().parents[2] / "docs/validation/20261230_REVIEW51/critical.py"
_CRITICAL_LAYOUTS = ("M2", "M4", "M6")

# Place of the runs below the outputs folder, and the word that follows the layout in the table.
PLACES = tuple((f"OutriggerBeams/T{arm}/{place}/Runs", f"Trial {arm}{suffix}")
               for arm in (1, 2) for place, suffix in (("Nonlinear", ""), ("Nonlinear_M0_M6", " common"))
               ) + (("Study42/Trials/Runs", "present"), ("OutriggerBeams/B21/Nonlinear/Runs", "B21"),
                    (CRITICAL + "/Runs", "T1 critical"), (T3_CRITICAL + "/Runs", "T3 critical"),
                    ("OutriggerBeams/T3/Nonlinear_M0_M6/Runs", "Final sizes"))
ENDS = ("Completed.json", "Failed.json", "Progress.json")
QUEUE, QUEUE_NAME = "OutriggerBeams/T3/Nonlinear_M0_M6", "Final sizes"    # the short runs of M0 to M6 with the final sizes, see nonlinear_queue.py
EARLIER_QUEUE = "OutriggerBeams/T1/Nonlinear_M0_M6"                       # Trial 1, on hold since 30 December 2026. Its finished runs stay in the lists


def monitor_study(study):
    """Share trial monitoring without enabling the P36 queue controls. [REF docs/source/components/ui/trial_runs.py.md]"""
    return study in ("Depth650_4000", "OutriggerBeamsT1", "OutriggerBeamsT2", "OutriggerBeamsT3", "OutriggerBeamsB21")


def check_queue_selection(folders):
    """Reject a mixed selection before any queue action. [REF docs/source/components/ui/trial_runs.py.md]"""
    if any(is_trial(folder) for folder in folders):
        raise ValueError("Trials have a separate launcher. Use Pause selected or Resume selected for a live trial.")


def outputs_of(root):
    """The outputs folder above one case folder, or None. [REF docs/source/components/ui/trial_runs.py.md]"""
    return next((p for p in Path(root).resolve().parents if p.name == "outputs"), None)


def is_trial(folder):
    """A trial keeps the identity of its run beside the run folder. [REF docs/source/components/ui/trial_runs.py.md]"""
    return (Path(folder).parent / "Identity.json").is_file()


def alive(folder):
    """True while the worker of a run holds its lock. The name of a trial folder holds no process number.

    [REF docs/source/components/ui/trial_runs.py.md]
    """
    if not is_trial(folder):
        return run_health.process_alive(folder)
    control = read_status(Path(folder) / "Control")
    return bool(control["live"]) if control else None


def _terminal_window(hwnd):
    """Read the exact Windows Terminal host and visibility without controlling it."""
    import psutil
    import win32gui
    import win32process
    import pywintypes

    try:
        if win32gui.GetClassName(hwnd) != "CASCADIA_HOSTING_WINDOW_CLASS":
            return None
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        host = psutil.Process(pid)
        if host.name().lower() != "windowsterminal.exe":
            return None
        return pid, host.create_time(), win32gui.GetWindowText(hwnd), bool(win32gui.IsWindowVisible(hwnd))
    except pywintypes.error:
        return None


def _terminal_hidden(root, control, worker):
    """A hidden console is still attached. Ignore stale records and restored windows."""
    if root.name != "Nonlinear" or root.parent.parent.name != "OutriggerBeams":
        return False
    receipt = root.parents[2] / "StudioTerminal" / f"{int(control['pid'])}.json"
    if not receipt.is_file():
        return False
    try:
        data = json.loads(receipt.read_bytes())
        return (data["run_id"] == control["run_id"] and data["worker_created"] == worker.create_time()
                and _terminal_window(int(data["hwnd"])) ==
                (data["host_pid"], data["host_created"], data["title"], False))
    except (ImportError, OSError, ValueError, TypeError, KeyError, OverflowError):
        return False


def _b21_background(folder, pid=None):
    """Match the CREATE_NO_WINDOW child to its live supervisor, including during gravity."""
    import psutil

    folder = folder.resolve()
    root = folder.parents[2]
    if root.parts[-3:] != ("OutriggerBeams", "B21", "Nonlinear"):
        return False
    job = "OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"
    receipt = json.loads((root.parent / "Progress.json").read_bytes())
    if (folder.parent.name != job or folder.name != "M5_Gorkha_XY_ULS_1" or receipt["job"] != job
            or receipt["status"] != "NLTHA worker" or (pid is not None and pid != receipt["child_pid"])):
        return False
    child = psutil.Process(receipt["child_pid"])
    parent = child.parent()
    if not parent or parent.pid != receipt["pid"] or parent.name().lower() != "pythonw.exe":
        return False
    child_args, parent_args = child.cmdline(), parent.cmdline()
    return (len(parent_args) >= 4 and Path(parent_args[-3]).name == "brace21.py"
            and parent_args[-2:] == [str(root.parents[2]), "--run"]
            and child_args[-5:] == [str(root / "nonlinear_run.py"), str(root.parents[2]), "Gorkha", "XY", "--run"])


def _critical_background(folder, card, pid=None):
    """Bind a critical trial to the worker's exact launch receipt, including before gravity."""
    import psutil

    layout = card["layout"]
    plan = card["plan"]
    run = f"{layout}_Kocaeli_YX_ULS_1"
    root = folder.parents[2]
    if (layout not in _CRITICAL_LAYOUTS or not root.match(CRITICAL) or folder.parent.parent.name != "Runs"
            or folder.parent.name != "OutriggerBeamsT1_" + run or folder.name != run
            or (plan["event"], plan["orientation"], plan["limit_state"], plan["peak_part"])
            != ("Kocaeli", "YX", "ULS", 1)):
        return False
    receipt = json.loads((root / layout / "Launch.json").read_bytes())
    if (receipt["layout"] != layout or receipt.get("job", folder.parent.name) != folder.parent.name
            or type(receipt["pid"]) is not int or receipt["pid"] <= 0
            or (pid is not None and pid != receipt["pid"])):
        return False
    worker = psutil.Process(receipt["pid"])
    args = worker.cmdline()
    if len(args) < 5:
        return False
    script = Path(args[-4])
    if script != _CRITICAL_SCRIPT:
        # The Downloads mirror can observe a process started in the main checkout.
        import hashlib
        if (not script.is_absolute() or not script.match("docs/validation/20261230_REVIEW51/critical.py")
                or receipt.get("script") != hashlib.sha256(_CRITICAL_SCRIPT.read_bytes()).hexdigest()
                or receipt["script"] != hashlib.sha256(script.read_bytes()).hexdigest()):
            return False
    return (worker.create_time() == receipt["birth"] and worker.name().lower() in ("python.exe", "pythonw.exe")
            and Path(args[-3]) == root.parents[2]
            and args[-2:] == ["--worker", layout])


def _t3_controller(root, snapshot):
    """A queue snapshot alone may outlive its controller."""
    import psutil

    lock = root / "Queue.lock"
    if not lock.is_file():
        return None
    pid = int(lock.read_text().strip())
    if pid <= 0 or pid != snapshot["pid"]:
        return None
    try:
        owner = psutil.Process(pid)
        args = owner.cmdline()
    except psutil.NoSuchProcess:
        return None
    if (owner.create_time() <= lock.stat().st_mtime and "--run" in args
            and owner.name().lower() in ("python.exe", "pythonw.exe")
            and any(Path(s) == root / "nonlinear_queue.py" for s in args)):
        return owner
    return None


def _t3_background(folder, card, control):
    """Recognise only the isolated queue's windowless child, including before Control exists."""
    import psutil

    root = folder.parents[2]
    layout, plan = card["layout"], card["plan"]
    event, axis, part = plan["event"], plan["orientation"], plan["peak_part"]
    run = f"{layout}_{event.replace(' ', '-')}_{axis}_ULS_{part}"
    job = "OutriggerBeamsT3_" + run
    if (layout not in {f"M{i}" for i in range(7)} or axis not in ("XY", "YX") or plan["limit_state"] != "ULS"
            or folder != root / "Runs" / job / run or not root.match(T3_CRITICAL)):
        return False
    bound = json.loads((folder.parent / "Identity.json").read_bytes())["job"]
    if (bound["id"], bound["study"], bound["layout"], bound["plan"]) != (job, "OutriggerBeamsT3", layout, plan):
        return False
    snapshot = json.loads((root / "Queue.json").read_bytes())
    owner = _t3_controller(root, snapshot)
    if not owner or not any((r["layout"], r["event"], r["orientation"], r["part"]) == (layout, event, axis, part)
                            for r in snapshot["runs"]):
        return False
    workers = [psutil.Process(control["pid"])] if control else owner.children()
    for worker in workers:
        args = worker.cmdline()
        if (worker.ppid() != owner.pid or worker.create_time() < owner.create_time()
                or (control and worker.create_time() > control["updated"])
                or worker.name().lower() not in ("python.exe", "pythonw.exe")
                or str(root / "nonlinear_run.py") not in args):
            continue
        tail = args[args.index(str(root / "nonlinear_run.py")) + 1:]
        if (len(tail) == 12 and tail[:3] == [str(root.parents[2]), event, axis]
                and tail[-3:] == ["--run", "--log", str(root / "Logs" / (job + ".log"))]
                and dict(zip(tail[3:9:2], tail[4:9:2])) == {"--layout": layout, "--place": "Critical", "--part": str(part)}):
            return True
    return False


def _t3_summary(outputs):
    """Read the separate Trial 3 queue without exposing its controls to the monitor."""
    import psutil
    from collections import Counter

    root = Path(outputs, T3_CRITICAL).resolve()
    file = root / "Queue.json"
    if not file.is_file():
        return ""
    label = "T3 critical · M0–M6"
    try:
        snapshot = json.loads(file.read_bytes())
        rows = snapshot["runs"]
        counts = Counter(row["state"] for row in rows)
        waiting = next((row for row in rows if row["state"] == "WAITING"), None)
        head = f"{label}   ·   {counts['DONE']}/{len(rows)} finished   ·   {counts['WAITING']} waiting"
        if counts["STOPPED"]:
            head += f"   ·   {counts['STOPPED']} ended early"
        if not (counts["WAITING"] or counts["RUNNING"]):
            return head
        if not _t3_controller(root, snapshot):
            return head + "   ·   Saved queue, controller offline"
        head += f"   ·   {counts['RUNNING']} active"
        if (root / "PAUSE_STARTS").is_file():
            return head + "   ·   New starts held"
        if waiting:
            head += f"   ·   Next {waiting['layout']} {waiting['event']} {waiting['orientation']} · Part {waiting['part']}"
        return head
    except (psutil.Error, OSError, ValueError, KeyError, TypeError, OverflowError):
        return label + "   ·   Queue status unavailable"


def worker_note(saved):
    """Distinguish a windowless interpreter from a possible console owner. [REF docs/source/components/ui/trial_runs.py.md]"""
    import psutil

    folder = saved["folder"]
    if any((folder / end).is_file() for end in ENDS[:2]):
        return ""
    unknown = "Keep any terminal open"
    try:
        control = read_status(folder / "Control")
        if folder.parents[2].match(CRITICAL) or folder.parents[2].match(T3_CRITICAL):
            if control and not control["live"]:
                return ""
            if control and any(control[k] != saved["card"]["plan"][k] for k in ("event", "orientation")):
                return unknown
            if folder.parents[2].match(T3_CRITICAL):
                return "Background" if _t3_background(folder.resolve(), saved["card"], control) else unknown
            pid = control["pid"] if control else None
            return "Background" if _critical_background(folder.resolve(), saved["card"], pid) else unknown
        if not control:                             # the first step comes after gravity. Until then the list of the queue knows the run
            return "Background" if _started_by_queue(folder.parents[2], saved["card"]) or _b21_background(folder) else unknown
        if not control["live"]:
            return ""
        plan = saved["card"]["plan"]
        worker = psutil.Process(control["pid"])
        if worker.create_time() > control["updated"] or any(control[k] != plan[k] for k in ("event", "orientation")):
            return unknown
        args = worker.cmdline()
        root = folder.resolve().parents[2]
        if root.name == "Trials" and root.parent.name == "Study42":
            if "--run-one" in args and folder.parent.name in args and str(root / "runner.py") in args:
                return "L5 batch"
            return unknown
        script = root / "nonlinear_run.py"
        if not any(Path(v).resolve() == script for v in args if v.lower().endswith("nonlinear_run.py")):
            return unknown
        if not all(k in args for k in ("--run", plan["event"], plan["orientation"])):
            return unknown
        if worker.name().lower() == "pythonw.exe" or _b21_background(folder, control["pid"]):
            return "Background"
        # The batch invokes python.exe with CREATE_NO_WINDOW. Its log argument alone
        # is insufficient evidence, so also check the live controller and job ID.
        if root.name == "Nonlinear_M0_M6" and "--log" in args:
            controller = worker.parent()
            if (controller and any(Path(arg).name == "nonlinear_queue.py" for arg in controller.cmdline())
                    and Path(args[args.index("--log") + 1]) == root / "Logs" / (folder.parent.name + ".log")
                    and (root / "Queue.lock").read_text().strip() == str(controller.pid)):
                return "Background"
        return "Terminal hidden" if _terminal_hidden(root, control, worker) else "Keep terminal open"
    except (psutil.Error, OSError, ValueError, TypeError, KeyError, IndexError, OverflowError):
        return unknown


def close_notice(trials, modes=None):
    """Keep terminal warnings visible even when the live row is filtered out. [REF docs/source/components/ui/trial_runs.py.md]"""
    warnings = []
    hidden = []
    for name, saved in trials:
        note = worker_note(saved) if modes is None else modes[saved["folder"]]
        if note == "Terminal hidden":
            plan = saved["card"]["plan"]
            hidden.append(f"{name} {plan['event']} {plan.get('orientation', '')} · Original terminal hidden.")
        if note.startswith("Keep"):
            plan = saved["card"]["plan"]
            tip = ("Keep the original black terminal open until this run ends. You can minimize it."
                   if note == "Keep terminal open" else "Launch unverified. Keep any solver terminal open.")
            warnings.append(f"{name} {plan['event']} {plan.get('orientation', '')} · {tip}")
    return "   |   ".join(warnings + hidden + ["You can close this monitor."])


def _queue_works(root):
    """True while the program of the queue lives. A lock can outlast a restart of the PC, and its number can belong to another program."""
    import psutil

    try:
        return any(Path(part).name == "nonlinear_queue.py" for part in psutil.Process(int((root / "Queue.lock").read_text())).cmdline())
    except (psutil.Error, OSError, ValueError):
        return False


def _started_by_queue(root, card):
    """True while the working queue lists this run as running."""
    if root.name != "Nonlinear_M0_M6" or not _queue_works(root):
        return False
    plan = card["plan"]
    return any(r["state"] == "RUNNING" and (r["layout"], r["event"], r["orientation"], r["part"]) == (card["layout"], plan["event"], plan["orientation"], plan["peak_part"])
               for r in json.loads((root / "Queue.json").read_bytes())["runs"])


def _critical_pending(outputs):
    """An unfinished run in the critical folder beside the queue reserves its job there."""
    root = Path(outputs or "", QUEUE).parent / "Critical"
    try:
        if (root / "Admission.lock").exists():
            return True
        return any(p.is_dir() and not (p / "Finished.json").is_file() for p in (root / "Runs").iterdir())
    except FileNotFoundError:
        return False
    except OSError:
        return True


def queue_state(outputs):
    """One sentence about the queue and the action that its button offers, or None without a queue. [REF docs/source/components/ui/trial_runs.py.md]"""
    root = Path(outputs or "", QUEUE)
    try:
        rows = json.loads((root / "Queue.json").read_bytes())["runs"]
    except (OSError, ValueError, KeyError):
        return None
    count = {s: sum(r["state"] == s for r in rows) for s in ("DONE", "RUNNING", "WAITING", "STOPPED")}
    published = len(list((root / "Published").glob("*.json")))
    parts = [f"{count['DONE']} of {len(rows)} finished", f"{published} on GitHub", f"{count['RUNNING']} running", f"{count['WAITING']} waiting"]
    if count["STOPPED"]:
        parts.append(f"{count['STOPPED']} ended without a result")
    if removed := sum(r["state"] == "REMOVED" for r in rows):
        parts.append(f"{removed} removed")
    text = "Queue M0–M6: " + ", ".join(parts) + "."
    waiting = next((r for r in rows if r["state"] == "WAITING"), None)
    if not waiting:
        return text, ""
    text += f" Next: {waiting['layout']} {waiting['event']} {waiting['orientation']}" + (f" part {waiting['part']}" if waiting["part"] > 1 else "") + "."
    working = _queue_works(root)
    if _critical_pending(outputs):
        held = (root / "PAUSE_STARTS").is_file()
        if not working:
            text += " Queue controller offline."
        if held:
            text += " New runs are on hold."
        action = "Hold new runs" if working and not held else ""
        return text + " Start and Continue are locked until the separate critical trials are reconciled.", action
    if not working:
        return text + " The queue program does not work at the moment.", "Start queue"
    if (root / "PAUSE_STARTS").is_file():
        own = (root / "PAUSE_STARTS").read_text(encoding="utf-8", errors="replace").startswith("Two runs in a row")
        why = " because two runs in a row ended without a result. The cause is in their logs, in the run folder" if own else ""
        return text + f" New runs are on hold{why}. Running ones go on.", "Continue queue"
    return text, "Hold new runs"


def hold_queue(outputs, held):
    """Hold or release the start of new runs. A running solver is never touched. [REF docs/source/components/ui/trial_runs.py.md]"""
    mark = Path(outputs, QUEUE, "PAUSE_STARTS")
    if held:
        mark.write_text("New runs are on hold from the trial monitor.\n", encoding="utf-8")
    else:
        if _critical_pending(outputs):
            raise ValueError("Reconcile the separate critical trials before releasing the common queue.")
        if (mark.parent / "PAUSE_RUNS").exists():
            raise ValueError("All runs are paused. Press Resume all.")
        mark.unlink(missing_ok=True)


def press_queue(outputs, action):
    """Do what the button of the queue says, if it still applies, and return a message. [REF docs/source/components/ui/trial_runs.py.md]"""
    current = queue_state(outputs)
    if not action or not current or current[1] != action:
        return ""
    if action != "Start queue":
        hold_queue(outputs, action == "Hold new runs")
        return "Working runs go on, and nothing new starts." if action == "Hold new runs" else "The queue goes on."
    starter = Path(outputs, QUEUE, "Start_Queue.cmd")
    if not starter.is_file():
        raise ValueError("Start_Queue.cmd is missing in the folder of the queue.")
    os.startfile(starter)                       # the queue is a program of its own and outlives this window
    return "The queue starts."


def runs(outputs):
    """(name, saved run) of every trial, the newest first. [REF docs/source/components/ui/trial_runs.py.md]"""
    found = []
    for place, word in PLACES if outputs else ():
        for card_file in Path(outputs, place).glob("*/*/Inputs.json"):
            folder = card_file.parent
            try:
                card = json.loads(card_file.read_bytes())
                end = next((folder / n for n in ENDS if (folder / n).is_file()), None)
                saved = dict(folder=folder, card=card, result=runner.outcome(json.loads(end.read_bytes())) if end else {})
                if is_trial(folder) and card["plan"]["event"]:
                    found.append((card_file.stat().st_mtime_ns, f"{card['layout']} {word}", saved))
            except (OSError, ValueError, KeyError, TypeError):      # a card that is being written is read at the next look
                continue
    return [(name, saved) for _, name, saved in sorted(found, key=lambda r: -r[0])]


def monitor(parent, outputs, *, selected=None, show_gorkha=False, show_dampers=False):
    """Open a trial reader with no solver, queue owner or power action on startup. [REF docs/source/components/ui/trial_runs.py.md]"""
    import tkinter as tk
    from tkinter import ttk
    from components.ui.studio_damped_nltha import COLUMNS, result_row
    from components.ui.studio_hibernate import add_hibernate_button
    from components.ui.output_folder import open_folder
    from components.ui import damper_review, member_details_tab, run_queue, size_results, trial_comparison, trial_review, trial_sizes, trial_gorkha, trial_evidence62

    if parent is not None:
        owner = parent.winfo_toplevel()
        if "trial_monitor" in owner.children:
            win = owner.children["trial_monitor"]
            win.deiconify()
            win.lift()
            if selected:
                win.select_trial(selected)
            if show_gorkha:
                win.show_gorkha()
            if show_dampers:
                win.show_dampers()
            return win
        win = tk.Toplevel(owner, name="trial_monitor")
    else:
        win = tk.Tk()
    win.title(f"OpenSees Studio | {trial_evidence62.TITLE} • NLTHA trials")
    win.geometry(f"{min(1540, win.winfo_screenwidth()-50)}x{min(1030, win.winfo_screenheight()-95)}")
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    bar = ttk.Frame(body)
    bar.pack(fill="x")
    ttk.Label(bar, text="NLTHA trials", font=("Segoe UI", 13, "bold"), foreground="#09576b").pack(side="left")
    add_hibernate_button(bar).pack(side="right")
    notice = ttk.Label(body, foreground="#8d4100", wraplength=950)
    notice.pack(fill="x", pady=(8, 6))
    t3_text = ttk.Label(body, foreground="#09576b", wraplength=1120)
    line = ttk.Frame(body)
    queue_text = ttk.Label(line, foreground="#09576b", wraplength=1200)
    queue_text.pack(side="left", fill="x", expand=True)
    foot = ttk.Label(body, foreground="#09576b")
    foot.pack(side="bottom", fill="x", pady=(6, 0))
    book = ttk.Notebook(body)
    book.pack(fill="both", expand=True)
    split = ttk.Panedwindow(book, orient="vertical")
    panel = ttk.Frame(split)
    sizes = trial_sizes.SizePanel(split, outputs)
    comparison = trial_comparison.Comparison(book, outputs, sizes.pool)
    queue_tab = run_queue.RunQueue(book, outputs, sizes.pool)
    book.add(queue_tab.box, text="  Run queue · all earthquakes  ")
    members = member_details_tab.MemberDetails(book, outputs, sizes.pool)
    book.add(members.box, text="  Members · strengths, bars, curves  ")
    results = size_results.SizeResults(book, outputs)
    book.add(results.box, text="  Results · final sizes  ")
    book.add(comparison.box, text="  All running trials  ")
    gorkha = trial_gorkha.Members(book, outputs, sizes.pool)
    book.add(gorkha.box, text="  M5 Gorkha XY · All members  ")
    dampers = damper_review.Dampers(book, Path(outputs, QUEUE))
    book.add(dampers.box, text="  Dampers M2 / M4 / M6  ")
    findings = damper_review.ReviewPanel(book, outputs)
    book.add(findings.box, text="  Member review  ")
    book.add(trial_evidence62.panel(book), text="  T3 · Interaction and joints  ")
    book.add(split, text="  Progress and individual sizes  ")
    split.add(panel, weight=1)
    split.add(sizes.box, weight=3)
    cols = ("Case", "Pair", "Dir", "Status", "Time s", "Worker", "Pace", "Left h", "Member checks")
    grid = ttk.Treeview(panel, columns=cols, show="headings", height=7, selectmode="browse")
    for column, size in zip(cols, (160, 100, 45, 135, 118, 144, 124, 58, 280)):
        grid.heading(column, text=column)
        grid.column(column, width=size, minwidth=size, anchor="center")
    for direction, side, fill, view in (("horizontal", "bottom", "x", grid.xview), ("vertical", "right", "y", grid.yview)):
        scroll = ttk.Scrollbar(panel, orient=direction, command=view)
        scroll.pack(side=side, fill=fill)
        grid.configure(**{fill+"scrollcommand": scroll.set})
    grid.tag_configure("warning", background="#fff0cb", foreground="#7e3800")
    grid.tag_configure("live", background="#dbf2ec", foreground="#00594f")
    grid.pack(fill="both", expand=True)
    folders = {}
    saved_runs = {}
    reports = trial_review.Catalogue()

    def selection(event=None, *, force=False):
        key = next(iter(grid.selection()), None)
        if key in saved_runs:
            name, saved = saved_runs[key]
            plan = saved["card"]["plan"]
            label = f"{name}   ·   {plan['event']} {plan['orientation']}   ·   Part {plan.get('peak_part', 1)}"
            sizes.follow(label, saved["folder"], force=force)
        else:
            sizes.follow("", None)

    def select_trial(folder):
        book.select(comparison.box)
        key = str(Path(folder).resolve())
        if not grid.exists(key):
            refresh()
        if grid.exists(key):
            grid.focus(key)
            grid.selection_set(key)
            grid.see(key)
            sizes.source.set("Selected run")
            selection()
        else:
            grid.selection_remove(*grid.selection())
            sizes.follow("", None)
            foot.configure(text="The selected trial is unavailable. Check its saved inputs.")

    win.select_trial = select_trial
    win.show_gorkha = lambda: book.select(gorkha.box)
    def show_gorkha_checks():
        """Open the verified local results for newly completed M5 intervals."""
        book.select(gorkha.box)
        gorkha.checks()
    win.show_gorkha_checks = show_gorkha_checks
    win.show_dampers = lambda: book.select(dampers.box)
    win.show_queue = lambda: book.select(queue_tab.box)
    win.show_members = lambda: book.select(members.box)
    win.show_member_review = lambda: book.select(findings.box)
    win.show_sizing = findings._sizes

    def open_checks(job):
        """Every check of one finished run of the member review."""
        found = next((saved for saved in saved_runs.values() if saved[1]["folder"].parent.name == job), None)
        if found:
            trial_review.show(win, *found)
        else:
            foot.configure(text="The folder of this run is not on this computer.")
    findings.opener = open_checks

    def review(event=None):
        if not event and book.select() == str(findings.box):
            findings.checks()
            return
        if not event and book.select() == str(dampers.box):
            dampers.show_checks()
            return
        if not event and book.select() == str(gorkha.box):
            gorkha.checks()
            return
        if not event and book.select() != str(split):
            book.select(split)
            foot.configure(text="Choose a trial and double-click its row for member checks.")
            return
        key = grid.identify_row(event.y) if event else grid.focus()
        if key in saved_runs:
            trial_review.show(win, *saved_runs[key])
        elif not event:
            foot.configure(text="Select a run to view its member checks.")

    def show():
        if book.select() != str(split):
            book.select(split)
            foot.configure(text="Choose a trial before opening its run folder.")
            return
        folder = folders.get(grid.focus())
        if folder:
            open_folder(folder, parent=win, title="Trial folder")

    def show_queue():
        t3 = _t3_summary(outputs) if _critical_pending(outputs) else ""       # finished runs are in the run queue tab
        if t3:
            t3_text.configure(text=t3)
            t3_text.pack(fill="x", pady=(0, 6), before=book)
        else:
            t3_text.pack_forget()
        state = queue_state(outputs)
        if state is None:
            line.pack_forget()
            return
        queue_text.configure(text=f"{QUEUE_NAME}   ·   " + state[0])
        line.pack(fill="x", pady=(0, 6), before=book)

    def refresh(*, force=False):
        show_queue()
        try:
            trials = runs(outputs)
            modes = {saved["folder"]: worker_note(saved) for _, saved in trials}
            note = close_notice(trials, modes)
            notice.configure(text=note, foreground="#8d4100" if "Keep" in note else "#09576b")
            rows, active, states, damped, queued = [], [], {}, [], {}
            for name, saved in trials:
                row = dict(zip(COLUMNS, result_row(name, saved, alive=alive)))
                mode = modes[saved["folder"]]
                place = saved["folder"].parents[2]
                if place.match(T3_CRITICAL) or place.match(CRITICAL):
                    row["Critical"] = True
                    row["T3"] = place.match(T3_CRITICAL)
                    if row["Status"] == "UNKNOWN" and mode == "Background":
                        row["Status"] = "STARTING"
                    damped.append((saved["card"]["layout"], row))
                elif place.match(QUEUE) or place.match(EARLIER_QUEUE):
                    row["Final"] = place.match(QUEUE)
                    if row["Final"]:
                        queued[saved["folder"].parent.name] = dict(row)
                    damped.append((saved["card"]["layout"], row))
                states[saved["folder"]] = row["Status"]
                column = trial_comparison.live_column(name, saved, row["Status"], row["Time s"], mode)
                if column:
                    active.append(column)
                row["Worker"] = {"Keep terminal open": "Original terminal",
                                 "Keep any terminal open": "Unverified"}.get(mode, mode or "—")
                interrupted = row["Status"] == "Ended early"
                if interrupted:
                    row["Left h"] = row["Pace"] = ""
                row["Member checks"] = "Incomplete · no review" if interrupted else reports.label(saved)
                tag = "warning" if interrupted or mode.startswith("Keep") else "live" if mode else ""
                rows.append((str(saved["folder"]), tuple(row.get(c, "") for c in cols), tag))
            queue_tab.update(queued)
            results.refresh()
            comparison.update(active, force)
            gorkha.follow(states, force)
            dampers.follow(damped, force)
            findings.follow(states, force)
            folders.clear()
            saved_runs.clear()
            saved_runs.update((str(saved["folder"]), (name, saved)) for name, saved in trials)
            for index, (key, values, tag) in enumerate(rows):
                folders[key] = Path(key)
                if grid.exists(key):
                    grid.item(key, values=values, tags=(tag,))
                    grid.move(key, "", index)
                else:
                    grid.insert("", index, iid=key, values=values, tags=(tag,))
            for key in grid.get_children():
                if key not in folders:
                    grid.delete(key)
            if not grid.selection() and rows:
                first = next((key for key, values, tag in rows if tag == "live"), rows[0][0])
                grid.focus(first)
                grid.selection_set(first)
            selection(force=force)
            foot.configure(text=f"{len(rows)} saved runs   ·   Refreshes every 5 seconds   ·   Closing the monitor leaves workers running. Hibernate pauses the PC.")
        except (OSError, KeyError, TypeError, ValueError) as error:
            comparison.update([])
            dampers.follow([], force)
            findings.follow({}, force)
            foot.configure(text=f"Check trial output. {error}")

    def tick():
        nonlocal timer
        refresh()
        timer = win.after(5000, tick)

    def close(event):
        if event.widget is win and timer is not None:
            win.after_cancel(timer)

    timer = None
    ttk.Button(bar, text="Refresh", command=lambda: refresh(force=True)).pack(side="right", padx=6)
    ttk.Button(bar, text="Open run folder", command=show).pack(side="right")
    ttk.Button(bar, text="Member checks", command=review).pack(side="right", padx=6)
    grid.bind("<Double-1>", review)
    grid.bind("<<TreeviewSelect>>", selection)
    grid.bind("<Return>", lambda event: review())
    win.bind("<Destroy>", close, add="+")
    tick()
    if selected:
        select_trial(selected)
    if show_gorkha:
        win.show_gorkha()
    if show_dampers:
        win.show_dampers()
    return win


def main(argv=None):
    """Print every trial with its progress. [REF docs/source/components/ui/trial_runs.py.md]"""
    from components.ui.live_nltha import LivePeaks
    from components.ui.studio_damped_nltha import COLUMNS, result_row

    parser = argparse.ArgumentParser(description="Progress of the trial runs outside the M0 to M6 folders. It only reads.")
    parser.add_argument("outputs", type=Path)
    parser.add_argument("--gui", action="store_true", help="Monitor trials without starting a solver")
    views = parser.add_mutually_exclusive_group()
    views.add_argument("--gorkha", action="store_true", help="Open the M5 Gorkha XY member comparison with --gui")
    views.add_argument("--dampers", action="store_true", help="Open the M2, M4 and M6 damper comparison with --gui")
    views.add_argument("--review", action="store_true", help="Show the indexed interval and member comparisons with --gui")
    views.add_argument("--sizing", action="store_true", help="Open the read-only member sizing schedule with --gui")
    args = parser.parse_args(argv)
    if args.gui:
        window = monitor(None, args.outputs.resolve(), show_gorkha=args.gorkha, show_dampers=args.dampers)
        if args.review or args.sizing:
            window.show_member_review()
        if args.sizing:
            window.after_idle(window.show_sizing)
        return window.mainloop()
    if args.sizing:
        parser.error("--sizing requires --gui")
    if args.review:
        parser.error("--review requires --gui")
    if args.gorkha or args.dampers:
        parser.error(("--gorkha" if args.gorkha else "--dampers") + " requires --gui")
    shown = ("Case", "Pair", "Dir", "Status", "Time s", "Drift X %", "Drift Y %", "Vx kN", "Vy kN", "Top X mm", "Top Y mm", "Left h")
    rows, peaks = [shown], LivePeaks()
    for name, saved in runs(args.outputs):
        row = dict(zip(COLUMNS, result_row(name, saved, alive=alive, live=peaks.sample(saved, wait=True))))
        rows.append([str(row.get(k, "")) for k in shown])
    for row in rows:
        print("  ".join(v.ljust(max(len(r[k]) for r in rows)) for k, v in enumerate(row)).rstrip())


if __name__ == "__main__":
    main()
