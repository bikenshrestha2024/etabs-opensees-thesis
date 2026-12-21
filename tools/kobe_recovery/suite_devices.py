"""Velocity-driven check of every nominal common inverted V history.

[REF suite_devices.py.md] Execute as one process with single-thread BLAS.
"""

import argparse
import csv
import json
import math
import re
import time
from pathlib import Path

import numpy as np
from numba import njit

from . import inverted_design as design
from . import layout_screen as s
from .layout_screen import require
from .nodal_review import STYLE, link, table


@njit(inline="always")
def _slope(force, v, cd, k):
    # Invert the dashpot law for the checked exponent 0.4.
    ratio = force / cd
    return k * (v - ratio * abs(ratio) * math.sqrt(abs(ratio)))


@njit(inline="always")
def _velocity(v0, dv, area, t):
    return v0 + t * dv + 6 * t * (1 - t) * area


@njit
def replay(v, u, dt, cd, k, sub, hermite):
    """Integrate one unloaded Maxwell state. No input force or modal kernel is used."""
    if not (
        len(v) == len(u) and len(v) > 1 and sub >= 1 and dt > 0 and k > 0 and cd > 0
    ):
        raise ValueError("Invalid replay grid or properties")
    force = 0.0
    out = np.zeros(len(v))
    h = dt / sub
    for i in range(1, len(v)):
        start = v[i - 1]
        dv = v[i] - start
        area = (u[i] - u[i - 1]) / dt - start - dv / 2 if hermite else 0.0
        for j in range(sub):
            x = j / sub
            a = _velocity(start, dv, area, x)
            b = _velocity(start, dv, area, (j + 0.5) / sub)
            c = _velocity(start, dv, area, (j + 1.0) / sub)
            k1 = h * _slope(force, a, cd, k)
            k2 = h * _slope(force + k1 / 2, b, cd, k)
            k3 = h * _slope(force + k2 / 2, b, cd, k)
            k4 = h * _slope(force + k3, c, cd, k)
            force += (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if not math.isfinite(force):
            raise ValueError("Nonfinite replay")
        out[i] = force
    return out


def diagnostic(u, v, force, dt, cd, peak):
    sub = round(dt / 0.00125)
    require(
        sub > 0
        and math.isclose(sub * 0.00125, dt)
        and u[0] == v[0] == force[0] == 0.0
        and np.isfinite(v).all()
        and np.isfinite(u).all()
        and np.isfinite(force).all()
        and peak >= max(abs(force.max()), abs(force.min())) - 1e-8
        and peak > 0,
        "Unexpected force, movement or clock",
    )
    linear = replay(v, u, dt, cd, s.K, 2 * sub, False)
    coarse = replay(v, u, dt, cd, s.K, sub, True)
    fine = replay(v, u, dt, cd, s.K, 2 * sub, True)
    error = abs(fine - force)
    index = int(error.argmax())
    reverse = np.flatnonzero(v[:-1] * v[1:] < 0) + 1
    trapezoids = dt * (v[:-1] + v[1:]) / 2
    return {
        "error_kN": float(error[index]),
        "error_s": index * dt,
        "error_pct": float(100 * error[index] / peak),
        "coupled_kN": float(force[index]),
        "replay_kN": float(fine[index]),
        "velocity_m_s": float(v[index]),
        "replay_refinement_kN": float(abs(coarse - fine).max()),
        "linear_error_kN": float(abs(linear - force).max()),
        "interpolation_kN": float(abs(fine - linear).max()),
        "integrated_velocity_gap_mm": float(
            1000 * abs(np.cumsum(trapezoids) - u[1:]).max()
        ),
        "sample_peak_gap_kN": max(0.0, float(peak - abs(force).max())),
        "reversal_intervals": len(reverse),
        "reversal_error_kN": float(error[reverse].max()) if len(reverse) else None,
    }


def saved(layout, home):
    root = design.study(home, layout)
    source = root / layout / "Devices.csv"
    stamp = s.read(root / layout / "Demands.json")
    require(
        stamp["artifacts"]["Devices.csv"] == s.sha(source)
        and stamp["schedule"] == s.sha(root / "Selected" / f"{layout}.json"),
        "Changed device reference",
    )
    rows = {}
    with source.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if float(row["factor"]) != 1:
                continue
            key = (row["event"], row["axis"], int(row["tag"]))
            require(
                key not in rows and float(row["cd"]) == design.COMMON,
                "Wrong nominal reference",
            )
            rows[key] = np.array(
                [
                    float(row[k])
                    for k in ("force_kN", "stroke_mm", "speed_mps", "work_kJ")
                ]
            )
    return rows, stamp


def check_motion(motion, modes, tags, reference):
    dt = motion.dt_s
    count = round(motion.duration_s / dt) + 1
    ag = np.column_stack((motion.x_m_s2[:count], motion.y_m_s2[:count]))
    require(
        ag.shape == (count, 2) and np.isfinite(ag).all(), "Incomplete paired record"
    )
    _, res = s.solve(modes, ag, dt, np.full(len(tags), float(design.COMMON)), 0.00125)
    hist = res[0]
    u = modes["axial"] @ hist[:, :96].T
    v = modes["axial"] @ hist[:, 96:192].T
    f = np.ascontiguousarray(hist[:, 192:].T)
    peaks = np.column_stack((res[5], res[6] * 1000, res[7], res[8]))
    rows = []
    for j, tag in enumerate(tags):
        key = motion.event, motion.orientation, tag
        require(
            np.allclose(reference.pop(key), peaks[j], rtol=1e-8, atol=1e-8),
            "Mismatch with scheduled device",
        )
        rows.append(
            dict(
                event=motion.event,
                axis=motion.orientation,
                tag=tag,
                cd=design.COMMON,
                duration_s=motion.duration_s,
                dt_ms=1000 * dt,
                peak_kN=float(peaks[j, 0]),
                stroke_mm=float(peaks[j, 1]),
                speed_mps=float(peaks[j, 2]),
                work_kJ=float(peaks[j, 3]),
                **diagnostic(u[j], v[j], f[j], dt, design.COMMON, peaks[j, 0]),
            )
        )
    return rows


def audit(home):
    start = time.perf_counter()
    root = home / "Layouts_Study/Diagonal/Apex"
    motions = s.load_suite(s.DEFAULT_RECORDS)
    require(len(motions) == 16, "Missing assignment")
    results = []
    sources = {}
    for layout in ("M2", "M4", "M6"):
        selection = design.schedule(layout, home)
        tags = [r["tag"] for r in selection["links"]]
        require(
            len(set(tags)) == s.LINKS[layout]
            and all(
                r["parameters"] == {"Cd": design.COMMON, "K": s.K, "alpha": 0.4}
                for r in selection["links"]
            ),
            "Different device law",
        )
        modes, _ = s.basis(root, layout)
        modes["axial"] = modes["Inverted"]
        require(
            modes["axial"].shape == (len(tags), 96)
            and np.isfinite(modes["axial"]).all(),
            "Invalid axial projection",
        )
        reference, stamp = saved(layout, home)
        cases = s.read(
            root / selection["folder"].removeprefix("Apex/") / "Report.json"
        )["inputs"]
        require(
            len(cases) == 16
            and all(s.identity(root, layout, m) in cases for m in motions.values()),
            "Changed source records",
        )
        sources[layout] = {"receipt": stamp, "motions": cases}
        for motion in motions.values():
            rows = check_motion(motion, modes, tags, reference)
            results.extend({"layout": layout} | row for row in rows)
            print(
                layout,
                motion.event,
                motion.orientation,
                round(time.perf_counter() - start, 1),
                flush=True,
            )
        require(not reference, "Unused reference")
    require(len(results) == 1280, "Incomplete device screen")
    return results, {
        "driver_sha256": s.sha(Path(__file__)),
        "sources": sources,
        "elapsed_s": time.perf_counter() - start,
    }


def render(name, rows):
    summary = []
    for model, event, axis in dict.fromkeys(
        (r["layout"], r["event"], r["axis"]) for r in rows
    ):
        group = [
            r
            for r in rows
            if (r["layout"], r["event"], r["axis"]) == (model, event, axis)
        ]
        worst = max(group, key=lambda x: x["error_kN"])
        summary.append(
            (
                model,
                event,
                axis,
                len(group),
                f"{worst['duration_s']:g}",
                f"{worst['dt_ms']:g}",
                worst["tag"],
                f"{worst['error_s']:g}",
                f"{worst['error_kN']:.5g}",
                *(
                    f"{max((r[k] for r in group if r[k] is not None), default=0):.5g}"
                    for k in (
                        "error_pct",
                        "linear_error_kN",
                        "replay_refinement_kN",
                        "sample_peak_gap_kN",
                        "reversal_error_kN",
                    )
                ),
            )
        )
    peak = max(rows, key=lambda x: x["error_kN"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>All records · Maxwell force replay</title><style>{STYLE}</style>
<header><small>INVERTED V · M2, M4 AND M6 · C = {design.COMMON:,}</small>
<h1>Independent damper force replay</h1>
<nav>{link(name + ".csv", "All 1,280 device histories (summaries)")}{link(name + ".json", "Inputs and hashes")}</nav></header>
<main><section><h2>Largest force differences across eight paired records</h2>
<aside>These 48 reduced analyses use 96 elastic modes and nonlinear dampers. The check uses the link movement from the same model. It cannot validate the building, hardware limits or connection capacity.</aside>
<p>The largest difference was {peak["error_kN"]:.5g} kN at {peak["error_s"]:g} s in {peak["layout"]}, {peak["event"]} {peak["axis"]}, device {peak["tag"]}. The signed coupled force was {peak["coupled_kN"]:+.6g} kN and the replay gave {peak["replay_kN"]:+.6g} kN.</p>
<p>Each row spans every damper in one model and assignment. The tag and time identify the largest absolute difference between simultaneous signed forces at recorded times. The other columns report separate maxima. The percentage uses each device's absolute internal peak as denominator.</p>
{table("Model|Event|Axis|Legs|End s|Grid ms|Tag|At s|Difference kN|Relative %|Linear kN|Refinement kN|Missed peak kN|Reversal kN", summary)}
</section><section><h2>How the histories were checked</h2>
<p>Each coupled solution uses a 1.25 ms step. A second calculation takes the link displacement and velocity at every record sample, fits a cubic displacement history and solves for signed force from zero with a 0.625 ms step. Linear uses the same fine step with linear interpolation of velocity alone. Refinement compares 1.25 and 0.625 ms replays of the cubic fit.</p>
<p>Missed peak measures how much the largest absolute coupled force between record samples exceeds the sampled maximum. Reversal gives the largest difference at the end of a sampled velocity sign change. The interpolation cannot recover every unobserved reversal. Loma Prieta ends at the last shared sample. The extra component sample remains in the source file.</p>
<p>{link("https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html", "OpenSeesPy damper formulation")}</p></section></main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="Device_check")
    name = parser.parse_args().name
    require(
        re.fullmatch(r"Device_check(?:_[A-Za-z0-9_-]+)?", name),
        "Choose a fresh Device_check_name",
    )
    home = Path.cwd()
    out = home / "Joint_Review/Consistency/NodePhases" / name
    require(
        not any(out.with_suffix(ext).exists() for ext in (".csv", ".json", ".html")),
        "Existing results",
    )
    rows, info = audit(home)
    path = out.with_suffix(".csv")
    with path.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    info["csv_sha256"] = s.sha(path)
    with out.with_suffix(".json").open("x", encoding="utf8") as f:
        json.dump(info, f, indent=2, allow_nan=False)
    with out.with_suffix(".html").open("x", encoding="utf8") as f:
        f.write(render(name, rows))


if __name__ == "__main__":
    main()
