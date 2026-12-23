"""Draw the result book of a saved NLTHA run and compare the same run across layouts M0 to M6.

[REF docs/source/components/nonlinear_time_history/result_book.py.md]
[REF NBC105-2025 §5.5.3 (drift limits), §9.3 (nonlinear time history)]

It only reads saved files. A figure whose recorder is absent is listed as missing, never drawn from other data.
Run: python -m components.nonlinear_time_history.result_book RUN_FOLDER
     python -m components.nonlinear_time_history.result_book --compare OUTPUT --layout M0=FOLDER --layout M1=FOLDER
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history import full_recorders as recorders
from components.nonlinear_time_history.damped_outrigger import DRIFT_LIMITS

COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
INK, MUTED, GRID = "#191919", "#666666", "#dddddd"
FOLDER = "RESULT_BOOK"
AXES = "XY"
LEVELS = {"ELASTIC_TOWER": "elastic tower with nonlinear dampers", "NONLINEAR_RC": "nonlinear RC model"}
SCOPE = "Research result. A finished solution is not a design approval."


def _table(path):
    """Numeric CSV as {column: array}, or None when the file is absent."""
    path = Path(path)
    if not path.is_file():
        return None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        names = next(csv.reader(stream))
        data = np.loadtxt(stream, delimiter=",", ndmin=2)
    if data.size == 0:
        return None
    if data.shape[1] != len(names) or not np.isfinite(data[:, 0]).all():
        raise ValueError(f"{path.name} is incomplete.")
    return dict(zip(names, data.T))


def _rows(path):
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _stack(table, pattern, axis):
    storeys = 0
    while pattern.format(k=storeys + 1, a=axis) in table:
        storeys += 1
    return np.array([table[pattern.format(k=k + 1, a=axis)] for k in range(storeys)]) if storeys else None


def load_run(folder):
    """Read one finished run of either level into the same shape.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    folder = Path(folder).resolve()
    plan = json.loads((folder / "Inputs.json").read_text(encoding="utf-8"))["plan"]
    result = json.loads((folder / "Completed.json").read_text(encoding="utf-8"))
    run = dict(folder=folder, plan=plan, result=result, drift={}, disp={}, accel={}, shear={}, end_drift={}, dampers=[])
    if plan["level"] == "ELASTIC_TOWER":
        data, h = folder, _table(folder / "Story_and_Base_History.csv")
        names = dict(disp="S{k}_{a}_disp_m", accel="S{k}_{a}_absolute_accel_m_s2")
        for a in AXES:
            edges = [_stack(h, "S{k}_{a}_edge%d_drift" % e, a) for e in (1, 2)]
            run["drift"][a] = np.max([abs(e).max(axis=1) for e in edges], axis=0)
            run["end_drift"][a] = np.max([abs(e[:, -1]) for e in edges], axis=0)
        d = _table(folder / "Device_History.csv") or {}
        for name in d:
            if name.endswith("_force_kN"):
                tag = name.split("_")[0]
                run["dampers"].append((tag, d["time_s"], d[f"{tag}_piston_stroke_m"], d[name]))
    else:
        data = folder / "NONLINEAR_RC" / plan["orientation"]
        h = _table(data / "Building_Nonlinear_history.csv")
        names = dict(disp="Storey_{k}_U{a}_m", accel="Storey_{k}_U{a}_absolute_accel_m_s2")
        edges = _rows(next(iter(data.glob("Floor_Edge_Drift_*.csv")), data / "none"))
        for a in AXES:
            master = _stack(h, "Storey_{k}_drift_{a}", a)
            run["end_drift"][a] = abs(master[:, -1])
            run["drift"][a] = abs(master).max(axis=1)
            for row in edges:
                if row["axis"] == a:
                    k = int(row["story_number"]) - 1
                    run["drift"][a][k] = max(run["drift"][a][k], float(row["design_drift_ratio"]))
        legs = {}
        for row in _rows(data / "Device_Accepted_Step_History.csv"):
            legs.setdefault(row["element_tag"], []).append(
                [float(row[c]) for c in ("time_s", "relative_displacement_m", "signed_force_kN")])
        run["dampers"] = [(tag, *np.array(v).T) for tag, v in legs.items()]
    gate = result.get("completion_gate") or {}
    run.update(data=data, time=h["time_s"],
               complete=result["status"] == "COMPLETED_FULL_RECORD" or bool(gate.get("full_record_completed")))
    for a in AXES:
        for key, pattern in names.items():
            run[key][a] = _stack(h, pattern, a)
        run["shear"][a] = h[f"base_shear_{a}_kN"]
    run["storeys"] = len(run["drift"]["X"])
    run["forces"] = _table(data / recorders.STOREY)
    run["columns"] = _table(data / recorders.COLUMNS)
    run["beams"] = _table(data / recorders.BEAMS)
    run["energy"] = _table(data / "Energy_Balance.csv")
    run["beam_checks"] = _rows(data / "Coupling_Beam_Checks.csv")
    run["pier_checks"] = _rows(data / "Wall_Pier_Checks.csv")
    run["index"] = json.loads((data / recorders.INDEX).read_text(encoding="utf-8")) if (data / recorders.INDEX).is_file() else None
    return run


