"""Run two independent native full-building M6 step trials without displacing active jobs."""

import argparse
import html
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .m6_checks import rejected_count
    from .m6_direct_trial import (
        CARRY_DEST,
        DEST,
        EARLY_DEST,
        FULL_STEP_LIMIT,
        GUARDED_DEST,
        GUARDED_LIMIT,
        HOME,
        PLANNED_DEST,
        PROFILE,
        SEVEN_DEST,
        SEVEN_LIMIT,
        TARGET,
        alongside_ready,
        commit_gib,
        digest,
        read,
        storage_gib,
    )
    from .m6_step_compare import compare
else:
    from m6_checks import rejected_count
    from m6_direct_trial import (
        CARRY_DEST,
        DEST,
        EARLY_DEST,
        FULL_STEP_LIMIT,
        GUARDED_DEST,
        GUARDED_LIMIT,
        HOME,
        PLANNED_DEST,
        PROFILE,
        SEVEN_DEST,
        SEVEN_LIMIT,
        TARGET,
        alongside_ready,
        commit_gib,
        digest,
        read,
        storage_gib,
    )
    from m6_step_compare import compare

CUTBACK_LIMITS = {
    SEVEN_DEST: SEVEN_LIMIT,
    EARLY_DEST: FULL_STEP_LIMIT,
    GUARDED_DEST: GUARDED_LIMIT,
    CARRY_DEST: GUARDED_LIMIT,
    PLANNED_DEST: GUARDED_LIMIT,
}
CUTBACK_LABELS = {
    SEVEN_DEST: "Seven",
    EARLY_DEST: "Early",
    GUARDED_DEST: "Guarded",
    CARRY_DEST: "Carry",
    PLANNED_DEST: "Planned",
}
NPT = timezone(timedelta(hours=5, minutes=45))
REF = HOME / "SharedPair"
TRIAL = Path(__file__).resolve().with_name("m6_direct_trial.py")
CORES = TRIAL.with_name("m6_performance_cores.py")
END = {"FAILED", "FULL SOLVER COMPLETE"}
AXES = ("XY", "YX")
FIELDS = (
    "Case",
    "Status",
    "Accepted (s)",
    "Retries",
    "Last step (ms)",
    "Max force residual (kN)¹",
    "Finish NPT",
)


def write(path, data):
    tmp = path.with_suffix(".tmp." + str(os.getpid()))
    tmp.write_text(data, encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.1)


def stamp(t):
    return datetime.fromtimestamp(t, NPT).strftime("%d %b %H:%M")


def pace_estimates(state, age, dt_samples):
    """Suppress estimates during slow retries, startup or insufficient observations."""
    t = state.get("accepted_s", 0)
    elapsed = state.get("elapsed_dynamic_s", 0)
    if (
        state["status"] != "DYNAMIC"
        or not 0.1 <= t < TARGET
        or not 0 <= age <= 180
        or elapsed <= 0
    ):
        return None
    mean = rate = elapsed / t
    result = {
        "mean_s_per_10ms": mean / 100,
        "remaining_hours_mean": mean * (TARGET - t) / 3600,
    }
    if dt_samples:
        wall, simulated = dt_samples[0]
        if elapsed - wall >= 300 and t > simulated and len(dt_samples) >= 3:
            recent = (elapsed - wall) / (t - simulated)
            rate = 0.6 * mean + 0.4 * recent
            result.update(
                recent_s_per_10ms=recent / 100,
                recent_duration_s=elapsed - wall,
                remaining_hours_recent=recent * (TARGET - t) / 3600,
            )
    result["remaining_hours"] = rate * (TARGET - t) / 3600
    return result


def remaining(state, age, dt_samples):
    """Seconds remaining at the displayed pace, or no forecast."""
    pace = pace_estimates(state, age, dt_samples)
    return pace["remaining_hours"] * 3600 if pace else None


