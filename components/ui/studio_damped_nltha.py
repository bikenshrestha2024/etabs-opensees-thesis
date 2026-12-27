"""Damped-outrigger NLTHA form shared by the main GUI and both Studio editions.

[REF docs/source/components/ui/studio_damped_nltha.py.md]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
from pathlib import Path
import subprocess
import sys
import time

from components.inputs.output_contract import atomic_json
from components.model import beam_axial_release
from components.model.outrigger_layout import PRESETS
from components.nonlinear_time_history import damped_outrigger as runner, peak_window, run_health
from components.nonlinear_time_history.device_recording import saved_fvd_peaks
from components.validation import report_folder

TITLE = "4   Run damped NLTHA"
# A tower worker held about 0.5 GB on the 11,000-node cases. Nonlinear RC runs held 4.9 GB.
# Bytes to keep free per run. Measured peaks: 2.0 GiB with designed steel, 6.1 GiB with the finer template sections.
MEMORY_BUDGET = {"ELASTIC_TOWER": int(1.5 * 2**30), "NONLINEAR_RC": 6 * 2**30, "DESIGNED": int(2.5 * 2**30)}
# The coupling-beam solution in the first nonlinear run of a layout held 7.0 GiB for a moment. It is saved, so later runs
# of the layout stay below their own budget. Gravity steps come after it.
SETUP_MEMORY, SETUP_DONE = int(7.5 * 2**30), b"[GRAVITY PROGRESS]"
ACTIVE = ("BUILDING", "GRAVITY", "MODAL", "RUNNING", "STARTING")
STALE_S = 900
WORKERS = (1, 2, 3, 4, 5, 6, 7)
QUEUE_FOLDER = "Nonlinear_Queue"
LEVEL_TEXT = {"Elastic tower + nonlinear FVDs (fast)": "ELASTIC_TOWER",
              "Nonlinear RC frames and walls + FVDs (slow)": "NONLINEAR_RC"}
SLOW = next(text for text, level in LEVEL_TEXT.items() if level == "NONLINEAR_RC")
# Every beam, column, wall, coupling beam, steel brace and FVD nonlinear, over the full record. An empty Cd keeps each layout's own size.
PEAK = "largest demands"        # short trials over the seconds with the largest member demands instead of a number of seconds
ALL_NONLINEAR = {"Model": SLOW, "Direction": "XY + YX", "Seconds (0 = full)": "0", "Solver": "AUTO", "Host braces": "REPLACE",
                 "Cd kN/(m/s)^α": "", "Cd factor": "1.0", "Column core": "CONFINED", "Beam core": "CONFINED", "Coupling beams": "HINGE",
                 "Wall ends": "ALL_ENDS", "Steel": "DESIGNED", "Steel braces": "BUCKLING", "Hinge start × beam": f"{runner.HINGE_START:g}", "Hinge pinching": runner.PINCHING[0],
                 "Beam axial × EA": f"{beam_axial_release.START:g}",
                 "Tolerance m": f"{runner.TOLERANCE['NONLINEAR_RC']:g}", "Time step s": f"{runner.STEP_S['NONLINEAR_RC']:g}"}
# The standard quick check of the project: the same model over the seconds in which the members are loaded most.
QUICK_CHECK = ALL_NONLINEAR | {"Seconds (0 = full)": PEAK}
COLUMNS = {"Case": 40, "Pair": 62, "Dir": 30, "State": 38, "Status": 114, "Time s": 76, "Drift X %": 57,
           "Drift Y %": 57, "Limit %": 51, "Vx kN": 50, "Vy kN": 50, "FVD kN": 50, "Stroke mm": 66, "Wall/pier": 66, "Hinge rad": 60,
           "Pace": 88, "Left h": 44}


def make_jobs(cases, events, orientations, options):
    """List one process per case, pair and direction after checking every choice. Short trials start with the piece that shows most.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    if not cases or not events:
        raise ValueError("Select at least one case and one ground-motion pair.")
    short = options.get("peak_window")
    wanted = [(event, orientation, dict(peak_part=n + 1) if short else {}) for event in events for orientation in orientations
              for n in range(peak_window.parts(event, orientation) if short else 1)]
    if short:
        wanted.sort(key=lambda x: peak_window.rank(x[0], x[1], x[2]["peak_part"]))
    return [dict(name=name, root=Path(root), model_sha256=digest, plan=runner.make_plan(event=event, orientation=orientation, **options, **piece))
            for event, orientation, piece in wanted for name, root, digest in cases]


def job_command(job):
    """The same command a terminal user would run. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    p = job["plan"]
    command = [sys.executable, "-u", "-m", runner.__name__, str(job["root"]), "--model-sha256", job["model_sha256"],
               "--event", p["event"], "--orientation", p["orientation"], "--limit-state", p["limit_state"],
               "--duration", repr(p["duration_s"]), "--method", p["method"], "--hosts", p["host_policy"],
               "--level", p["level"], "--damping", repr(p["damping_percent"]), "--tolerance", repr(p["tolerance"]),
               "--cd-factor", repr(p["cd_factor"]), "--column-core", p["column_core"], "--beam-core", p["beam_core"],
               "--coupling-beams", p["coupling_beams"], "--wall-boundaries", p["wall_boundaries"],
               "--reinforcement", p["reinforcement"], "--braces", p["braces"], "--recovery", p["recovery"],
               "--hinge-stiffness", repr(p["hinge_stiffness"]), "--hinge-pinching", p.get("hinge_pinching", "NONE"), "--beam-axial", repr(p["beam_axial"])]
    if p.get("start_s"):
        command += ["--start", repr(p["start_s"])]
    if p.get("peak_window"):
        command += ["--peak-window", "--peak-part", str(p.get("peak_part") or 1)]
    for name in ("cd", "dt_s"):
        if p[name] is not None:
            command += ["--" + name.removesuffix("_s"), repr(p[name])]
    return command


def report_command(folder, member=None):
    """Command that writes the Excel and Word report of a run, or the history of one member such as "beam 742".

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    command = [sys.executable, "-u", "-m", "components.nonlinear_time_history.run_report", str(folder)]
    if member is not None:
        kind, _, name = member.strip().rpartition(" ")
        if not kind:
            raise ValueError("Type the kind and the name, for example: beam 742, column 60 or coupling beam 844.")
        command += ["--member", kind, name]
    return command


