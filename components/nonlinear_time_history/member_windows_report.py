"""Peak times of every member type and the intervals to run: Excel, Word, figures and plain data.

    python -m components.nonlinear_time_history.member_windows_report "<folder of finished runs>" "<new report folder>" --records "<layout folder with linked pairs>"

The runs come from ``member_windows``. The peak times say where to look. The forces of a design still come from the nonlinear runs.
A trial over an interval is no full-record check of NBC 105:2025 §9.3, printed pp. 45–48.
[REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

from components.nonlinear_time_history import member_windows as study

KINDS = {"Base shear X": "Building", "Base shear Y": "Building", "Storey drift X": "Building", "Storey drift Y": "Building", "Beam moment": "Beam", "Beam shear": "Beam",
         "Column axial force": "Column", "Column moment": "Column", "Column shear": "Column", "Column axial force and both moments": "Column",
         "Wall shear and plate": "Shear wall and steel plate", "Wall axial force and moment": "Shear wall and steel plate", "Coupling beam shear": "Coupling beam",
         "Coupling beam moment": "Coupling beam", "Steel brace force": "Steel brace", "Damper force": "FVD", "Damper stroke": "FVD"}
EVENTS = ("Gorkha", "Landers", "Northridge", "Kobe", "Kocaeli", "Chi-Chi", "Hector Mine", "Loma Prieta")
BUILDINGS = dict(Member4000="25 storeys of 4.00 m", Level800="25 storeys of 3.80 m (U800)")
MINUTES_PER_SECOND = 13.7           # measured: seven full Kobe runs of M0 to M6 side by side, 13.4 to 13.9 min of computing for each second of the record
SHORT = {"Base shear X": "Base shear X", "Base shear Y": "Base shear Y", "Storey drift X": "Drift X", "Storey drift Y": "Drift Y", "Beam moment": "Beams", "Column axial force and both moments": "Columns",
         "Wall shear and plate": "Walls and plate", "Coupling beam shear": "Coupling beams", "Steel brace force": "Braces", "Damper force": "FVD force", "Damper stroke": "FVD stroke"}
SOURCES = (
    ("Three-component groups, scaling and full records of a nonlinear time history", "NBC 105:2025 main code §9.3, printed pp. 45-48. Both horizontal directions: §9.3.2.3(c), p. 47"),
    ("Response of a building as the sum of its modes, also after yielding", "Chopra, A. K. and Goel, R. K. (2002). A modal pushover analysis procedure for estimating seismic demands for buildings. Earthquake Engineering & Structural Dynamics 31(3), 561-582. doi:10.1002/eqe.144"),
    ("Force of a nonlinear viscous damper, F = C|v|^a", "Lin, W.-H. and Chopra, A. K. (2002). Earthquake response of elastic SDF systems with non-linear fluid viscous dampers. Earthquake Engineering & Structural Dynamics 31, 1623-1642. doi:10.1002/eqe.179"),
    ("Damper in line with the spring of its brace", "Lin, W.-H. and Chopra, A. K. (2003). Earthquake response of elastic single-degree-of-freedom systems with nonlinear viscoelastic dampers. Journal of Engineering Mechanics 129(6), 597-606. doi:10.1061/(ASCE)0733-9399(2003)129:6(597)"),
    ("Loss of stiffness of the slow modes", "Fitted in this project to its own nonlinear runs. See the sheet Method check. No published value is claimed."),
)
LOOK_S, PAST_S = 1.5, .3                            # a peak this soon after the end is included, with a moment more
# Part of the full record that an interval must show: (largest of the building, largest in every fifth of the height).
WORTH = .005                                        # a further second must cut the shortfall of the demands by this much
NEED = dict(expected=(.90, .80), stiffer=(.85, .70), softer=(.85, .70))


class Run(NamedTuple):
    """One layout with one stiffness case. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    building: str
    layout: str
    case: str
    data: object

    @property
    def events(self):
        return [k.split("|")[0] for k in self.data.files if k.endswith("|starts_s")]


def gather(folder):
    """All finished runs of a folder, named building_layout_case.npz. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    return [Run(*p.stem.rsplit("_", 2), np.load(p, allow_pickle=False)) for p in sorted(Path(folder).glob("*_M?_*.npz"))]


def groups(times, *, gap_s=1.0):
    """Peak times closer than ``gap_s`` belong together: (first, last, how many), the most common first.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    times = np.sort(np.asarray(times, float))
    parts = np.split(times, np.flatnonzero(np.diff(times) > gap_s) + 1)
    return sorted(((float(p[0]), float(p[-1]), len(p)) for p in parts if len(p)), key=lambda g: (-g[2], g[0]))


