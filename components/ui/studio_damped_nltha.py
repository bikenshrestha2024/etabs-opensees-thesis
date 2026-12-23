"""Damped-outrigger NLTHA form shared by the main GUI and both Studio editions.

[REF docs/source/components/ui/studio_damped_nltha.py.md]
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import time

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history import damped_outrigger as runner, run_health

TITLE = "4   Run damped NLTHA"
# A tower worker held about 0.5 GB on the 11,000-node cases. Nonlinear RC runs held 4.9 GB.
MEMORY_BUDGET = {"ELASTIC_TOWER": int(1.5 * 2**30), "NONLINEAR_RC": 6 * 2**30}
STALE_S = 900
LEVEL_TEXT = {"Elastic tower + nonlinear FVDs (fast)": "ELASTIC_TOWER",
              "Nonlinear RC frames and walls + FVDs (slow)": "NONLINEAR_RC"}
SLOW = next(text for text, level in LEVEL_TEXT.items() if level == "NONLINEAR_RC")
# Every beam, column, wall, coupling beam, steel brace and FVD nonlinear, over the full record. An empty Cd keeps each layout's own size.
ALL_NONLINEAR = {"Model": SLOW, "Direction": "XY + YX", "Seconds (0 = full)": "0", "Solver": "AUTO", "Host braces": "REPLACE",
                 "Cd kN/(m/s)^α": "", "Cd factor": "1.0", "Column core": "CONFINED", "Beam core": "CONFINED", "Coupling beams": "HINGE",
                 "Wall ends": "END_ZONES", "Steel": "DESIGNED", "Steel braces": "BUCKLING"}
COLUMNS = {"Case": 60, "Pair": 90, "Dir": 40, "State": 46, "Status": 150, "Time s": 90, "Drift X %": 72,
           "Drift Y %": 72, "Limit %": 60, "Vx kN": 76, "Vy kN": 76, "FVD kN": 76, "Stroke mm": 76, "Pier stress": 80, "Beam hinge rad": 96, "Left h": 56}


def make_jobs(cases, events, orientations, options):
    """List one process per case, pair and direction after checking every choice.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    if not cases or not events:
        raise ValueError("Select at least one case and one ground-motion pair.")
    return [dict(name=name, root=Path(root), model_sha256=digest,
                 plan=runner.make_plan(event=event, orientation=orientation, **options))
            for name, root, digest in cases for event in events for orientation in orientations]


def job_command(job):
    """The same command a terminal user would run. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    p = job["plan"]
    command = [sys.executable, "-u", "-m", runner.__name__, str(job["root"]), "--model-sha256", job["model_sha256"],
               "--event", p["event"], "--orientation", p["orientation"], "--limit-state", p["limit_state"],
               "--duration", repr(p["duration_s"]), "--method", p["method"], "--hosts", p["host_policy"],
               "--level", p["level"], "--damping", repr(p["damping_percent"]), "--tolerance", repr(p["tolerance"]),
               "--cd-factor", repr(p["cd_factor"]), "--column-core", p["column_core"], "--beam-core", p["beam_core"],
               "--coupling-beams", p["coupling_beams"], "--wall-boundaries", p["wall_boundaries"],
               "--reinforcement", p["reinforcement"], "--braces", p["braces"], "--recovery", p["recovery"]]
    return command + (["--cd", repr(p["cd"])] if p["cd"] is not None else [])


def still_needed(jobs, alive=run_health.process_alive):
    """Leave out jobs whose exact plan has a finished full record or a run that is still going.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    def covered(job):
        for saved in runner.saved_runs(job["root"], job["model_sha256"]):
            same = all(saved["card"]["plan"].get(k) == v for k, v in job["plan"].items())
            ended = any((saved["folder"] / n).is_file() for n in ("Completed.json", "Failed.json"))
            if same and (saved["result"].get("status") == "COMPLETED_FULL_RECORD" or not ended and alive(saved["folder"])):
                return True
        return False

    return [job for job in jobs if job["plan"]["duration_s"] or not covered(job)]