def records_command(case):
    """Command that checks the members of M0 to M6 over all finished earthquake records.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    folder = report_folder.study(case)
    if folder == Path(case).resolve():
        raise ValueError("Open a case that stands in a folder with M0 to M6.")
    return [sys.executable, "-u", "-m", "components.nonlinear_time_history.record_demands", str(folder)]


def common_command(case):
    """Command that gives M0 to M6 the same bars in every beam, column, wall and coupling beam, checks every layout and writes the report.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    return [*records_command(case)[:3], "components.nbc105.common_design", str(report_folder.study(case)), "--report"]


def elastic_command(case):
    """Command that checks every member of this layout under all linked records, elastic and with P-Delta.

    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    return [sys.executable, "-u", "-m", "components.linear_time_history.member_check", str(case)]


def peak_times_folder():
    """Folder with the peak times of all member types and the intervals of the quick check. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return Path(__file__).resolve().parents[2] / peak_window.STUDY


def dampers_command(case):
    """Command that sizes the dampers of M2, M4 and M6 over the full linked earthquakes and writes Excel and Word.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    return [*records_command(case)[:3], "components.sections.fvd_building_sizing", str(report_folder.study(case))]


def _current_inputs(model, plan, cache):
    """Read each model, registered pair catalog and sizing receipt once per queue scan."""
    from components.nbc105.reinforcement_design import latest_design
    from components.shared.file_hashing import sha256_file
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions
    from components.ui.studio_device_workflow import _receipt

    if model not in cache:
        root, digest = model
        case = load_case(root)
        if case.model_sha256 != digest:
            raise ValueError("The model changed. Reopen the linked case.")
        layout = json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {}
        sizing = sha256_file(_receipt(case)) if layout.get("damped") else None
        from components.sections import retained_fvd
        if layout and retained_fvd.selection(case):
            cache["retained", model] = case
        cache[model] = case.config_sha256, sizing, _linked_motions(case)
    config, sizing, motions = cache[model]
    if plan["reinforcement"] == "DESIGNED" and ("design", model) not in cache:
        design = latest_design(*model)
        cache["design", model] = sha256_file(design) if design else None
    records = [{k: r[k] for k in ("event", "component", "dt", "duration", "source_sha256")}
               for r in motions if r["event"] == plan["event"]]
    if len(records) != 2:
        raise ValueError(f"Link the {plan['event']} motion pair first.")
    extra = {}
    if ("retained", model) in cache:
        from components.model.r90_workflow import retained_history
        key = ("linear_reference", model, plan["limit_state"])
        if key not in cache:
            cache[key] = retained_history(cache["retained", model], plan["limit_state"])
        extra["linear_reference"] = cache[key]
    return dict(config_sha256=config, sizing_sha256=sizing, **extra,
                records=records if plan["orientation"] == "XY" else records[::-1], design_hash=cache.get(("design", model)))


def _asked(plan):
    """The plan as it was asked for. A peak trial saves the start and length that its records gave; older runs have neither key and no pinching."""
    plan = dict(dict(start_s=0.0, peak_window=False, hinge_pinching="NONE", peak_part=int(bool(plan.get("peak_window")))), **plan)
    return dict(plan, start_s=0.0, duration_s=0.0) if plan["peak_window"] else plan


def _same_piece(plan):
    """A finished trial counts only when it covers the seconds that its pair has now."""
    pieces = peak_window.pieces(plan["event"], plan["orientation"])
    return not pieces or (plan["start_s"], plan["duration_s"]) == pieces[int(plan.get("peak_part") or 1) - 1]


def still_needed(jobs, alive=run_health.process_alive):
    """Leave out jobs whose exact plan has a finished full record, a finished peak trial or a run that is still going.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    scans, inputs, seen, pending = {}, {}, set(), []
    for job in jobs:
        if job["plan"]["duration_s"]:  # deliberate repeat trials are useful for benchmarking
            pending.append(job)
            continue
        model = (Path(job["root"]), job["model_sha256"])
        key = model + (json.dumps(job["plan"], sort_keys=True),)
        if key in seen:
            continue
        seen.add(key)
        if model not in scans:
            scans[model] = runner.saved_runs(*model)
        done = ("COMPLETED_FULL_RECORD", *(["COMPLETED_TRUNCATED_TRIAL"] if job["plan"].get("peak_window") else []))
        for saved in scans[model]:
            if _asked(saved["card"]["plan"]) != _asked(job["plan"]):
                continue
            if job["plan"].get("peak_window") and not _same_piece(saved["card"]["plan"]):
                continue
            if not saved["card"].get("config_sha256"):
                continue  # historical review only, no input binding
            current = _current_inputs(model, job["plan"], inputs)
            design = current.pop("design_hash", None)
            if any(saved["card"].get(k) != v for k, v in current.items()):
                continue
            if job["plan"]["reinforcement"] == "DESIGNED":
                config = saved["folder"] / "Nonlinear_RC_Config.json"
                if config.is_file():
                    if not design or json.loads(config.read_bytes()).get("expected_reinforcement_sha256") != design:
                        continue
                elif saved["result"].get("status") in done:
                    continue
            ended = any((saved["folder"] / n).is_file() for n in ("Completed.json", "Failed.json"))
            if saved["result"].get("status") in done or not ended and alive(saved["folder"]):
                break
        else:
            pending.append(job)
    return pending