def show(folder, axis, label, now, samples, default, active):
    path = folder / "Progress.json"
    if not path.exists():
        return (label, default, "0.000000", "—", "—", "—", "—")
    d = read(path)
    if d["orientation"] != axis or d["layout"] != "M6" or d["target_s"] != TARGET:
        raise ValueError("Unexpected record " + label)
    if folder.parent in (DEST, *CUTBACK_LIMITS):
        settings = d["step_trial"]
        if folder.parent == PLANNED_DEST:
            if __package__:
                from .m6_substep_plan import verify_guarded
            else:
                from m6_substep_plan import verify_guarded
            verify_guarded(settings, axis)
            if (
                settings["planned_grid"]
                != read(folder.parent / "Start.json")["planned_grids"][axis]
            ):
                raise ValueError("Changed GuardedPlan reference")
        elif "plan_policy" in settings or (
            "planned_grid" in settings and folder.parent != EARLY_DEST
        ):
            raise ValueError("Unexpected trial plan")
        if settings.get("carry_halves", False) is not (folder.parent == CARRY_DEST):
            raise ValueError("Trial carry policy changed")
        if any(settings[k] != v for k, v in PROFILE.items()) or (
            settings.get("full_step_max_iterations") != CUTBACK_LIMITS[folder.parent]
            if folder.parent in CUTBACK_LIMITS
            else "full_step_max_iterations" in settings
        ):
            raise ValueError("Trial settings changed")
    t = d["accepted_s"]
    status = d["status"]
    if status == "FULL SOLVER COMPLETE" and (
        d.get("full_record") is not True or abs(t - TARGET) > 1e-8
    ):
        raise ValueError("Incomplete terminal receipt")
    age = now - path.stat().st_mtime
    eta = "—"
    elapsed = d.get("elapsed_dynamic_s", 0)
    if status not in END:
        if d["worker_pid"] not in active:
            status = "Check worker exit"
        elif age > 180:
            status = "Awaiting step"
        else:
            left = remaining(d, age, samples)
            if left is not None:
                eta = stamp(now + left)
    if elapsed > 0 and (not samples or samples[-1][1] != t):
        samples.append((elapsed, t))
        samples[:] = [(e, s) for e, s in samples if elapsed - e <= 1800]
    attempts = d.get("failed_attempts", 0)
    if folder.parent in (DEST, *CUTBACK_LIMITS) and status in (
        "DYNAMIC",
        "Awaiting step",
        "FAILED",
    ):
        try:
            current = rejected_count(folder, d)
        except (OSError, ValueError, KeyError, TypeError):
            current = "—"
            if status != "FAILED":
                status = "Verify retries"
            eta = "—"
        else:
            if status != "FAILED" and current > attempts:
                status, eta = "Retrying", "—"
        attempts = current
    force = d.get("gauge", {}).get("ASSEMBLED_EQUILIBRIUM/0/max_force_kN")
    step = "—"
    log = folder / "Committed_Iterations.csv"
    if log.is_file() and t > 0:
        with log.open("rb") as f:
            f.seek(max(0, log.stat().st_size - 320))
            for line in reversed(f.read().splitlines()):
                fields = line.split(b",")
                if (
                    len(fields) == 7
                    and fields[0] != b"time_s"
                    and abs(float(fields[0]) - t) < 1e-8
                ):
                    step = f"{float(fields[1]) * 1000:.5g}"
                    break
    return (
        label,
        status,
        f"{t:.6f}",
        str(attempts),
        step,
        "—" if force is None else f"{force:.3f}",
        eta,
    )


def trial_budget(dest):
    if dest not in CUTBACK_LIMITS:
        return "24 iterations"
    budget = f"{CUTBACK_LIMITS[dest]} iterations at 10 ms, 24 on smaller steps"
    if dest == CARRY_DEST:
        budget += ", two 5 ms steps after cutback"
    if dest == PLANNED_DEST:
        budget += ", prior Direct subdivisions on the measured prefix (line search at recorded depth)"
    return budget


