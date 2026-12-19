"""Publish immutable shared M6 end-action snapshots without touching the solver.

[REF m6_end_transfer.py audit]
[REF m6_corner_view.py publish]
[REF m6_live.py read_pair]
"""

import argparse
import hashlib
import json
import logging
import math
import time
from pathlib import Path

if __package__:
    from . import m6_corner_view
    from .m6_end_transfer import audit, blocks, need, verify_steps
    from .m6_live import TARGET, read, read_pair
else:
    import m6_corner_view
    from m6_end_transfer import audit, blocks, need, verify_steps
    from m6_live import TARGET, read, read_pair


MILESTONES = (2.0, 2.5, 2.75, 2.80, 2.88, 3.0, 3.31, *range(5, 41, 5))
TERMINAL = {"FAILED", "FULL SOLVER COMPLETE"}
TOL = 1e-9
INPUTS = {
    "model/OpenSees_Complete_Model_Data_V118.json",
    "model/OpenSees_Complete_Element_Map_V118.json",
    "Native_Assembly_And_Gravity.json",
    "Native_Device_Assignment.json",
    "M6_Coupling_Research_Demand.json",
    "Failure_Window_Gauges.json",
}
PREFIXES = {
    "Committed_Iterations.csv",
    "Joint_Actions.csv",
    "Native_Device_History.csv",
    "Ground_Acceleration.csv",
    "Storey_Centre_History.csv",
    "Accepted_Energy.csv",
    "Failure_Window_405_474.csv",
}
OUTPUTS = {"Joint_Summary.csv", "Joint_Sums.csv", "Projected_FVD.csv"}
LOG = logging.getLogger("end_watch")


def targets(accepted, terminal):
    due = [t for t in MILESTONES if t <= accepted + TOL]
    if terminal and accepted > 0 and (not due or accepted - due[-1] > TOL):
        due.append(accepted)
    return due


def committed(folder, through, states, requested):
    steps = []
    for t, rows in blocks(folder / "Committed_Iterations.csv", through, {}):
        (r,) = rows
        steps.append((t, float(r["dt_s"])))
    verify_steps(steps)
    need(
        steps and len(steps) + 1 == states and abs(through - steps[-1][0]) < TOL,
        "Progress and committed ledger disagree",
    )
    result = []
    for target in requested:
        matches = [(i, t) for i, (t, _) in enumerate(steps, 1) if abs(t - target) < TOL]
        need(len(matches) == 1, f"No unique committed sample at {target} s")
        result.extend(matches)
    return result


def digest(path, size=None):
    """Hash the recorded bytes only. The underlying live file may have grown."""
    h = hashlib.sha256()
    with path.open("rb") as stream:
        if size is None:
            return hashlib.file_digest(stream, "sha256").hexdigest()
        need(type(size) is int and size > 0, "Invalid recorded length")
        while size:
            data = stream.read(min(size, 1024 * 1024))
            need(data, f"Short prefix in {path.name}")
            h.update(data)
            size -= len(data)
    return h.hexdigest()


def verify(folder, dest, info, count, t):
    need(
        info["orientation"] == folder.name[:2]
        and info["committed_steps"] == count
        and abs(info["through_s"] - t) < TOL
        and info["watched"] == 16
        and info["ends_per_step"] == 67
        and info["checked_end_actions"] == 67 * count
        and info["projected_actions"] == 2 * count,
        f"Wrong end-transfer receipt at {dest}",
    )
    need(
        info["inputs"].keys() == INPUTS
        and info["csv_prefixes"].keys() == PREFIXES
        and info["output_sha256"].keys() == OUTPUTS,
        "Incomplete receipt manifest",
    )
    for base, manifest in ((folder, info["inputs"]), (dest, info["output_sha256"])):
        for name, expected in manifest.items():
            need(digest(base / name) == expected, f"Changed digest for {name}")
    for name, ref in info["csv_prefixes"].items():
        need(
            digest(folder / name, ref["bytes"]) == ref["sha256"],
            f"Changed prefix for {name}",
        )


