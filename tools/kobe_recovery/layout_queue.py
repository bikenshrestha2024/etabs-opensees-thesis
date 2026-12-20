"""Supervise the 14 native shared-joint Kobe histories. [REF layout_queue.py.md]"""

import argparse
import csv
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from components.inputs.output_contract import exclusive_output_lock

from . import layout_native as native
from .layout_native import (
    AXES,
    LAYOUTS,
    LINKS,
    base,
    direct,
    location,
    require,
    sections,
)
from .m6_fitted_review import stopped

WORKER = "tools.kobe_recovery.layout_native"
PRIOR = "tools.kobe_recovery.m6_fitted_kobe"
ORDER = ("M6", *(m for m in LAYOUTS if m != "M6"))
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ROOT = base.ROOT


def verified_inputs():
    """Isolate OpenSees, its C-extension state and the pinned worker's import path."""
    result = subprocess.run(
        [sys.executable, "-B", "-u", "-m", WORKER, "--check-all"],
        stdout=subprocess.PIPE,
        check=True,
        creationflags=FLAGS,
    )
    (line,) = [s for s in result.stdout.splitlines() if s.startswith(b"KOBE_INPUTS=")]
    inputs = json.loads(line.split(b"=", 1)[1])
    require(
        set(inputs) == {m + a for m in LAYOUTS for a in AXES}
        and all(
            inputs[m + "XY"] == inputs[m + "YX"]
            and inputs[m + "XY"]["links"] == LINKS[m]
            for m in LAYOUTS
        ),
        "Incomplete paired Kobe inventory",
    )
    return inputs


def argv(layout, axis, item):
    return [
        "-m",
        WORKER,
        layout,
        axis,
        "--expected",
        item["model_sha256"],
        item["demand_sha256"],
    ]


def active(pid, layout, axis, item):
    import psutil

    try:
        p = psutil.Process(pid)
        cmd = p.cmdline()
        if (
            Path(p.exe()).resolve() != Path(sys.executable).resolve()
            or Path(p.cwd()) != Path.cwd()
        ):
            return False
        tail = cmd[cmd.index("-m") :]
        return tail == argv(layout, axis, item) or (
            layout == "M6" and tail == ["-m", PRIOR, axis]
        )
    except (psutil.Error, OSError, ValueError):
        return False


def verify_basis(folder, p, item):
    layout, axis = p["layout"], p["orientation"]
    t = direct.read(folder / "Trial.json")
    s = p["scope"]
    m = s["motion"]
    native.check_scope(s, layout, axis, item["motion"], item["model_sha256"])
    require(
        set(s["physical_supports"]) == set(item["physical_supports"]),
        "Changed support mapping",
    )
    require(
        m["event"] == "Kobe"
        and m["runtime_duration_s"] == direct.TARGET
        and m["runtime_dt_s"] == base.DT
        and m["additional_spectral_scale"] == 1.0
        and s["input_sha256"] == item["demand_sha256"]
        and s["fitted_trial_sha256"] == direct.digest(folder / "Trial.json")
        and t["scope"] == layout
        and t["assignment"] == s["wall_card_sha256"] == sections.REFERENCE_CARD
        and t["trial_type"] == s["wall_control"] == "FITTED_WALL_RESEARCH"
        and t["cylinder_factor"] == 0.8
        and len(t["coupons"]) == 16
        and t["coupons"][0]["target_mpa"] == 36
        and t["test"] == base.DUAL
        and t["dt_s"] == base.DT
        and t["tolerance"] == base.DISP
        and t["mixed_rhs_limit"] == base.RHS
        and t["max_iterations"] == native.steps.CAP
        and t["max_depth"] == native.steps.DEPTH
        and t["algorithm"] == "ModifiedNewton",
        "Unexpected trial basis, controls or registered motion",
    )
    if p["accepted_s"] > 0:
        base.check_equilibrium(p["gauge"], base.RHS)
        require(
            abs(p["building"]["time_s"] - p["accepted_s"]) < 1e-9,
            "Response time mismatch",
        )


def completed(folder, p):
    if p["status"] != "FULL SOLVER COMPLETE":
        return False
    require(
        p["full_record"] is True
        and abs(p["accepted_s"] - direct.TARGET) < 1e-9
        and p["accepted_states"] >= 4095
        and p["energy"]["status"] == "PASS"
        and p["path_end_policy"] == "PRESERVE_LAST_AT_ENDPOINT",
        "Unverified endpoint",
    )
    native.verify_wall_balance(folder, p)
    checks = direct.read(folder / "Kobe_Checkpoints.json")
    for t in (3.31, 5.0, direct.TARGET):
        check = checks[str(t)]
        require(
            check["time_s"] == t
            and check["motion_checked"] is True
            and check["energy"]["status"] == "PASS",
            "Incomplete energy or motion checks",
        )
        base.check_equilibrium(check["gauge"], base.RHS)
    return True