def coverage_line(cases, saved, alive=run_health.process_alive):
    """How far the fully nonlinear runs of each listed layout got. ``saved`` holds (layout, run) pairs.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows = [dict(run_health.describe(run["folder"], alive=alive), layout=name) for name, run in saved
            if run["card"]["plan"]["level"] == "NONLINEAR_RC"]
    return run_health.coverage_text(run_health.coverage(cases, rows))


def _live_control(folder, control, alive):
    """Require the control PID to belong to this run before testing the folder."""
    return bool(control.get("live") and Path(folder).name.rsplit("_", 1)[-1] == str(control.get("pid"))
                and alive(folder))


def result_row(name, saved, now=None, alive=run_health.process_alive, *, live=None):
    """Format one saved run without turning a screen result into an acceptance.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    plan, r = saved["card"]["plan"], saved["result"]
    status = r.get("status", "STARTING")
    active = status in ACTIVE
    progress = saved["folder"] / "Progress.json"
    left, pace = r.get("remaining_hours"), ""
    if active:
        # A nonlinear RC run keeps its own progress file, and a stopped process leaves no final status.
        health = run_health.describe(saved["folder"], now=now, alive=alive)
        if health["reached_s"] != "" and "accepted_s" not in r:
            target = health["target_s"] if isinstance(health["target_s"], (int, float)) else r.get("record_s", 0)
            r = dict(r, accepted_s=health["reached_s"], target_s=target)
            status = "RUNNING"
        pace = health["pace"]
        if left is None and health["remaining_hours"] != "":
            left = health["remaining_hours"]
        if health["state"] == "ENDED EARLY":
            status = "Ended early"
        elif plan["level"] == "NONLINEAR_RC":
            if health["state"] in ("STUCK ON ONE STEP", "UNKNOWN"):
                status = health["state"]
    if status in ACTIVE and progress.is_file() and (now or time.time()) - progress.stat().st_mtime > STALE_S:
        status = "NO RECENT UPDATE"
    if active and status != "Ended early":
        from components.nonlinear_time_history.pilot_control import read_status
        control = read_status(saved["folder"] / "Control")
        if _live_control(saved["folder"], control, alive):
            if control.get("status") == "PAUSED_LIVE":
                status, left, pace = "PAUSED LIVE", None, ""
            elif control.get("pause_requested"):
                status = "PAUSE REQUESTED"
    preview = live is not None and active and status != "Ended early" and plan["level"] == "NONLINEAR_RC"
    if preview:
        r = {**live, **r}
    drift = {n: v["ratio"] for n, v in (r.get("drift_screen") or {}).items()} or r.get("peak_drift") or {}
    shear, legs = r.get("base_shear_peak_kN") or {}, r.get("device_peaks")
    if legs is None and plan["level"] == "NONLINEAR_RC":        # the nonlinear runs keep the damper peaks in their own folder
        legs = saved_fvd_peaks(saved["folder"] / "NONLINEAR_RC" / plan["orientation"])
    no_fvd = r.get("devices") == 0 or name in PRESETS and not PRESETS[name][2]
    end = r.get("target_s", r.get("record_s", 0))
    walls = r.get("wall_checks") or {}
    number = lambda value, form: "" if value is None else format(value, form)
    pending = "Reading" if preview and "accepted_s" in r else "Setup" if preview else ""
    use = walls.get("aci_wall_shear_use") or {}
    ratios = "/".join(number(use[k], ".2f") for k in ("STOREY", "PIER") if k in use)
    rotation = "N/A" if preview and plan.get("coupling_beams") != "HINGE" else pending
    return (name, plan["event"], plan["orientation"], plan["limit_state"],
            {"COMPLETED_FULL_RECORD": "Full record", "COMPLETED_TRUNCATED_TRIAL": "Trial (partial)"}.get(status, status),
            f"{r['accepted_s']:.2f} / {end:.2f}" if "accepted_s" in r else "",
            *(number(100 * drift[n] if n in drift else None, ".4f") or pending for n in "XY"),
            f"{100 * runner.DRIFT_LIMITS[plan['limit_state']]:.1f}",
            *(number(shear.get(n), ",.0f") or pending for n in "XY"),
            *("no FVD" if no_fvd else number(max((d[key] for d in legs or ()), default=None), form)
              for key, form in (("force_kN", ",.0f"), ("stroke_mm", ".2f"))),
            # Shear over the ACI 318-25 rule: all walls of a direction, then the single piers. Runs of earlier versions saved the NBC design limit only.
            ratios or "/".join(number(walls[k], ".2f") + " NBC" for k in ("highest_plane_stress_ratio", "highest_pier_stress_ratio") if walls.get(k) is not None) or pending,
            number(walls.get("highest_beam_rotation_rad"), ".5f") or rotation,
            pace, number(left, ".2f") if active else "")


def _pending_rows(queues, roots, seen):
    """Show queued plans before they have a solver folder, without duplicating a live row."""
    started = set()
    for name, saved in seen:
        plan = saved["card"]["plan"]
        if saved["result"].get("status", "STARTING") in ACTIVE:
            started.add((name, plan["event"], plan["orientation"], plan.get("peak_part", 0)))
    for other in queues:
        for job in other["jobs"]:
            name, status = job["layout"], job["status"]
            if name not in roots or status not in ("WAITING", "RUNNING"):
                continue
            if job.get("model_sha256") and job["model_sha256"] != roots[name][1]:
                continue
            part = job.get("part", 0)
            key = (name, job["pair"], job["direction"], part)
            if status == "RUNNING":
                if key in started or ("part" not in job and any(k[:3] == key[:3] for k in started)):
                    continue
                status = "STARTING"
            yield (name, job["pair"], job["direction"], "", status + (f" · part {part}" if part else ""))


def run_memory(plan):
    """Memory one run needs. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    designed = plan["level"] == "NONLINEAR_RC" and plan.get("reinforcement") == "DESIGNED"
    return MEMORY_BUDGET["DESIGNED" if designed else plan["level"]]


class Queue:
    """Start jobs in order while memory allows, and stop only the processes it started.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """

    def __init__(self, popen=subprocess.Popen):
        self.popen, self.waiting, self.active, self.finished = popen, [], [], []
        self.started = 0
        self.low_space = False

    def add(self, jobs, workers):
        self.workers = workers
        self.waiting.extend(jobs)

    def _room(self, job):
        from components.nonlinear_time_history.batch_execution import _DESKTOP_RESERVE_BYTES, _can_start_parallel_worker, _memory_sample

        # Keep all accepted-state recorders. Pause dispatch before filling the study disk.
        root = job.get("root")
        self.low_space = bool(root and Path(root).is_dir() and shutil.disk_usage(root).free < 12 * 2**30)
        if self.low_space:
            return False
        if not self.active:
            return True
        if len(self.active) >= self.workers:
            return False
        budget = max(run_memory(j["plan"]) for j in (job, *self.active))
        available, resident = _memory_sample([j["process"].pid for j in self.active])
        if not _can_start_parallel_worker(available, resident, budget):
            return False
        need = self._setup_need(job) + sum(max(0, self._setup_need(j) - used) for j, used in zip(self.active, resident))
        return available >= _DESKTOP_RESERVE_BYTES + need

    @staticmethod
    def _setup_need(job):
        """Memory a run may still reach: more while it sets up than while it follows the earthquake."""
        log = job.get("log")
        plan, root = job["plan"], job.get("root")
        settled = (plan["level"] != "NONLINEAR_RC"
                   or (root and runner.coupling_demand_saved(root, job["model_sha256"], plan["limit_state"]))
                   or (log and Path(log).is_file() and SETUP_DONE in Path(log).read_bytes()[:200_000]))
        return run_memory(plan) if settled else SETUP_MEMORY

    def pump(self):
        """Collect finished workers and start at most one more. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        for job in [j for j in self.active if j["process"].poll() is not None]:
            self.active.remove(job)
            self.finished.append(job)
        if self.waiting and self._room(self.waiting[0]):
            self._start(self.waiting.pop(0))

    def _start(self, job):
        from components.nonlinear_time_history.batch_execution import _native_worker_environment, use_fast_cores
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
        use_fast_cores(job["process"].pid)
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


