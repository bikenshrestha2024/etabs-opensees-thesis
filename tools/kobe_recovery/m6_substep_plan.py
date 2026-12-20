"""Reuse only measured time subdivisions in a fresh same-orientation M6 trial."""

import csv
import hashlib
import json
import math
from pathlib import Path

EPS = 1e-9
DEPTH = 7
UNITS = 2**DEPTH


def parse_grid(rows, end):
    """Represent accepted steps as leaves of each 10 ms binary subdivision tree."""
    if (
        not math.isfinite(end)
        or not 0 < end <= 40.94
        or abs(round(100 * end) / 100 - end) > EPS
    ):
        raise ValueError("Expected a completed source interval")
    stop = round(100 * end)
    grid = {}
    elapsed = cuts = 0
    leaves = []
    for row in rows:
        dt, t = float(row["dt_s"]), float(row["time_s"])
        units = round(dt * 100 * UNITS)
        if (
            not 1 <= units <= UNITS
            or units & (units - 1)
            or elapsed % units
            or abs(dt - units / (100 * UNITS)) > EPS
            or not math.isfinite(t)
            or abs(t - (elapsed + units) / (100 * UNITS)) > EPS
            or float(row["tolerance"]) != 1e-7
            or not 1 <= int(row["iterations"]) <= 24
        ):
            raise ValueError("Changed or misaligned Direct grid")
        leaves.append(DEPTH - (units.bit_length() - 1))
        elapsed += units
        if elapsed % UNITS:
            continue
        tick = elapsed // UNITS
        cuts += len(leaves) - 1
        if int(row["bisections"]) != cuts or int(row["failed_attempts"]) != cuts:
            raise ValueError("Unmatched Direct subdivisions or failures")
        if len(leaves) > 1:
            grid[tick] = tuple(leaves)
        leaves = []
        if tick == stop:
            return grid
    raise ValueError("Incomplete Direct grid")


def schedule(folder, axis, end):
    if __package__:
        from .m6_step_compare import identity
    else:
        from m6_step_compare import identity

    binding, settings, _ = identity(folder, end, False, early_cutback=True)
    if binding["orientation"] != axis or "planned_grid" in settings:
        raise ValueError("Expected same-axis unplanned Direct reference")
    with (folder / "Committed_Iterations.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        grid = parse_grid(csv.DictReader(f), end)
    if not grid:
        raise ValueError("No completed cutbacks to reuse")
    recorded = {
        "axis": axis,
        "through_s": end,
        "intervals": len(grid),
        "substeps": sum(map(len, grid.values())),
    }
    payload = json.dumps(
        [recorded, binding, settings, grid], sort_keys=True, allow_nan=False
    )
    recorded["reference_sha256"] = hashlib.sha256(payload.encode()).hexdigest()
    recorded["adapter_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return grid, recorded


def advance(native, ops, dt, kwargs, levels):
    """Preserve subdivision algorithm and remaining depth. Re-solve every leaf."""
    start = float(ops.getTime())
    elapsed = count = 0
    for level in levels:
        if type(level) is not int or not 1 <= level <= DEPTH:
            raise ValueError("Invalid planned depth")
        units = UNITS >> level
        if elapsed % units or elapsed + units > UNITS:
            raise ValueError("Invalid planned alignment")
        elapsed += units
        count += native(ops, dt / (2**level), **{**kwargs, "depth": level})
        now = float(ops.getTime())
        if not math.isfinite(now) or abs(now - (start + dt * elapsed / UNITS)) > EPS:
            raise RuntimeError("Clock mismatch on planned M6 subdivision")
    if elapsed != UNITS:
        raise RuntimeError("Incomplete planned interval")
    return count
