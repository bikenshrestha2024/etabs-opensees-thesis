"""Local OpenSeesPy full records. Single manager, independent workers, no reset of live reference."""

from audit_all import HOME, record, now
import sys, msvcrt, psutil, subprocess, os, time, shutil, traceback, collections
from pathlib import Path
from datetime import datetime, timedelta
from paths import OUT
from Build_Regular import load_case, read, digest, atomic_json
from components.inputs.output_contract import record_gui_analysis_outputs
from components.ui.opensees_studio_runs import (
    publish_live_nltha_progress,
    publish_results_page,
    read_live_nltha_progress,
)
from Follow_Export5_Wall_Trials import available_commit_gib

LAYOUTS = [f"M{i}" for i in range(7)]
AXES = ["XY", "YX"]
PROOF = {k: read(OUT / f"{k}_Direct_Verified.json") for k in LAYOUTS}
TARGET = 40.94
STATE = HOME / "Launches.json"
SAMPLES = collections.defaultdict(lambda: collections.deque(maxlen=80))
SENT = {}
PROCS = {}


def folder(k):
    return OUT / k / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"


def attempt(name):
    return Path(tasks[name]["directory"])


def alive(task):
    try:
        p = psutil.Process(task["pid"])
        return p.is_running() and abs(p.create_time() - task["created"]) < 0.1
    except psutil.NoSuchProcess:
        return False


def start(name, script, args, out):
    assert name not in tasks and not out.exists()
    out.parent.mkdir(exist_ok=True, parents=True)
    with (
        out.with_suffix(".out").open("xb") as log,
        out.with_suffix(".err").open("xb") as err,
    ):
        p = subprocess.Popen(
            [sys.executable, "-u", script, *args],
            cwd=HOME,
            stdout=log,
            stderr=err,
            creationflags=subprocess.CREATE_NO_WINDOW
            | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
        )
    PROCS[name] = p
    tasks[name] = dict(
        pid=p.pid,
        created=psutil.Process(p.pid).create_time(),
        directory=str(out),
        script=script,
        arguments=args,
    )
    record(STATE, tasks)
    print(now(), name, p.pid, out, flush=True)


def finish(k, axis, d, state):
    success = (
        state["status"] == "FULL SOLVER COMPLETE" and state.get("full_record") is True
    )
    if state.get("scope"):
        s = state["scope"]
        assert (
            s["model_sha256"] == PROOF[k]["model_sha256"]
            and s["layout"] == k
            and s["orientation"] == axis
        )
        assert (
            s["active_fvd_tags"] == PROOF[k]["tags"]
            and len(s["physical_supports"]) == 32
        )
    if success:
        gate = read(d / "Accepted_History_Completion_Gate.json")
        assert (
            gate["full_record_completed"]
            and abs(gate["achieved_time_s"] - TARGET) < 1e-8
        )
        assert state["scope"] and abs(state["accepted_s"] - TARGET) < 1e-8
        assert state["energy"]["status"] == "PASS"
    receipt = d / "Linked_Receipt.json"
    if not receipt.exists():
        files = sorted(
            f
            for f in d.iterdir()
            if f.is_file() and f.suffix in (".json", ".csv", ".log", ".gz")
        )
        case = load_case(OUT / k)
        assert case.model_sha256 == PROOF[k]["model_sha256"]
        run = record_gui_analysis_outputs(
            case.root,
            "NLTHA",
            f"{k}_One_Metre_Kobe_{axis}_40p94s",
            "RESEARCH_LAYOUT_COMPARISON",
            model_sha256=case.model_sha256,
            status="COMPLETED_SOLVER_ONLY" if success else "INCOMPLETE",
            files=files,
            snapshot=True,
        )
        atomic_json(receipt, dict(run=str(run), full_solver_completed=success))
    assert read(receipt)["full_solver_completed"] == success
    return success