def layout_cases(folder):
    """The M0 to M6 exports inside ``folder`` as (name, path, model fingerprint).

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    from components.model.outrigger_layout import MODEL, PRESETS
    from components.ui.opensees_studio_case import load_case

    rows = [(name, Path(folder) / name) for name in PRESETS if (Path(folder) / name / MODEL).is_file()]
    if not rows:
        raise ValueError(f"No M0 to M6 export lies in {folder}.")
    return [(name, root, load_case(root).model_sha256) for name, root in rows]


def queue_folder(jobs):
    """Queue records lie next to the layouts. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return Path(jobs[0]["root"]).parent / QUEUE_FOLDER


def live_queues(parent, now=None):
    """Status of each queue below ``parent`` that wrote its table in the last minute.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows = []
    for path in sorted((Path(parent) / QUEUE_FOLDER).glob("*/Status.json")):
        try:
            status = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if status["status"] in ("RUNNING", "LOW_SPACE") and (now or time.time()) - status["updated"] < 60:
            rows.append(dict(status, folder=path.parent))
    return rows


def run_queue(jobs, workers, *, folder=None, queue=None, pause=5.0):
    """Run every job with one status table. An empty file named STOP in its folder ends it.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    folder = Path(folder or queue_folder(jobs) / time.strftime("%Y%m%d_%H%M%S"))
    folder.mkdir(parents=True)
    queue = queue or Queue()
    queue.add(jobs, workers)
    return _drive_queue(folder, queue, workers, pause)


def _drive_queue(folder, queue, workers, pause, *, adopted=False):
    """Run a prepared Studio queue. A handoff keeps its original folder and workers."""
    print("[QUEUE]", folder, flush=True)

    def save(state):
        rows = []
        for status, group in (("RUNNING", queue.active), ("WAITING", queue.waiting), ("ENDED", queue.finished)):
            for job in group:
                code = job["process"].returncode if status == "ENDED" else None
                rows.append(dict(layout=job["name"], pair=job["plan"]["event"], direction=job["plan"]["orientation"],
                                 part=job["plan"].get("peak_part", 0), model_sha256=job.get("model_sha256"),
                                 status="FAILED" if code else "DONE" if code == 0 else status, log=str(job.get("log", ""))))
        atomic_json(folder / "Status.json", dict(status=state, updated=time.time(), workers=queue.workers if adopted else workers, jobs=rows,
                                                 scope=runner.SCOPE))

    seen, final = 0, "FINISHED"
    try:
        while queue.waiting or queue.active:
            if (folder / "STOP").is_file():
                final = "STOPPED"
                break
            started = queue.started
            queue.pump()
            if queue.started > started:
                job = queue.active[-1]
                print("[START]", job["name"], job["plan"]["event"], job["plan"]["orientation"], job["log"], flush=True)
            for job in queue.finished[seen:]:
                print("[ENDED]", job["name"], job["plan"]["orientation"], "code", job["process"].returncode, flush=True)
            seen = len(queue.finished)
            save("LOW_SPACE" if getattr(queue, "low_space", False) else "RUNNING")
            time.sleep(pause)
    except BaseException:
        # A dashboard or scheduler fault must not kill already adopted analyses.
        final = "DISPATCH_ERROR" if adopted else "STOPPED"
        raise
    finally:
        if final == "STOPPED":
            queue.stop()
        save(final)
    return final, folder


def start_queue(jobs, workers, popen=subprocess.Popen):
    """Start the windowless queue with these jobs. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    parent = queue_folder(jobs)
    parent.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S") + f"_{time.time_ns() % 10**6}"
    listed = parent / f"Jobs_{stamp}.json"
    atomic_json(listed, [dict(name=j["name"], root=str(j["root"]), model_sha256=j["model_sha256"], plan=j["plan"]) for j in jobs])
    with (parent / f"Queue_{stamp}.log").open("xb") as stream:
        return popen([sys.executable, "-u", "-m", "components.ui.studio_damped_nltha", "--jobs", str(listed), "--workers", str(workers)],
                     cwd=Path(__file__).resolve().parents[2], stdout=stream, stderr=subprocess.STDOUT,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main(argv=None):
    """Run the fully nonlinear M0 to M6 set, or a job list saved by the form, without a window.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    parser = argparse.ArgumentParser(description=main.__doc__.splitlines()[0])
    parser.add_argument("layouts", type=Path, nargs="?", help="Folder that holds M0 to M6")
    parser.add_argument("--jobs", type=Path, help="Job list written by the form")
    parser.add_argument("--only", nargs="+", help="Layouts to run, in this order (default M0 to M6)")
    parser.add_argument("--event", action="append", help="Registered pair. A quick check defaults to all eight pairs.")
    parser.add_argument("--orientation", choices=("XY", "YX", "BOTH"), default="BOTH")
    parser.add_argument("--limit-state", choices=tuple(runner.DRIFT_LIMITS), default="ULS")
    parser.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 runs the full record")
    parser.add_argument("--peak-window", action="store_true", help="Short trials over the seconds with the largest member demands of each pair")
    parser.add_argument("--tolerance", type=float, default=runner.TOLERANCE["NONLINEAR_RC"])
    parser.add_argument("--dt", type=float)
    parser.add_argument("--hinge-stiffness", type=float, choices=runner.HINGE_STIFFNESS, default=runner.HINGE_START)
    parser.add_argument("--hinge-pinching", choices=runner.PINCHING, default=runner.PINCHING[0],
                        help="Pinched loops of the coupling beams as tested; NONE repeats older runs, TRIAL is illustrative, D80_FIT uses D80-1.5")
    parser.add_argument("--beam-axial", type=float, choices=beam_axial_release.RATIOS, default=beam_axial_release.START,
                        help="Axial stiffness share at the soft point of each beam; 1 holds the beams as in older runs")
    parser.add_argument("--workers", type=int, choices=WORKERS, default=2)
    parser.add_argument("--dry-run", action="store_true", help="List the runs and stop")
    args = parser.parse_args(argv)
    if bool(args.jobs) == bool(args.layouts):
        parser.error("Give the folder with M0 to M6, or --jobs.")
    if args.jobs:
        jobs = [dict(job, root=Path(job["root"])) for job in json.loads(args.jobs.read_bytes())]
    else:
        cases = layout_cases(args.layouts)
        if args.only:
            known = {row[0]: row for row in cases}
            if set(args.only) - set(known):
                parser.error("Not found: " + ", ".join(sorted(set(args.only) - set(known))))
            cases = [known[name] for name in args.only]
        options = dict(limit_state=args.limit_state, peak_window=args.peak_window, duration_s=args.duration, level="NONLINEAR_RC", reinforcement="DESIGNED",
                       tolerance=args.tolerance, dt_s=args.dt, hinge_stiffness=args.hinge_stiffness, hinge_pinching=args.hinge_pinching, beam_axial=args.beam_axial)
        directions = ("XY", "YX") if args.orientation == "BOTH" else (args.orientation,)
        # One direction of every layout first, so the layouts can be compared early.
        from components.nbc105.slab550_setup import preferred_event
        if args.peak_window:
            jobs = make_jobs(cases, args.event or list(peak_window.STUDIED), directions, options)
        else:
            events = args.event or [preferred_event(args.layouts)]
            jobs = [job for d in directions for job in make_jobs(cases, events, (d,), options)]
    jobs = still_needed(jobs)
    for job in jobs:
        print(job["name"], job["plan"]["event"], job["plan"]["orientation"], flush=True)
    if args.dry_run or not jobs:
        print(f"{len(jobs)} run(s) needed.", flush=True)
        return 0
    final, folder = run_queue(jobs, args.workers)
    print(f"[{final}]", folder / "Status.json", flush=True)
    bad = any(row["status"] == "FAILED" for row in json.loads((folder / "Status.json").read_bytes())["jobs"])
    return 1 if bad or final != "FINISHED" else 0


