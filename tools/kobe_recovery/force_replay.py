"""Check measured link forces against velocity-driven Maxwell histories, kN, m, s.

[REF force_replay.py.md]
[REF L004 Eq. 2, components/sections/fvd_maxwell_chalarca2022.py maxwell_force_rate]
"""

import argparse
import csv
import json
import math
from bisect import bisect_left
from itertools import pairwise
from pathlib import Path

from components.sections.fvd_maxwell_chalarca2022 import maxwell_force_rate

from . import kobe_joint_motion as motion
from .m6_wall_audit import digest, read, require
from .reversal_review import nanoseconds


def integrate(steps, rate, device, subdivisions):
    """RK4 from zero force. Keep every accepted knot and linearly interpolate v."""
    args = (device["Cd"], device["alpha"], device["K"])
    require(
        len(steps) == len(rate) > 1
        and steps[0] == 0
        and all(math.isfinite(x) and x > 0 for x in (*args, *steps[1:]))
        and all(map(math.isfinite, rate))
        and subdivisions > 0,
        "Invalid Maxwell input",
    )
    f = 0.0
    out = [f]
    for step, (start, end) in zip(steps[1:], pairwise(rate), strict=True):
        h = step / subdivisions
        dv = (end - start) / subdivisions
        for n in range(subdivisions):
            v = start + n * dv
            mid = v + dv / 2
            a = maxwell_force_rate(f, v, *args)
            b = maxwell_force_rate(f + h * a / 2, mid, *args)
            c = maxwell_force_rate(f + h * b / 2, mid, *args)
            d = maxwell_force_rate(f + h * c, v + dv, *args)
            f += h * (a + 2 * b + 2 * c + d) / 6
        require(math.isfinite(f), "Unstable Maxwell reference integration")
        out.append(f)
    return out


def summary(rows, tag, device):
    """Check force, extension and work from gravity. Retain the largest excursions."""
    key = f"link{tag}_"
    steps = [r["step_s"] for r in rows]
    u = [r[key + "mm"] for r in rows]
    v = [r[key + "mps"] for r in rows]
    f = [r[key + "kN"] for r in rows]
    require(
        f[0] == v[0] == 0 and all(map(math.isfinite, (*u, *f))),
        "Invalid gravity or response",
    )
    trial = integrate(steps, v, device, 8)
    fine = integrate(steps, v, device, 16)
    error = [abs(native - other) for native, other in zip(f, fine, strict=True)]
    delta = max(abs(x - y) for x, y in zip(trial, fine, strict=True))
    gap = work = power = 0.0
    travel = u[0]
    for j in range(1, len(rows)):
        h = steps[j]
        travel += 500 * h * (v[j - 1] + v[j])
        gap = max(gap, abs(travel - u[j]))
        work += (f[j - 1] + f[j]) * (u[j] - u[j - 1]) / 2000
        power += h * (f[j - 1] * v[j - 1] + f[j] * v[j]) / 2
    result = {
        "peak_kN": max(map(abs, f)),
        "peak_mps": max(map(abs, v)),
        "error_kN": max(error),
        "error_s": rows[error.index(max(error))]["t"],
        "refinement_kN": delta,
        "gap_mm": gap,
        "work_kJ": work,
        "power_work_kJ": power,
        "spring_kJ": f[-1] ** 2 / (2 * device["K"]),
        "zero_rate_stops": sum(a != 0 and b == 0 for a, b in pairwise(v)),
    }
    piston_power = [
        abs(force) * (abs(force) / device["Cd"]) ** (1 / device["alpha"]) for force in f
    ]
    result["piston_kJ"] = math.fsum(
        h * (a + b) / 2
        for h, (a, b) in zip(steps[1:], pairwise(piston_power), strict=True)
    )
    result["energy_residual_kJ"] = power - result["piston_kJ"] - result["spring_kJ"]
    for unit, values in (("mps", v), ("kN", f)):
        jump, j = max((abs(b - a), j) for j, (a, b) in enumerate(pairwise(values), 1))
        result["jump_" + unit] = jump
        result["jump_" + unit + "_s"] = rows[j]["t"]
    return result


def tags(fields, active=None):
    """Read the crossed pair or exactly the selected single or twin schedule."""
    links = [105009, 105010] if active is None else sorted(active)
    require(
        links
        in ([105009, 105010], [105009], [105010], [105009, 905009], [105010, 905010]),
        "Incorrect link schedule",
    )
    expected = [
        f"link{tag}_{suffix}" for tag in links for suffix in ("kN", "mm", "mps")
    ]
    actual = [field for field in fields if field.startswith("link")]
    require(
        sorted(actual) == sorted(expected), "Incomplete or unexpected link channels"
    )
    return links