def item(k, axis, waiting):
    name = k + " " + axis
    row = dict(
        case=name,
        status=waiting,
        accepted="0.0000000",
        target="40.94",
        estimated_finish_local="",
        remaining="",
        fvds=len(PROOF[k]["tags"]),
        retries=0,
        complete=False,
        terminal=False,
        path=str(folder(k)),
        message="",
    )
    if name not in tasks:
        return row
    d = attempt(name)
    p = d / "Progress.json"
    running = alive(tasks[name])
    s = read(p) if p.exists() else dict(status="STARTING")
    t = float(s.get("accepted_s", 0))
    assert (
        0 <= t <= TARGET + 1.0e-7
        and s.get("layout", k) == k
        and s.get("orientation", axis) == axis
    )
    row.update(
        status=s["status"],
        accepted=f"{t:.7f}",
        retries=s.get("failed_attempts", 0),
        message=s.get("failure", ""),
        path=str(d),
        pid=tasks[name]["pid"],
    )
    if not running:
        row["terminal"] = True
        if s["status"] not in ("FULL SOLVER COMPLETE", "FAILED"):
            row["status"] = "Interrupted · review log"
            if d.exists() and not (d / "Interruption.json").exists():
                record(d / "Interruption.json", s)
        else:
            try:
                row["complete"] = finish(k, axis, d, s)
            except Exception:
                row.update(
                    status="Receipt requires review", message=traceback.format_exc()
                )
                print(row["message"], flush=True)
    elif s["status"] == "DYNAMIC":
        samples = SAMPLES[name]
        stamp = p.stat().st_mtime
        if not samples or t > samples[-1][1]:
            samples.append((stamp, t))
        if time.time() - stamp > 180:
            row["status"] = "Waiting for accepted step"
        elif (
            len(samples) >= 3
            and samples[-1][0] - samples[0][0] >= 45
            and t - samples[0][1] >= 0.025
        ):
            secs = (TARGET - t) * (stamp - samples[0][0]) / (t - samples[0][1])
            row.update(
                remaining=f"{int(secs // 3600)} h {int(secs % 3600 // 60)} min",
                estimated_finish_local=(
                    datetime.now().astimezone() + timedelta(seconds=secs)
                ).strftime("%d %b %H:%M NPT"),
            )
        else:
            row["remaining"] = "Measuring"
    return row


def publish(rows, levels, resources, finished):
    observed = now()
    title = "Kobe 40.94 s · 1 m slab · OpenSeesPy"
    pages = {}
    warnings = []
    for k in LAYOUTS:
        group = [r for r in rows if r["case"].split()[0] == k]
        summary = levels.get(k, {}).get("devices", levels.get(k, {}).get("result", {}))
        label = title + " · " + k
        if summary:
            label += f" · {summary['nmodes']} modes · X {summary['X']['project_pct']:.3f}% · Y {summary['Y']['project_pct']:.3f}%"
        if summary:
            label += " · " + (
                "FVD links" if summary.get("device_count") else "steel reference"
            )
        signature = (str(group), label)
        if (
            k in SENT
            and SENT[k][0] == signature
            and (
                time.time() - SENT[k][1] < 120
                or not any("pid" in r and not r["terminal"] for r in group)
            )
        ):
            pages[k] = SENT[k][2]
            continue
        try:
            case = load_case(OUT / k)
            assert case.model_sha256 == PROOF[k]["model_sha256"]
            page = publish_live_nltha_progress(
                case, title=label, observed_local=observed, rows=group, batch=True
            )
            assert read_live_nltha_progress(case)["title"] == label
            assert publish_results_page(case) == page and page.exists()
            pages[k] = str(page)
            SENT[k] = (signature, time.time(), str(page))
            del case
        except Exception as e:
            traceback.print_exc()
            warnings.append(f"{k}: {e}")
    details = dict(
        title=title,
        pid=os.getpid(),
        observed=observed,
        rows=rows,
        mass=levels,
        resources=resources,
        finished=finished,
        pages=pages,
        warnings=warnings,
    )
    record(HOME / "Live.json", details)
    from kobe_gui import site

    site(details)


