"""Windows S4 controls for the four-process M6 session. Never terminate a solver."""

import ctypes
import json
import os
from pathlib import Path
import subprocess
import time

if __package__:
    from .m6_reference_hold import DIRECT, HOME, STATE, identity_matches, read
else:
    from m6_reference_hold import DIRECT, HOME, STATE, identity_matches, read

ARCHIVE = DIRECT / "Power_Sessions"
TERMINAL = {"FULL SOLVER COMPLETE", "FAILED"}


def hibernate_allowed():
    if os.name != "nt":
        return False
    allowed = ctypes.WinDLL("powrprof").IsPwrHibernateAllowed
    allowed.restype = ctypes.c_ubyte
    return bool(allowed())


def sleep_seconds():
    """Time spent asleep since boot, unaffected by manual clock changes."""
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    uptime = api.GetTickCount64
    uptime.restype = ctypes.c_ulonglong
    active = ctypes.c_ulonglong()
    if not api.QueryUnbiasedInterruptTime(ctypes.byref(active)):
        raise ctypes.WinError(ctypes.get_last_error())
    return uptime() / 1000 - active.value / 1e7


def observe():
    import psutil

    hold = read(STATE)
    entries = {}
    paused = False
    for axis in ("XY", "YX"):
        case = hold["cases"][axis]
        ref = HOME / ("Load_Path/SharedPair/XY" if axis == "XY" else "YX")
        for role, folder in (("trial", DIRECT / axis), ("reference", ref)):
            label = role + " " + axis
            receipt = read(folder / "Progress.json")
            pid = case[role]
            created = case[role + "_started"]
            if (
                receipt["worker_pid"] != pid
                or receipt["orientation"] != axis
                or receipt["layout"] != "M6"
                or receipt["target_s"] != 40.94
                or not 0 <= receipt["accepted_s"] <= 40.94000001
            ):
                raise ValueError("Changed receipt for " + label)
            record = dict(
                pid=pid,
                created=created,
                accepted_s=receipt["accepted_s"],
                status=receipt["status"],
                paused=False,
            )
            entries[label] = record
            if record["status"] in TERMINAL:
                continue
            p = psutil.Process(pid)
            if (
                p.create_time() != created
                or Path(p.cwd()).resolve() != Path.cwd()
                or not identity_matches(
                    axis, folder, receipt, p.cmdline(), role == "trial"
                )
                or not p.is_running()
            ):
                raise ValueError("Missing or replaced worker for " + label)
            record["paused"] = p.status() == psutil.STATUS_STOPPED
            if record["paused"] != (
                role == "reference" and case["status"] == "Paused in memory"
            ):
                raise ValueError("Check suspension for " + label)
            paused |= record["paused"]
    for axis in ("XY", "YX"):
        if (
            entries["trial " + axis]["status"] not in TERMINAL
            and entries["reference " + axis]["status"] not in TERMINAL
            and not entries["reference " + axis]["paused"]
        ):
            raise ValueError("Reference released before the matching trial finished")
    if paused:
        monitor = psutil.Process(hold["monitor"])
        if (
            Path(monitor.cwd()).resolve() != Path.cwd()
            or not any(
                Path(a).name == "m6_reference_hold.py" for a in monitor.cmdline()
            )
            or monitor.status() == psutil.STATUS_STOPPED
            or not 0 <= time.time() - hold["updated"] <= 90
        ):
            raise ValueError("Reference monitor needs checking")
    return dict(workers=entries, observed=time.time(), slept=sleep_seconds())


def store_snapshot(record, name):
    """Durable receipt only. Windows retains the actual memory image."""
    ARCHIVE.mkdir(exist_ok=True, parents=True)
    path = ARCHIVE / f"{time.time_ns()}_{name}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    return path