def _load(folder):
    folder = Path(folder)
    r = read(folder / "Report.json")
    d = read(folder / "Damping.json")
    path = folder / "History.csv"
    require(
        r["complete"]
        and r["balanced"]
        and not r.get("failure")
        and digest(path) == r["sha256"]
        and r["input"]["identity"]["assignment"] == r["axis"]
        and r["input"]["identity"]["event"] == "Kobe"
        and r["input"]["identity"]["layout"] == "M6"
        and r["dt_s"] == motion.DT / r["divisions"]
        and r["attempts"] == r["states"] - 1 + r["retries"]
        and abs(r["through_s"] - r["accepted_s"]) < 1e-9,
        "Incomplete, changed or mismatched history",
    )
    with path.open(newline="") as f:
        stream = csv.DictReader(f)
        links = tags(stream.fieldnames, d.get("active_fvd_tags"))
        require(
            len(links) == d["counts"]["TwoNodeLink"],
            "Active link count differs from cut",
        )
        rows = [{k: float(x) for k, x in row.items()} for row in stream]
    require(
        len(rows) == r["states"] > 1
        and rows[0]["step_s"] == rows[0]["t"] == 0
        and all(abs(b["t"] - a["t"] - b["step_s"]) < 1e-9 for a, b in pairwise(rows))
        and all(
            all(map(math.isfinite, row.values())) and motion.i.eq.balanced(row)
            for row in rows
        ),
        "Invalid clocks or failed balance",
    )
    motion.schedule([row["step_s"] for row in rows[1:]], r["through_s"], r["divisions"])
    return r, d, links, rows


def analyze(folder):
    """Return one independent rate replay per native device tag."""
    _, d, links, rows = _load(folder)
    return {tag: summary(rows, tag, d["device"]) for tag in links}


def rate_range(x, y, key):
    """Range in metres of integrated velocity difference, including interior extrema."""
    ticks = sorted(x.keys() | y.keys())

    def rates(data):
        times = sorted(data)
        require(
            times[0] == ticks[0] and times[-1] == ticks[-1],
            "Incompatible velocity clocks",
        )
        for t in ticks:
            if t in data:
                yield data[t][key]
            else:
                j = bisect_left(times, t)
                a, b = times[j - 1], times[j]
                yield data[a][key] + (data[b][key] - data[a][key]) * (t - a) / (b - a)

    dv = [b - a for a, b in zip(rates(x), rates(y), strict=True)]
    q = lo = hi = 0.0
    for (ta, tb), (a, b) in zip(pairwise(ticks), pairwise(dv), strict=True):
        h = (tb - ta) / 1e9
        if a * b < 0:
            inner = q + 0.5 * h * a * a / (a - b)
            lo, hi = min(lo, inner), max(hi, inner)
        q += 0.5 * h * (a + b)
        lo, hi = min(lo, q), max(hi, q)
    return hi - lo


def compare(coarse, fine):
    """Signed history differences at simultaneous accepted stations only."""
    a, da, tags_a, ra = _load(coarse)
    b, db, tags_b, rb = _load(fine)
    require(
        all(
            a[k] == b[k]
            for k in ("axis", "input", "through_s", "research_runtime", "smooth")
        )
        and a["divisions"] < b["divisions"]
        and tags_a == tags_b
        and da == db
        and read(Path(coarse) / "Experiment.json")
        == read(Path(fine) / "Experiment.json"),
        "Changed comparison basis",
    )
    x, y = ({nanoseconds(r["t"]): r for r in records} for records in (ra, rb))
    common = sorted(x.keys() & y.keys())
    require(
        len(common) >= round(a["through_s"] / a["dt_s"]) + 1
        and all(abs(x[t]["drift_pct"] - y[t]["drift_pct"]) < 1e-8 for t in common),
        "Incomplete shared grid or different motion",
    )
    high = [t for t in common if min(x[t]["drift_pct"], y[t]["drift_pct"]) >= 0.30]
    result = {}
    for tag in tags_a:
        d = {"common": len(common), "high": len(high)}
        span = rate_range(x, y, f"link{tag}_mps")
        d["rate_range_mm"] = 1000 * span
        d["continuous_bound_kN"] = da["device"]["K"] * span
        for unit in ("kN", "mps", "mm"):
            key = f"link{tag}_{unit}"
            for name, group in (("", common), ("high_", high)):
                if group:
                    diff, t = max((abs(x[t][key] - y[t][key]), t) for t in group)
                    d[name + unit] = diff
                    d[name + unit + "_s"] = t / 1e9
        result[tag] = d
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Private KobeReversal directory")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--regions16", action="store_true", help="Also check the 0.625 ms original pair"
    )
    parser.add_argument(
        "--selected",
        type=int,
        nargs="+",
        help="Include these TowerSelected subdivisions",
    )
    a = parser.parse_args()
    report = {"module": digest(Path(__file__)), "cases": {}, "comparisons": {}}
    groups = {
        "TowerRegions": (2, 4, 8, 16) if a.regions16 else (2, 4, 8),
        "TowerSeries": (4, 8),
    }
    if a.selected:
        groups["TowerSelected"] = sorted(a.selected)
    for experiment, grids in groups.items():
        for axis in ("XY", "YX"):
            folders = [a.root / experiment / f"{axis}_{q}" for q in grids]
            for path in folders:
                report["cases"][f"{experiment}/{path.name}"] = {
                    "digests": {
                        n: digest(path / n)
                        for n in (
                            "History.csv",
                            "Report.json",
                            "Experiment.json",
                            "Damping.json",
                        )
                    },
                    "links": analyze(path),
                }
            for lo, hi in pairwise(folders):
                report["comparisons"][f"{experiment}/{lo.name}-{hi.name}"] = compare(
                    lo, hi
                )
    with a.out.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