def tick():
    for p in PROCS.values():
        p.poll()
    levels = (
        read(HOME / "Mass.json")["layouts"] if (HOME / "Mass.json").exists() else {}
    )
    ram = psutil.virtual_memory().available / 2**30
    commit = available_commit_gib()
    disk = shutil.disk_usage(HOME).free / 2**30
    active = [name for name, t in tasks.items() if alive(t)]
    workers = [name for name in active if " " in name]
    capacity = dict(ram=ram, commit=commit, disk=disk, workers=len(workers))
    # The modal sweep takes priority. Only one additional study process may start per tick.
    ready_mass = len(levels) == 7 and all(
        "result" in v or v["stage"] in ("Mass audit error", "Interrupted audit, review")
        for v in levels.values()
    )
    permit = (
        ready_mass
        and disk > 12
        and all(time.time() - tasks[t]["created"] > 180 for t in active)
    )
    # Independently check the elastic reference with actual Maxwell links installed.
    # Keep these screens distinct from the steel CQC demand basis.
    device_pending = False
    for k in ("M2", "M4", "M6"):
        ref = levels.get(k, {}).get("result")
        if not ref:
            continue
        n = ref["nmodes"]
        target = folder(k) / f"DeviceMass_{n}"
        key = k + "_devices"
        if (target / "Participation.json").exists():
            val = read(target / "Participation.json")
            assert val["model_sha256"] == ref["model_sha256"] and val[
                "device_count"
            ] == len(PROOF[k]["tags"])
            levels[k]["devices"] = val
        elif key in active:
            levels[k]["device_state"] = "Computing FVD modes"
            device_pending = True
        elif key in tasks or target.exists():
            levels[k]["device_state"] = "FVD modal review"
        else:
            levels[k]["device_state"] = "FVD modal check queued"
            device_pending = True
            if permit and not active and ram >= 2.55 and commit >= 3.0:
                start(key, "device_mass.py", [k, str(n)], target)
                permit = False
    permit = permit and not device_pending
    waiting = {}
    eligible = []
    for k in LAYOUTS:
        level = levels.get(k, {})
        r = level.get("result")
        if not r:
            waiting[k] = level.get("stage", "Queued · modal audit")
            continue
        assert r["layout"] == k and r["model_sha256"] == PROOF[k]["model_sha256"]
        if not r["pass_90"] or not r["frequencies_below_33"]:
            waiting[k] = "Modal review required"
            continue
        if "device_state" in level:
            waiting[k] = level["device_state"]
            continue
        if "devices" in level and not level["devices"]["pass_90"]:
            waiting[k] = "Review FVD participation"
            continue
        n = r["nmodes"]
        dest = folder(k) / f"Modal_{n}"
        if not (dest / "Verified.json").exists():
            if k in active:
                waiting[k] = f"CQC · {n} modes"
            elif k in tasks or dest.exists():
                waiting[k] = "CQC needs review"
            elif permit and not active and ram >= 2.55 and commit >= 3.0:
                start(k, "modal.py", [k, str(n)], dest)
                waiting[k] = f"CQC · {n} modes"
                permit = False
            else:
                waiting[k] = (
                    "Queued · CQC"
                    if not ready_mass or active
                    else "CQC · waiting for capacity"
                )
            continue
        demand = dest / "Demand.json"
        try:
            if k not in VERIFIED:
                assert read(dest / "Verified.json") == dict(
                    layout=k, demand=digest(demand)
                )
                d = read(demand)
                assert (
                    d["modal_mass_gate"] == "PASS_90_PERCENT"
                    and d["model_data_sha256"] == r["model_sha256"]
                )
                assert (
                    d["nmodes"] == n and d["model_config_sha256"] == r["config_sha256"]
                )
                assert all(
                    abs(100 * d["effective_modal_mass_ratio"][a] - r[a]["project_pct"])
                    < 1.0e-5
                    for a in "XY"
                )
                assert read(dest / "Hinge_474_Cyclic_Summary.json")[
                    "demand_sha256"
                ] == digest(demand)
                VERIFIED.add(k)
        except Exception:
            traceback.print_exc()
            waiting[k] = "Input verification failed"
            continue
        waiting[k] = (
            "Waiting for modal sweep"
            if not ready_mass or device_pending
            else "Queued · resources"
        )
        for a in AXES:
            if k + " " + a not in tasks:
                eligible.append((k, a, n))
    if (
        eligible
        and permit
        and len(workers) == len(active) < 2
        and ram >= 8.5
        and commit >= 9.5
    ):
        k, axis, n = eligible[0]
        key = k + " " + axis
        d = folder(k) / axis
        if not d.exists():
            start(key, "history.py", [k, axis, str(d), str(n)], d)
        else:
            waiting[k] = "Attempt exists · review"
    rows = [item(k, a, waiting[k]) for k in LAYOUTS for a in AXES]
    finished = all(r["terminal"] for r in rows)
    publish(rows, levels, capacity, finished)
    return finished


VERIFIED = set()
if __name__ == "__main__":
    lock = (HOME / "Batch.lock").open("a+b")
    lock.seek(0)
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    tasks = read(STATE) if STATE.exists() else {}
    while True:
        try:
            if tick():
                break
        except Exception:
            traceback.print_exc()
        time.sleep(15)