def coverage_line(cases, saved, alive=run_health.process_alive):
    """How far the fully nonlinear runs of each listed layout got. ``saved`` holds (layout, run) pairs.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows = [dict(run_health.describe(run["folder"], alive=alive), layout=name) for name, run in saved
            if run["card"]["plan"]["level"] == "NONLINEAR_RC"]
    return run_health.coverage_text(run_health.coverage(cases, rows))


def result_row(name, saved, now=None):
    """Format one saved run without turning a screen result into an acceptance.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    plan, r = saved["card"]["plan"], saved["result"]
    status = r.get("status", "STARTING")
    active = status in ("BUILDING", "GRAVITY", "MODAL", "RUNNING", "STARTING")
    progress = saved["folder"] / "Progress.json"
    if active and progress.is_file() and (now or time.time()) - progress.stat().st_mtime > STALE_S:
        status = "NO RECENT UPDATE"
    drift = {n: v["ratio"] for n, v in (r.get("drift_screen") or {}).items()} or r.get("peak_drift") or {}
    shear, legs = r.get("base_shear_peak_kN") or {}, r.get("device_peaks") or []
    end = r.get("target_s", r.get("record_s", 0))
    walls = r.get("wall_checks") or {}
    number = lambda value, form: "" if value is None else format(value, form)
    return (name, plan["event"], plan["orientation"], plan["limit_state"],
            {"COMPLETED_FULL_RECORD": "Full record", "COMPLETED_TRUNCATED_TRIAL": "Trial (partial)"}.get(status, status),
            f"{r['accepted_s']:.2f} / {end:.2f}" if "accepted_s" in r else "",
            *(number(100 * drift[n] if n in drift else None, ".4f") for n in "XY"),
            f"{100 * runner.DRIFT_LIMITS[plan['limit_state']]:.1f}",
            *(number(shear.get(n), ",.0f") for n in "XY"),
            number(max((d["force_kN"] for d in legs), default=None), ",.0f"),
            number(max((d["stroke_mm"] for d in legs), default=None), ".2f"),
            number(walls.get("highest_pier_stress_ratio"), ".2f"), number(walls.get("highest_beam_rotation_rad"), ".5f"),
            number(r.get("remaining_hours"), ".2f") if active else "")


class Queue:
    """Start jobs in order while memory allows, and stop only the processes it started.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """

    def __init__(self, popen=subprocess.Popen):
        self.popen, self.waiting, self.active, self.finished = popen, [], [], []
        self.started = 0

    def add(self, jobs, workers):
        self.workers = workers
        self.waiting.extend(jobs)

    def _room(self, job):
        from components.nonlinear_time_history.batch_execution import _can_start_parallel_worker, _memory_sample

        if not self.active:
            return True
        if len(self.active) >= self.workers:
            return False
        budget = max(MEMORY_BUDGET[j["plan"]["level"]] for j in (job, *self.active))
        return _can_start_parallel_worker(*_memory_sample([j["process"].pid for j in self.active]), budget)

    def pump(self):
        """Collect finished workers and start at most one more. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        for job in [j for j in self.active if j["process"].poll() is not None]:
            self.active.remove(job)
            self.finished.append(job)
        if self.waiting and self._room(self.waiting[0]):
            self._start(self.waiting.pop(0))

    def _start(self, job):
        from components.nonlinear_time_history.batch_execution import _native_worker_environment
        from components.ui.studio_device_workflow import _receipt
        from components.ui.opensees_studio_case import load_case

        folder = _receipt(load_case(job["root"])).parent
        folder.mkdir(parents=True, exist_ok=True)
        self.started += 1
        job["log"] = folder / f"Damped_NLTHA_{time.time_ns()}_{self.started}.log"
        with job["log"].open("xb") as stream:
            job["process"] = self.popen(
                job_command(job), cwd=Path(__file__).resolve().parents[2], env=_native_worker_environment(),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdout=stream, stderr=subprocess.STDOUT)
        self.active.append(job)

    def stop(self):
        """Cancel waiting jobs and end active ones. Accepted steps stay on disk.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        self.waiting.clear()
        for job in self.active:
            if job["process"].poll() is None:
                job["process"].terminate()
                job["process"].wait(timeout=30)
            for line in job["log"].read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("[OUTPUT] "):
                    out = Path(line[9:])
                    if not (out / "Completed.json").is_file() and not (out / "Failed.json").is_file():
                        old = json.loads((out / "Progress.json").read_bytes()) if (out / "Progress.json").is_file() else {}
                        atomic_json(out / "Failed.json", dict(old, status="STOPPED BY USER", scope=runner.SCOPE))
        self.finished.extend(self.active)
        self.active.clear()