def peak_rows(runs, events=None):
    """Peak time of every action in every run, with its member and the other high moments.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    rows = []
    for run in runs:
        data, action = run.data, run.data["action"]
        for event in events or run.events:
            for order in ("XY", "YX"):
                key = f"{event}|{order}|"
                value, time, line = (data[key + k] for k in ("value", "time_s", "line"))
                others = study.moments(np.arange(len(line)) * 2 * study.KEEP_S, line)["others_s"]
                for k, name in enumerate(data["actions"]):
                    here = np.flatnonzero(action == name)
                    top = here[value[here].argmax()]
                    rows.append(dict(building=run.building, layout=run.layout, case=run.case, event=event, order=order, kind=KINDS[str(name)], action=str(name),
                                     peak_s=round(float(time[top]), 2), member=str(data["member"][top]), storey=int(data["storey"][top]),
                                     also_s=", ".join(f"{t:.1f}" for t in sorted(others[k]) if abs(t - time[top]) > .5)))
    return rows


def height_rows(runs):
    """Peak time of every action in every fifth of the height, for the bars and the member sizes over the height.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    rows = []
    for run in runs:
        data, action, storey = run.data, run.data["action"], run.data["storey"]
        part = (storey - 1) * study.BANDS // 25
        for event in run.events:
            for order in ("XY", "YX"):
                value, time = (data[f"{event}|{order}|{k}"] for k in ("value", "time_s"))
                for name in data["actions"]:
                    for b in np.unique(part[action == name]):
                        here = np.flatnonzero((action == name) & (part == b))
                        top = here[value[here].argmax()]
                        rows.append(dict(building=run.building, layout=run.layout, case=run.case, event=event, order=order, kind=KINDS[str(name)], action=str(name),
                                         storeys="-".join(str(int(x)) for x in (b * 25 // study.BANDS + 1, (b + 1) * 25 // study.BANDS)), peak_s=round(float(time[top]), 2),
                                         member=str(data["member"][top]), storey=int(storey[top])))
    return rows


def summary_rows(rows, *, case="expected"):
    """One line for each earthquake, order and action over all layouts. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    out = []
    for event, order, action in dict.fromkeys((r["event"], r["order"], r["action"]) for r in rows):
        mine = [r for r in rows if (r["event"], r["order"], r["action"], r["case"]) == (event, order, action, case)]
        main, *others = groups([r["peak_s"] for r in mine])
        rest = groups([float(t) for r in mine for t in r["also_s"].split(", ") if t] + [t for a, b, n in others for t in (a, b)])
        out.append(dict(event=event, order=order, kind=KINDS[action], action=action, from_s=main[0], to_s=main[1], layouts=f"{main[2]} of {len(mine)}",
                        also_s=", ".join(f"{(a + b) / 2:.1f}" for a, b, _ in sorted(rest) if b < main[0] - .5 or a > main[1] + .5)))
    return out


def needed(runs, event, orders):
    """Part shown by every trial interval over the part that is asked for: length x start x (run, order, action).

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    share, names = [], []
    for run in runs:
        whole, parts = NEED[run.case]
        for order in orders:
            key = f"{event}|{order}|"
            share.append(np.minimum(run.data[key + "whole"] / whole, run.data[key + "parts"] / parts))
            names += [(run.building, run.layout, run.case, order, str(a)) for a in run.data["actions"]]
    return np.concatenate(share, 2), names


def one_or_two(share, lengths, starts, *, worth=WORTH):
    """One interval, or two that do not overlap, with the best balance of what they show and how long they take.

    ``share`` is 1 where a demand is shown well enough. The root mean square of all shortfalls counts, so that one odd demand does not
    decide, and every further second must cut it by ``worth``. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    share = np.asarray(share, "f4").reshape(-1, np.shape(share)[2])
    flat = np.minimum(share, 1)
    cost, begin = np.repeat(np.asarray(lengths, float), len(starts)), np.tile(np.asarray(starts, float), len(lengths))
    shows = lambda seen: 1 - np.sqrt(((1 - seen) ** 2).mean(-1))
    alone = shows(flat) - worth * cost
    picked, best = (int(alone.argmax()),), float(alone.max())
    for i in np.argsort(cost, kind="stable"):
        after = np.flatnonzero((begin >= begin[i] + cost[i] - 1e-9) & (1 - worth * (cost + cost[i]) > best))
        if len(after):
            both = shows(np.maximum(flat[i], flat[after])) - worth * (cost[after] + cost[i])
            k = int(both.argmax())
            if both[k] > best + 1e-6:
                picked, best = (int(i), int(after[k])), float(both[k])
    seen = np.max([share[k] for k in picked], 0)
    return dict(intervals=[(float(begin[k]), float(cost[k])) for k in picked], share=float(seen.min()), met=bool(seen.min() >= 1), poorest=int(seen.argmin()))


def past_peaks(intervals, peaks_s, lengths):
    """Let an interval run on when a largest demand follows shortly after its end. A second interval is never overlapped.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    out = []
    for k, (start, length) in enumerate(intervals):
        end, limit = start + length, intervals[k + 1][0] if k + 1 < len(intervals) else np.inf
        soon = [t for t in peaks_s if end - PAST_S < t <= end + LOOK_S]
        longer = [float(n) for n in lengths if soon and start + n >= max(soon) + PAST_S - 1e-9]
        out.append((start, longer[0] if longer and start + longer[0] <= limit else length))
    return out


def choose(runs, event, orders=("XY", "YX"), *, worth=WORTH):
    """The intervals of every order of one earthquake, from all layouts and stiffness cases together.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    out = {}
    for order in orders:
        share, names = needed(runs, event, (order,))
        lengths, starts = (runs[0].data[k] for k in ("lengths_s", f"{event}|starts_s"))
        found = one_or_two(share, lengths, starts, worth=worth)
        peaks = [p["peak_s"] for p in peak_rows([r for r in runs if r.case == "expected"], (event,)) if p["order"] == order]
        intervals = past_peaks(found["intervals"], peaks, lengths)
        seen = np.max([share[int(np.argmin(np.abs(lengths - n))), int(np.argmin(np.abs(starts - a)))] for a, n in intervals], 0)
        out[event, order] = dict(intervals=intervals, share=float(seen.min()), met=bool(seen.min() >= 1), poorest=names[int(seen.argmin())])
    return out


def shown(runs, chosen):
    """Part of the full record that the intervals show, by run, earthquake, order and action. ``main`` counts the first interval alone.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    rows = []
    for run in runs:
        for (event, order), found in chosen.items():
            lengths, starts = list(run.data["lengths_s"]), list(run.data[f"{event}|starts_s"])
            key = f"{event}|{order}|"
            at = [(lengths.index(n), int(np.argmin(np.abs(np.array(starts) - a)))) for a, n in found["intervals"]]
            whole, parts = (np.stack([run.data[key + k][i, j] for i, j in at]) for k in ("whole", "parts"))
            value, action = run.data[key + "value"], run.data["action"]
            for k, name in enumerate(run.data["actions"]):
                rows.append(dict(building=run.building, layout=run.layout, case=run.case, event=event, order=order, kind=KINDS[str(name)], action=str(name),
                                 each=tuple(float(v) for v in whole[:, k]), main=float(whole[0, k]), both=float(whole[:, k].max()), by_height=float(parts[:, k].max()), value=float(value[action == name].max())))
    return rows


def governing(rows, peaks, *, case="expected", count=3):
    """The earthquakes that give the largest value of every action, over all layouts. The largest one is 1.00.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    out = []
    when = {(p["building"], p["layout"], p["case"], p["event"], p["order"], p["action"]): p for p in peaks}
    for action in dict.fromkeys(r["action"] for r in rows):
        mine, best = [r for r in rows if r["action"] == action and r["case"] == case], {}
        tops = {k: max(r["value"] for r in mine if (r["building"], r["layout"]) == k) for k in {(r["building"], r["layout"]) for r in mine}}
        for r in mine:                                                  # every layout is compared with its own largest value
            best.setdefault((r["event"], r["order"]), []).append((r["value"] / tops[r["building"], r["layout"]], r))
        ranked = sorted(best.items(), key=lambda kv: -np.mean([v for v, _ in kv[1]]))
        for place, ((event, order), group) in enumerate(ranked[:count], 1):
            main = groups([when[r["building"], r["layout"], case, event, order, action]["peak_s"] for _, r in group])[0]
            out.append(dict(kind=KINDS[action], action=action, place=place, event=event, order=order, part=float(np.mean([v for v, _ in group])), from_s=main[0], to_s=main[1]))
    return out


def run_order(rows, *, case="expected"):
    """The intervals in the order in which they add most to the largest values of all earthquakes, with what is shown after each one.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    mine = [r for r in rows if r["case"] == case]
    demands = list(dict.fromkeys((r["building"], r["layout"], r["action"]) for r in mine))
    top = {d: max(r["value"] for r in mine if (r["building"], r["layout"], r["action"]) == d) for d in demands}
    gives = {}
    for r in mine:
        d = (r["building"], r["layout"], r["action"])
        for part, share in enumerate(r["each"], 1):
            gives.setdefault((r["event"], r["order"], part), np.zeros(len(demands)))[demands.index(d)] = min(1.0, share * r["value"] / top[d])
    seen, out = np.zeros(len(demands)), []
    while gives:
        best = max(gives, key=lambda k: (np.maximum(seen, gives[k]).mean(), gives[k].mean()))
        seen = np.maximum(seen, gives.pop(best))
        out.append(dict(rank=len(out) + 1, event=best[0], order=best[1], part=best[2], average=float(seen.mean()), lowest=float(seen.min()), poorest=" ".join(demands[int(seen.argmin())][1:])))
    return out


def write_plan(path, chosen, hashes, ranks):
    """The intervals as plain data with their place in the run order, for the runs and for the design. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    rows = [dict(event=event, order=order, part=k, rank=ranks[event, order, k], component_in_X=order[0].replace("X", "A").replace("Y", "B"), start_s=round(a, 3), duration_s=round(n, 3), end_s=round(a + n, 3),
                 record_sha256=hashes[event]) for (event, order), found in chosen.items() for k, (a, n) in enumerate(found["intervals"], 1)]
    Path(path).write_text(json.dumps(dict(purpose="Short nonlinear trials around the largest member demands. No full-record check of NBC 105:2025 §9.3.", intervals=rows), indent=1, ensure_ascii=False) + "\n",
                          encoding="utf-8", newline="\n")
    return rows


RESPONSES = ("Roof X", "Roof Y", "Base shear X", "Base shear Y")


def run_response(folder):
    """Time, roof movement and base shear of a nonlinear run, also of one that ended early.

    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    short, full = Path(folder) / "BaseShear_RoofDisplacement_XY.csv", Path(folder) / "Building_Nonlinear_history.csv"
    with open(short if short.exists() else full, encoding="utf-8-sig", newline="") as text:
        head, *lines = [r for r in csv.reader(text) if r]
    names = ("time_s", "roof_UX_m", "roof_UY_m") if short.exists() else ("time_s", "Storey_25_UX_m", "Storey_25_UY_m")
    columns = [head.index(n) for n in (*names, "base_shear_X_kN", "base_shear_Y_kN")]
    return np.array([[float(r[c]) for c in columns] for r in lines if len(r) == len(head) and all(r[c] for c in columns)])


def compare(folder, modes_file, files, *, order="XY", start_s=0.0):
    """This study beside a nonlinear run of the same building: the study starts at the same first periods and at the same second.

    ``match`` is the correlation over the run, 1 is the same course. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    from components.model.common_sections import DAMPER

    run, found = run_response(folder), study.read(modes_file)
    if not len(found["legs"]):
        found.pop("leg_unit", None)
    first = json.loads((Path(folder) / "Nonlinear_Initial_Modal_Audit.json").read_text(encoding="utf-8"))["periods_s"][:3]
    stretch = float(np.mean(np.array(first) * study.tower(found).omega[:3] / (2 * np.pi)))
    model = study.tower(found, stretch=stretch)
    pair, dt = study.read_pair(files)
    pair = pair if order == "XY" else pair[::-1]
    steps = min(int(run[-1, 0] / dt), len(pair[0]) - round(start_s / dt) - 2)
    law = DAMPER if model.leg_shape.shape[1] else None
    out = dict(stretch=stretch, first_period_s=first[0], length_s=float(run[-1, 0]))
    for name, soft in (("study", study.softening(model, found)), ("elastic", None)):
        got = study.respond(model, pair, dt, [round(start_s / dt)], steps, law=law, soft=soft)
        mine = np.concatenate([got.modal[:, 0] @ model.phi[:, -1, :2], got.strength[:, 0] @ model.base.T], 1)
        real = np.stack([np.interp(got.time, run[:, 0], run[:, k]) for k in range(1, 5)], 1)
        out[name] = dict(match=[float(np.corrcoef(mine[:, k], real[:, k])[0, 1]) for k in range(4)], peak_s=[float(got.time[np.abs(mine[:, k]).argmax()]) + start_s for k in range(4)],
                         size=[float(np.abs(mine[:, k]).max() / np.abs(real[:, k]).max()) for k in range(4)],
                         shown=[float(np.abs(real[np.abs(got.time - got.time[np.abs(mine[:, k]).argmax()]) <= .5, k]).max() / np.abs(real[:, k]).max()) for k in range(4)])
    out["time"], out["study_line"], out["run_line"] = got.time + start_s, None, real
    got = study.respond(model, pair, dt, [round(start_s / dt)], steps, law=law, soft=study.softening(model, found))
    out["study_line"] = np.concatenate([got.modal[:, 0] @ model.phi[:, -1, :2], got.strength[:, 0] @ model.base.T], 1)
    out["run_peak_s"] = [float(got.time[np.abs(real[:, k]).argmax()]) + start_s for k in range(4)]
    return out


def settings_of(row):
    """The interval as options of ``damped_outrigger``. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    return f'--event "{row["event"]}" --orientation {row["order"]} --start {row["start_s"]:g} --duration {row["duration_s"]:g}'


def write_csv(path, rows):
    """Rows of equal keys as a table file. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    with open(path, "w", encoding="utf-8-sig", newline="") as out:
        table = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        table.writeheader(), table.writerows(rows)


def _span(low, high):
    return f"{(low + high) / 2:.1f}" if high - low < .25 else f"{low:.1f}-{high:.1f}"


def _use(order, p):
    """The interval of a pair that adds most is the main one. The other one completes the check of this earthquake alone."""
    ranks = {part: x["rank"] for (event, turn, part), x in order.items() if (event, turn) == (p["event"], p["order"])}
    return "Main" if p["part"] == min(ranks, key=ranks.get) else "Extra"


def _tables(runs, chosen, plan, peaks, heights, checks, other=()):
    from components.nonlinear_time_history.report_tables import Column, Table

    rows, lines = shown(runs, chosen), summary_rows(peaks)
    order = {(x["event"], x["order"], x["part"]): x for x in run_order(rows)}
    first = runs[0].building
    text, sec, part = (lambda k, h: Column(k, h, "@")), (lambda k, h: Column(k, h, "0.00")), (lambda k, h: Column(k, h, "0%"))
    where = (text("event", "Earthquake"), text("order", "Order"))
    pick = lambda e, o, key, how, all_cases=True: how([r[key] for r in rows if (r["event"], r["order"]) == (e, o) and (all_cases or r["case"] == "expected")])
    intervals = Table("Intervals", "Intervals to run, for every layout M0 to M6", (
        *where, Column("part", "Interval", "0"), text("in_X", "Component in X"), text("in_Y", "Component in Y"), sec("start_s", "Start (s)"), sec("duration_s", "Length (s)"), Column("end_s", "End (s)", "0.00", "{start_s}+{duration_s}"),
        text("use", "Use"), Column("rank", "Run as number", "0"), part("average", "Average part shown"), part("lowest", "Lowest part shown"), Column("hours", "Computing (h) for one layout", "0.0", f"{{duration_s}}*{MINUTES_PER_SECOND}/60"), text("settings", "Settings for damped_outrigger")),
        [dict(p, in_X=p["component_in_X"], in_Y="AB".replace(p["component_in_X"], ""), use=_use(order, p), rank=order[p["event"], p["order"], p["part"]]["rank"], average=pick(p["event"], p["order"], "both", np.mean, False), lowest=pick(p["event"], p["order"], "both", min),
              hours=p["duration_s"] * MINUTES_PER_SECOND / 60, settings=settings_of(p)) for p in plan],
        "The part shown is the largest demand in all intervals of a line pair over the largest one in the full record. The average is for the expected stiffness, the lowest for every layout, demand and stiffness case.")
    wide = []
    for event, turn in chosen:
        wide.append(dict(event=event, order=turn) | {x["action"]: _span(x["from_s"], x["to_s"]) for x in lines if (x["event"], x["order"]) == (event, turn)})
    times = Table("Peak times", "Second of the record at which each demand is largest", (*where, *(text(a, a + " (s)") for a in KINDS if any(a in w for w in wide))), wide,
                  "The most common time of all layouts with the expected stiffness. A range is given when the layouts differ. Other high moments are on the next sheet.")
    long = Table("Other high moments", "Largest demand and other moments within 10% of it", (
        *where, text("kind", "Member type"), text("action", "Demand"), sec("from_s", "Peak from (s)"), sec("to_s", "Peak to (s)"), text("layouts", "Layouts with this time"), text("also_s", "Other high moments (s)")), lines,
        "A small change of the stiffness can make one of the other moments the largest one.")
    main = [p for p in peaks if p["case"] == "expected" and p["building"] == first]
    reach = {}
    for p in peaks:
        reach.setdefault((p["layout"], p["event"], p["order"], p["action"]), []).append(p["peak_s"])
    layout = Table("By layout", f"Peak times of every layout, {BUILDINGS.get(first, first)}", (
        text("layout", "Layout"), *where, text("kind", "Member type"), text("action", "Demand"), sec("peak_s", "Peak (s)"), text("member", "Member"), Column("storey", "Storey", "0"), text("also_s", "Other high moments (s)"),
        sec("low", "Earliest peak of all cases (s)"), sec("high", "Latest peak of all cases (s)")),
        [dict(p, low=min(reach[p["layout"], p["event"], p["order"], p["action"]]), high=max(reach[p["layout"], p["event"], p["order"], p["action"]])) for p in main],
        "All cases are the two storey heights and the stiffer and softer building.")
    height = Table("By height", f"Peak times in every fifth of the height, {BUILDINGS.get(first, first)}", (
        text("layout", "Layout"), *where, text("kind", "Member type"), text("action", "Demand"), text("storeys", "Storeys"), sec("peak_s", "Peak (s)"), text("member", "Member"), Column("storey", "Storey", "0")),
        [h for h in heights if h["case"] == "expected" and h["building"] == first], "For the bars and sizes over the height. All other cases are in Peak_Times_by_Height.csv.")
    top = Table("Largest earthquakes", "Earthquakes that give the largest demand of each member type", (
        text("kind", "Member type"), text("action", "Demand"), Column("place", "Place", "0"), *where, part("part", "Part of the largest"), sec("from_s", "Peak from (s)"), sec("to_s", "Peak to (s)")), governing(rows, peaks),
        "Average of all layouts. Each layout is compared with its own largest value of the 16 records. The study stays partly elastic, so the ranking is a guide.")
    turn = Table("Run order", "Which interval adds most", (Column("rank", "Number", "0"), *where, Column("part", "Interval", "0"), part("average", "Average shown so far"), part("lowest", "Lowest shown so far"), text("poorest", "Least shown so far")), list(order.values()),
                 "Part of the largest demand of all 16 full records that is shown once the intervals down to this line are finished.")
    seen = Table("Coverage", "Part of the full record that the intervals show", (text("building", "Building"), text("layout", "Layout"), text("case", "Stiffness"), *where, text("kind", "Member type"), text("action", "Demand"), part("both", "Largest member"), part("by_height", "Poorest fifth of the height")),
                 rows, "Above 100% the short run gives more than the full record at that moment, because it starts from rest. Where it is below 100%, divide a trial value by it for a first estimate of the full record.")
    tables = [intervals, times, long, turn, top, layout, height, seen]
    if other:
        away = shown(other, chosen)
        tables.append(Table("Other building", "The same intervals on a building that had no part in the choice", (
            text("building", "Building"), *where, part("average", "Average part shown"), part("lowest", "Lowest part shown"), text("poorest", "Least shown")), [
            dict(building=b, event=e, order=o, average=float(np.mean([x["both"] for x in one])), lowest=least["both"], poorest=f"{least['layout']} {least['action']}")
            for b in dict.fromkeys(x["building"] for x in away) for e, o in chosen
            for one in [[x for x in away if (x["building"], x["event"], x["order"]) == (b, e, o)]] for least in [min(one, key=lambda x: x["both"])]],
            "Expected stiffness. It shows that the intervals hold when the sizes change a little."))
    if checks:
        tables.append(Table("Method check", "This study beside finished nonlinear runs", (
            text("layout", "Layout"), text("event", "Earthquake"), sec("start_s", "Start (s)"), sec("length_s", "Length (s)"), *(sec(f"match_{k}", f"{n}, match") for k, n in enumerate(RESPONSES)), *(sec(f"plain_{k}", f"{n}, match without stiffness loss") for k, n in enumerate(RESPONSES)),
            *(sec(f"study_{k}", f"{n}, peak here (s)") for k, n in enumerate(RESPONSES)), *(sec(f"run_{k}", f"{n}, peak in the run (s)") for k, n in enumerate(RESPONSES)), *(part(f"shown_{k}", f"{n}, part at this time") for k, n in enumerate(RESPONSES))), checks,
            "Match is the correlation of the two histories, 1 is the same course. The last columns give the largest value of the nonlinear run within 0.5 s of the time found here, over its largest value."))
    tables.append(Table("Sources", "Sources and settings", (text("what", "Item"), text("source", "Source")), [dict(what=a, source=b) for a, b in SOURCES] + _settings(runs)))
    return tables, rows


def _settings(runs):
    stiff, bend = study.CASES["expected"]
    return [dict(what="Inherent damping", source=f"{study.DAMPING:.1%} in every mode"),
            dict(what="Expected stiffness", source=f"First periods {stiff:g} times the linear ones with P-Delta, slow modes bend at {bend:.2%} storey drift"),
            dict(what="Stiffer and softer case", source="; ".join(f"{k}: {a:g} times, {b:.2%}" for k, (a, b) in study.CASES.items() if k != "expected")),
            dict(what="Stiffness after the bend", source=f"{study.AFTER:g} of the first one, unloading power {study.UNLOAD:g}, for the first {study.SOFT_MODES} modes"),
            *(dict(what=f"Model {r.building} {r.layout}", source="SHA-256 " + str(r.data["model_sha256"])) for r in runs if r.case == "expected")]


def _figures(target, runs, chosen, plan, peaks, checks):
    from matplotlib.figure import Figure

    ink, blue, grey, light = "#1a1a1a", "#2a78d6", "#666666", "#dcdcdc"
    out, building = [], runs[0].building
    kinds = [a for a in SHORT if any(p["action"] == a for p in peaks)]
    for turn in ("XY", "YX"):
        events = [e for e, o in chosen if o == turn]
        figure = Figure(figsize=(11, 3.1 * ((len(events) + 1) // 2)), layout="constrained")
        axes = np.atleast_1d(figure.subplots((len(events) + 1) // 2, 2 if len(events) > 1 else 1)).ravel()
        for ax, event in zip(axes, events):
            mine = [p for p in peaks if (p["event"], p["order"], p["case"], p["building"]) == (event, turn, "expected", building) and p["action"] in SHORT]
            for p in plan:
                if (p["event"], p["order"]) == (event, turn):
                    ax.axvspan(p["start_s"], p["end_s"], color=blue, alpha=.16, lw=0, label="Interval to run")
            also = [(float(t), kinds.index(p["action"])) for p in mine for t in p["also_s"].split(", ") if t]
            if also:
                ax.plot(*zip(*also), "o", ms=4, mfc="white", mec=grey, mew=.8, ls="", label="Within 10% of the largest")
            ax.plot([p["peak_s"] for p in mine], [kinds.index(p["action"]) for p in mine], "o", ms=6, color=blue, mec="white", mew=.8, label="Largest, one dot per layout")
            ax.set_yticks(range(len(kinds)), [SHORT[a] for a in kinds], fontsize=8)
            ax.set(ylim=(len(kinds) - .5, -.5), xlabel="Second of the record")
            ax.set_title(f"{event} {turn}", fontsize=10, color=ink, loc="left")
            ax.grid(axis="x", color=light, lw=.6)
            ax.set_axisbelow(True)
            ax.spines[["top", "right"]].set_visible(False)
            ax.tick_params(labelsize=8)
        for ax in axes[len(events):]:
            ax.remove()
        handles = {label: h for ax in axes[:len(events)] for h, label in zip(*ax.get_legend_handles_labels())}
        figure.legend(handles.values(), handles.keys(), loc="outside lower center", ncols=3, frameon=False, fontsize=9)
        out.append((f"Peaks_{turn}", f"Times of the largest demands, component {'A in X and B in Y' if turn == 'XY' else 'B in X and A in Y'}", figure))
    full = [c for c in checks if c.get("time") is not None and c["length_s"] > 30]
    if full:
        c = next((x for x in full if x["layout"] == "M6"), full[0])
        figure = Figure(figsize=(11, 5), layout="constrained")
        for ax, k, unit in zip(figure.subplots(2, 1, sharex=True), (0, 2), ("m", "MN")):
            scale = 1 if k == 0 else 1000
            ax.plot(c["time"], c["run_line"][:, k] / scale, color=ink, lw=1.2, label="Nonlinear run")
            ax.plot(c["time"], c["study_line"][:, k] / scale, color=blue, lw=1.2, label="This study")
            ax.set_ylabel(f"{RESPONSES[k]} ({unit})")
            ax.grid(color=light, lw=.6)
            ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlabel("Second of the record")
        figure.legend(*ax.get_legend_handles_labels(), loc="outside upper right", ncols=2, frameon=False, fontsize=9)
        out.append(("Method_Check", f"{c['layout']} {c['event']} XY: roof displacement and base shear in X of the full nonlinear run and of this study", figure))
    made = []
    for n, (name, title, figure) in enumerate(out, 1):
        figure.savefig(target / f"{n:02d}_{name}.png", dpi=150)
        made.append((name, title, target / f"{n:02d}_{name}.png"))
    return made


def _word(path, tables, rows, plan, checks, figures):
    from components.nonlinear_time_history.run_report import _Word

    by = {t.name: t for t in tables}
    word, lines = _Word(dict(tables={}), figures), by["Intervals"].rows
    order = by["Run order"].rows
    total, enough = sum(p["duration_s"] for p in plan), next((x for x in order if x["lowest"] >= .9), order[-1])
    word.doc.add_paragraph("Peak times and intervals for the short nonlinear runs", "Title")
    word.text("Eight earthquakes, both orders of the two components, layouts M0 to M6.")
    word.heading("Results")
    word.bullets((f"Each layout needs {len(plan)} short runs with {total:.0f} s of shaking in all. At the measured {MINUTES_PER_SECOND:g} min for each second this is about {total * MINUTES_PER_SECOND / 60:.0f} h of computing for one layout.",
                  f"The first {enough['rank']} intervals of the run order show {enough['average']:.0%} of the largest demands of all full records on average, and at least {enough['lowest']:.0%} of each one. They need {sum(p['duration_s'] for p in lines if p['rank'] <= enough['rank']):.0f} s for one layout: "
                  + ", ".join(f"{x['event']} {x['order']}" for x in order[:enough["rank"]]) + ".",
                  f"All intervals together show {order[-1]['average']:.0%} on average and at least {order[-1]['lowest']:.0%}."))
    word.table("Intervals to run for every layout", ("Earthquake", "Order", "Start (s)", "End (s)", "Length (s)", "Run as number", "Average shown", "Lowest shown"),
               [(x["event"], x["order"], f"{x['start_s']:.2f}", f"{x['end_s']:.2f}", f"{x['duration_s']:.1f}", str(x["rank"]), f"{x['average']:.0%}", f"{x['lowest']:.0%}") for x in lines], (1.7, .8, 1, 1, 1, 1, 1.1, 1.1), (0, 1))
    word.text("XY has component A in X and component B in Y. YX is the reverse. The part shown is the largest demand in the intervals over the largest one in the full record. The lowest value covers every layout, member type and stiffness case.")
    used = [a for a in SHORT if any(a in r for r in by["Peak times"].rows)]
    word.table("Second of the record with the largest demand", ("Earthquake", *(SHORT[a] for a in used)), [(f"{r['event']} {r['order']}", *(r.get(a, "") for a in used)) for r in by["Peak times"].rows], (1.6, *([1] * len(used))), (0,))
    word.text("The time is the most common one of all layouts. A range is given where the layouts differ. Other moments with nearly the same demand are in the workbook. "
              "Some of these seconds lie outside the interval to run. Another part of the record then shows nearly the same demand with less computing.")
    word.figure("Peaks_XY", "Peaks_YX", note="Shaded: interval to run.")
    word.heading("How to use the results")
    word.bullets(("Run the intervals in the given order. Each line of the workbook has the exact settings for the run.",
                  "Give each short run the bars, devices and earthquake pair of its own layout. The start and the length are the same for M0 to M6.",
                  "For the design take the largest value of all finished intervals. The sheet Coverage gives the part of the full record that each interval shows, so a value can be raised to the full record.",
                  "Repeat this study when the sizes change the periods by more than the stiffer and softer case: " + " and ".join(f"{a:g}" for k, (a, _) in study.CASES.items() if k != "expected") + " times the linear periods."))
    word.heading("How the times were found")
    word.text("The linear model of each layout gives the force of every member in 48 modes, with P-Delta. Each earthquake pair then acts on all modes together, from the first to the last second. The dampers follow their own force law. "
              "The slow modes lose stiffness as the storeys drift, in the way the nonlinear runs of this project showed.")
    if checks:
        long = [c for c in checks if c["length_s"] > 30]
        mean = lambda rows, key: np.mean([[r[f"{key}_{k}"] for k in range(4)] for r in rows])
        word.text(f"{len(checks)} finished nonlinear runs of earlier buildings were compared with this method. {len(long)} of them are full Kobe records. The average match is {mean(checks, 'match'):.2f} over all runs and {mean(long, 'match'):.2f} over the full records. "
                  f"Without the loss of stiffness it would be {mean(long, 'plain'):.2f}. Within 0.5 s of the times found here the nonlinear runs reach {mean(checks, 'shown'):.0%} of their own largest value on average, and at least {min(c[f'shown_{k}'] for c in checks for k in range(4)):.0%}.")
        word.figure("Method_Check")
    for name in dict.fromkeys(x["building"] for x in by["Other building"].rows) if "Other building" in by else ():
        rows_there = [x for x in by["Other building"].rows if x["building"] == name]
        word.text(f"{name} had no part in the choice of the intervals. There they show {np.mean([x['average'] for x in rows_there]):.0%} of the full records on average and at least {min(x['lowest'] for x in rows_there):.0%}.")
    word.heading("Limits")
    word.bullets(("The study says when to look. The forces for the design must come from the nonlinear runs.",
                  "A short run starts from rest and leaves out the rest of the shaking. It is a sizing trial and no full-record check of NBC 105:2025 main code §9.3, printed pp. 45-48.",
                  "Members do not break in this study, and beams, columns, walls and braces lose stiffness together, not one by one.",
                  "Buildings studied: " + " and ".join(BUILDINGS.get(b, b) for b in dict.fromkeys(r["building"] for r in rows)) + "."))
    word.heading("Sources")
    word.bullets(f"{a}: {b}" for a, b in SOURCES)
    word.doc.save(path)


def check_rows(checks):
    """Results of ``compare`` as table rows. [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    out = []
    for c in checks:
        row = {k: c.get(k) for k in ("layout", "event", "start_s", "length_s", "time", "run_line", "study_line")}
        for k in range(4):
            row |= {f"match_{k}": c["study"]["match"][k], f"plain_{k}": c["elastic"]["match"][k], f"study_{k}": c["study"]["peak_s"][k], f"run_{k}": c["run_peak_s"][k], f"shown_{k}": c["study"]["shown"][k]}
        out.append(row)
    return out


def write(folder, target, hashes, *, events=EVENTS, checks=(), other=None):
    """Choose the intervals from the finished runs and write every file of the report into a new folder.

    ``other`` is a folder with runs of a building that takes no part in the choice. The report says how well the intervals suit it.
    [REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]
    """
    from components.nonlinear_time_history.record_demands import _workbook

    runs = sorted(gather(folder), key=lambda r: (list(BUILDINGS).index(r.building) if r.building in BUILDINGS else 9, r.building, r.layout, r.case))
    if not runs:
        raise ValueError("No finished run was found in this folder.")
    target = Path(target)
    target.mkdir(parents=True, exist_ok=False)
    chosen = {}
    for event in events:
        chosen |= choose(runs, event)
    plan, peaks, heights, checks = write_plan(target / "Intervals.json", chosen, hashes, {(x["event"], x["order"], x["part"]): x["rank"] for x in run_order(shown(runs, chosen))}), peak_rows(runs), height_rows(runs), check_rows(checks)
    tables, rows = _tables(runs, chosen, plan, peaks, heights, checks, gather(other) if other else ())
    write_csv(target / "Intervals.csv", [{k: v for k, v in r.items() if k != "record_sha256"} for r in tables[0].rows])
    write_csv(target / "Peak_Times.csv", peaks)
    write_csv(target / "Peak_Times_by_Height.csv", heights)
    _workbook(target / "Peak_Times_and_Intervals.xlsx", tables)
    _word(target / "Peak_Times_and_Intervals.docx", tables, rows, plan, checks, _figures(target, runs, chosen, plan, peaks, checks))
    return target


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/member_windows_report.py.md]"""
    from components.nonlinear_time_history.window_study import _records

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", type=Path, help="Folder with the finished runs of member_windows")
    parser.add_argument("target", type=Path, help="New folder for the report")
    parser.add_argument("--records", type=Path, required=True, help="Layout folder with the linked ground motion pairs")
    parser.add_argument("--other", type=Path, help="Folder with runs of a building that takes no part in the choice, as a check")
    args = parser.parse_args(argv)
    pairs = _records(args.records)
    hashes = {e: {c: hashlib.sha256(Path(p).read_bytes()).hexdigest() for c, p in zip("AB", files)} for e, files in pairs.items()}
    print("[OUTPUT]", write(args.runs, args.target, hashes, events=tuple(e for e in EVENTS if e in pairs), other=args.other), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