def _linked_cd(entries):
    """Display saved coefficients, keeping the solver's per-layout selection intact."""
    from types import SimpleNamespace
    from components.ui.studio_device_workflow import _receipt
    counts = {"M2": 20, "M4": 20, "M6": 40}
    active = sorted(set(entries) & set(counts))
    if not active:
        return "No FVD", "No viscous dampers in this selection."
    pairs = set()
    for name in active:
        entry = entries[name]
        identity = entry["identity"]
        case = SimpleNamespace(root=Path(entry["root"]), model_sha256=identity["model_sha256"])
        review = json.loads(_receipt(case).read_bytes())
        if (review["layout"] != name or review["identity"] != identity
                or len(review["proposed"]) != counts[name]):
            raise ValueError("Recheck the current FVD nomination in " + name)
        pairs.update((leg["parameters"]["Cd"], leg["parameters"]["alpha"]) for leg in review["proposed"])
    if len(pairs) != 1:
        return "By layout", "Review the different saved damper coefficients before starting."
    cd, alpha = pairs.pop()
    return f"{cd:g}", f"Cd {cd:,.0f} per damper  ·  α {alpha:g}  ·  " + ", ".join(active) + " only. Other layouts have no FVD."


def _verify_quick_jobs(jobs):
    """Verify the entire GUI selection before deduplication on an explicit batch start."""
    expected = [(event, axis, part, f"M{i}") for event, axis, part in peak_window.RUN_ORDER for i in range(7)]
    keys = [(j["plan"]["event"], j["plan"]["orientation"], j["plan"]["peak_part"], j["name"]) for j in jobs]
    if keys != expected or len(expected) != 133:
        raise ValueError("The GUI must cover the 19 published pieces for all seven layouts in rank order.")
    for job in jobs:
        p = job["plan"]
        requested = runner.make_plan(event=p["event"], orientation=p["orientation"], peak_part=p["peak_part"],
                                     peak_window=True, level="NONLINEAR_RC", reinforcement="DESIGNED", limit_state="ULS",
                                     tolerance=1e-7, dt_s=.0025, damping_percent=2.5, hinge_pinching="TESTED",
                                     beam_axial=1.e-5, braces="BUCKLING")
        if requested != p:
            raise ValueError(f"Changed numerical settings for {job['name']} {p['event']}")


