"""Cold rerun of one interrupted Direct orientation from gravity and time zero.

[REF m6_direct_trial.py.md] [REF m6_step_compare.py.md]
Run in a fresh Windows process from One_Metre. No imported solver state.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import psutil

if __package__:
    from . import m6_direct_trial as direct
    from .m6_committed_summary import summary
    from .m6_step_compare import EPS, FILES, digest, require
else:
    import m6_direct_trial as direct
    from m6_committed_summary import summary
    from m6_step_compare import EPS, FILES, digest, require

ROOT = direct.DEST.parent / "ColdReplay"
OPENINGS = "Opening_Shears.csv"
OPENING_KEYS = ("opening_history_file", "opening_recorder_sha256")
MEMBERS = "Member_History.csv"
MEMBER_INDEX = "Member_Index.json"
MEMBER_KEYS = ("member_history_file", "member_index_file", "member_recorder_sha256")
AXES = ("XY", "YX")
ACTIVE = {"CHECKING", "REPLAYING", "VERIFIED PREFIX"}
JOBS = {
    "m6_direct_queue.py",
    "m6_direct_trial.py",
    "m6_reference_hold.py",
    "m6_dispatch.py",
    "m6_peak_queue.py",
    "m6_fallback_queue.py",
    "history.py",
    "edge_history.py",
    "m6_cold_replay.py",
}


def safe(path):
    require(path.resolve() == path, f"Redirected path {path}")
    return path


def slots(here, axis):
    require(axis in AXES, "Expected XY or YX")
    root = safe(here / ROOT)
    return sorted(root.glob(axis + "_" + "[0-9]" * 6))


def reserve(here, axis):
    folders = slots(here, axis)
    n = int(folders[-1].name.split("_")[1]) + 1 if folders else 1
    require(n < 1_000_000, "Attempt sequence exhausted")
    dest = safe(here / ROOT / f"{axis}_{n:06d}")
    dest.mkdir(parents=True, exist_ok=False)
    return dest


def write_state(slot, state):
    temp = slot / "Cold.tmp"
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(state, stream, allow_nan=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, slot / "Cold.json")


def live_attempt(state, here):
    try:
        p = psutil.Process(state["pid"])
        return (
            p.create_time() == state["started"]
            and Path(p.cwd()).resolve() == here
            and any(Path(a).name.lower() == "m6_cold_replay.py" for a in p.cmdline())
        )
    except (KeyError, OSError, psutil.Error):
        return False


def latest_attempt(axis, here=None):
    """Read-only GUI lookup. Only a matching process creation time and command count."""
    here = Path(here or Path.cwd()).resolve()
    attempts = slots(here, axis)
    if not attempts:
        return None
    slot = safe(attempts[-1])
    folder = safe(slot / axis)
    state = {
        "status": "INTERRUPTED",
        "verified": False,
        "prefix_s": None,
        "failure": None,
        "accepted_s": 0.0,
    }
    try:
        state.update(direct.read(slot / "Cold.json"))
        if state["status"] in ACTIVE and not live_attempt(state, here):
            state.update(
                status="INTERRUPTED", failure="Replay process no longer matches"
            )
        progress = folder / "Progress.json"
        if progress.exists():
            p = direct.read(progress)
            require(p["orientation"] == axis, "Replay orientation mismatch")
            state["accepted_s"] = float(p["accepted_s"])
            if p["status"] == "FAILED":
                state.update(
                    status="FAILED", failure=p.get("failure", "Solver failure")
                )
    except (KeyError, ValueError, OSError, TypeError) as exc:
        state.update(status="INTERRUPTED", failure=str(exc))
    state["path"] = str(folder)
    return state


def check_idle(here, processes=None):
    """Check actual launches, including suspended workers. Never act on a recorded PID."""
    for proc in psutil.process_iter() if processes is None else processes:
        if proc.pid == os.getpid():
            continue
        try:
            if not proc.name().lower().startswith(("python", "pypy", "pythonw")):
                continue
            args = proc.cmdline()
            if any(Path(a).name.lower() in JOBS for a in args) and (
                Path(proc.cwd()).resolve() == here
                or any(
                    Path(a).is_absolute() and Path(a).is_relative_to(here) for a in args
                )
            ):
                raise RuntimeError(
                    f"A live solver or controller owns this workspace ({proc.pid})"
                )
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied as exc:
            raise RuntimeError("Cannot exclude a live Python worker") from exc


def check_resources(ram, commit, space):
    if not (ram >= 10 and direct.alongside_ready(ram, commit, space)):
        raise RuntimeError(
            "Need 10 GiB available RAM, 10.5 GiB free commit and 24 GiB disk"
        )


def check_closed(path):
    """Read-only Windows share check. A persistent write handle prevents this open."""
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.restype = wintypes.HANDLE
    create.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    # GENERIC_READ, share READ/DELETE only, OPEN_EXISTING. Never write, truncate or create.
    handle = create(str(safe(path)), 0x80000000, 5, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        error = ctypes.WinError(ctypes.get_last_error())
        raise RuntimeError(
            f"Cannot rule out a live writer for {path}: {error}"
        ) from error
    if not close(handle):
        raise ctypes.WinError(ctypes.get_last_error())


def check_writers(here):
    root = safe(here / direct.DEST)
    paths = [root / a / "Progress.json" for a in AXES]
    paths.extend(
        root / name
        for name in ("Start.json", "Reference_Hold.json", "Live.json")
        if (root / name).exists()
    )
    newest = max(safe(path).stat().st_mtime for path in paths)
    if newest >= psutil.boot_time() and time.time() - newest < 120:
        raise RuntimeError(
            "Recent original activity. Require 120 quiet seconds on the same boot"
        )
    for axis in AXES:
        # LayoutHistory holds this stream open from the first accepted step through close.
        check_closed(root / axis / "Committed_Iterations.csv")
        check_closed(root / (axis + ".out"))


def ready(here):
    check_idle(here)
    check_writers(here)
    check_resources(
        psutil.virtual_memory().available / 2**30,
        direct.commit_gib(),
        direct.storage_gib(),
    )


@contextmanager
def exclusive(here):
    """The OS releases this cross-orientation byte lock even on process death."""
    import msvcrt

    root = safe(here / ROOT)
    root.mkdir(parents=True, exist_ok=True)
    with safe(root / "Replay.lock").open("a+b") as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def prefix_hash(path, end):
    """Include the complete header and every row through the old observation time."""
    checksum = hashlib.sha256()
    last = -1.0
    with safe(path).open("rb") as stream:
        header = stream.readline()
        require(
            header.startswith(b"time_s,") and header.endswith(b"\n"),
            f"Bad header {path.name}",
        )
        checksum.update(header)
        for line in stream:
            if not line.endswith(b"\n"):
                break
            t = float(line.split(b",", 1)[0])
            require(math.isfinite(t) and t >= last, f"Invalid clock {path.name}")
            if t > end + EPS:
                break
            checksum.update(line)
            last = t
    require(abs(last - end) <= EPS, f"Missing end of {path.name} at {end:g} s")
    return checksum.hexdigest()


def verify_prefix(folder, evidence, t):
    end = evidence["prefix_s"]
    require(abs(t - end) <= EPS, "Replay passed the comparison clock")
    for name, expected in evidence["hashes"].items():
        actual = (
            digest(safe(folder / name))
            if name == MEMBER_INDEX
            else prefix_hash(folder / name, end)
        )
        require(
            actual == expected,
            f"Diverged in {name} through {end:g} s",
        )


def _clock(folder, end, increments):
    with safe(folder / "Committed_Iterations.csv").open(encoding="utf-8-sig") as f:
        clock = [0.0]
        for row in csv.DictReader(f):
            if len(clock) > increments:
                break
            clock.append(float(row["time_s"]))
    require(
        len(clock) == increments + 1
        and abs(clock[-1] - end) <= EPS
        and all(b > a for a, b in itertools.pairwise(clock)),
        "Unexpected recorder comparison clock",
    )
    return clock


def member_evidence(folder, trial, end, increments):
    """Preserve older Direct archives without importing a new recorder into their worker."""
    paths = [safe(folder / name) for name in (MEMBERS, MEMBER_INDEX)]
    if not any(key in trial for key in MEMBER_KEYS):
        require(
            not any(path.exists() for path in paths),
            "Unidentified member history or index",
        )
        return {}
    source = Path(direct.__file__).resolve()
    helper = safe(source.with_name("m6_member_history.py"))
    require(
        trial.get("member_history_file") == MEMBERS
        and trial.get("member_index_file") == MEMBER_INDEX
        and callable(getattr(direct, "direct_recorder", None))
        and trial.get("trial_sha256") == digest(source)
        and helper.is_file()
        and trial.get("member_recorder_sha256") == digest(helper)
        and all(path.is_file() for path in paths),
        "Different or missing pinned member recorder",
    )
    if __package__:
        from . import m6_member_history as members
    else:
        import m6_member_history as members
    require(
        Path(members.__file__).resolve() == helper, "Unexpected member recorder source"
    )
    members.validate_prefix(folder, _clock(folder, end, increments))
    return {key: trial[key] for key in MEMBER_KEYS}


def opening_evidence(folder, trial, end, increments):
    """Require a pinned helper and one complete set of 100 hinges per accepted clock."""
    path = safe(folder / OPENINGS)
    if not any(key in trial for key in OPENING_KEYS):
        require(not path.exists(), "Unidentified opening history")
        return {}
    helper = safe(Path(direct.__file__).resolve().with_name("m6_opening_history.py"))
    require(
        trial.get("opening_history_file") == OPENINGS
        and callable(getattr(direct, "direct_recorder", None))
        and helper.is_file()
        and trial.get("opening_recorder_sha256") == digest(helper),
        "Different or missing pinned opening recorder",
    )
    clock = _clock(folder, end, increments)
    with path.open(encoding="utf-8") as f:
        rows = csv.reader(line for line in f if line.endswith("\n"))
        expected = "time_s,object,story,bay,tag,node_i,node_j,slip_m,shear_kN,signed_work_kJ,slip_reversal,tangent_kN_per_m"
        require(next(rows, None) == expected.split(","), "Unexpected opening columns")
        for t in clock:
            batch = []
            for _ in range(100):
                row = next(rows, None)
                require(
                    row is not None
                    and len(row) == 12
                    and abs(float(row[0]) - t) <= EPS
                    and all(math.isfinite(float(value)) for value in row[7:])
                    and row[10] in ("0", "1"),
                    f"Missing or invalid opening row at {t:g} s",
                )
                batch.append(row[1:7])
            if t == 0:
                inventory = batch
                require(
                    len({item[0] for item in batch})
                    == len({item[3] for item in batch})
                    == 100,
                    "Duplicate opening or spring",
                )
            require(batch == inventory, f"Changed opening inventory at {t:g} s")
        extra = next(rows, None)
        require(
            extra is None or (extra and float(extra[0]) > end + EPS),
            "Extra opening rows",
        )
    return {key: trial[key] for key in OPENING_KEYS}


def prepare(here, axis):
    require(axis in AXES, "Expected XY or YX")
    require(
        not sys.flags.optimize and os.getenv("KOBE_REVIEW_WORKER") == "1",
        "Use the review worker with assertions enabled",
    )
    repo = Path(os.getenv("KOBE_WORKER_REPO", ""))
    require(
        repo.is_absolute(),
        "Set KOBE_WORKER_REPO to the pinned absolute repository path",
    )
    old = safe(here / direct.DEST / axis)
    start = direct.read(old.parent / "Start.json")
    proof = direct.read(old / "Native_Assembly_And_Gravity.json")
    progress = direct.read(old / "Progress.json")
    scope, trial = proof["scope"], proof["step_trial"]
    signature = digest(Path(direct.__file__))
    require(
        progress["status"] == "DYNAMIC"
        and not progress.get("full_record")
        and progress["orientation"] == axis
        and scope["orientation"] == axis
        and trial["trial_sha256"] == start["trial"] == signature
        and trial["baseline"] == "SharedPair"
        and start["profile"] == direct.PROFILE
        and all(trial[k] == v for k, v in direct.PROFILE.items()),
        "Expected an interrupted optimized Direct run with unchanged policy",
    )
    ref = here / direct.HOME / "SharedPair"
    direct.same_model(
        scope, direct.read(ref / "XY/Native_Assembly_And_Gravity.json")["scope"], axis
    )
    modules = repo / "components/nonlinear_time_history"
    for key, path in {
        "recovery": modules / "runner_and_gui.py",
        "energy": modules / "energy_balance.py",
        "builder": here / "RevisionDriver/history.py",
        "driver": here.parents[3]
        / "outputs/Export5_RC_Detailing/Run_M6_Graded_Kobe_Diagnostic.py",
        "input": ref / "Modal_96/Demand.json",
    }.items():
        require(digest(path) == scope[key + "_sha256"], f"Different pinned {key}")
    report = summary(old)
    end = report["end_s"]
    openings = opening_evidence(old, trial, end, report["accepted_increments"])
    members = member_evidence(old, trial, end, report["accepted_increments"])
    names = (*FILES, "Physical_32_Reactions", "Storey_Centre_History", "Joint_Actions")
    hashes = {name + ".csv": prefix_hash(old / (name + ".csv"), end) for name in names}
    if openings:
        hashes[OPENINGS] = prefix_hash(old / OPENINGS, end)
    if members:
        hashes[MEMBERS] = prefix_hash(old / MEMBERS, end)
        hashes[MEMBER_INDEX] = digest(safe(old / MEMBER_INDEX))
    return {
        **openings,
        **members,
        "prefix_s": end,
        "hashes": hashes,
        "source": str(old),
        "trial_sha256": signature,
        "increments": report["accepted_increments"],
        "replay_sha256": digest(Path(__file__)),
    }


def rerun(here, axis, slot, state):
    h, proof, demand = direct.load_runtime(here)
    folder = slot / axis
    trial = dict(
        direct.PROFILE, trial_sha256=state["trial_sha256"], baseline="SharedPair"
    )
    recorder = h.GridRecorder
    openings = OPENINGS in state["hashes"] or any(key in state for key in OPENING_KEYS)
    members = any(name in state["hashes"] for name in (MEMBERS, MEMBER_INDEX)) or any(
        key in state for key in MEMBER_KEYS
    )
    if openings or members:
        recorder = direct.direct_recorder(h, trial)
    if members:
        require(
            MEMBERS in state["hashes"]
            and MEMBER_INDEX in state["hashes"]
            and digest(Path(direct.__file__)) == state["trial_sha256"]
            and all(
                key in trial and state.get(key) == trial[key] for key in MEMBER_KEYS
            ),
            "Member recorder changed after preflight",
        )
    if openings:
        require(
            OPENINGS in state["hashes"]
            and all(state.get(key) == trial[key] for key in OPENING_KEYS),
            "Opening recorder changed after preflight",
        )

    def build(*args, **kwargs):
        result = h.build(*args, edge=True, **kwargs)
        direct.same_model(result[7], proof, axis)
        return result

    with direct.controls(h, trial):
        save = h.driver.atomic_json

        def gate(path, data, **kwargs):
            result = save(path, data, **kwargs)
            if (
                path == folder / "Progress.json"
                and data["status"] == "DYNAMIC"
                and not state["verified"]
                and data["accepted_s"] >= state["prefix_s"] - EPS
            ):
                verify_prefix(folder, state, data["accepted_s"])
                require(
                    data["accepted_states"] == state["increments"] + 1,
                    "Different accepted count",
                )
                state.update(verified=True, status="VERIFIED PREFIX")
                write_state(slot, state)
            return result

        h.driver.atomic_json = gate
        try:
            h.driver.run(
                folder,
                axis,
                target=direct.TARGET,
                gauge_start_s=0.0,
                layout="M6",
                layout_demand=demand,
                builder=build,
                gravity_check=h.gravity_check,
                recorder_type=recorder,
            )
        finally:
            h.driver.atomic_json = save
    final = direct.read(folder / "Progress.json")
    require(
        state["verified"]
        and final["status"] == "FULL SOLVER COMPLETE"
        and final["full_record"]
        and abs(final["accepted_s"] - direct.TARGET) <= EPS,
        "No verified full Direct result",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axis", choices=AXES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    here = Path.cwd().resolve()
    ready(here)
    if args.check:
        print(json.dumps(prepare(here, args.axis), allow_nan=False))
        return
    with exclusive(here):
        previous = latest_attempt(args.axis, here)
        require(
            not previous or previous["status"] != "FULL SOLVER COMPLETE",
            "Already complete",
        )
        slot = reserve(here, args.axis)
        state = {
            "status": "CHECKING",
            "pid": os.getpid(),
            "started": psutil.Process().create_time(),
            "axis": args.axis,
            "verified": False,
            "failure": None,
            "engineering_acceptance": "RESEARCH_ONLY",
        }
        write_state(slot, state)
        try:
            state.update(prepare(here, args.axis))
            ready(here)
            state.update(status="REPLAYING")
            write_state(slot, state)
            print(
                f"Cold replay from zero in {slot} with comparison at {state['prefix_s']:g} s",
                flush=True,
            )
            rerun(here, args.axis, slot, state)
            state.update(status="FULL SOLVER COMPLETE")
        except BaseException as exc:
            state.update(status="FAILED", failure=f"{type(exc).__name__} {exc}")
            raise
        finally:
            write_state(slot, state)


if __name__ == "__main__":
    main()