def ensure(folder, count, t):
    dest = folder.parent.parent / "End_Transfer" / f"{folder.name}_{count:06d}"
    if not dest.exists():
        try:
            audit(folder, t)
        except FileExistsError:
            if not dest.is_dir():
                raise
            LOG.info("Another publisher claimed %s", dest.name)
    need(dest.is_dir(), f"Expected a snapshot directory at {dest}")
    # audit creates its exclusive directory first and writes Summary.json last.
    for attempt in range(31):
        try:
            info = read(dest / "Summary.json")
            break
        except (FileNotFoundError, PermissionError, json.JSONDecodeError):
            if attempt == 30:
                raise
            time.sleep(1)
    verify(folder, dest, info, count, t)
    LOG.info("Verified %s at %.9g s", dest.name, t)


def refresh(root):
    m6_corner_view.publish(root, m6_corner_view.latest(root))


def process(root, folder, progress, done, through=None):
    accepted = progress["accepted_s"]
    terminal = progress["status"] in TERMINAL
    need(
        progress["layout"] == "M6"
        and progress["orientation"] == folder.name[:2]
        and progress["target_s"] == TARGET
        and 0 <= accepted <= TARGET + TOL,
        "Wrong M6 attempt or invalid clock",
    )
    if through is not None:
        need(0 < through <= accepted + TOL, "Requested time outside accepted prefix")
        todo = [through]
    else:
        todo = targets(accepted, terminal)
    todo = [t for t in todo if (folder.name, t) not in done]
    if not todo:
        return
    need(
        progress["scope"]["header_attachment"] == "SHARED_NODES",
        "Expected shared nodes",
    )
    steps = committed(folder, accepted, progress["accepted_states"], todo)
    for target, (count, instant) in zip(todo, steps, strict=True):
        need(
            read_pair(root / "SharedPair")[folder.name[:2]] == folder.name,
            "Active run changed",
        )
        ensure(folder, count, instant)
        refresh(root)
        done.add((folder.name, target))


def poll(root, done):
    home = root / "SharedPair"
    pair = read_pair(home)
    finished = set()
    errors = False
    for axis, name in pair.items():
        folder = home / name
        try:
            if not (folder / "Progress.json").is_file():
                continue
            progress = read(folder / "Progress.json")
            if progress["status"] in TERMINAL:
                finished.add(axis)
            process(root, folder, progress, done)
        except (OSError, KeyError, TypeError, ValueError, ArithmeticError):
            LOG.exception("Failed to refresh %s", name)
            errors = True
    return len(finished) == 2 and read_pair(home) == pair, errors


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("load_path", type=Path)
    p.add_argument(
        "--watch", action="store_true", help="Poll until both attempts terminate"
    )
    p.add_argument(
        "--interval",
        type=float,
        default=30,
        help="Wall-clock polling interval in seconds",
    )
    p.add_argument("--axis", choices=("XY", "YX"), help="One-off snapshot orientation")
    p.add_argument("--through", type=float, help="One-off committed time in seconds")
    args = p.parse_args()
    if (args.axis is None) != (args.through is None) or (args.watch and args.axis):
        p.error(
            "Use --axis and --through together for a single snapshot without --watch"
        )
    if not math.isfinite(args.interval) or args.interval < 1:
        p.error("Choose a finite interval of at least one second")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    root = args.load_path.resolve()
    home = root / "SharedPair"
    done = set()
    if args.axis:
        folder = home / read_pair(home)[args.axis]
        process(root, folder, read(folder / "Progress.json"), done, args.through)
        return 0
    attempts = 0
    while True:
        try:
            finished, errors = poll(root, done)
        except (OSError, KeyError, TypeError, ValueError):
            LOG.exception("Cannot read the shared pair")
            finished, errors = False, True
        attempts = attempts + 1 if finished and errors else 0
        if not args.watch or (finished and (not errors or attempts >= 3)):
            LOG.info("Ending audit loop. Both terminal=%s, errors=%s", finished, errors)
            return int(errors)
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