def build_tab(tab, case, linked_cases, guarded):
    """Lay out the run form. ``linked_cases`` returns the verified M0 to M6 folders.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, ttk
    from components.nonlinear_time_history import result_book
    from components.ui import opensees_studio_inputs as inputs
    from components.ui.output_folder import open_folder
    from components.ui.studio_device_workflow import _receipt

    win = tab.winfo_toplevel()
    layout = json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {}
    own_name = layout.get("variant") or "Source"
    queue, folders, timer = Queue(), {}, None
    sizes, nominal = [], None
    if _receipt(case).is_file():
        review = json.loads(_receipt(case).read_bytes())
        sizes, nominal = sorted({r["cd"] for r in review["grid"] if r["eligible"]}), review["selected"]["Cd"]
        legs = len(review["proposed"])
    else:
        legs = 0
    ttk.Label(tab, wraplength=960, justify="left", text=(
        f"{own_name}   ·   32 physical supports, wall-base points kept as mesh   ·   gravity first, P-Delta on   ·   "
        + (f"{legs} FVD legs from the saved sizing review" if layout.get("damped") else "conventional case, no FVDs")
        + "\nResearch runs. A drift inside the limit is a screen, not design acceptance.")).pack(anchor="w")
    form = ttk.Frame(tab)
    form.pack(fill="x", pady=4)
    pairs = tk.Listbox(form, selectmode="extended", height=5, exportselection=False, width=22)
    pairs.grid(row=0, column=0, rowspan=6, padx=(0, 10), sticky="ns")

    def reload_pairs():
        pairs.delete(0, "end")
        names = list(dict.fromkeys(r["event"] for r in inputs._linked_motions(case)))
        for i, event in enumerate(names):
            pairs.insert("end", event)
            if event == "Kobe":
                pairs.selection_set(i)

    values = {}

    def choice(row, column, label, options, start, width):
        ttk.Label(form, text=label).grid(row=row, column=2 * column + 1, sticky="e", padx=3, pady=2)
        values[label] = tk.StringVar(win, value=start)
        box = ttk.Combobox(form, textvariable=values[label], values=options, width=width,
                           state="normal" if label == "Seconds (0 = full)" else "readonly")
        box.grid(row=row, column=2 * column + 2, sticky="w", pady=2)

    choice(0, 0, "Direction", ["XY + YX", "XY", "YX"], "XY + YX", 12)
    choice(1, 0, "Limit state", list(runner.DRIFT_LIMITS), "ULS", 12)
    choice(2, 0, "Seconds (0 = full)", ["0.3", "1", "5", "10", "0"], "0.3", 12)
    choice(3, 0, "Solver", ["AUTO", *runner.METHODS], "AUTO", 12)
    choice(0, 1, "Model", list(LEVEL_TEXT), next(iter(LEVEL_TEXT)), 42)
    choice(1, 1, "Host braces", ["REPLACE", "RETAIN"], "REPLACE", 12)
    choice(2, 1, "Cd kN/(m/s)^α", [f"{v:g}" for v in sizes], f"{nominal:g}" if nominal else "", 12)
    choice(3, 1, "Cd factor", ["1.0", "0.85", "1.15"], "1.0", 12)
    choice(0, 2, "Damping %", ["2.5", "2", "1", "5"], "2.5", 6)
    choice(1, 2, "Parallel runs", ["1", "2", "3", "4"], "2", 6)
    every = tk.BooleanVar(win, value=False)
    ttk.Checkbutton(form, text="All linked M0–M6", variable=every).grid(row=2, column=5, columnspan=2, sticky="w")
    choice(4, 0, "Column core", list(runner.CORES), "CONFINED", 12)
    choice(4, 1, "Coupling beams", list(runner.COUPLING), "HINGE", 16)
    choice(4, 2, "Wall ends", list(runner.BOUNDARIES), "END_ZONES", 12)
    choice(3, 2, "Steel", list(runner.REINFORCEMENT), "DESIGNED", 12)
    choice(5, 0, "Beam core", list(runner.BEAM_CORES), "CONFINED", 12)
    choice(6, 0, "Steel braces", list(runner.BRACES), "BUCKLING", 12)
    ttk.Label(form, foreground="#555555", wraplength=640, text="Cores, coupling beams, wall ends, "
              "steel and brace model apply to the nonlinear RC model. DESIGNED uses the NBC 105 Annex A bars of every member and designs them "
              "first when none are saved. TEMPLATE uses one bar layout per section size.").grid(row=5, column=3, columnspan=4, sticky="w")

    box = ttk.Frame(tab)
    box.pack(fill="both", expand=True, pady=4)
    table = ttk.Treeview(box, show="headings", columns=list(COLUMNS), height=9)
    for name, width in COLUMNS.items():
        table.heading(name, text=name)
        table.column(name, width=width, minwidth=36, anchor="center")
    bar = ttk.Scrollbar(box, command=table.yview)
    bar.pack(side="right", fill="y")
    table.configure(yscrollcommand=bar.set)
    table.pack(fill="both", expand=True)
    line = tk.StringVar(win, value="Pick pairs and press Start. Try 0.3 s first, then 0 for the full record.")
    ttk.Label(tab, textvariable=line, wraplength=960).pack(anchor="w")
    covered = tk.StringVar(win)
    ttk.Label(tab, textvariable=covered, wraplength=960, justify="left").pack(anchor="w")

    def cases():
        if not every.get():
            return [(own_name, case.root, case.model_sha256)]
        rows = [(name, entry["root"], entry["identity"]["model_sha256"]) for name, entry in linked_cases().items()
                if name != "Source study"]
        if not rows:
            raise ValueError("Link the M0–M6 folder at the top of this window first.")
        return rows

    def all_nonlinear():
        for label, value in ALL_NONLINEAR.items():
            values[label].set(value)
        every.set(True)
        refresh(False)
        line.set("Set for M0 to M6 with every member nonlinear, both directions, full record. Press Start.")

    def start():
        seconds = float(values["Seconds (0 = full)"].get())
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Seconds must be 0 or a positive number.")
        direction = values["Direction"].get()
        cd = values["Cd kN/(m/s)^α"].get()
        jobs = make_jobs(cases(), [pairs.get(i) for i in pairs.curselection()],
                         ("XY", "YX") if "+" in direction else (direction,),
                         dict(limit_state=values["Limit state"].get(), duration_s=seconds, method=values["Solver"].get(),
                              host_policy=values["Host braces"].get(), level=LEVEL_TEXT[values["Model"].get()],
                              damping_percent=float(values["Damping %"].get()), cd=float(cd) if cd else None,
                              cd_factor=float(values["Cd factor"].get()), column_core=values["Column core"].get(),
                              beam_core=values["Beam core"].get(), braces=values["Steel braces"].get(),
                              coupling_beams=values["Coupling beams"].get(), wall_boundaries=values["Wall ends"].get(),
                              reinforcement=values["Steel"].get() if values["Model"].get() == SLOW else "TEMPLATE"))
        listed, jobs = len(jobs), still_needed(jobs)
        if not jobs:
            raise ValueError("Every selected run already has a full record or is still running.")
        left_out = f" {listed - len(jobs)} already finished or running are left out." if listed > len(jobs) else ""
        length = "full records, which can take hours each" if seconds == 0 else f"the first {seconds:g} s"
        if messagebox.askyesno("Run damped NLTHA", f"Start {len(jobs)} run(s) over {length}?{left_out}", parent=win):
            queue.add(jobs, int(values["Parallel runs"].get()))
            refresh(False)

    def refresh(again=True):
        nonlocal timer
        try:
            queue.pump()
            picked = {folders.get(item) for item in table.selection()}
            table.delete(*table.get_children())
            folders.clear()
            roots = {name: (Path(root), digest) for name, root, digest in cases()}
            seen = []
            for name, (root, digest) in roots.items():
                for saved in runner.saved_runs(root, digest):
                    item = table.insert("", "end", values=result_row(name, saved))
                    folders[item] = saved["folder"]
                    seen.append((name, saved))
                    if saved["folder"] in picked:
                        table.selection_add(item)
            covered.set(coverage_line(list(roots), seen))
            bad = [j for j in queue.finished if j["process"].returncode]
            if queue.active or queue.waiting or queue.finished:
                line.set(f"{len(queue.active)} running · {len(queue.waiting)} waiting · {len(queue.finished)} ended"
                         + (f" · {len(bad)} with errors, see {bad[-1]['log'].name}" if bad else "")
                         + (" · waiting runs start only while this window is open" if queue.waiting else ""))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            line.set(f"Check the run list. {exc}")
        if again:
            timer = win.after(5000, refresh)

    def stop():
        if queue.active or queue.waiting:
            if messagebox.askyesno("Stop runs", "Stop the runs started here? Accepted steps stay saved.", parent=win):
                queue.stop()
                refresh(False)

    def show_folder():
        picked = next(iter(table.selection()), None)
        target = folders.get(picked) or runner.runs_folder(case.root)
        if not target.is_dir():
            raise ValueError("No runs are saved for this case yet.")
        open_folder(target, parent=win, title=TITLE)

    def figures():
        picked = folders.get(next(iter(table.selection()), None))
        if picked is None or not (Path(picked) / "Completed.json").is_file():
            raise ValueError("Select a finished run first.")
        open_folder(result_book.latest_book(picked) or result_book.build(picked), parent=win, title=TITLE)

    def compare():
        picked = [folders[i] for i in table.selection()]
        runs = {json.loads((Path(p) / "Inputs.json").read_bytes())["layout"] or Path(p).parents[2].name: p for p in picked}
        if len(picked) < 2 or len(runs) != len(picked):
            raise ValueError("Tick All linked M0–M6, then select one finished run of each layout with Ctrl.")
        target = result_book._next(Path(picked[0]).parent, "LAYOUT_COMPARISON")
        open_folder(result_book.compare(dict(sorted(runs.items())), target), parent=win, title=TITLE)

    def steel():
        from components.nbc105.reinforcement_design import latest_design

        saved = latest_design(case.root, case.model_sha256)
        if saved is None:
            raise ValueError("No steel design is saved for this case. Use Run all checks with the design stage.")
        open_folder(saved.parent, parent=win, title="Reinforcement design")

    row = ttk.Frame(tab)
    row.pack(fill="x")
    for text, fn in (("Set all M0–M6 nonlinear", all_nonlinear), ("Start", start), ("Stop", stop), ("Open run folder", show_folder), ("Result figures", figures),
                     ("Compare layouts", compare), ("Steel design", steel), ("Reload pairs", reload_pairs)):
        ttk.Button(row, text=text, command=guarded(fn)).pack(side="left", padx=3)
    try:
        reload_pairs()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        line.set(f"Link the eight registered pairs in tab 2 first. {exc}")
    refresh()
    win.bind("<Destroy>", lambda e: win.after_cancel(timer) if e.widget is win and timer else None, add="+")
    return queue
