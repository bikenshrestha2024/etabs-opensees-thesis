"""Read positive committed M6 gauge and iteration records on a supplied building clock."""

import json
import math
from itertools import pairwise
from pathlib import Path

if __package__:
    from .m6_building_records import COMMITTED, EPS, REACTIONS
else:
    from m6_building_records import COMMITTED, EPS, REACTIONS

EQUILIBRIUM = "ASSEMBLED_EQUILIBRIUM"
TEST = ("SOLVER_TEST", "0", "displacement_increment_norm")
RESIDUALS = (
    "unclassified_equation_count",
    "ambiguous_equation_count",
    "node_equation_query_failures",
    "max_force_kN",
    "l2_force_kN",
    "max_moment_kNm",
    "l2_moment_kNm",
)
OWNERS = tuple(
    f"{action}_{item}"
    for action in ("force_kN", "moment_kNm")
    for item in ("owner", "dof", "signed")
)
STRAINS = ("lower_jamb", "upper_jamb", *(f"row_{i}" for i in range(1, 6)))
DRIFTS = {
    ("STORY_CENTRE", str(i), d) for i in range(1, 26) for d in ("drift_X", "drift_Y")
}


def _clock(times):
    if (
        len(times) < 2
        or times[0] != 0
        or not all(
            math.isfinite(b) and EPS < b - a <= 0.01 + EPS for a, b in pairwise(times)
        )
    ):
        raise ValueError("Expected gravity followed by increasing M6 committed times")


def _row(stream, t, width):
    line = stream.readline()
    cells = line.rstrip("\n").split(",")
    if not line.endswith("\n") or len(cells) != width:
        raise ValueError(f"Incomplete {stream.name} at {t:g} s")
    if not abs(float(cells[0]) - t) <= EPS:
        raise ValueError(f"Clock mismatch in {stream.name} at {t:g} s")
    return cells[1:]


def _check_tail(stream, end):
    # A completed extra row at the same time is a duplicate. Ignore a live tail.
    extra = stream.readline()
    if extra.endswith("\n") and float(extra.partition(",")[0]) <= end + EPS:
        raise ValueError(f"Extra row in {stream.name} at or before {end:g} s")


def _channels(folder, sample):
    expected = {
        TEST,
        *DRIFTS,
        *(("WALL_405_BOTTOM_CUT", "405", r) for r in REACTIONS),
        *(("WALL_483_BOTTOM_CUT", "483", r) for r in ("Fx_kN", "Fz_kN", "My_x17_kNm")),
        *(("WALL_405_STRAIN_GAUGE", s, "vertical_strain") for s in STRAINS),
        *((EQUILIBRIUM, "0", r) for r in RESIDUALS),
    }
    for group in ("SPANDREL_474_HINGE", "SPANDREL_722_HINGE"):
        tags = {tag for g, tag, _ in sample if g == group}
        if len(tags) != 1 or not next(iter(tags)).isdigit():
            raise ValueError(f"Expected one tag for {group}")
        expected.update(
            (group, next(iter(tags)), r) for r in ("shear_kN", "shear_slip_m")
        )
    # Earlier YX lacks all six owner responses. Use its own receipt as the source
    # of that distinction so deleting the entire block cannot mimic an older run.
    progress = json.loads((folder / "Progress.json").read_bytes())
    registered = set(progress["gauge"])
    if f"{EQUILIBRIUM}/0/force_kN_owner" in registered:
        expected.update((EQUILIBRIUM, "0", r) for r in OWNERS)
    core = {
        "/".join(k)
        for k in expected
        if k[0] not in ("STORY_CENTRE", "SPANDREL_722_HINGE", "WALL_483_BOTTOM_CUT")
    }
    if core != registered:
        raise ValueError("Gauge inventory differs from the M6 progress receipt")
    return expected


def read_gauges(folder: Path, times: list[float]) -> dict:
    """Return group → tag string → response → [None, ...signed samples]."""
    _clock(times)
    result, channels = {}, {}
    with (folder / "Failure_Window_405_474.csv").open(encoding="utf-8-sig") as f:
        if f.readline() != "time_s,group,tag,response,value\n":
            raise ValueError("Gauge header")
        for i, t in enumerate(times[1:]):
            sample = {}
            while True:
                group, tag, response, raw = _row(f, t, 5)
                k = group, tag, response
                value = float(raw)
                if len(sample) >= 84 or k in sample or not math.isfinite(value):
                    raise ValueError(
                        f"Duplicate, excess or nonfinite gauge {k} at {t:g} s"
                    )
                sample[k] = value
                if k == TEST:
                    break
            if i == 0:
                expected = _channels(folder, sample)
                for k in sample:
                    group, tag, response = k
                    if group != "STORY_CENTRE":
                        values = result.setdefault(group, {}).setdefault(tag, {})
                        values[response] = channels[k] = [None]
            if sample.keys() != expected or sample[TEST] < 0:
                raise ValueError(f"Changed or incomplete gauge set at {t:g} s")
            for k, values in channels.items():
                values.append(sample[k])
        _check_tail(f, times[-1])
    return result


def read_iterations(folder: Path, times: list[float]) -> dict:
    """Return committed solver fields with a zero sentinel at gravity."""
    _clock(times)
    out = {k: [0] for k in COMMITTED}
    with (folder / "Committed_Iterations.csv").open(encoding="utf-8-sig") as f:
        if f.readline() != "time_s," + ",".join(COMMITTED) + "\n":
            raise ValueError("Iteration header")
        for prev, t in pairwise(times):
            row = _row(f, t, 7)
            dt, tol = float(row[0]), float(row[-1])
            count, failures, cuts, rollbacks = map(int, row[1:-1])
            if not (
                dt > 0
                and abs(t - prev - dt) <= EPS
                and math.isfinite(tol)
                and tol > 0
                and count > 0
                and failures >= out["failed_attempts"][-1]
                and cuts >= out["bisections"][-1]
                and rollbacks >= out["rollback_recoveries"][-1]
            ):
                raise ValueError(f"Invalid committed step or counters at {t:g} s")
            for dest, v in zip(
                out.values(), (dt, count, failures, cuts, rollbacks, tol), strict=True
            ):
                dest.append(v)
        _check_tail(f, times[-1])
    return out