def trial_profile(dest):
    profile = dict(PROFILE)
    if dest in CUTBACK_LIMITS:
        profile["full_step_max_iterations"] = CUTBACK_LIMITS[dest]
    if dest == CARRY_DEST:
        profile["carry_halves"] = True
    if dest == PLANNED_DEST:
        if __package__:
            from .m6_substep_plan import PLAN_POLICY
        else:
            from m6_substep_plan import PLAN_POLICY
        profile["plan_policy"] = PLAN_POLICY
    return profile


def publish(rows, ram, note, *, dest=DEST):
    now = stamp(time.time()) + " NPT"
    state = {
        "rows": rows,
        "available_gib": round(ram, 1),
        "note": note,
        "updated": now,
        "controller": os.getpid(),
    }
    write(dest / "Live.json", json.dumps(state, indent=2))
    budget = trial_budget(dest)
    parts = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="20"><title>M6 · Kobe integration trials</title>
<style>body{font:16px/1.55 system-ui;color:#162d41;max-width:1120px;margin:4vh auto;padding:0 18px}
header{border-bottom:3px solid #08756b}h1{margin:.2em 0}small{color:#506574}div{overflow:auto}
table{border-collapse:collapse;width:100%}th,td{padding:.7em;text-align:right;border-bottom:1px solid #dce5ea}
th{background:#203950;color:white}td:first-child,td:nth-child(2),th:first-child,th:nth-child(2){text-align:left}
tr:nth-child(-n+2) td{background:#ecf8f6}a{color:#075c74;margin-right:1.2em}progress{accent-color:#08756b;width:94px;display:block}</style>
<header><small>OPENSEESPY &nbsp; / &nbsp; 25 STOREYS &nbsp; / &nbsp; 32 SUPPORTS &nbsp; / &nbsp; 40 FVDs</small>
<h1>M6 damped outrigger · Kobe</h1><p>40.94 s per orientation · Direct nonlinear integration with shared header joints</p></header>
<p>Trial settings &nbsp; <b>10 ms, 10⁻⁷, """
        + budget
        + """</b> &nbsp; · &nbsp; Automatic halving on rejection</p>
<div><table><tr>""",
        "".join("<th>" + html.escape(k) + "</th>" for k in FIELDS),
        "</tr>",
    ]
    for row in rows:
        parts.append("<tr>")
        for j, cell in enumerate(row):
            bar = (
                f'<progress value="{float(cell)}" max="40.94"></progress>'
                if j == 2
                else ""
            )
            parts.append("<td>" + html.escape(cell) + bar + "</td>")
        parts.append("</tr>")
    parts += [
        "</table></div><p>" + html.escape(note) + "</p>",
        f"<p>Updated {now} · {ram:.1f} GiB available · Estimates pause after 3 minutes without an accepted step.</p>",
        "<p>¹ Largest translational residual at the latest recorded state. Solver completion alone does not establish equilibrium. The original YX has different header links and cannot serve as a matched reference.</p>",
    ]
    if dest in CUTBACK_LIMITS and (dest / "Evidence.html").is_file():
        parts.append(
            '<a href="Evidence.html">Candidate response and retry evidence</a>'
        )
    for name, label in [
        ("../M6_Step_Trials.xlsx", "Excel"),
        ("../M6_Step_Trials.docx", "Word"),
        ("../../SharedPair/Progress.html", "Strict reference"),
        ("XY/Progress.json", "XY receipt"),
        ("YX/Progress.json", "YX receipt"),
    ] + [(p.name, p.stem) for p in dest.glob("Compare_*.json")]:
        if (dest / name).is_file():
            parts.append(f'<a href="{html.escape(name)}">{html.escape(label)}</a>')
    write(dest / "Progress.html", "".join(parts) + "</html>")


def running(*, exclusive=False):
    import psutil

    workers = set()
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() not in {"python.exe", "pythonw.exe"}:
            continue
        try:
            if Path(p.cwd()).resolve() != Path.cwd():
                continue
            names = {Path(a).name for a in p.cmdline()}
            if exclusive and p.pid != os.getpid():
                if names & {
                    "m6_direct_queue.py",
                    "tools.kobe_recovery.m6_direct_queue",
                }:
                    raise RuntimeError("Another paired controller is active")
                if "tools.kobe_recovery.m6_direct_trial" in names:
                    workers.add(p.pid)
            if names & {"m6_dispatch.py", "m6_peak_queue.py", "m6_fallback_queue.py"}:
                raise RuntimeError("Earlier launch controller still enabled")
            if names & {"history.py", "edge_history.py", "m6_direct_trial.py"}:
                workers.add(p.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return workers


def slot(ram, active, quiet_s):
    if active >= 2:
        return "Both slots in use"
    if ram < 10:
        return "Waiting for 10 GiB"
    if quiet_s < 60:
        return "Checking available RAM"
    return "Ready"


def concurrent_slot(ram, commit, space, active, starting):
    if active >= 4:
        return "Four workers active"
    if starting:
        return "First solver starting"
    if not alongside_ready(ram, commit, space):
        if space < 24:
            return "Waiting for storage"
        if ram < 1.5:
            return "RAM pressure"
        return "Commit headroom"
    return "Ready"


def performance_plan():
    try:
        if __package__:
            from . import m6_performance_cores as cores
        else:
            import m6_performance_cores as cores
        if Path(cores.__file__).resolve() != CORES:
            raise ValueError("Unexpected Windows affinity helper")
        return cores.plan()
    except (AttributeError, ImportError, OSError, RuntimeError, ValueError) as exc:
        raise RuntimeError(
            f"Cannot verify P-core pools ({exc}). Omit --performance-cores for normal scheduling."
        ) from exc


def queue(
    alongside=False,
    *,
    early_cutback=False,
    guarded_cutback=False,
    seven_cutback=False,
    reuse_through=None,
    carry_halves=False,
    performance_cores=False,
):
    import psutil

    if carry_halves and not guarded_cutback:
        raise ValueError("--carry-halves requires --guarded-cutback")
    if sum((early_cutback, guarded_cutback, seven_cutback)) > 1:
        raise ValueError("Select one cutback policy")
    if carry_halves and reuse_through is not None:
        raise ValueError("Cannot combine carry and prior grids")
    if seven_cutback and reuse_through is not None:
        raise ValueError("SevenCutback takes no prior grid")
    option = "--guarded-cutback" if guarded_cutback else "--early-cutback"
    if seven_cutback:
        option = "--seven-cutback"
    early_cutback = early_cutback or guarded_cutback or seven_cutback

    if early_cutback and alongside:
        raise ValueError("Use normal resource admission for early cutback")
    plans = {}
    if reuse_through is not None:
        if not early_cutback or len(reuse_through) != 2:
            raise ValueError("Provide the XY and YX prefixes for early cutback")
        if __package__:
            from .m6_substep_plan import guarded_schedule, schedule
        else:
            from m6_substep_plan import guarded_schedule, schedule
        for a, end in zip(AXES, reuse_through, strict=True):
            if guarded_cutback:
                _, plans[a] = guarded_schedule(DEST / a, a, end)
            else:
                schedule(DEST / a, a, end)
    dest = (GUARDED_DEST if guarded_cutback else EARLY_DEST) if early_cutback else DEST
    if seven_cutback:
        dest = SEVEN_DEST
    if carry_halves:
        dest = CARRY_DEST
    if plans:
        dest = PLANNED_DEST
    profile = trial_profile(dest)
    if early_cutback and dest.exists():
        raise FileExistsError("Preserve the existing cutback directory")
    if dest.resolve() != Path.cwd() / dest or any(
        (dest / (a + ext)).exists() for a in AXES for ext in ("", ".out", ".err")
    ):
        raise FileExistsError("Preserve prior attempts")

    def active_workers():
        workers = running(exclusive=True) if seven_cutback else running()
        if seven_cutback and workers.difference(
            p.pid for p in jobs.values() if p.poll() is None
        ):
            raise RuntimeError("Another worker is active. Preserve its run.")
        return workers

    jobs = {}
    launched = {}
    active_workers()
    affinity = performance_plan() if performance_cores else None
    receipt = {}
    if affinity:
        receipt = {"affinity": affinity, "affinity_helper_sha256": digest(CORES)}
    if plans:
        receipt["planned_grids"] = plans
    dest.mkdir(exist_ok=not early_cutback, parents=True)
    # Exclusive marker intentionally persists. Never replay over a prior run.
    with (dest / "Start.json").open("x", encoding="utf-8") as f:
        signature = digest(TRIAL)
        json.dump(
            {
                "pid": os.getpid(),
                "trial": signature,
                "profile": profile,
                "started": time.time(),
                "alongside": alongside,
                "reuse_through": reuse_through,
                **receipt,
            },
            f,
        )
    pending = list(AXES)
    samples = {}
    quiet = None
    if early_cutback:
        label = CUTBACK_LABELS[dest]
        watch = [(dest / a, a, label + " " + a) for a in AXES] + [
            (DEST / a, a, "Direct " + a) for a in AXES
        ]
    else:
        original = HOME.parent / read(HOME.parent / "Pair.json")["YX"]
        watch = [(dest / a, a, "Trial " + a) for a in AXES] + [
            (REF / "XY", "XY", "Strict XY"),
            (original, "YX", "Original YX"),
        ]
    while True:
        now = time.time()
        active = active_workers() if pending else running()
        active.update(p.pid for p in jobs.values() if p.poll() is None)
        ram = psutil.virtual_memory().available / 2**30
        if ram < 10 or len(active) >= 2:
            quiet = None
        elif quiet is None:
            quiet = now
        reason = slot(ram, len(active), now - (quiet or now))
        if alongside:
            # Stagger the two gravity peaks. A failed start never passes as a complete record.
            first = dest / "XY/Progress.json"
            starting = (
                "XY" in jobs
                and jobs["XY"].poll() is None
                and (not first.exists() or not read(first).get("accepted_s", 0) > 0)
            )
            commit = commit_gib()
            reason = concurrent_slot(ram, commit, storage_gib(), len(active), starting)
        if (
            early_cutback
            and pending
            and reason == "Ready"
            and not alongside_ready(ram, commit_gib(), storage_gib())
        ):
            reason = "Waiting for commit or disk space"
        if pending and reason == "Ready":
            if digest(TRIAL) != signature:
                raise ValueError("Changed trial script")
            prefix_args = []
            if affinity:
                if digest(CORES) != receipt["affinity_helper_sha256"]:
                    raise ValueError("Changed affinity helper")
                prefix_args = [str(CORES), json.dumps(affinity, separators=(",", ":"))]
            a = pending.pop(0)
            if (
                plans
                and guarded_schedule(DEST / a, a, reuse_through[AXES.index(a)])[1]
                != plans[a]
            ):
                raise ValueError(
                    "GuardedPlan reference changed while waiting for a worker"
                )
            if seven_cutback:
                active_workers()
            with (
                (dest / (a + ".out")).open("xb") as out,
                (dest / (a + ".err")).open("xb") as err,
            ):
                if seven_cutback:
                    started = time.time()
                jobs[a] = subprocess.Popen(
                    [sys.executable, "-B", "-u", *prefix_args, str(TRIAL), a]
                    + (["--alongside"] if alongside else [])
                    + ([option] if early_cutback else [])
                    + (["--carry-halves"] if carry_halves else [])
                    + (
                        ["--reuse-through", str(reuse_through[AXES.index(a)])]
                        if reuse_through
                        else []
                    ),
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    stdout=out,
                    stderr=err,
                )
            if seven_cutback:
                launched[a] = {"pid": jobs[a].pid, "started": started}
                write(dest / "Launched.json", json.dumps(launched, indent=2))
            active.add(jobs[a].pid)
            quiet = None
            reason = "Checking available RAM"
        rows = []
        for folder, axis, label in watch:
            default = (
                (reason if axis in pending else "Starting")
                if folder.parent == dest
                else "No reference"
            )
            if folder.parent == dest and axis in jobs and jobs[axis].poll() is not None:
                default = "Exited before receipt"
            try:
                row = show(
                    folder,
                    axis,
                    label,
                    now,
                    samples.setdefault(label, []),
                    default,
                    active,
                )
            except (PermissionError, FileNotFoundError, json.JSONDecodeError):
                row = (label, "Reading receipt", "0.000000", "—", "—", "—", "—")
            rows.append(row)
        note = "Original wall materials, gravity, constraints and dampers retained. Research only."
        if seven_cutback:
            note += " SevenCutback uses fresh histories. The 7-iteration cap was selected using partial Direct records."
        if reuse_through:
            note += f" Reusing Direct step sizes through {reuse_through[0]:g} s XY and {reuse_through[1]:g} s YX."
        if alongside:
            note = f"{len(active)} workers · {commit:.1f} GiB commit headroom. " + note
        for i, a in enumerate(AXES if early_cutback else ("XY",)):
            for end in (0.10, 0.50, 1.24, 2.55, 2.59, 2.68, 2.80, 3.31, 3.45, 5, 40.94):
                prefix = f"Compare_{a}" if early_cutback else "Compare"
                output = dest / f"{prefix}_{end:.2f}.json"
                if (
                    min(float(rows[j][2]) for j in (i, i + 2)) >= end
                    and not output.exists()
                ):
                    try:
                        result = compare(
                            (DEST if early_cutback else REF) / a,
                            dest / a,
                            end,
                            early_cutback=early_cutback,
                        )
                        write(output, json.dumps(result, allow_nan=False, indent=2))
                    except (OSError, ValueError, KeyError, StopIteration) as error:
                        note = "Comparison pending review. " + str(error)
                        break
        if plans:
            note += " Reference-informed trial. Exclude the reused prefix from independent timing comparisons."
        if affinity:
            pools = affinity["logical_processors"]
            note += f" Windows P-core pools requested · XY {pools['XY']} · YX {pools['YX']}."
        publish(rows, ram, note, dest=dest)
        if not pending and all(p.poll() is not None for p in jobs.values()):
            write(
                dest / "Exit.json",
                json.dumps({a: p.returncode for a, p in jobs.items()}),
            )
            break
        time.sleep(15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--alongside", action="store_true")
    policy.add_argument("--early-cutback", action="store_true")
    policy.add_argument("--guarded-cutback", action="store_true")
    policy.add_argument("--seven-cutback", action="store_true")
    parser.add_argument(
        "--carry-halves",
        action="store_true",
        help="With --guarded-cutback, start the interval after a cutback with two halves",
    )
    parser.add_argument(
        "--performance-cores",
        action="store_true",
        help="Require separate Windows P-core pools for the two workers",
    )
    parser.add_argument(
        "--reuse-through", type=float, nargs=2, metavar=("XY_SECONDS", "YX_SECONDS")
    )
    args = parser.parse_args()
    queue(
        args.alongside,
        early_cutback=args.early_cutback,
        guarded_cutback=args.guarded_cutback,
        seven_cutback=args.seven_cutback,
        carry_halves=args.carry_halves,
        performance_cores=args.performance_cores,
        reuse_through=args.reuse_through,
    )
