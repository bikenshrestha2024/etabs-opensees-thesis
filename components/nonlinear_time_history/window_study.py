"""Find the shortest piece of every earthquake pair that still shows the largest demand of the building.

    python -m components.nonlinear_time_history.window_study "<folder with M0 to M6>" [--modes "<folder with modal results>"]

Both components act together on the modes of the building. Every quiet start (a step of 0.25 s) and every end (a step of 0.5 s) is
tried from rest and compared with the full record: storey shear, storey drift, both drifts together and the force of a corner column
from both overturning moments. The seconds are then spent where they add most to the largest demand of all pairs and to each pair.

The building is linear here, with longer periods as a second case for cracking. It places the window. It gives no member force and is
no check of NBC 105:2025 §9.3, printed pp. 45–48.
[REF docs/source/components/nonlinear_time_history/window_study.py.md]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from typing import NamedTuple

import numpy as np

from components.nbc105.constants import GRAVITY_M_S2, NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as TABLE_5_1
from components.nonlinear_time_history import peak_window

QUANTITIES = ("Storey shear X", "Storey shear Y", "Storey drift X", "Storey drift Y", "Drift, both directions", "Corner column force")
START_STEP, END_STEP, LONGEST_S = .25, .5, 16.0
QUIET = .10                 # both ground accelerations at the start, each divided by its own peak, together
STRETCHES = (1.0, 1.15)     # periods of the saved modes and 15% longer ones
DAMPING = .025
SHORTEST = 6                # steps of 0.5 s
RESULTS = "04_MODAL/RUNS/ULS/*/02_RESULTS/NBC105_Modal_V111.csv"


class Building(NamedTuple):
    """Modes of one layout for one direction each. [REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    omega: dict             # rad/s by direction
    shapes: dict            # direction: storey shear, drift and overturning moment of a unit modal displacement (mode x storey)
    span: tuple             # plan size X, Y in m
    mass_share: dict        # part of the floor mass that the modes move


def building(modes, participation, weights, *, shortest_s=.08):
    """Storey response of every mode from the saved mode table, its mass shares (%) and the floor weights.

    [REF NBC105-2025 §5.2, printed p. 30]
    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    floors = modes[modes["node_role"] == "master"].sort_values(["mode", "z_m"])
    count, storeys = floors["mode"].nunique(), len(weights)
    grid = lambda name: floors[name].to_numpy(float).reshape(count, storeys)
    mass = sum(TABLE_5_1[kind] * weights[f"{kind}_load_kN"] for kind in ("dead", "other_live", "storage_live")).to_numpy(float) / GRAVITY_M_S2
    height, period = np.diff(np.r_[0, weights["height_m"]]), grid("period_s")[:, 0]
    omega, shapes, share = {}, {}, {}
    for axis, column in (("X", "ux_raw"), ("Y", "uy_raw")):
        part = participation[f"U{axis}_participation_percent"].to_numpy(float)[:count] / 100
        on = (period > shortest_s) & (part > .004)
        shape, w = grid(column)[on], 2 * np.pi / period[on]
        shape = shape * (part[on] * mass.sum() / (shape * mass).sum(1))[:, None]        # displacement for a modal displacement of 1
        shear = (shape * mass * w[:, None] ** 2)[:, ::-1].cumsum(1)[:, ::-1]
        omega[axis], share[axis] = w, float(part[on].sum())
        shapes[axis] = dict(shear=shear, drift=np.diff(np.c_[np.zeros(len(w)), shape], axis=1) / height,
                            moment=(shear * height)[:, ::-1].cumsum(1)[:, ::-1])
    size = lambda name: float(modes[name].max() - modes[name].min())
    return Building(omega, shapes, (size("x_m"), size("y_m")), share)


def exact_step(omega, dt, damping=DAMPING):
    """Exact step of one-mass oscillators under a ground acceleration that is straight between samples (mode x 2 x 4).

    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    from scipy.linalg import expm

    out = np.zeros((len(omega), 2, 4))
    for k, w in enumerate(omega):
        system = np.zeros((4, 4))
        system[0, 1], system[2, 3] = 1, 1 / dt
        system[1] = -w * w, -2 * damping * w, -1, 0
        out[k] = expm(system * dt)[:2]
    return out


def demands(model, pair, dt, starts, steps, every, *, stretch=1.0, damping=DAMPING, skip=2):
    """Largest demand so far (time x start x quantity x storey) after every ``every`` samples, from rest at each start sample.

    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    starts, ground, state, step = np.asarray(starts, int), {}, {}, {}
    for axis, values in zip("XY", pair):
        ground[axis] = np.r_[np.asarray(values, float), np.zeros(steps + 2)]
        step[axis] = exact_step(model.omega[axis] / stretch, dt, damping)
        state[axis] = np.zeros((2, len(starts), len(model.omega[axis])))
    largest, out = np.zeros((len(starts), len(QUANTITIES), model.shapes["X"]["shear"].shape[1])), []
    for k in range(steps):
        now = {}
        for axis in "XY":
            a, (u, v) = step[axis], state[axis]
            first = ground[axis][starts + k][:, None]
            change = ground[axis][starts + k + 1][:, None] - first
            state[axis] = np.stack([a[:, i, 0] * u + a[:, i, 1] * v + a[:, i, 2] * first + a[:, i, 3] * change for i in (0, 1)])
            if k % skip == 0:
                now[axis] = {name: state[axis][0] @ shape for name, shape in model.shapes[axis].items()}
        if k % skip == 0:
            x, y = now["X"], now["Y"]
            corner = np.abs(x["moment"]) / model.span[0] + np.abs(y["moment"]) / model.span[1]
            np.maximum(largest, np.stack([np.abs(x["shear"]), np.abs(y["shear"]), np.abs(x["drift"]), np.abs(y["drift"]),
                                          np.hypot(x["drift"], y["drift"]), corner], 1), out=largest)
        if (k + 1) % every == 0:
            out.append(largest.copy())
    return np.array(out)


def match(share):
    """1 when a piece shows the same demand as the full record. A piece that shows more loses as much as one that shows less.

    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    return np.clip(np.where(share > 1, 2 - share, share), 0, 1)


def quiet_starts(pair, dt, *, latest_s=None, most=200):
    """Samples near every 0.25 s where both ground accelerations are close to zero.

    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    loud = sum(np.abs(v) / np.abs(v).max() for v in pair)
    energy = np.cumsum(sum(np.square(v) for v in pair))
    begin, end = np.searchsorted(energy, [.01 * energy[-1], .97 * energy[-1]]) * dt
    end = min(end, len(loud) * dt - 3, np.inf if latest_s is None else latest_s)
    near, found = max(1, round(START_STEP / 2 / dt)), []
    for at in np.arange(max(0, begin - 4), end + 1e-9, START_STEP)[:most]:
        low = max(0, round(at / dt) - near)
        sample = low + int(loud[low:round(at / dt) + near + 1].argmin())
        if loud[sample] < QUIET and sample not in found:
            found.append(sample)
    return np.array(found or [0])


def try_pair(job):
    """All windows and the named ones of one pair on one building. [REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    event, records, model, stretch, turned, named = job
    from components.inputs.records import _read_peer_text_record

    read = [_read_peer_text_record(path)[:3] for path in records]
    dt, count = read[0][1], min(len(r[0]) for r in read)
    pair = [np.asarray(r[0][:count], float) * (GRAVITY_M_S2 if str(r[2]) == "g" else 1.0) for r in read]
    starts, every = quiet_starts(pair, dt), round(END_STEP / dt)
    acting = pair[::-1] if turned else pair
    run = lambda s, n, step: demands(model, acting, dt, s, n, step, stretch=stretch)
    full = run([0], count - 1, count - 1)[0, 0]
    tried = run(starts, round(LONGEST_S / dt), every)
    pieces = {name: run([round(at / dt)], round(length / dt), round(length / dt))[0, 0] for name, (at, length) in named.items()}
    return dict(event=event, starts=starts * dt, full=full, tried=tried.astype("f4"), pieces=pieces)


def spend(full, tried, *, limit_s=76.0):
    """Lengthen the windows where one more second adds most. Returns [(total s, match, gain per s, steps, start index)].

    ``full`` is pair x case x quantity x storey. ``tried`` has, for each pair, case x length x start x quantity x storey.
    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    own = [match(t / f[:, None, None]).mean((0, 3, 4)) for t, f in zip(tried, full)]        # length x start
    best, longest = [o.argmax(1) for o in own], tried[0].shape[1]

    def value(steps):
        piece = np.stack([t[:, n - 1, b[n - 1]] for t, b, n in zip(tried, best, steps)])
        return .5 * match(piece.max(0) / full.max(0)).mean() + .5 * match(piece / full).mean()

    steps, path = [min(SHORTEST, longest)] * len(tried), []
    now = value(steps)
    path.append((sum(steps) * END_STEP, now, None, list(steps), [int(b[n - 1]) for b, n in zip(best, steps)]))
    while sum(steps) * END_STEP < limit_s:
        gains = [((value([n + (add if k == i else 0) for k, n in enumerate(steps)]) - now) / (add * END_STEP), i, add)
                 for i in range(len(steps)) for add in (1, 2, 3, 4, 6, 8) if steps[i] + add <= longest]
        if not gains or max(gains)[0] <= 1e-6:
            break
        gain, i, add = max(gains)
        steps[i] += add
        now = value(steps)
        path.append((sum(steps) * END_STEP, now, gain, list(steps), [int(b[n - 1]) for b, n in zip(best, steps)]))
    return path


def judge(full, pieces):
    """How well one window of every pair stands in for the full records. [REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    single = match(pieces / full)
    return dict(largest=float(match(pieces.max(0) / full.max(0)).mean()), mean=float((pieces.mean(0) / full.mean(0)).mean()),
                single=float(single.mean()), by_pair=[float(v) for v in single.mean((1, 2, 3))])


def named_windows(records):
    """{name: {event: (start, length)}} of the windows that are compared. [REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    from components.inputs.records import _read_peer_text_record

    out = {"2 s before to the ground peak": {}, "2 s before to 3 s after": {}, "Chosen": {}}
    for event, paths in records.items():
        pair = [_read_peer_text_record(path)[:3] for path in paths]
        found, rule = peak_window.peak_window(pair), peak_window.peak_window(pair, studied=False)
        first = max(0.0, min(found["peak_s"]) - 2)
        out["2 s before to the ground peak"][event] = first, max(found["peak_s"]) - first
        out["2 s before to 3 s after"][event] = rule["start_s"], rule["duration_s"]
        out["Chosen"][event] = found["start_s"], found["duration_s"]
    return out


# --- files ------------------------------------------------------------------------------------------------------------------

def _load(root, modes_root, layout):
    """Modes of one layout. The modal results must belong to the present model."""
    import pandas as pd
    from components.shared.file_hashing import sha256_file

    case, wanted = Path(root) / layout, None
    model = sha256_file(case / "OpenSees_Complete_Model_Data_V118.json")
    for table in sorted((Path(modes_root) / layout).glob(RESULTS), reverse=True):
        if json.loads(table.with_suffix(".json").read_text(encoding="utf-8")).get("model_sha256") == model:
            wanted = table
            break
    if wanted is None:
        raise FileNotFoundError(f"{layout} has no ULS modal result of the present model. Run the Modal stage first.")
    return building(pd.read_csv(wanted.with_name("Modal_Story_Mode_Shapes.csv"), encoding="utf-8-sig"), pd.read_csv(wanted, encoding="utf-8-sig"),
                    pd.read_csv(case / "NBC105_ESM_Story_Weights_Assembled_V118.csv", encoding="utf-8-sig"))


def _records(case_root):
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions

    out = {}
    for row in sorted(_linked_motions(load_case(case_root)), key=lambda r: r["component"]):
        out.setdefault(row["event"], []).append(str(row["source"]))
    if not out or any(len(paths) != 2 for paths in out.values()):
        raise ValueError("Link the registered pairs in the Ground motions tab first.")
    return out


def _figures(records, named, path, scores):
    from matplotlib.figure import Figure
    from components.inputs.records import _read_peer_text_record

    ink, blue, grey = "#1a1a1a", "#2a78d6", "#9a9a97"
    curve = Figure(figsize=(7.6, 4.6), layout="constrained")
    ax = curve.subplots()
    ax.plot([p[0] for p in path], [p[1] for p in path], color=blue, lw=2, label="Best use of the seconds")
    for name, mark in zip(named, ("v", "s", "o")):
        ax.plot(sum(length for _, length in named[name].values()), .5 * (scores[name]["largest"] + scores[name]["single"]), mark, ms=9, color=blue if name == "Chosen" else ink,
                mec="white", label=name)
    ax.set(xlabel="Seconds of all pairs together, one run each", ylabel="Match with the full records", ylim=(.4, 1.0))
    chosen = [_read_peer_text_record(path)[:3] for paths in records.values() for path in paths]
    panels = Figure(figsize=(11, 1.9 * ((len(records) + 1) // 2)), layout="constrained")
    axes = np.atleast_1d(panels.subplots((len(records) + 1) // 2, 2 if len(records) > 1 else 1)).ravel()
    for k, (event, paths) in enumerate(records.items()):
        start, length = named["Chosen"][event]
        for (values, dt, _), colour, label in zip(chosen[2 * k:2 * k + 2], (ink, grey), ("Component A", "Component B")):
            time = np.arange(len(values)) * dt
            on = (time > start - 12) & (time < start + length + 25)
            axes[k].plot(time[on], np.asarray(values, float)[on], color=colour, lw=.6, label=label)
        axes[k].axvspan(start, start + length, color=blue, alpha=.22, lw=0, label="Trial")
        axes[k].set_title(f"{event}: {start:g} to {start + length:g} s", fontsize=9)
        axes[k].set_ylabel("g", fontsize=8)
    for ax in axes[len(records):]:
        ax.remove()
    axes[0].figure.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3, frameon=False, fontsize=8)
    ax = curve.axes[0]
    ax.legend(frameon=False, loc="lower right")
    for one in (*curve.axes, *panels.axes):
        one.spines[["top", "right"]].set_visible(False)
        one.grid(color="#dcdcdc", lw=.6)
        one.set_axisbelow(True)
        one.tick_params(labelsize=8)
    return [("01_Sweet_Spot", curve), ("02_Chosen_Windows", panels)]


def write(records, named, results, path, starts, target):
    """Tables and figures of a finished study in a new folder. [REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    from components.nonlinear_time_history.record_demands import _workbook
    from components.nonlinear_time_history.report_tables import Column, Table

    target, events = Path(target), list(records)
    target.mkdir(parents=True, exist_ok=False)
    full = np.stack([[r["full"] for r in results[e]] for e in events])
    scores = {name: judge(full, np.stack([[r["pieces"][name] for r in results[e]] for e in events])) for name in named}
    windows = Table("Windows", "Piece of every pair that is run in a short trial", (
        Column("event", "Record pair", "@"), Column("start", "Start (s)", "0.000"), Column("end", "End (s)", "0.000"), Column("length", "Length (s)", "0.0"),
        *(Column(name, name, "0.00") for name in named)),
        [dict(event=e, start=named["Chosen"][e][0], end=sum(named["Chosen"][e]), length=named["Chosen"][e][1], **{n: scores[n]["by_pair"][k] for n in named})
         for k, e in enumerate(events)], "The last columns give the match with the full record. 1.00 is the same demand. Both components act together, in both orders.")
    rules = Table("Rules", "How well each rule stands in for the full records", (
        Column("rule", "Rule", "@"), Column("seconds", "Seconds in all", "0.0"), Column("largest", "Largest of all pairs, match", "0.00"),
        Column("mean", "Mean of all pairs, part shown", "0.00"), Column("single", "Single pair, match", "0.00")),
        [dict(rule=n, seconds=sum(v[1] for v in named[n].values()), **{k: scores[n][k] for k in ("largest", "mean", "single")}) for n in named])
    spent = Table("Seconds", "What another second adds", (
        Column("seconds", "Seconds in all", "0.0"), Column("match", "Match", "0.000"), Column("gain", "Gain per second", "0.0000"),
        *(Column(e, f"{e} start to end (s)", "@") for e in events)),
        [dict(seconds=t, match=v, gain=g, **{e: f"{starts[e][b]:.2f} to {starts[e][b] + n * END_STEP:.2f}" for e, n, b in zip(events, steps, at)}) for t, v, g, steps, at in path])
    _workbook(target / "Window_Study.xlsx", [windows, rules, spent])
    for name, figure in _figures(records, named, path, scores):
        figure.savefig(target / f"{name}.png", dpi=150)
    return target, scores


def study(root, *, modes=None, target=None, layouts=("M0", "M3", "M6"), workers=6):
    """Try all windows of the linked pairs on the modes of some layouts and write the result.

    [REF docs/source/components/nonlinear_time_history/window_study.py.md]
    """
    from components.validation import report_folder

    root = Path(root).resolve()
    models = {m: _load(root, modes or root, m) for m in layouts}
    records = _records(root / layouts[0])
    named = named_windows(records)
    jobs = [(e, paths, model, stretch, turned, {n: w[e] for n, w in named.items()})
            for e, paths in records.items() for model in models.values() for stretch in STRETCHES for turned in (False, True)]
    with ProcessPoolExecutor(workers) as pool:
        done = list(pool.map(try_pair, jobs))
    results = {e: [r for r in done if r["event"] == e] for e in records}
    full = np.stack([[r["full"] for r in results[e]] for e in records])
    path = spend(full, [np.stack([r["tried"] for r in results[e]]) for e in records])
    target = target or report_folder.comparison(root / layouts[0], report_folder.RECORDS, "Windows")
    return write(records, named, results, path, {e: results[e][0]["starts"] for e in records}, target)


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/window_study.py.md]"""
    from components.validation import report_folder

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="Folder that holds M0 to M6 with linked ground motions")
    parser.add_argument("--modes", type=Path, help="Folder with the ULS modal results of the same models, when they are elsewhere")
    parser.add_argument("--layout", action="append", help="Layout to use, repeat for more. Default: M0, M3 and M6")
    parser.add_argument("--target", type=Path, help="New folder for the result")
    args = parser.parse_args(argv)
    made, scores = study(args.folder, modes=args.modes, target=args.target, layouts=tuple(args.layout or ("M0", "M3", "M6")))
    if args.target is None:
        report_folder.write_index(report_folder.reports_root(Path(args.folder).resolve() / "M0"))
    for name, found in scores.items():
        print(f"[RESULT] {name}: largest of all pairs {found['largest']:.2f}, single pair {found['single']:.2f}")
    print(f"[OUTPUT] {made}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
