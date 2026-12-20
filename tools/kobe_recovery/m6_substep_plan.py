"""Reuse only measured time subdivisions in a fresh same-orientation M6 trial."""

import csv
import hashlib
import json
import math
import re
from pathlib import Path

EPS = 1e-9
PLAN_POLICY = "DIRECT_SAME_AXIS_REPLAY"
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


def grid_digest(grid):
    return hashlib.sha256(
        json.dumps(grid, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def journal_digest(folder, end, grid):
    """Check the rejected parent of every split in this Direct Maxwell prefix."""
    digest = hashlib.sha256()

    def take(reader):
        row = next(reader, None)
        if not row or None in row or None in row.values():
            raise ValueError("Missing Direct journal row")
        digest.update(json.dumps(row, sort_keys=True).encode())
        return row

    with (
        (folder / "Committed_Iterations.csv").open(
            encoding="utf-8-sig", newline=""
        ) as c,
        (folder / "Rejected_Iterations.csv").open(
            encoding="utf-8-sig", newline=""
        ) as r,
    ):
        commits, rejections = csv.DictReader(c), csv.DictReader(r)
        accepted = failed = recovered = 0
        for tick in range(1, round(100 * end) + 1):
            cursor = 0
            for depth in grid.get(tick, (0,)):
                origin = (tick - 1 + cursor / UNITS) / 100
                width = UNITS >> depth
                # Largest aligned remaining subtree at this clock, then its left halves.
                parent = cursor & -cursor if cursor else UNITS
                if parent > width:
                    recovered += 1
                while parent > width:
                    failed += 1
                    reject = take(rejections)
                    if not (
                        int(reject["failure_index"]) == failed
                        and int(reject["attempt"]) == accepted + failed
                        and abs(float(reject["committed_s"]) - origin) < EPS
                        and abs(float(reject["dt_s"]) - parent / (100 * UNITS)) < EPS
                        and reject["algorithm"]
                        == ("Newton" if parent == UNITS else "NewtonLineSearch")
                        and int(reject["code"]) == -3
                        and int(reject["iterations"]) == 25
                        and int(reject["active_links"])
                        == int(reject["flagged_links"])
                        == int(reject["nonfinite_elements"])
                        == 40
                        and int(reject["nonfinite_nodes"]) == 0
                    ):
                        raise ValueError("Unmatched Direct rejected subdivision")
                    parent //= 2
                row = take(commits)
                accepted += 1
                cursor += width
                if not (
                    abs(float(row["time_s"]) - (tick - 1 + cursor / UNITS) / 100) < EPS
                    and abs(float(row["dt_s"]) - width / (100 * UNITS)) < EPS
                    and int(row["bisections"]) == int(row["failed_attempts"]) == failed
                    and int(row["rollback_recoveries"]) == recovered
                ):
                    raise ValueError("Unmatched Direct committed subdivision")
        extra = next(rejections, None)
        if extra and not float(extra["committed_s"]) >= end - EPS:
            raise ValueError("Extra Direct rejection before prefix end")
    return digest.hexdigest()


def guarded_schedule(folder, axis, end):
    """Use the matching Direct recording only, never a previous cutback trial."""
    if (
        folder.parent.name != "Direct"
        or folder.name != axis
        or folder.resolve() != folder.absolute()
    ):
        raise ValueError("Expected the unredirected same-axis Direct folder")
    grid, proof = schedule(folder, axis, end)
    return grid, {
        **proof,
        "grid_sha256": grid_digest(grid),
        "journal_sha256": journal_digest(folder, end, grid),
    }


def verify_guarded(settings, axis, grid=None):
    """Check the guarded plan declaration and, at dispatch, its exact depth sequence."""
    proof = settings.get("planned_grid")
    if (
        settings.get("plan_policy") != PLAN_POLICY
        or settings.get("carry_halves", False) is not False
        or settings.get("full_step_max_iterations") != 10
        or not isinstance(proof, dict)
        or axis not in ("XY", "YX")
        or proof.get("axis") != axis
    ):
        raise ValueError("Unexpected GuardedPlan policy or axis")
    end = proof.get("through_s")
    intervals, steps = proof.get("intervals"), proof.get("substeps")
    if (
        type(end) not in (int, float)
        or not 0 < end <= 40.94
        or abs(round(end * 100) / 100 - end) > EPS
        or type(intervals) is not int
        or type(steps) is not int
        or not 1 <= intervals <= round(end * 100)
        or not 2 * intervals <= steps <= UNITS * intervals
        or proof.get("adapter_sha256")
        != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        or not all(
            isinstance(proof.get(k), str) and re.fullmatch("[a-f0-9]{64}", proof[k])
            for k in ("reference_sha256", "grid_sha256", "journal_sha256")
        )
    ):
        raise ValueError("Invalid GuardedPlan receipt")
    if grid is not None and (
        len(grid) != intervals
        or sum(map(len, grid.values())) != steps
        or any(type(k) is not int or not 1 <= k <= round(end * 100) for k in grid)
        or grid_digest(grid) != proof["grid_sha256"]
    ):
        raise ValueError("Changed GuardedPlan subdivision sequence")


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
