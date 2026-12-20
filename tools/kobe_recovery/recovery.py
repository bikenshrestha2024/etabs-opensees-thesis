"""Read-only solver observer. Publish labelled timing context beside Studio results."""

import csv
import html
import json
import math
import re
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOME = Path(__file__).resolve().parent
REFERENCE = HOME.parent / "Uniform_Grid/M0/07_NONLINEAR_TIME_HISTORY/Regular_Kobe"
ZONE = timezone(timedelta(hours=5, minutes=45))
MARKER = "<!-- kobe-timing-v1 -->"
HEAD = ("Case", "State", "Accepted (s)", "Retries", "RAM GiB", "ETA NPT*", "Time left*")


def load(path):
    return json.loads(path.read_bytes())


def write(path, value):
    tmp = path.with_suffix(".watch.tmp")
    if tmp.is_symlink() or path.is_symlink():
        raise ValueError("Observer refuses linked outputs")
    tmp.write_text(value, encoding="utf8")
    tmp.replace(path)


def estimate(t, target, elapsed, age, moving):
    """Throughput over the whole dynamic run, including time spent on retries."""
    if not moving or not all(map(math.isfinite, (t, target, elapsed, age))):
        return None
    if not 0.025 <= t < target or elapsed < 45 or age < -2:
        return None
    return (target - t) * (elapsed + max(0.0, age)) / t


def tail(path):
    if not path.is_file():
        return ""
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - 4096))
        lines = f.read().decode("utf8", errors="replace").splitlines()
    return lines[-1] if lines else ""


def observe(case, directory, previous, now, *, created=None):
    import psutil

    progress = directory / "Progress.json"
    state = load(progress)
    name, axis = case.split()
    if (
        state["layout"] != name
        or state["orientation"] != axis
        or state["target_s"] != 40.94
    ):
        raise ValueError("Receipt identity or target mismatch")
    t = float(state["accepted_s"])
    pid = state["worker_pid"]
    key = str(directory), pid
    active = False
    memory = ""
    stamp = progress.stat().st_mtime
    label = state["status"]
    interruption = directory / "Interruption.json"
    if label == "DYNAMIC" and interruption.is_file():
        stopped = load(interruption)
        keys = ("layout", "orientation", "target_s", "accepted_s", "worker_pid")
        if (
            stopped.get("status") == "INTERRUPTED"
            and all(stopped.get(k) == state[k] for k in keys)
            and interruption.stat().st_mtime >= stamp
        ):
            label = "INTERRUPTED"
    if label == "DYNAMIC":
        try:
            process = psutil.Process(pid)
            birth = process.create_time()
            if (
                birth > stamp + 2
                or (created is not None and abs(created - birth) > 0.1)
                or not any(
                    str(directory).lower() in arg.lower() for arg in process.cmdline()
                )
            ):
                raise ValueError("Worker identity changed")
            cpu = process.cpu_times()
            current = cpu.user + cpu.system
            prior, last = previous.get(key, (current, 0))
            if current > prior:
                last = now
            previous[key] = current, last
            active = last > 0 and now - last < 45
            memory = f"{process.memory_info().rss / 2**30:.2f}"
            label = "Solving" if active else "Checking CPU"
            line = tail(directory.with_suffix(".out"))
            match = re.search(
                r"\[NLTHA RECOVERY\] algorithm=(\w+) start_s=(\S+) dt_s=(\S+)", line
            )
            if active and match and abs(float(match[2]) - t) < 1e-8:
                label = f"Retry {match[1]} {float(match[3]) * 1000:g} ms"
            elif active and now - stamp > 180:
                label = "CPU active / no new step"
            elif not active and now - stamp > 180:
                label = "No recent advance / check CPU"
        except (psutil.Error, ValueError):
            label = "Worker unverified / review"
    rejected = directory / "Rejected_Iterations.csv"
    retries = state.get("failed_attempts", 0)
    if rejected.exists():
        entry = next(csv.reader([tail(rejected)]), [])
        if entry and entry[0].isdigit():
            retries = max(retries, int(entry[0]))
    eta = estimate(t, 40.94, state.get("elapsed_dynamic_s", 0), now - stamp, active)
    finish = left = ""
    if eta is not None and eta < 365 * 86400:
        finish = datetime.fromtimestamp(now + eta, ZONE).strftime("%d %b %H:%M")
        left = f"{int(eta // 3600)} h {int(eta % 3600 // 60):02d} min"
    return [case, label, f"{t:.7f}", retries, memory, finish, left]


def collect(previous):
    now = time.time()
    live = load(HOME / "Live.json")
    stale = now - (HOME / "Live.json").stat().st_mtime > 120 and not live["finished"]
    refs, queue = [], []
    if (REFERENCE / "Progress.json").is_file():
        for row in load(REFERENCE / "Progress.json")["rows"]:
            case = row["case"]
            if case not in ("M0 XY", "M0 YX"):
                continue
            folder = REFERENCE / Path(row["receipt"]).parent.name
            if folder.is_dir() and folder.parent.resolve() == REFERENCE.resolve():
                refs.append(observe(case, folder, previous, now))
    tasks = load(HOME / "Launches.json")
    for row in live["rows"]:
        case = row["case"]
        task = tasks.get(case)
        folder = (
            HOME
            / "Layouts"
            / case[:2]
            / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"
            / case[-2:]
        )
        if (
            task
            and Path(task["directory"]) == folder
            and (folder / "Progress.json").is_file()
        ):
            sample = observe(case, folder, previous, now, created=task["created"])
            if row["terminal"]:
                sample[1] = row["status"]
                sample[5:] = ["", ""]
            queue.append(sample)
        else:
            queue.append(
                [
                    case,
                    "Queue update overdue" if stale else row["status"],
                    row["accepted"],
                    row["retries"],
                    "",
                    "",
                    "",
                ]
            )
    finished = live["finished"] and all(
        r[1] in ("FULL SOLVER COMPLETE", "FAILED", "INTERRUPTED") for r in refs
    )
    return live, dict(
        observed=now, reference=refs, queue=queue, stale=stale, finished=finished
    )