def _figure(columns=2, rows=1, size=(9.2, 5.2)):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=size, dpi=150, facecolor="white", layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(rows, columns, squeeze=False).ravel()
    for ax in axes:
        ax.locator_params(axis="x", nbins=6)
        ax.grid(color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(MUTED)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.xaxis.label.set_color(MUTED)
        ax.yaxis.label.set_color(MUTED)
    return fig, axes


def _legend(ax, **options):
    ax.legend(frameon=False, fontsize=8, labelcolor=INK, **options)


def _profile(values, xlabel, *, limit=None):
    """Two panels, X and Y, of one or more storey profiles: {label: {axis: values}}."""
    fig, axes = _figure()
    for ax, a in zip(axes, AXES):
        for colour, (label, data) in zip(COLOURS, values.items()):
            ax.plot(data[a], np.arange(1, len(data[a]) + 1), color=colour, linewidth=2, label=label)
        highest = max(float(np.max(data[a])) for data in values.values())
        if limit and highest > 0.1 * limit:
            ax.axvline(limit, color=INK, linestyle="--", linewidth=1.2, label=f"Limit {limit:g}")
        elif limit:
            ax.set_title(f"Limit {limit:g} is off the scale", fontsize=8, color=MUTED)
        ax.set(xlabel=f"{xlabel}, direction {a}", ylabel="Storey", ylim=(0.5, None))
        ax.set_xlim(left=0)
    if len(axes[0].lines) > 1:
        _legend(axes[0], loc="best")
    return fig


def _drift(run):
    limit = 100 * DRIFT_LIMITS[run["plan"]["limit_state"]]
    return _profile({"Peak": {a: 100 * run["drift"][a] for a in AXES}}, "Peak storey drift (%)", limit=limit)


def _end_drift(run):
    return _profile({"End": {a: 100 * run["end_drift"][a] for a in AXES}}, "Drift at the last step (%)")


def _displacement(run):
    return _profile({"Peak": {a: 1000 * abs(run["disp"][a]).max(axis=1) for a in AXES}}, "Peak floor displacement (mm)")


def _acceleration(run):
    return _profile({"Peak": {a: abs(run["accel"][a]).max(axis=1) / GRAVITY_M_S2 for a in AXES}}, "Peak floor acceleration (g)")


def _roof(run):
    fig, axes = _figure(1, 2)
    for ax, a in zip(axes, AXES):
        ax.plot(run["time"], 1000 * run["disp"][a][-1], color=COLOURS[0], linewidth=1.2)
        ax.set(xlabel="Time (s)", ylabel=f"Roof displacement {a} (mm)")
    return fig


def _hysteresis(run):
    fig, axes = _figure()
    for ax, a in zip(axes, AXES):
        ax.plot(1000 * run["disp"][a][-1], run["shear"][a] / 1000, color=COLOURS[0], linewidth=0.9)
        ax.set(xlabel=f"Roof displacement {a} (mm)", ylabel=f"Base shear {a} (MN)")
    return fig


def _group_peaks(run, action, scale):
    f = run["forces"]
    present = [g for g in recorders.GROUPS if any(np.any(f[f"S{k + 1}_{g}_{action[a]}"]) for k in range(run["storeys"]) for a in AXES)]
    return {g.capitalize(): {a: np.array([abs(f[f"S{k + 1}_{g}_{action[a]}"]).max() * scale for k in range(run["storeys"])])
                             for a in AXES} for g in ("total", *present)}


def _storey_shear(run):
    if run["forces"] is None:
        return None
    return _profile(_group_peaks(run, dict(X="VX_kN", Y="VY_kN"), 1e-3), "Peak storey shear (MN)")


def _overturning(run):
    if run["forces"] is None:
        return None
    return _profile(_group_peaks(run, dict(X="MY_kNm", Y="MX_kNm"), 1e-3), "Peak overturning moment (MN·m)")


def _column_axial(run):
    c = run["columns"]
    if c is None:
        return None
    fig, (ax,) = _figure(1)
    top, low = np.full(run["storeys"], -np.inf), np.full(run["storeys"], np.inf)
    for name, values in c.items():
        if name != "time_s":
            k = int(name.split("_")[1][1:]) - 1
            top[k], low[k] = max(top[k], values.max()), min(low[k], values.min())
    level = np.arange(1, run["storeys"] + 1)
    ax.plot(top / 1000, level, color=COLOURS[0], linewidth=2, label="Highest compression")
    ax.plot(low / 1000, level, color=COLOURS[1], linewidth=2, label="Lowest compression")
    ax.axvline(0, color=INK, linewidth=1)
    ax.set(xlabel="Column axial force with gravity, compression positive (MN)", ylabel="Storey")
    _legend(ax)
    return fig


def _dampers(run):
    if not run["dampers"]:
        return None
    legs = sorted(run["dampers"], key=lambda d: -abs(d[3]).max())[:1]
    fig, axes = _figure()
    for tag, time, stroke, force in legs:
        axes[0].plot(1000 * stroke, force, color=COLOURS[0], linewidth=0.9)
        axes[1].plot(np.gradient(stroke, time), force, color=COLOURS[0], linewidth=0, marker=".", markersize=2.5)
        axes[0].set(xlabel="Damper displacement (mm)", ylabel="Damper force (kN)", title=f"Damper {tag}, highest force")
        axes[1].set(xlabel="Damper velocity from displacement (m/s)", ylabel="Damper force (kN)")
        axes[0].title.set(color=INK, fontsize=9)
    return fig


def _damper_peaks(run):
    if not run["dampers"]:
        return None
    fig, axes = _figure(1, 2)
    place = np.arange(1, len(run["dampers"]) + 1)
    axes[0].bar(place, [abs(d[3]).max() for d in run["dampers"]], color=COLOURS[0], width=0.7)
    axes[1].bar(place, [1000 * abs(d[2]).max() for d in run["dampers"]], color=COLOURS[0], width=0.7)
    axes[0].set(ylabel="Peak force (kN)", xlabel="Damper number")
    axes[1].set(ylabel="Peak displacement (mm)", xlabel="Damper number")
    return fig


def _energy(run):
    e = run["energy"]
    if e is None:
        return None
    fig, (ax,) = _figure(1)
    names = [n for n in e if n.endswith("_kJ")]
    for colour, name in zip(COLOURS, names):
        ax.plot(e["time_s"], e[name] / 1000, color=colour, linewidth=1.8, label=name[:-3].replace("_", " ").capitalize())
    ax.set(xlabel="Time (s)", ylabel="Energy (MJ)")
    _legend(ax)
    return fig


def _by_storey(rows, column, xlabel, scale=1.0, limits=()):
    """Highest checked value at each storey. ``rows`` are (storey, value) pairs."""
    best = {}
    for storey, value in rows:
        best[storey] = max(best.get(storey, 0.0), value * scale)
    if not best:
        return None
    fig, (ax,) = _figure(1)
    ax.barh(list(best), list(best.values()), color=COLOURS[0], height=0.7, label=column)
    for (label, value), style in zip(limits, ("--", ":")):
        ax.axvline(value, color=INK, linestyle=style, linewidth=1.2, label=label)
    ax.set(xlabel=xlabel, ylabel="Storey")
    if limits:
        _legend(ax)
    return fig


def _beam_rotation(run):
    rows = [(int(r["storey"].lower().replace("story", "")), float(r["hinge_rotation_rad"])) for r in run["beam_checks"]]
    limits = [(f"Strength loss starts, {1000 * float(r['plateau_rad']):g} mrad", 1000 * float(r["plateau_rad"]))
              for r in run["beam_checks"][:1]]
    return _by_storey(rows, "Highest beam", "Coupling-beam hinge rotation (mrad)", 1000, limits)


def _beam_loop(run):
    b = run["beams"]
    if b is None:
        return None
    names = [n[:-len("_slip_m")] for n in b if n.endswith("_slip_m")]
    worst = max(names, key=lambda n: abs(b[n + "_slip_m"]).max())
    fig, (ax,) = _figure(1)
    ax.plot(1000 * b[worst + "_slip_m"], b[worst + "_V_kN"], color=COLOURS[0], linewidth=0.9)
    ax.set(xlabel="Mid-span slip (mm)", ylabel="Shear (kN)", title=f"Coupling beam {worst[1:]}, largest slip")
    ax.title.set(color=INK, fontsize=9)
    return fig


def _pier_shear(run):
    checks = [r for r in run["pier_checks"] if r["stress_ratio"]]
    if not checks:
        return None
    fig, (ax,) = _figure(1)
    ax.plot([float(r["stress_ratio"]) for r in checks], [float(r["z_min_m"]) for r in checks], color=COLOURS[0], linewidth=0,
            marker="o", markersize=4)
    ax.axvline(1, color=INK, linestyle="--", linewidth=1.2, label="Limit 1.0")
    ax.set(xlabel="Pier shear stress / limit", ylabel="Height (m)", xlim=(0, None))
    _legend(ax)
    return fig


def _frame_rotation(run):
    if not run["index"]:
        return None
    files = {r["file"] for r in run["index"]["native"]}
    chosen = [(c, f"{c}_Peak_Plastic_Rotation.out") for c in ("Beam", "Column") if f"{c}_Peak_Plastic_Rotation.out" in files]
    if not chosen:
        return None
    fig, axes = _figure(len(chosen))
    for ax, (label, file) in zip(axes, chosen):
        row, data = recorders.read_peaks(run["data"], file)
        ends = [i for i, c in enumerate(row["channels"]) if c.startswith("theta")]
        ax.plot(1000 * np.sort(data[2][:, ends].max(axis=1))[::-1], color=COLOURS[0], linewidth=2)
        ax.set(xlabel=f"{label}s, highest first", ylabel="Peak plastic rotation (mrad)")
    return fig


FIGURES = (
    ("01_Storey_Drift", "Peak storey drift at the floor edges", _drift),
    ("02_Floor_Displacement", "Peak floor displacement", _displacement),
    ("03_Floor_Acceleration", "Peak absolute floor acceleration", _acceleration),
    ("04_Storey_Shear", "Peak storey shear, total and by member group", _storey_shear),
    ("05_Overturning_Moment", "Peak overturning moment, total and by member group", _overturning),
    ("06_Roof_History", "Roof displacement history", _roof),
    ("07_Base_Shear_Roof", "Base shear against roof displacement", _hysteresis),
    ("08_Damper_Loop", "Damper force, displacement and velocity", _dampers),
    ("09_Damper_Peaks", "Peak force and displacement of every damper", _damper_peaks),
    ("10_Energy", "Energy balance", _energy),
    ("11_Column_Axial", "Column axial force range", _column_axial),
    ("12_Coupling_Beam_Rotation", "Coupling-beam hinge rotation by storey", _beam_rotation),
    ("13_Coupling_Beam_Loop", "Coupling-beam shear against slip", _beam_loop),
    ("14_Pier_Shear", "Wall pier shear stress ratio", _pier_shear),
    ("15_Member_Rotation", "Beam and column plastic rotation", _frame_rotation),
    ("16_End_Drift", "Drift at the last step of the run", _end_drift),
)


def _title(run):
    p, r = run["plan"], run["result"]
    part = "full record" if run["complete"] else f"trial, first {run['time'][-1]:g} s only"
    return f"{p['event']} {p['orientation']}, {p['limit_state']}, {LEVELS[p['level']]}, {part}"


def _publish(target, figures, subtitle):
    """Save each figure as PNG and all of them as one PDF."""
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(target / "Result_Book.pdf") as book:
        for name, title, fig in figures:
            fig.suptitle(f"{title}\n{subtitle}", fontsize=10, color=INK)
            fig.supxlabel(SCOPE, fontsize=7, color=MUTED)
            fig.savefig(target / f"{name}.png")
            book.savefig(fig)


def _fresh(target):
    target = Path(target)
    if target.exists():
        raise FileExistsError(f"{target} already exists. Results are never overwritten.")
    target.mkdir(parents=True)
    return target


def _next(folder, name):
    """``name``, or ``name_2`` and so on, so that an earlier book stays as it was."""
    path, number = Path(folder) / name, 1
    while path.exists():
        number += 1
        path = Path(folder) / f"{name}_{number}"
    return path


def build(folder, target=None):
    """Write the result book of one finished run and return its folder.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    run = load_run(folder)
    target = _fresh(target or _next(run["folder"], FOLDER))
    drawn, missing = [], []
    for name, title, draw in FIGURES:
        fig = draw(run)
        drawn.append((name, title, fig)) if fig is not None else missing.append(title)
    _publish(target, drawn, _title(run))
    columns = {}
    for a in AXES:
        columns.update({f"drift_{a}": run["drift"][a], f"end_drift_{a}": run["end_drift"][a],
                        f"displacement_{a}_m": abs(run["disp"][a]).max(axis=1),
                        f"acceleration_{a}_m_s2": abs(run["accel"][a]).max(axis=1)})
    if run["forces"] is not None:
        for key, action in (("shear", dict(X="VX_kN", Y="VY_kN")), ("overturning", dict(X="MY_kNm", Y="MX_kNm"))):
            for group, data in _group_peaks(run, action, 1.0).items():
                columns.update({f"{key}_{group.lower()}_{a}_{action[a][3:]}": data[a] for a in AXES})
    with (target / "Storey_Results.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("storey", *columns))
        writer.writerows((k + 1, *(float(v[k]) for v in columns.values())) for k in range(run["storeys"]))
    atomic_json(target / "Result_Book.json", dict(
        run=_title(run), status=run["result"]["status"], figures=[n for n, _, _ in drawn], missing_data_for=missing,
        peak_drift={a: float(run["drift"][a].max()) for a in AXES},
        peak_base_shear_kN={a: float(abs(run["shear"][a]).max()) for a in AXES}, scope=SCOPE,
        design_acceptance="NOT_VERIFIED"))
    return target


def latest_book(folder):
    """The newest result book of a run, or None. [REF docs/source/components/nonlinear_time_history/result_book.py.md]"""
    books = sorted(Path(folder).glob(f"{FOLDER}*/Result_Book.pdf"), key=lambda p: p.stat().st_mtime_ns)
    return books[-1].parent if books else None


def compare(layouts, target):
    """Compare finished runs of several layouts. All must share the record, direction, state, level and length.

    ``layouts`` maps a layout name to its run folder.
    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    if len(layouts) < 2:
        raise ValueError("Choose at least two finished layouts to compare.")
    runs = {name: load_run(folder) for name, folder in layouts.items()}
    settings = ("event", "orientation", "limit_state", "level", "damping_percent", "column_core", "beam_core",
                "coupling_beams", "wall_boundaries", "reinforcement", "braces")
    keys = {name: (*(r["plan"].get(k) for k in settings), round(float(r["time"][-1]), 6)) for name, r in runs.items()}
    if len(set(keys.values())) != 1:
        raise ValueError(f"The runs differ in their settings or length, so they cannot be compared: {keys}")
    target = _fresh(target)
    first = next(iter(runs.values()))
    limit = 100 * DRIFT_LIMITS[first["plan"]["limit_state"]]

    def profile(key, scale, label, limit=None):
        peak = (lambda v: v) if key == "drift" else (lambda v: abs(v).max(axis=1))
        return _profile({n: {a: scale * peak(r[key][a]) for a in AXES} for n, r in runs.items()}, label, limit=limit)

    figures = [("01_Drift_Comparison", "Peak storey drift by layout", profile("drift", 100, "Peak storey drift (%)", limit)),
               ("02_Displacement_Comparison", "Peak floor displacement by layout", profile("disp", 1000, "Peak floor displacement (mm)")),
               ("03_Acceleration_Comparison", "Peak floor acceleration by layout", profile("accel", 1 / GRAVITY_M_S2, "Peak floor acceleration (g)"))]
    if all(r["forces"] is not None for r in runs.values()):
        for number, (title, label, action) in enumerate((
                ("Peak storey shear by layout", "Peak storey shear (MN)", dict(X="VX_kN", Y="VY_kN")),
                ("Peak overturning moment by layout", "Peak overturning moment (MN·m)", dict(X="MY_kNm", Y="MX_kNm"))), 4):
            data = {n: _group_peaks(r, action, 1e-3)["Total"] for n, r in runs.items()}
            figures.append((f"0{number}_{title.split()[1].capitalize()}_{title.split()[2].capitalize()}_Comparison", title,
                            _profile(data, label)))
    _publish(target, figures, _title(first))
    with (target / "Layout_Comparison.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("layout", "dampers", "drift_X_percent", "drift_Y_percent", "drift_limit_percent", "base_shear_X_kN",
                         "base_shear_Y_kN", "roof_X_mm", "roof_Y_mm", "damper_force_kN", "damper_stroke_mm", "run"))
        for name, r in runs.items():
            writer.writerow((name, len(r["dampers"]), *(100 * float(r["drift"][a].max()) for a in AXES), limit,
                             *(float(abs(r["shear"][a]).max()) for a in AXES),
                             *(1000 * float(abs(r["disp"][a][-1]).max()) for a in AXES),
                             max((float(abs(d[3]).max()) for d in r["dampers"]), default=""),
                             max((1000 * float(abs(d[2]).max()) for d in r["dampers"]), default=""), r["folder"].name))
    return target


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/result_book.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path, nargs="?", help="One finished run folder")
    parser.add_argument("--compare", type=Path, help="New folder for the comparison")
    parser.add_argument("--layout", action="append", default=[], metavar="NAME=RUN_FOLDER")
    args = parser.parse_args(argv)
    if bool(args.run) == bool(args.compare):
        parser.error("Give one run folder, or --compare with --layout entries.")
    out = build(args.run) if args.run else compare(dict(item.split("=", 1) for item in args.layout), args.compare)
    print(f"[OUTPUT] {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