def build_tab(tab, case, linked_cases, guarded, *, launch_verified_quick=False, monitor_quick=False):
    """Lay out the run form. ``linked_cases`` returns the verified M0 to M6 folders.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk
    from components.nonlinear_time_history import result_book
    from components.ui import opensees_studio_inputs as inputs
    from components.ui.output_folder import open_folder
    from components.ui.studio_device_workflow import _receipt

    win = tab.winfo_toplevel()
    layout = json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {}
    own_name = layout.get("variant") or "Source"
    depth650 = json.loads(case.config_path.read_bytes()).get("member_scope", {}).get("study") == "Depth650_4000"
    from components.ui.live_nltha import LivePeaks
    peaks = LivePeaks()
    queue, folders, timer = Queue(), {}, None
    sizes, nominal = [], None
    if _receipt(case).is_file():
        review = json.loads(_receipt(case).read_bytes())
        sizes, nominal = sorted({r["cd"] for r in review["grid"] if r["eligible"]}), (review.get("selected") or {}).get("Cd")
        legs = len(review["proposed"])
    else:
        legs = 0
    ttk.Label(tab, wraplength=960, justify="left", text=(
        f"Base tab {own_name}   ·   32 physical supports, wall-base points kept as mesh   ·   gravity first, P-Delta on   ·   "
        + ((f"{legs} FVD legs for numerical screening only" if depth650 and not sizes else f"{legs} FVD legs from the saved sizing review") if layout.get("damped") else "conventional case, no FVDs")
        + "\nRunning rows show partial peaks from saved steps. Wall/pier shows storey and pier ratios. Checkpoints can lag. Research screening only.")).pack(anchor="w")
    form = ttk.Frame(tab)
    form.pack(fill="x", pady=4)
    pairs = tk.Listbox(form, selectmode="extended", height=5, exportselection=False, width=22)
    pairs.grid(row=0, column=0, rowspan=6, padx=(0, 10), sticky="ns")

    def reload_pairs():
        pairs.delete(0, "end")
        names = list(dict.fromkeys(r["event"] for r in inputs._linked_motions(case)))
        from components.nbc105.slab550_setup import preferred_event
        primary = preferred_event(case.root.parent)
        for i, event in enumerate(names):
            pairs.insert("end", event)
            if event == primary:
                pairs.selection_set(i)

    values = {}

    def choice(row, column, label, options, start, width):
        ttk.Label(form, text=label).grid(row=row, column=2 * column + 1, sticky="e", padx=3, pady=2)
        values[label] = tk.StringVar(win, value=start)
        box = ttk.Combobox(form, textvariable=values[label], values=options, width=width,
                           state="normal" if label == "Seconds (0 = full)" else "readonly")
        box.grid(row=row, column=2 * column + 2, sticky="w", pady=2)
        return box

    choice(0, 0, "Direction", ["XY + YX", "XY", "YX"], "XY + YX", 12)
    choice(1, 0, "Limit state", list(runner.DRIFT_LIMITS), "ULS", 12)
    choice(2, 0, "Seconds (0 = full)", [PEAK, "0.3", "1", "5", "10", "0"], "0.3", 12)
    choice(3, 0, "Solver", ["AUTO", *runner.METHODS], "AUTO", 12)
    choice(0, 1, "Model", list(LEVEL_TEXT), next(iter(LEVEL_TEXT)), 42)
    choice(1, 1, "Host braces", ["REPLACE", "RETAIN"], "REPLACE", 12)
    cd_box = choice(2, 1, "Cd kN/(m/s)^α", [f"{v:g}" for v in sizes], f"{nominal:g}" if nominal else "", 12)
    choice(3, 1, "Cd factor", ["1.0", "0.85", "1.15"], "1.0", 12)
    choice(0, 2, "Damping %", ["2.5", "2", "1", "5"], "2.5", 6)
    initial_workers = 2
    if monitor_quick:
        current = live_queues(case.root.parent)
        if len(current) == 1 and current[0].get("workers") in WORKERS:
            initial_workers = current[0]["workers"]
    choice(1, 2, "Parallel runs", [str(n) for n in WORKERS], str(initial_workers), 6)
    every = tk.BooleanVar(win, value=False)
    ttk.Checkbutton(form, text="All linked M0–M6", variable=every).grid(row=2, column=5, columnspan=2, sticky="w")
    choice(4, 0, "Column core", list(runner.CORES), "CONFINED", 12)
    choice(4, 1, "Coupling beams", list(runner.COUPLING), "HINGE", 16)
    choice(4, 2, "Wall ends", list(runner.BOUNDARIES), "ALL_ENDS", 12)
    choice(3, 2, "Steel", list(runner.REINFORCEMENT), "DESIGNED", 12)
    choice(5, 0, "Beam core", list(runner.BEAM_CORES), "CONFINED", 12)
    choice(6, 0, "Steel braces", list(runner.BRACES), "BUCKLING", 12)
    choice(6, 1, "Hinge start × beam", [f"{v:g}" for v in sorted(runner.HINGE_STIFFNESS)], f"{runner.HINGE_START:g}", 12)
    choice(6, 2, "Tolerance m", [f"{v:g}" for v in runner.TOLERANCES], f"{runner.TOLERANCE['ELASTIC_TOWER']:g}", 8)
    choice(7, 0, "Time step s", ["", "0.01", "0.005", "0.0025"], "", 12)
    choice(7, 1, "Beam axial × EA", [f"{v:g}" for v in beam_axial_release.RATIOS], f"{beam_axial_release.START:g}", 12)
    choice(7, 2, "Hinge pinching", list(runner.PINCHING), runner.PINCHING[0], 8)

    def follow_model(*_):
        level = LEVEL_TEXT[values["Model"].get()]
        values["Tolerance m"].set(f"{runner.TOLERANCE[level]:g}")
        values["Time step s"].set(f"{runner.STEP_S[level]:g}" if runner.STEP_S[level] else "")
        seconds = values["Seconds (0 = full)"]
        if seconds.get().strip() in ("0.3", PEAK):              # the quick check of each model, unless other seconds were typed
            seconds.set(PEAK if level == "NONLINEAR_RC" else "0.3")

    cd_note = tk.StringVar(win)
    def show_cd(*_):
        if not depth650:
            return
        try:
            linked = linked_cases() if every.get() else {own_name: dict(root=case.root, identity=inputs._identity(case))}
            text, note = _linked_cd(linked)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            text, note = "Check inputs", str(exc)
        cd_note.set(note)
        cd_box.configure(values=[text])
        values["Cd kN/(m/s)^α"].set(text)

    if depth650:
        every.trace_add("write", show_cd)
        show_cd()
        ttk.Label(form, textvariable=cd_note, foreground="#15576b").grid(row=8, column=1, columnspan=4, sticky="w")
    values["Model"].trace_add("write", follow_model)
    keep = tk.BooleanVar(win, value=True)
    ttk.Checkbutton(form, text="Keep running when this window closes", variable=keep).grid(row=8, column=5, columnspan=2, sticky="w")
    ttk.Label(form, foreground="#555555", wraplength=640, text="Cores, coupling beams, wall ends, "
              "steel and brace model apply to the nonlinear RC model. DESIGNED uses the NBC 105 Annex A bars of every member and designs them "
              "first when none are saved. TEMPLATE uses one bar layout per section size. A small beam axial share lets cracked beams "
              "grow longer under the rigid floor. 1 holds them.").grid(row=5, column=3, columnspan=4, sticky="w")

    box = ttk.Frame(tab)
    box.pack(fill="both", expand=True, pady=4)
    table = ttk.Treeview(box, show="headings", columns=list(COLUMNS), height=6)
    for name, width in COLUMNS.items():
        table.heading(name, text=name)
        table.column(name, width=width, minwidth=36, anchor="center")
    bar, across = ttk.Scrollbar(box, command=table.yview), ttk.Scrollbar(box, orient="horizontal", command=table.xview)
    bar.pack(side="right", fill="y")
    across.pack(side="bottom", fill="x")
    table.configure(yscrollcommand=bar.set, xscrollcommand=across.set)
    table.pack(fill="both", expand=True)
    cost = tk.StringVar(win)
    ttk.Label(tab, textvariable=cost, wraplength=1000).pack(anchor="w")

    def show_cost(*_):
        folder = folders.get(next(iter(table.selection()), None))
        if folder is None:
            cost.set("Select a nonlinear run to see its measured solver and recording times.")
            return
        info = run_health.describe(folder)
        if info["s_per_interval"] == "":
            cost.set("Transient timing is unavailable for this run.")
            return
        cost.set(f"{info['accepted_steps']} accepted steps   ·   {info['s_per_interval']} s per interval   ·   "
                 f"Solver and retries {info['solver_hours']} h   ·   Recording {info['capture_hours']} h "
                 f"({info['capture_percent']}%)   ·   Time excludes setup and reports.")

    table.bind("<<TreeviewSelect>>", show_cost)
    show_cost()
    line = tk.StringVar(win, value="Press Quick check M0–M6 for the short nonlinear runs, or pick pairs and press Start. 0 s runs the full record.")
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

    def fill(choice):
        for label, value in choice.items():
            values[label].set(value)
        every.set(True)
        refresh(False)

    def quick_check():
        pairs.selection_set(0, "end")
        if depth650:
            fill(QUICK_CHECK | {"Limit state": "ULS", "Tolerance m": "1e-07", "Time step s": "0.0025",
                                "Damping %": "2.5", "Hinge pinching": "TESTED", "Beam axial × EA": "1e-05"})
        else:
            fill(QUICK_CHECK)
        line.set("Quick check selected for M0 to M6: all pairs, XY and YX, only the seconds with the largest demands. The most useful interval runs first. "
                 "Review connections and reinforcement, then press Start. It is a sizing trial and no full record.")

    def all_nonlinear():
        fill(ALL_NONLINEAR)
        line.set("Full nonlinear record selected for M0 to M6, XY and YX. "
                 "Review connections, reinforcement and short tests before starting.")

    def start(*, authorized_queue=False):
        near_peak = values["Seconds (0 = full)"].get().strip() == PEAK
        seconds = 0.0 if near_peak else float(values["Seconds (0 = full)"].get())
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Seconds must be 0 or a positive number.")
        direction = values["Direction"].get()
        cd = values["Cd kN/(m/s)^α"].get()
        if depth650:
            show_cd()
            if values["Cd kN/(m/s)^α"].get() == "Check inputs":
                raise ValueError(cd_note.get())
            # Numeric readout means use the values from the validated leg receipts.
            # Sending a global override would change the plan key and duplicate a run.
            cd = None
        jobs = make_jobs(cases(), [pairs.get(i) for i in pairs.curselection()],
                         ("XY", "YX") if "+" in direction else (direction,),
                         dict(limit_state=values["Limit state"].get(), duration_s=seconds, peak_window=near_peak, method=values["Solver"].get(),
                              host_policy=values["Host braces"].get(), level=LEVEL_TEXT[values["Model"].get()],
                              damping_percent=float(values["Damping %"].get()), cd=float(cd) if cd else None,
                              cd_factor=float(values["Cd factor"].get()), column_core=values["Column core"].get(),
                              beam_core=values["Beam core"].get(), braces=values["Steel braces"].get(),
                              coupling_beams=values["Coupling beams"].get(), wall_boundaries=values["Wall ends"].get(),
                              hinge_stiffness=float(values["Hinge start × beam"].get()), hinge_pinching=values["Hinge pinching"].get(),
                              beam_axial=float(values["Beam axial × EA"].get()),
                              tolerance=float(values["Tolerance m"].get()),
                              dt_s=float(values["Time step s"].get()) if values["Time step s"].get() else None,
                              reinforcement=values["Steel"].get() if values["Model"].get() == SLOW else "TEMPLATE"))
        if authorized_queue:
            if not depth650 or not near_peak or not keep.get():
                raise ValueError("Automatic start is limited to the verified Depth650 quick queue.")
            if live_queues(case.root.parent):
                raise ValueError("A queue is already working on these layouts.")
            _verify_quick_jobs(jobs)
        listed, jobs = len(jobs), still_needed(jobs)
        if not jobs:
            raise ValueError("Every selected run already has a full record or is still running.")
        left_out = f" {listed - len(jobs)} already finished or running are left out." if listed > len(jobs) else ""
        length = "the seconds with the largest demands, a sizing trial" if near_peak else "full records, which can take hours each" if seconds == 0 else f"the first {seconds:g} s"
        if authorized_queue or messagebox.askyesno("Run damped NLTHA", f"Start {len(jobs)} run(s) over {length}?{left_out}", parent=win):
            if keep.get():
                start_queue(jobs, int(values["Parallel runs"].get()))
                line.set("Queue started. It keeps running when this window closes. Stop ends it.")
            else:
                queue.add(jobs, int(values["Parallel runs"].get()))
                refresh(False)

    def refresh(again=True):
        nonlocal timer
        try:
            queue.pump()
            picked = {folders[item] for item in table.selection() if item in folders}
            roots = {name: (Path(root), digest) for name, root, digest in cases()}
            queues = live_queues(case.root.parent)
            if monitor_quick and len(queues) == 1 and queues[0].get("workers") in WORKERS:
                current_limit = str(queues[0]["workers"])
                if values["Parallel runs"].get() != current_limit:
                    values["Parallel runs"].set(current_limit)
            seen, rows, warnings, reading = [], [], [], set()
            for name, (root, digest) in roots.items():
                for saved in runner.saved_runs(root, digest):
                    try:
                        live = None
                        if (saved["card"]["plan"]["level"] == "NONLINEAR_RC" and
                                saved["result"].get("status", "STARTING") in ACTIVE):
                            reading.add(saved["folder"])
                            live = peaks.sample(saved)
                        row = result_row(name, saved, live=live)
                    except (OSError, ValueError, KeyError, TypeError) as exc:
                        warnings.append(f"{name} · {exc}")
                        plan = saved["card"].get("plan", {})
                        row = (name, plan.get("event", ""), plan.get("orientation", ""),
                               plan.get("limit_state", ""), "Check output")
                    rows.append((row, saved["folder"]))
                    seen.append((name, saved))
            peaks.retain(reading)
            rows.extend((row, None) for row in _pending_rows(queues, roots, seen))
            position = table.yview()[0]
            table.delete(*table.get_children())
            folders.clear()
            for row, folder in rows:
                item = table.insert("", "end", values=row)
                if folder is not None:
                    folders[item] = folder
                    if folder in picked:
                        table.selection_add(item)
            table.yview_moveto(position)
            chosen = [pairs.get(i) for i in pairs.curselection()]
            if len(chosen) == 1:
                state, axial = values["Limit state"].get(), float(values["Beam axial × EA"].get())
                matching = [(name, run) for name, run in seen
                            if run["card"]["plan"].get("event") == chosen[0]
                            and run["card"]["plan"].get("limit_state") == state
                            and run["card"]["plan"].get("beam_axial", beam_axial_release.HELD) == axial]
                covered.set(f"History for {chosen[0]}, {state}, beam EA × {axial:g} across settings. "
                            + coverage_line(list(roots), matching))
            else:
                covered.set("Select one motion for its XY and YX history. Start checks each selected plan separately.")
            bad = [j for j in queue.finished if j["process"].returncode]
            for other in queues:
                count = {s: sum(j["status"] == s for j in other["jobs"]) for s in ("RUNNING", "WAITING", "DONE", "FAILED")}
                line.set(("Low disk space · dispatch paused · " if other["status"] == "LOW_SPACE" else "Queue ") + other["folder"].name + ": " + " · ".join(f"{n} {s.lower()}" for s, n in count.items()))
            if queue.active or queue.waiting or queue.finished:
                line.set(f"{len(queue.active)} running · {len(queue.waiting)} waiting · {len(queue.finished)} ended"
                         + (f" · {len(bad)} with errors, see {bad[-1]['log'].name}" if bad else "")
                         + (" · waiting runs start only while this window is open" if queue.waiting else ""))
            if warnings:
                covered.set("Check this run's output. " + warnings[0])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            line.set(f"Check the run list. {exc}")
        if again:
            timer = win.after(5000, refresh)

    def stop():
        for other in live_queues(case.root.parent):
            if messagebox.askyesno("Stop runs", f"Stop queue {other['folder'].name}? Accepted steps stay saved.", parent=win):
                (other["folder"] / "STOP").touch()
        if queue.active or queue.waiting:
            if messagebox.askyesno("Stop runs", "Stop the runs started here? Accepted steps stay saved.", parent=win):
                queue.stop()
                refresh(False)

    def live_control(paused):
        """Pause or resume one selected transient worker without closing OpenSees.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        from components.nonlinear_time_history.pilot_control import read_status, request_pause
        ids = table.selection()
        if len(ids) != 1 or ids[0] not in folders:
            raise ValueError("Select one live run.")
        path = folders[ids[0]] / "Control"
        state = read_status(path)
        if not _live_control(folders[ids[0]], state, run_health.process_alive):
            raise ValueError("Wait for transient steps. Closed workers need a new run.")
        request_pause(path, paused=paused, run_id=state["run_id"])
        cost.set("Pause requested. Wait for PAUSED LIVE before hibernating. Keep the worker open."
                 if paused else "Resume requested for the selected live worker.")

    def show_folder():
        picked = next(iter(table.selection()), None)
        target = folders.get(picked) or runner.runs_folder(case.root)
        if not target.is_dir():
            raise ValueError("No runs are saved for this case yet.")
        open_folder(target, parent=win, title=TITLE)

    def figures():
        picked = folders.get(next(iter(table.selection()), None))
        if picked is None or not (Path(picked) / "Inputs.json").is_file():
            raise ValueError("Select a run first.")
        # A running or stopped run is drawn again each time, because it may have saved more steps.
        done = (Path(picked) / "Completed.json").is_file()
        open_folder(done and result_book.latest_book(picked) or result_book.build(picked), parent=win, title=TITLE)

    def in_background(command, waiting, folder_of=Path):
        """Run a report writer while the form stays usable, then open what it made."""
        process = subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                   env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        line.set(waiting)

        def finished():
            if process.poll() is None:
                win.after(500, finished)
                return
            said = process.stdout.read().strip().splitlines() or ["No message."]
            made = next((s.removeprefix("[OUTPUT] ") for s in said if s.startswith("[OUTPUT] ")), None)
            line.set(f"Saved {Path(made).name}." if made else said[-1])
            if made:
                open_folder(folder_of(made), parent=win, title=TITLE)

        finished()

    def write_report(member=None):
        picked = folders.get(next(iter(table.selection()), None))
        if picked is None or not (Path(picked) / "Inputs.json").is_file():
            raise ValueError("Select a run first.")
        in_background(report_command(picked, member), "Saving the member history." if member else "Writing the Excel and Word report. This takes about a minute.",
                      (lambda made: Path(made).parent) if member else Path)

    def member_history():
        asked = simpledialog.askstring("Member history", "Kind and name, for example beam 742, column 60, wall 12,\ncoupling beam 844 or pier X6_Z0-2.3_X6-8@0", parent=win)
        if asked:
            write_report(asked)

    def compare():
        if any(i not in folders for i in table.selection()):
            raise ValueError("Waiting jobs do not have results yet. Select finished runs.")
        picked = [folders[i] for i in table.selection()]
        runs = {json.loads((Path(p) / "Inputs.json").read_bytes())["layout"] or Path(p).parents[2].name: p for p in picked}
        if len(picked) < 2 or len(runs) != len(picked):
            raise ValueError("Tick All linked M0–M6, then select one finished run of each layout with Ctrl.")
        made = result_book.compare(dict(sorted(runs.items())), report_folder.comparison(case.root))
        report_folder.write_index(report_folder.reports_root(case.root))
        open_folder(made, parent=win, title=TITLE)

    def records():
        in_background(records_command(case.root), "Checking every member over all finished records. This takes a minute or two.")

    def same_bars():
        in_background(common_command(case.root), "Designing one set of bars that carries M0 to M6. All checks and the Excel and Word report follow. This takes about ten minutes.")

    def elastic():
        in_background(elastic_command(case.root), "Checking every member under the linked records on the elastic building. This takes one to three minutes.")

    def peak_times():
        open_folder(peak_times_folder(), parent=win, title="Peak times and intervals")

    def dampers():
        in_background(dampers_command(case.root), "Sizing the dampers of M2, M4 and M6 over the full earthquakes. This takes about ten minutes.")

    def steel():
        from components.nbc105.reinforcement_design import latest_design

        saved = latest_design(case.root, case.model_sha256)
        if saved is None:
            raise ValueError("No steel design is saved for this case. Use Run all checks with the design stage.")
        open_folder(saved.parent, parent=win, title="Reinforcement design")

    this_run = (("Quick check M0–M6", quick_check), ("Full records M0–M6", all_nonlinear), ("Start", start), ("Stop", stop), ("Open run folder", show_folder), ("Result figures", figures),
                ("Excel and Word report", write_report), ("Member history", member_history), ("Reload pairs", reload_pairs))
    whole_study = (("Same bars M0–M6", same_bars), ("Steel design", steel), ("Elastic member check", elastic), ("Size dampers", dampers),
                   ("Compare layouts", compare), ("Check all records", records), ("Peak times", peak_times))
    live = (("Pause selected", lambda: live_control(True)), ("Resume selected", lambda: live_control(False)))
    for buttons in (this_run, whole_study, live):
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=(0, 3))
        for text, fn in buttons:
            ttk.Button(row, text=text, command=guarded(fn)).pack(side="left", padx=3)
    try:
        reload_pairs()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        line.set(f"Link the eight registered pairs in tab 2 first. {exc}")
    refresh()
    if launch_verified_quick or monitor_quick:
        quick_check()
    if launch_verified_quick:
        start(authorized_queue=True)
    def release_reader(event):
        if event.widget is win:
            if timer:
                win.after_cancel(timer)
            peaks.close()
    win.bind("<Destroy>", release_reader, add="+")
    return queue


if __name__ == "__main__":
    raise SystemExit(main())