def table(rows):
    def line(values, tag):
        return (
            "<tr>"
            + "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        "<table>" + line(HEAD, "th") + "".join(line(r, "td") for r in rows) + "</table>"
    )


def render(data):
    stamp = datetime.fromtimestamp(data["observed"], ZONE).strftime(
        "%d %b %H:%M:%S NPT"
    )
    finished = data.get("finished", False)
    refresh = "" if finished else '<meta http-equiv="refresh" content="15">'
    page = f"""<!doctype html><meta charset="utf-8">{refresh}
<style>body{{font:14px system-ui;color:#15344a;margin:5px}}table{{width:100%;border-collapse:collapse}}
td,th{{padding:5px;text-align:left;border-bottom:1px solid #dbe6eb}}th{{background:#e5f1f3}}
h3,p{{margin:5px 0}}small{{float:right}}</style>
<small>{stamp}</small><h3>Earlier M0 · 0.5 × 1 m · separate reference</h3>
<div id="clock">{table(data["reference"])}
<p>*Average since shaking began, including retries. Estimated only while CPU advances. Target 40.94 s.</p>
<h3>1 m slab · independent M0–M6 queue</h3>{table(data["queue"])}</div>"""
    if finished:
        return page
    return (
        page
        + f"""<script>if(Date.now()/1000 - {data["observed"]} > 90)
document.getElementById('clock').textContent='Timing update overdue. Check the local observer.';</script>"""
    )


def link(page, layout, home=HOME):
    """Only decorate the generated, model-verified view. Leave model and solver receipts alone."""
    if not re.fullmatch("M[0-6]", layout):
        raise ValueError("Unknown layout")
    proof = load(home / "Layouts" / (layout + "_Direct_Verified.json"))
    digest = proof["model_sha256"]
    if not re.fullmatch("[0-9a-f]{64}", digest) or proof["layout"] != layout:
        raise ValueError("Unexpected layout proof")
    expected = (
        home
        / "Layouts"
        / layout
        / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
        / digest
        / "Linked_Analysis_Results.html"
    )
    if page != expected or page.resolve() != expected or not page.is_file():
        raise ValueError("Unexpected Studio page")
    stamp = page.stat().st_mtime_ns
    body = page.read_text(encoding="utf8")
    if digest not in body or "</h1>" not in body:
        raise ValueError("Unverified Studio page")
    uri = (home / "Recovery.html").as_uri()
    panel = (
        f'{MARKER}<a target="_blank" href="{uri}">Open live Kobe timing · separate runs</a>'
        f'<iframe title="Kobe ETA" src="{uri}" style="display:block;width:100%;height:184px;border:0"></iframe>'
    )
    links = []
    if layout == "M6":
        trial = home / "M6_Edge_Kobe" / "Progress.html"
        if trial.is_file() and trial.resolve()==trial and trial.as_uri() not in body:
            links.append(f'<a target="_blank" href="{html.escape(trial.as_uri())}">M6 edge-beam trial and ETA (separate model)</a>')
    for name, label in (
        ("Mode_Audit.html", "Modal mass"),
        ("Y_Mode_Review.html", "Y mode shapes"),
        ("Edge_Beams/Edge_Review.html", "Free edges and main-beam alternative"),
        (
            "Edge_Beams/Gravity/Gravity.html",
            "Edge-beam gravity · separate M0–M6 assemblies",
        ),
    ):
        path = home / name
        if path.is_file() and path.resolve() == path and path.as_uri() not in body:
            links.append(
                f'<a target="_blank" href="{html.escape(path.as_uri())}">{label}</a>'
            )
    addition = "" if MARKER in body else panel
    if links:
        addition += "<p>" + " · ".join(links) + "</p>"
    if addition and page.stat().st_mtime_ns == stamp:
        write(page, body.replace("</h1>", "</h1>" + addition, 1))


def main():
    import msvcrt

    with (HOME / "Observer.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        previous = {}
        stamps = {}
        while True:
            try:
                live, data = collect(previous)
                write(HOME / "Recovery.html", render(data))
                write(HOME / "Recovery.json", json.dumps(data, indent=2))
                for k, name in live["pages"].items():
                    path = Path(name)
                    try:
                        if stamps.get(name) != path.stat().st_mtime_ns:
                            link(path, k)
                            stamps[name] = path.stat().st_mtime_ns
                    except (OSError, ValueError):
                        traceback.print_exc()
                if data["finished"]:
                    return
            except (OSError, KeyError, ValueError):
                traceback.print_exc()
            time.sleep(15)


if __name__ == "__main__":
    main()