def observe(root, layout, axis, item):
    folder = location(root, layout, axis)
    row = {
        "layout": layout,
        "orientation": axis,
        "directory": folder.relative_to(root).as_posix(),
        "status": "waiting",
        "accepted_s": 0.0,
        "failed_attempts": 0,
        "elapsed_dynamic_s": 0.0,
        "reason": "",
    }
    try:
        require(
            folder.absolute() == folder.resolve() and not folder.is_symlink(),
            "Redirected output",
        )
        if not folder.exists():
            require(
                not any(
                    (folder.parent / (axis + end)).exists()
                    for end in (
                        "_attempts.csv",
                        "_steps.csv",
                        "_dual.csv",
                        ".out",
                        ".err",
                    )
                ),
                "Worker evidence exists without a case",
            )
            return row
        p = direct.read(folder / "Progress.json")
        require(
            p["layout"] == layout
            and p["orientation"] == axis
            and p["target_s"] == direct.TARGET
            and 0 <= p["accepted_s"] <= direct.TARGET + 1e-9,
            "Wrong case or clock",
        )
        row.update(
            accepted_s=p["accepted_s"],
            failed_attempts=p.get("failed_attempts", 0),
            elapsed_dynamic_s=p.get("elapsed_dynamic_s", 0.0),
            worker_pid=p["worker_pid"],
        )
        require(
            math.isfinite(row["elapsed_dynamic_s"])
            and row["elapsed_dynamic_s"] >= 0
            and row["failed_attempts"] >= 0,
            "Invalid timing or retries",
        )
        if p["status"] == "FAILED":
            raise ValueError(p.get("failure", "Solver stopped"))
        if p["status"] != "ASSEMBLY":
            verify_basis(folder, p, item)
        if stopped(folder):
            require(p["status"] == "DYNAMIC", "Inconsistent stop notice")
            row.update(
                status="held",
                reason="Stopped by request. Partial history only.",
                stopped=True,
            )
        elif completed(folder, p):
            row["status"] = "complete"
        else:
            require(
                p["status"] in ("ASSEMBLY", "GRAVITY", "DYNAMIC"),
                "Unknown progress status",
            )
            require(
                active(p["worker_pid"], layout, axis, item),
                "Lost worker. Retain partial data for review.",
            )
            row.update(status="running", reason=p["status"])
    except (ValueError, KeyError, OSError, IndexError, TypeError, csv.Error) as error:
        row.update(status="held", reason=str(error)[:250])
    return row


def eligible(rows, paused, available, headroom, capacity):
    """Choose at most one job per tick. Re-read memory after assembly."""
    if paused:
        return None, "Dispatch paused by Batch.pause. Running analyses continue."
    if any(r["status"] == "held" for r in rows):
        return (
            None,
            "Review held cases before dispatch. Existing workers are untouched.",
        )
    live = [r for r in rows if r["status"] in ("running", "starting")]
    if len(live) >= 2 or any(r["reason"] != "DYNAMIC" for r in live):
        return None, "Waiting for a solver slot or native assembly."
    if available < 8 or not direct.alongside_ready(available, headroom, capacity):
        return None, "Waiting for available RAM, commit space or disk."
    for r in rows:
        if r["status"] == "waiting" and all(
            a["orientation"] != r["orientation"] for a in live
        ):
            return r, "Starting a fresh full history."
    return None, "Waiting for the previous history in each orientation."


def launch(root, row, item):
    layout, axis = row["layout"], row["orientation"]
    dest = location(root, layout, axis)
    require(
        dest.resolve() == dest.absolute() and not dest.exists(), "Case path changed"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    with (
        dest.with_suffix(".out").open("xb") as out,
        dest.with_suffix(".err").open("xb") as err,
    ):
        return subprocess.Popen(
            [sys.executable, "-B", "-u", *argv(layout, axis, item)],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            creationflags=FLAGS,
        )


def publish(path, content):
    tmp = path.with_suffix(path.suffix + "." + str(os.getpid()) + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def supervise(root, inputs, run):
    import psutil

    from .layout_batch_view import render

    children = {}
    while True:
        rows = [observe(root, m, a, inputs[m + a]) for m in ORDER for a in AXES]
        for r in rows:
            key = r["layout"] + r["orientation"]
            child = children.get(key)
            if child is not None:
                if (
                    child.poll() is None
                    and r["status"] in ("waiting", "held")
                    and not (root / r["directory"] / "Progress.json").exists()
                ):
                    r.update(status="starting", reason="Starting native process")
                elif child.returncode is not None and r["status"] != "complete":
                    r.update(
                        status="held",
                        reason=r["reason"] or f"Worker exit {child.returncode}",
                    )
        job, why = eligible(
            rows,
            (root / "Batch.pause").exists(),
            psutil.virtual_memory().available / 2**30,
            direct.commit_gib(),
            direct.storage_gib(),
        )
        if job and run:
            key = job["layout"] + job["orientation"]
            child = launch(root, job, inputs[key])
            children[key] = child
            job.update(status="starting", worker_pid=child.pid, reason=why)
            print(key, child.pid, flush=True)
        done = all(r["status"] == "complete" for r in rows)
        blocked = any(r["status"] == "held" for r in rows) and not any(
            r["status"] in ("running", "starting") for r in rows
        )
        data = {
            "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
            "cases": rows,
            "supervisor_pid": os.getpid(),
            "dispatch": run and not (done or blocked),
            "message": "All fourteen solver records complete. Research review required."
            if done
            else why
            if run
            else "Read-only batch inspection. No dispatch.",
        }
        try:
            publish(root / "Batch.json", json.dumps(data, indent=2, allow_nan=False))
            publish(root / "Batch.html", render(data, root))
        except PermissionError as exc:
            if not run or done or blocked:
                raise
            print(exc, file=sys.stderr, flush=True)
        if done or blocked or not run:
            return
        time.sleep(30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run",
        action="store_true",
        help="Continue from verified full records and active workers",
    )
    args = parser.parse_args()
    require(
        ROOT.is_dir() and ROOT.resolve() == ROOT.absolute(),
        "Use the private One_Metre directory",
    )
    with exclusive_output_lock(ROOT / "Batch.lock", purpose="native Kobe supervisor"):
        supervise(ROOT, verified_inputs(), args.run)