def check_resume(before, after, *, require_wake=True):
    if require_wake and after["slept"] - before["slept"] < 1:
        return "Waiting for Windows sleep and wake"
    waiting = []
    for name, old in before["workers"].items():
        new = after["workers"][name]
        if (old["pid"], old["created"]) != (new["pid"], new["created"]) or new[
            "accepted_s"
        ] < old["accepted_s"]:
            raise ValueError("Changed or rolled-back history for " + name)
        if old["status"] in TERMINAL:
            if new != old:
                raise ValueError("Changed terminal receipt")
            continue
        if new["status"] in TERMINAL:
            if new["status"] == "FAILED" or abs(new["accepted_s"] - 40.94) > 1e-8:
                raise ValueError("Inspect terminal receipt for " + name)
            continue
        if new["paused"]:
            if not old["paused"] or old["accepted_s"] != new["accepted_s"]:
                raise ValueError("Unexpected pause or advance for " + name)
        elif new["accepted_s"] <= old["accepted_s"]:
            waiting.append(name)
    if waiting:
        return "Waiting for accepted steps · " + ", ".join(waiting)
    return "Verified after wake · active runs advanced and held runs checked"


def request_hibernate(confirm):
    """Only callable by the interactive button. Never force-close applications."""
    if not hibernate_allowed():
        raise ValueError("Windows Hibernate is unavailable. Keep this session open.")
    observe()
    if not confirm():
        return None
    if not hibernate_allowed():
        raise ValueError("Windows Hibernate is no longer available")
    state = observe()
    store_snapshot(state, "before")
    exe = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
    subprocess.run(
        [str(exe), "/h"], check=True, creationflags=subprocess.CREATE_NO_WINDOW
    )
    return state


def original_session_live():
    import psutil

    for case in read(STATE)["cases"].values():
        for key in ("trial", "reference"):
            try:
                p = psutil.Process(case[key])
                if abs(p.create_time() - case[key + "_started"]) < 0.001:
                    return True
            except psutil.NoSuchProcess:
                continue
    return False


