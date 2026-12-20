"""Publish validated, read-only M6 recorder snapshots beside the Direct monitor.

[REF m6_recorder_view.py.md] [REF m6_direct_trial.py.md]
"""

import argparse
import json
import os
import time
from pathlib import Path

from .m6_building_records import read_building
from .m6_device_records import read_devices
from .m6_direct_queue import CUTBACK_LABELS, DEST, END, NPT, REF, TARGET, read, write
from .m6_gauge_records import read_gauges, read_iterations
from .m6_header_records import read_headers
from .m6_member_history import read_members

SOURCES = (
    "Building_History.csv",
    "Storey_Centre_History.csv",
    "Physical_32_Reactions.csv",
    "Ground_Acceleration.csv",
    "Native_Device_History.csv",
    "Accepted_Energy.csv",
    "Failure_Window_405_474.csv",
    "Native_Panel_405.csv.gz",
    "Joint_Actions.csv",
    "Opening_Shears.csv",
    "Member_History.csv",
    "Member_Index.json",
    "Committed_Iterations.csv",
    "Rejected_Iterations.csv",
    "Rejected_Scans.jsonl.gz",
    "First_Rejected_Step.json",
    "Progress.json",
    "Native_Assembly_And_Gravity.json",
    "Failure_Window_Gauges.json",
    "Native_Device_Assignment.json",
    "Base_Transfer.json",
)


def runs():
    for axis in ("XY", "YX"):
        yield axis, "Trial " + axis, DEST / axis
    yield "StrictXY", "Strict XY", REF / "XY"
    yield "OriginalYX", "Original YX", REF.parents[1] / "YX"
    for dest, name in CUTBACK_LABELS.items():
        for axis in ("XY", "YX"):
            if (dest / axis / "Progress.json").is_file():
                yield name + axis, f"{name} {axis}", dest / axis


def match_clock(reference, actual):
    if len(reference) != len(actual) or any(
        not abs(t - u) <= 1e-9 for t, u in zip(reference, actual, strict=True)
    ):
        raise ValueError("Different accepted step clocks")


def response_summary(data, end=None):
    """Signed values at an actual clock and peaks with simultaneous counterparts."""
    clock = data["time_s"]
    stop = (
        len(clock) - 1
        if end is None
        else next((i for i, t in enumerate(clock) if abs(t - end) < 1e-9), None)
    )
    if stop is None:
        raise ValueError("Not an accepted state")
    result = {}
    for axis in "XY":
        base = data["building"]["base_F" + axis.lower() + "_kN"]
        roof = data["building"][f"roof_{axis}_m"]
        drift = data["building"][f"max_drift_{axis}"]

        def sample(i, base=base, roof=roof, drift=drift, axis=axis):
            level = max(
                data["levels"], key=lambda k: abs(data["levels"][k]["drift_" + axis][i])
            )
            return [clock[i], base[i], 1000 * roof[i], 100 * drift[i], int(level)]

        result[axis] = [sample(stop)] + [
            sample(max(range(stop + 1), key=lambda i: abs(series[i])))
            for series in (base, roof, drift)
        ]
    return result


def snapshot(folder, progress):
    end = float(progress["accepted_s"])
    if (
        not 0 < end <= TARGET + 1e-9
        or progress["orientation"] != folder.name
        or progress["layout"] != "M6"
    ):
        raise ValueError("No matching M6 dynamic state")
    data = read_building(folder, end)
    times = data["time_s"]
    devices = read_devices(folder, end)
    match_clock(times, devices.pop("time_s"))
    data.update(devices)
    data["iterations"] = read_iterations(folder, times)
    data["gauges"] = read_gauges(folder, times)
    data["headers"] = read_headers(folder, times)
    settings = progress.get("step_trial") or {}
    data["members"] = []
    if any(k.startswith("member_") for k in settings):
        members = read_members(folder, end)
        match_clock(times, members["time_s"])
        data["members"] = members["members"]
    elif any(
        (folder / f).exists() for f in ("Member_History.csv", "Member_Index.json")
    ):
        raise ValueError("Member files without a recorder declaration")
    data["attachment"] = progress["scope"].get(
        "header_attachment", "Earlier header links"
    )
    data["target_s"] = progress["target_s"]
    data["sources"] = {
        name: Path(os.path.relpath(folder / name, DEST)).as_posix()
        for name in SOURCES
        if (folder / name).is_file()
    }
    return data


def javascript(callback, payload):
    # External local scripts work offline even where browsers deny file: fetch.
    return (
        callback
        + "("
        + json.dumps(payload, allow_nan=False, separators=(",", ":"))
        + ")\n"
    )


def export_case(key, folder, progress):
    data = snapshot(folder, progress)
    data["id"] = key
    summary = {
        "end": data["end_s"],
        "count": len(data["time_s"]),
        "summary": response_summary(data),
        "checkpoints": {
            str(limit): response_summary(data, limit)
            for limit in (2.45, 3.0, 3.11, 3.45, 5.0, 10.0, 20.0, 30.0, TARGET)
            if any(abs(t - limit) < 1e-9 for t in data["time_s"])
        },
        "stamp": time.time(),
    }
    write(DEST / f"Records_{key}.js", javascript("receiveCase", data))
    return summary


def publish(cache):
    from datetime import datetime

    rows = []
    for key, label, folder in runs():
        row = {"id": key, "label": label}
        try:
            p = read(folder / "Progress.json")
            end = float(p["accepted_s"])
            if (
                not 0 < end <= TARGET + 1e-9
                or p["orientation"] != folder.name
                or p["layout"] != "M6"
            ):
                raise ValueError("No matching M6 dynamic state")
            row["accepted"] = end
            row["closed"] = p.get("status") in END
            row["terminal"] = p.get("status") if row["closed"] else None
            if (
                key not in cache
                or abs(cache[key]["end"] - end) > 1e-9
                or not (DEST / f"Records_{key}.js").is_file()
            ):
                cache[key] = export_case(key, folder, p)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            RuntimeError,
            IndexError,
            StopIteration,
            OverflowError,
        ) as exc:
            row["error"] = type(exc).__name__ + " · " + str(exc)[:150]
        rows.append({**row, **cache.get(key, {})})
    manifest = {
        "cases": rows,
        "updated": time.time(),
        "npt": datetime.now(NPT).strftime("%d %b %H:%M:%S"),
    }
    write(DEST / "Recorder_List.js", javascript("receiveList", manifest))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    if not DEST.is_dir():
        parser.error("Run from One_Metre after Direct has started")
    cache = {}
    first = True
    while True:
        start = time.monotonic()
        rows = publish(cache)
        if first or not (DEST / "Recorders.html").exists():
            first = False
            write(
                DEST / "Recorders.html",
                Path(__file__)
                .with_name("m6_recorders.html")
                .read_text(encoding="utf-8"),
            )
        for row in rows:
            if "error" in row or not args.watch:
                print(row["label"], row.get("end"), row.get("error", ""), flush=True)
        if not args.watch:
            if any("error" in row for row in rows):
                raise SystemExit(1)
            return
        if all(r.get("closed") and not r.get("error") for r in rows):
            return
        # Cap this sidecar's duty cycle as the histories grow.
        time.sleep(max(32, min(300, 15 * (time.monotonic() - start))))


if __name__ == "__main__":
    main()
