"""Resume the offline gravity-loaded layout screen in one foreground process.

[REF layout_batch.py.md, layout_basis.py, layout_screen.py, layout_sizing.py]
"""

import argparse
import math
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import layout_basis

# Initial study extractor, retained across formatting-only edits.
PILOT = "5473ea281ab66a70a79b07fa52f26eb56ef97dd6664bdaeba30792d09a0d91b3"
GRAVITY = Path("Edge_Beams/Gravity")
MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
CONFIG = "model/OpenSees_Complete_Model_Config_V118.json"


@contextmanager
def lock(folder):
    """Hold an OS lock for this workspace. Process exit releases it after interruption."""
    with (folder / ".layout_batch.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(
                "Offline layout batch active or lock unavailable"
            ) from exc
        yield


def verified(root, layout, screen):
    """Check both staged and original inputs before reusing the modal arrays."""
    import edge_report

    sha = screen.sha
    folder = root / "Bases" / layout
    src = GRAVITY.resolve() / layout
    screen.require(
        Path(edge_report.__file__).resolve() == Path.cwd() / "edge_report.py",
        "Unexpected gravity reader",
    )
    record = edge_report.checked(src.parent, layout, screen.LINKS.get(layout, 0))
    manifest = screen.read(folder / "Basis.json")
    gravity = screen.read(folder / "Gravity.json")
    plan = screen.read(src / "Devices.json")
    for link in plan["links"]:
        link["nodes"] = [link["node_i"], link["node_j"]]
    screen.require(
        manifest["extractor"] in (PILOT, sha(Path(layout_basis.__file__)))
        and manifest["source"] == sha(src / "Verified.json")
        and manifest["model"]
        == record["model_sha256"]
        == sha(src / MODEL)
        == sha(folder / MODEL)
        and record["config_sha256"] == sha(src / CONFIG) == sha(folder / CONFIG)
        and plan == screen.read(folder / "Plan.json")
        and sha(src / "Base_Transfer.json") == sha(folder / "Base_Transfer.json")
        and gravity["gravity_frozen"] is True
        and abs(gravity["support_vertical_reaction_kN"] - record["seismic_preload_kN"])
        < 1e-4,
        f"{layout} gravity or extraction fingerprint mismatch",
    )
    return screen.basis(root, layout)


def prepare(root, layout, screen):
    """Only a checked basis is promoted. Failed scratch directories stay isolated."""
    folder = root / "Bases" / layout
    if folder.exists():
        return verified(root, layout, screen)
    folder.parent.mkdir(exist_ok=True, parents=True)
    tmp = Path(tempfile.mkdtemp(prefix=f"pending_{layout}_", dir=folder.parent))
    stage = tmp / "Bases" / layout
    print(f"Extracting {layout} in {tmp.name}", flush=True)
    layout_basis.run(stage, layout)
    result = verified(tmp, layout, screen)
    if folder.exists():
        raise FileExistsError(folder)
    stage.rename(folder)
    stage.parent.rmdir()
    tmp.rmdir()
    return result


def publish(root, records):
    from .layout_report import publish as report

    report(root, records)


def execute(root, records, screen, sizing, *, hours=None, limit=None, kobe_only=False):
    """One new case means one layout and orientation with any required sizing pass."""
    if (limit is not None and limit < 1) or (
        hours is not None and (not math.isfinite(hours) or hours <= 0)
    ):
        raise ValueError("Expected positive --hours and --limit")
    deadline = math.inf if hours is None else time.monotonic() + hours * 3600
    suite = screen.load_suite(records)
    events = dict.fromkeys(event for event, _ in suite)
    if (
        len(events) != 8
        or "Kobe" not in events
        or set(suite) != {(e, a) for e in events for a in ("XY", "YX")}
    ):
        raise ValueError("Expected all eight paired motions")
    cases = (
        (layout, suite[event, axis])
        for event in sorted(events, key=lambda e: e != "Kobe")
        if not kobe_only or event == "Kobe"
        for layout in screen.LAYOUTS
        for axis in ("XY", "YX")
    )
    bases = {}
    completed = new = 0
    receipts = set()

    for layout, m in cases:
        name = screen.case_id(layout, m)
        alternate = layout in screen.LINKS
        fresh = not (root / "Runs" / name).exists() or (
            alternate and not (root / "Sensitivity" / name).exists()
        )
        if time.monotonic() >= deadline or (
            fresh and limit is not None and new >= limit
        ):
            return new
        if layout not in bases:
            bases[layout] = prepare(root, layout, screen)
        if time.monotonic() >= deadline:
            return new
        # Both APIs validate the identity and files of completed cases on entry.
        screen.run(root, layout, m, *bases[layout])
        receipts.add(root / "Runs" / name / "Complete.json")
        if alternate:
            if time.monotonic() >= deadline:
                return new
            sizing.evaluate(root, layout, m, *bases[layout])
            receipts.add(root / "Sensitivity" / name / "Check.json")
        new += int(fresh)
        completed += 1
        print(f"{completed} checked, {new} new | {name}", flush=True)
    if completed == 112 and not kobe_only and time.monotonic() < deadline:
        if len(receipts) != 112 + 48 or not all(p.is_file() for p in receipts):
            raise ValueError("Incomplete layout study receipts")
        publish(root, records)
    return new


def main():
    # Set numerical thread counts before importing NumPy or the integration kernel.
    layout_basis.configure()
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    from . import layout_screen, layout_sizing

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=layout_screen.ROOT)
    parser.add_argument("--records", type=Path, default=layout_screen.DEFAULT_RECORDS)
    parser.add_argument(
        "--hours", type=float, help="Soft elapsed-time budget, checked between jobs"
    )
    parser.add_argument(
        "--limit", type=int, help="Maximum new layout/event/orientation cases"
    )
    parser.add_argument("--kobe-only", action="store_true")
    args = parser.parse_args()
    if not (Path("edge_report.py").is_file() and GRAVITY.is_dir()):
        parser.error(
            "Run from the private One_Metre workspace with checked gravity inputs"
        )
    if args.root.resolve().parent != Path.cwd():
        parser.error(
            "--root must be a study directory directly under One_Metre, beside Edge_Beams"
        )
    with lock(Path.cwd()):
        count = execute(
            args.root.resolve(),
            args.records.resolve(),
            layout_screen,
            layout_sizing,
            hours=args.hours,
            limit=args.limit,
            kobe_only=args.kobe_only,
        )
    print(
        f"Session ended with {count} new complete cases. Resume with the same study root.",
        flush=True,
    )


if __name__ == "__main__":
    main()