def launch_replay(axis):
    import sys

    if axis not in ("XY", "YX"):
        raise ValueError("Expected XY or YX")
    if original_session_live():
        raise ValueError("The original session is still live. Use Hibernate.")
    repo = Path(os.environ["KOBE_WORKER_REPO"]).resolve()
    if not repo.is_dir():
        raise ValueError("Open with the pinned M6 launcher")
    env = dict(
        os.environ,
        KOBE_REVIEW_WORKER="1",
        PYTHONPATH=str(Path.cwd()),
        KOBE_WORKER_REPO=str(repo),
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    script = Path(__file__).with_name("m6_cold_replay.py").resolve()
    log = DIRECT / f"Rebuild_{axis}_{time.time_ns()}.log"
    with log.open("xb") as f:
        child = subprocess.Popen(
            [
                str(Path(sys.executable).with_name("python.exe")),
                "-B",
                "-u",
                str(script),
                axis,
            ],
            env=env,
            stdout=f,
            stderr=f,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    return child, log


def panel(root, parent):
    from tkinter import messagebox, ttk
    import psutil

    if __package__:
        from .m6_cold_replay import latest_attempt
    else:
        from m6_cold_replay import latest_attempt

    frame = ttk.LabelFrame(parent, text="Power and recovery", padding=8)
    frame.pack(fill="x", pady=6)
    row = ttk.Frame(frame)
    row.pack(fill="x")
    info = ttk.Label(frame, wraplength=920)
    info.pack(anchor="w", pady=(5, 0))
    replay = ttk.Label(frame, wraplength=920)
    replay.pack(anchor="w")
    pending = None
    baseline = None
    job = None
    errors = (ValueError, KeyError, OSError, psutil.Error, subprocess.SubprocessError)

    def confirm():
        return messagebox.askyesno(
            "Hibernate this PC?",
            "Save other work first. Windows will pause ALL apps and power off. "
            "Wait until it has switched off, then press the power button when ready to continue.\n\n"
            "The two older jobs stay held until their paired trials exit. "
            "This does not create a solver checkpoint. A restart, shutdown or failed wake can lose progress.\n\n"
            "Hibernate now?",
            default="no",
            parent=root,
        )

    def pause():
        nonlocal pending, baseline
        try:
            pending = request_hibernate(confirm)
            if pending:
                baseline = None
                info.config(
                    text="Waiting for Windows to hibernate. Do not shut down manually."
                )
        except errors as e:
            info.config(text=f"No confirmed hibernation. Keep Windows open. {e}")

    def refresh():
        nonlocal pending, baseline, job
        try:
            live = original_session_live()
            for control in rebuild_buttons:
                control.config(
                    state="disabled"
                    if live or (job and job[0].poll() is None)
                    else "normal"
                )
            if not live:
                info.config(
                    text="Original session closed. Only interrupted optimized records can be rebuilt. Rebuilding repeats the calculation from gravity."
                )
                button.config(state="disabled")
            elif pending:
                after = observe()
                if after["slept"] - pending["slept"] >= 1:
                    if baseline is None:
                        check_resume(pending, after)
                        baseline = after
                        info.config(
                            text="Wake detected. Checking for new steps after wake…"
                        )
                    else:
                        result = check_resume(pending, after)
                        if result.startswith("Verified") and check_resume(
                            baseline, after, require_wake=False
                        ).startswith("Verified"):
                            store_snapshot(after, "verified")
                            info.config(text=result)
                            pending = None
                        else:
                            info.config(
                                text="Waiting for new accepted steps after wake…"
                            )
                elif time.time() - pending["observed"] > 90:
                    pending = None
                    info.config(
                        text="No wake detected. Keep Windows open and check power settings."
                    )
            elif not info.cget("text") or info.cget("text").startswith("Check session"):
                observe()
                info.config(
                    text="Workers checked. Use Hibernate for a break. Shut down, Restart and sign-out end the solver processes."
                )
            button.config(
                state="normal"
                if live and not pending and hibernate_allowed()
                else "disabled"
            )
        except errors as e:
            info.config(text=f"Check session before power-off. {e}")
        try:
            notes = []
            if job is not None:
                child, log = job
                if child.poll() is None:
                    notes.append("Rebuild in progress")
                elif child.returncode:
                    notes.append("Rebuild stopped. See " + log.name)
            for axis in ("XY", "YX"):
                p = latest_attempt(axis)
                if p:
                    notes.append(f"{axis} {p['status']} · {p['accepted_s']} / 40.94 s")
            replay.config(text="    ".join(notes))
        except errors as e:
            replay.config(text=f"Check recovery files. {e}")
        root.after(8000, refresh)

    def rebuild(axis):
        nonlocal job
        if job and job[0].poll() is None:
            return
        if not messagebox.askyesno(
            "Recompute " + axis + " from gravity?",
            "Only for a lost Windows session. This repeats earlier computation in a separate folder "
            "and checks the recorded prefix before continuing. It can take many hours. "
            "The old results remain untouched.\n\nStart the optimized "
            + axis
            + " replay?",
            default="no",
            parent=root,
        ):
            return
        try:
            job = launch_replay(axis)
            replay.config(text="Checking replay eligibility…")
        except errors as e:
            messagebox.showerror("Rebuild unavailable", str(e), parent=root)

    button = ttk.Button(row, text="Pause PC · Hibernate…", command=pause)
    button.pack(side="left")
    ttk.Label(
        row, text="   Power on to continue.    After a lost session only   "
    ).pack(side="left")
    rebuild_buttons = []
    for axis in ("XY", "YX"):
        control = ttk.Button(
            row,
            text="Rebuild " + axis + "…",
            command=lambda a=axis: rebuild(a),
            state="disabled",
        )
        control.pack(side="left", padx=2)
        rebuild_buttons.append(control)
    ttk.Button(
        row, text="Recovery files", command=lambda: os.startfile(DIRECT.parent)
    ).pack(side="right")
    refresh()
