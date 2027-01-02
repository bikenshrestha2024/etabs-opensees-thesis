"""Draw the result book of a saved NLTHA run and compare the same run across layouts M0 to M6.

[REF docs/source/components/nonlinear_time_history/result_book.py.md]
[REF NBC105-2025 §5.5.3, printed p. 37 (drift limits), §9.3, printed pp. 45–48 (nonlinear time history)]

It only reads saved files. A figure whose recorder is absent is listed as missing, never drawn from other data.
Run: python -m components.nonlinear_time_history.result_book RUN_FOLDER
     python -m components.nonlinear_time_history.result_book --compare OUTPUT --layout M0=FOLDER --layout M1=FOLDER
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import sys

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nbc105.constants import GRAVITY_M_S2
from components.nonlinear_time_history import aci_wall_shear, full_recorders as recorders, member_energy, member_histories, member_states
from components.nonlinear_time_history.damped_outrigger import DRIFT_LIMITS, outcome
from components.nonlinear_time_history.designed_reinforcement import REPORT as DESIGNED
from components.validation import report_folder

COLOURS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
INK, MUTED, GRID = "#191919", "#666666", "#dddddd"
FOLDER = "RESULT_BOOK"
AXES = "XY"
LEVELS = {"ELASTIC_TOWER": "elastic tower with nonlinear dampers", "NONLINEAR_RC": "nonlinear RC model"}
SCOPE = "Research result. A finished solution is not a design approval."
RESIDUAL_S = 5.0        # residual drift is the mean over this last part of a full record
ENERGY = (("input_kJ", "Earthquake input"), ("kinetic_kJ", "Kinetic"), ("rayleigh_kJ", "Inherent damping"),
          ("strain_hysteretic_kJ", "Frame and wall members"), ("dampers_kJ", "Fluid viscous dampers"),
          ("coupling_beam_slip_kJ", "Coupling-beam shear slip"), ("braces_kJ", "Steel braces"),
          ("Beams_kJ", "Beams"), ("Columns_kJ", "Columns"), ("Walls_kJ", "Walls"), ("Slabs_kJ", "Slabs"))
MEMBERS = (("COLUMN", "Columns"), ("BEAM", "Beams"), ("WALL", "Walls"))
YIELD_ORDER = (("COUPLING BEAM", "Coupling beams"), ("BEAM", "Beams"), ("COLUMN", "Columns"), ("WALL", "Walls"), ("STEEL BRACE", "Steel braces"))
FIRST_CYCLE = 0.1       # the early stiffness comes from the first half cycle with at least this share of the largest movement
PALE = "#a9c9ee"
NO_ROTATION = 1e-6     # rad. A smaller range is numerical noise, as in a beam that the rigid floor holds sideways


def _table(path):
    """Numeric CSV as {column: array}, or None when the file is absent."""
    path = Path(path)
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8-sig")
    head, _, body = text[:text.rfind("\n") + 1].partition("\n")      # a line that is still being written is left out
    if not body.strip():
        return None
    names, data = next(csv.reader([head])), np.loadtxt(io.StringIO(body), delimiter=",", ndmin=2)
    if data.shape[1] != len(names) or not np.isfinite(data[:, 0]).all():
        raise ValueError(f"{path.name} is incomplete.")
    return dict(zip(names, data.T))


def _work(times, histories):
    """Running sum of force times displacement change (kJ) of several (time, displacement, force) histories."""
    total = np.zeros(len(times))
    for time, moved, force in histories:
        steps = 0.5 * (force[1:] + force[:-1]) * np.diff(moved)
        total += np.interp(times, time, np.concatenate(([0.0], np.cumsum(steps))))
    return total


def _pairs(table, force, moved):
    """(time, displacement, force) of every member that has both columns saved. An elastic brace has no extension."""
    names = [n[:-len(force)] for n in table or {} if n.endswith(force) and np.isfinite(table[n[:-len(force)] + moved]).all()]
    return [(table["time_s"], table[n + moved], table[n + force]) for n in names]


def energy_parts(energy, dampers, beams, braces, split=None):
    """Energy balance with dampers, coupling-beam slip and braces apart.

    The solver's ``device_kJ`` holds all elements without Rayleigh damping: dampers, coupling-beam
    springs, braces and rigid links. The first three come from their own saved force and displacement.
    ``split`` is the saved energy of every kind of member. With it, beams, columns, walls and slabs replace the one sum of all of them.
    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    if energy is None:
        return None
    time, device = energy["time_s"], energy["device_kJ"]
    parts = dict(dampers_kJ=_work(time, [d[1:] for d in dampers]),
                 coupling_beam_slip_kJ=_work(time, _pairs(beams, "_V_kN", "_slip_m")),
                 braces_kJ=_work(time, _pairs(braces, "_N_kN", "_extension_m")))
    out = {**{n: v for n, v in energy.items() if n != "device_kJ"}, **parts, "links_kJ": device - sum(parts.values())}
    own = {n: split[n][:len(time)] for n in ("Beams_kJ", "Columns_kJ", "Walls_kJ", "Slabs_kJ") if n in split} if split else {}
    if own and all(len(v) == len(time) for v in own.values()):
        rest = out.pop("strain_hysteretic_kJ") - sum(own.values())
        out.update(own, links_kJ=out["links_kJ"] + rest)
    return out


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


def _mean_of_end(time, drift):
    """Size of the mean drift over the last RESIDUAL_S seconds, so the swing at the last step does not count."""
    return abs(drift[:, time >= time[-1] - RESIDUAL_S].mean(axis=1))


def _checks_so_far(folder):
    """Coupling-beam, pier and whole-wall checks of an unfinished run, or four empty lists."""
    from components.nonlinear_time_history import damped_outrigger

    try:
        checks = damped_outrigger.partial_checks(folder, save=False)
    except (OSError, ValueError, KeyError) as error:
        print("[WALL AND BEAM CHECKS NOT AVAILABLE]", repr(error), flush=True)
        return [], [], [], []
    return checks["coupling_beams"], checks["piers"], checks.get("planes", []), checks.get("aci_wall_shear", [])


NO_STEP = "This run has not saved any earthquake step yet."


def floor_edges(history, model):
    """Signed storey drift at the two edges of every floor in time, {axis: (storeys, 2, steps)}.

    A rigid floor moves and turns, so an edge moves by the reference point and by the twist times its distance.
    It uses the edges and signs of ``response_checks.export_history_checks``, which runs only when an analysis ends.
    Without saved twist or floor geometry the result is empty.
    [REF NBC105-2025 §5.5.3, printed p. 37, docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    floors = sorted((model or {}).get("diaphragms") or (), key=lambda f: f["master_xyz"][2])
    if not floors or any(f"Storey_{k}_RZ_rad" not in history for k in range(1, len(floors) + 1)):
        return {}
    found = {}
    for a, across, sign in (("X", 1, -1), ("Y", 0, 1)):
        def moved(k, at):
            return history[f"Storey_{k}_U{a}_m"] + sign * history[f"Storey_{k}_RZ_rad"] * (at - floors[k - 1]["master_xyz"][across])

        drift, base = [], model["base_z_m"]
        for k, floor in enumerate(floors, 1):
            points = [model["nodes"][str(n)][across] for n in floor["slave_node_tags"] if str(n) in model["nodes"]]
            top = floor["master_xyz"][2]
            drift.append([(moved(k, at) - (moved(k - 1, at) if k > 1 else 0.)) / (top - base) for at in (min(points), max(points))])
            base = top
        found[a] = np.array(drift)
    return found


def load_run(folder):
    """Read one run of either level into the same shape. A stopped or running run gives the part it has saved.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    folder = Path(folder).resolve()
    plan = json.loads((folder / "Inputs.json").read_text(encoding="utf-8"))["plan"]
    ended = next((folder / n for n in ("Completed.json", "Failed.json") if (folder / n).is_file()), None)
    result = {"status": "NOT_FINISHED", **(outcome(json.loads(ended.read_text(encoding="utf-8"))) if ended else {})}
    run = dict(folder=folder, plan=plan, result=result, drift={}, disp={}, accel={}, shear={}, end_drift={}, residual={}, dampers=[])
    if plan["level"] == "ELASTIC_TOWER":
        data, h = folder, _table(folder / "Story_and_Base_History.csv")
        if h is None:
            raise ValueError(NO_STEP)
        names = dict(disp="S{k}_{a}_disp_m", accel="S{k}_{a}_absolute_accel_m_s2")
        for a in AXES:
            edges = [_stack(h, "S{k}_{a}_edge%d_drift" % e, a) for e in (1, 2)]
            run["drift"][a] = np.max([abs(e).max(axis=1) for e in edges], axis=0)
            run["end_drift"][a] = np.max([abs(e[:, -1]) for e in edges], axis=0)
            run["residual"][a] = np.max([_mean_of_end(h["time_s"], e) for e in edges], axis=0)
        d = _table(folder / "Device_History.csv") or {}
        for name in d:
            if name.endswith("_force_kN"):
                tag = name.split("_")[0]
                run["dampers"].append((tag, d["time_s"], d[f"{tag}_piston_stroke_m"], d[name]))
    else:
        data = folder / "NONLINEAR_RC" / plan["orientation"]
        h = _table(data / "Building_Nonlinear_history.csv")
        if h is None:
            raise ValueError(NO_STEP)
        names = dict(disp="Storey_{k}_U{a}_m", accel="Storey_{k}_U{a}_absolute_accel_m_s2")
        from components.nonlinear_time_history.report_tables import payload

        edges = _rows(next(iter(data.glob("Floor_Edge_Drift_*.csv")), data / "none"))
        run["edges"] = floor_edges(h, payload(run)) if "Storey_1_RZ_rad" in h else {}
        run["edge_drift"], run["centre"], run["twist"] = bool(edges or run["edges"]), {}, _stack(h, "Storey_{k}_RZ_rad", "")
        for a in AXES:
            run["centre"][a] = master = _stack(h, "Storey_{k}_drift_{a}", a)
            lines = [master, *(run["edges"][a].swapaxes(0, 1) if run["edges"] else ())]
            run["end_drift"][a] = np.max([abs(e[:, -1]) for e in lines], axis=0)
            run["residual"][a] = np.max([_mean_of_end(h["time_s"], e) for e in lines], axis=0)
            run["drift"][a] = np.max([abs(e).max(axis=1) for e in lines], axis=0)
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
    run["braces"] = _table(data / recorders.BRACES)
    run["energy"] = energy_parts(_table(data / "Energy_Balance.csv"), run["dampers"], run["beams"], run["braces"], _table(data / member_energy.KINDS))
    if plan["level"] == "NONLINEAR_RC" and not (folder / "Completed.json").is_file():
        # The two tables are saved at the end of a run. Before that they come from the peaks so far.
        run["beam_checks"], run["pier_checks"], run["plane_checks"], run["aci_checks"] = _checks_so_far(folder)
    else:
        run["beam_checks"] = _rows(data / "Coupling_Beam_Checks.csv")
        run["pier_checks"], run["plane_checks"] = _rows(data / "Wall_Pier_Checks.csv"), _rows(data / "Wall_Plane_Checks.csv")
        run["aci_checks"] = _rows(data / aci_wall_shear.FILE)
    run["states"], run["state_counts"] = _rows(data / member_states.STATES), _rows(data / member_states.STOREYS)
    steel = data / DESIGNED
    if not run["states"] and steel.is_file() and (data / recorders.INDEX).is_file():
        # The run did not reach its end, so its member table comes from the peaks it has saved.
        _, run["states"], run["state_counts"] = member_states.tables(data, json.loads(steel.read_text(encoding="utf-8")))
    saved = (data / member_histories.INDEX).is_file() and any(
        (data / f).is_file() for f in (member_histories.DATA, member_histories.REMOTE))
    run["members"] = member_histories.SavedHistories(data) if saved else None
    run["index"] = json.loads((data / recorders.INDEX).read_text(encoding="utf-8")) if (data / recorders.INDEX).is_file() else None
    run["aci_checks"] = run["aci_checks"] or aci_wall_shear.older_rows(folder / "Reinforcement_Design.json", run)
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
        _legend(ax, loc="best")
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
        moved = 1000 * run["disp"][a][-1]
        at = int(abs(moved).argmax())
        ax.plot(run["time"], moved, color=COLOURS[0], linewidth=1.2, label=f"Roof displacement {a}")
        ax.plot(run["time"][at], moved[at], "o", color=COLOURS[1], markersize=6, label=f"Largest {abs(moved[at]):,.0f} mm at {run['time'][at]:.2f} s")
        ax.set(xlabel="Time (s)", ylabel=f"Roof displacement {a} (mm)")
        _legend(ax, loc="best")
    return fig


def first_yield(run):
    """{member type: (number of members, sorted first yield times)} for every type with a saved history.

    Beams and columns: the bars pass their yield strain. Walls: the vertical strain at an edge of the element passes it.
    Coupling beams: the shear reaches the hinge strength. Steel braces: the force reaches yield or the buckling load.
    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    found = {}

    def put(category, total, time, passed):
        """``passed`` holds one yes or no per saved step and member."""
        found[category] = (total, np.sort([time[np.argmax(p)] for p in passed if np.any(p)]))

    beams, braces = run["beams"], run["braces"]
    checks = [r for r in run["beam_checks"] or () if beams is not None and f"L{r['beam']}_V_kN" in beams]
    if checks:
        put("COUPLING BEAM", len(checks), beams["time_s"], [abs(beams[f"L{r['beam']}_V_kN"]) >= 0.999 * float(r["capacity_kN"]) for r in checks])
    rows = {c: [r for r in run["states"] or () if r["category"] == c] for c, _ in MEMBERS}
    for category in ("BEAM", "COLUMN"):
        if rows[category]:
            when = [float(r["first_yield_before_s"]) for r in rows[category] if r["first_yield_before_s"]]
            found[category] = (len(rows[category]), np.sort(when))
    strained = [r for r in rows["WALL"] if float(r["yield_ratio"] or 0) > 0]
    if strained and run["members"] is not None and len(run["members"].time):
        # The strain screen saves the peak strain and its ratio to the yield strain, so the yield strain follows from both.
        limit = np.median([max(abs(float(r["tension_strain"])), abs(float(r["compression_strain"]))) / float(r["yield_ratio"]) for r in strained])
        names, channels, data = run["members"].group("WALL")
        edges = [channels.index("first_vertical_strain"), channels.index("last_vertical_strain")]
        put("WALL", len(names), run["members"].time, (abs(np.asarray(data[:, :, edges])).max(axis=2) >= limit).T)
    laws = run["data"] / "Buckling_Braces.json"
    if braces is not None and laws.is_file():
        some = json.loads(laws.read_text(encoding="utf-8"))["braces"]
        force = [braces[f"B{b['source']}_N_kN"] for b in some]
        put("STEEL BRACE", len(some), braces["time_s"], [(n >= b["yield_kN"]) | (-n >= b["buckling_kN"]) for n, b in zip(force, some)])
    return found


def half_cycles(movement, force):
    """[largest movement, largest force] of every half cycle, both without sign. A half cycle ends where the movement changes sign.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    size = min(len(movement), len(force))      # the two files of a run that still goes can differ by some steps
    movement, force = movement[:size], force[:size]
    side = np.sign(movement)
    kept = np.maximum.accumulate(np.where(side != 0, np.arange(len(side)), 0))      # a step at zero stays with the half cycle before it
    cuts = [0, *(np.flatnonzero(np.diff(side[kept]) * side[kept][:-1]) + 1), len(side)]
    return np.array([(abs(movement[i:j]).max(), abs(force[i:j]).max()) for i, j in zip(cuts[:-1], cuts[1:])])


def _base_moment(run, axis):
    moment = run["forces"][f"S1_total_M{'Y' if axis == 'X' else 'X'}_kNm"]
    return moment - moment[0]


def softening(run):
    """{axis: [roof movement (m), base moment (kNm)]} of the half cycles that move the roof further than all before them.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    out = {}
    for a in AXES:
        rows = half_cycles(run["disp"][a][-1], _base_moment(run, a))
        out[a] = rows[rows[:, 0] >= np.maximum.accumulate(rows[:, 0])]
    return out


def stiffness_left(curve):
    """Base moment per roof movement at the largest movement, as a share of the same in the first larger half cycle.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    curve = curve[curve[:, 0] >= FIRST_CYCLE * curve[-1, 0]]
    return float(curve[-1, 1] / curve[-1, 0] / (curve[0, 1] / curve[0, 0])) if len(curve) and curve[0].all() else None


def at_time(run, second):
    """Index of the saved building step at a time. [REF docs/source/components/nonlinear_time_history/result_book.py.md]"""
    return min(int(np.searchsorted(run["time"], second - 1e-9)), len(run["time"]) - 1)


def _hysteresis(run):
    fig, axes = _figure()
    found = first_yield(run)
    marked = [(colour, title, found[c][1][0]) for colour, (c, title) in zip(COLOURS[1:], YIELD_ORDER) if c in found and len(found[c][1])]
    for ax, a in zip(axes, AXES):
        moved, shear = 1000 * run["disp"][a][-1], run["shear"][a] / 1000
        ax.plot(moved, shear, color=PALE if marked else COLOURS[0], linewidth=0.9, label=f"Base shear and roof displacement {a}")
        steps = [at_time(run, second) for _, _, second in marked]
        for number, (k, (colour, title, second)) in enumerate(zip(steps, marked)):
            size = 8 + 6 * steps[number + 1:].count(k)      # two types that yield in the same step show as rings
            ax.plot(moved[k], shear[k], "o", markersize=size, color=colour, markeredgecolor="white", markeredgewidth=1.2, label=f"{title}, first at {second:.1f} s")
        ax.set(xlabel=f"Roof displacement {a} (mm)", ylabel=f"Base shear {a} (MN)")
        for mark in ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="lower right").legend_handles[1:]:
            mark.set_markersize(8)
    return fig


def _softening(run):
    if run["forces"] is None:
        return None
    fig, axes = _figure(2, 2, (9.2, 6.6))
    for col, a in enumerate(AXES):
        roof = run["disp"][a][-1]
        for row, (force, label) in enumerate(((run["shear"][a] / 1e3, "Largest base shear (MN)"), (_base_moment(run, a) / 1e6, "Largest base moment (GN·m)"))):
            ax, rows = axes[2 * row + col], half_cycles(roof, force)
            far = rows[rows[:, 0] >= np.maximum.accumulate(rows[:, 0])]
            ax.plot(1000 * rows[:, 0], rows[:, 1], "o", markersize=4, color=PALE, label="Every half cycle")
            ax.plot(1000 * far[:, 0], far[:, 1], "-o", color=COLOURS[0], linewidth=2, markersize=5, label="Further than all before")
            ax.set(xlabel=f"Largest roof displacement {a} (mm)", ylabel=label, xlim=(0, None), ylim=(0, None))
            _legend(ax, loc="lower right")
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
        axes[0].plot(1000 * stroke, force, color=COLOURS[0], linewidth=0.9, label=f"Damper {tag}, largest force {abs(force).max():,.0f} kN")
        axes[1].plot(np.gradient(stroke, time), force, color=COLOURS[0], linewidth=0, marker=".", markersize=2.5, label=f"Damper {tag}, every saved step")
        axes[0].set(xlabel="Damper displacement (mm)", ylabel="Damper force (kN)", title=f"Damper {tag}, highest force")
        axes[1].set(xlabel="Damper velocity from displacement (m/s)", ylabel="Damper force (kN)")
        axes[0].title.set(color=INK, fontsize=9)
    for ax in axes:
        _legend(ax, loc="upper left")
    return fig


def _damper_peaks(run):
    if not run["dampers"]:
        return None
    fig, axes = _figure(1, 2)
    place = np.arange(1, len(run["dampers"]) + 1)
    axes[0].bar(place, [abs(d[3]).max() for d in run["dampers"]], color=COLOURS[0], width=0.7, label="Largest force of each damper")
    axes[1].bar(place, [1000 * abs(d[2]).max() for d in run["dampers"]], color=COLOURS[1], width=0.7, label="Largest displacement of each damper")
    axes[0].set(ylabel="Peak force (kN)", xlabel="Damper number")
    axes[1].set(ylabel="Peak displacement (mm)", xlabel="Damper number")
    for ax in axes:
        ax.margins(y=.2)
        _legend(ax, loc="upper left", ncols=2)
    return fig


def _energy(run):
    e = run["energy"]
    if e is None:
        return None
    fig, (ax,) = _figure(1)
    for colour, (name, label) in zip(COLOURS, ENERGY):
        if name in e and abs(e[name]).max() > 0:
            ax.plot(e["time_s"], e[name] / 1000, color=colour, linewidth=1.8, label=label)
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
    _legend(ax)
    return fig


def _beam_rotation(run):
    rows = [(int(r["storey"].lower().replace("story", "")), float(r["hinge_rotation_rad"])) for r in run["beam_checks"]]
    lowest = min((1000 * float(r["plateau_rad"]) for r in run["beam_checks"]), default=None)
    limits = [] if lowest is None else [(f"Strength loss starts from {lowest:.0f} mrad", lowest)]
    return _by_storey(rows, "Highest beam", "Coupling-beam hinge rotation (mrad)", 1000, limits)


def _beam_loop(run):
    b = run["beams"]
    if b is None:
        return None
    names = [n[:-len("_slip_m")] for n in b if n.endswith("_slip_m")]
    worst = max(names, key=lambda n: abs(b[n + "_slip_m"]).max())
    fig, (ax,) = _figure(1)
    ax.plot(1000 * b[worst + "_slip_m"], b[worst + "_V_kN"], color=COLOURS[0], linewidth=0.9, label=f"Coupling beam {worst[1:]}, shear hinge")
    ax.set(xlabel="Mid-span slip (mm)", ylabel="Shear (kN)", title=f"Coupling beam {worst[1:]}, largest slip")
    ax.title.set(color=INK, fontsize=9)
    _legend(ax, loc="upper left")
    return fig


def _pier_shear(run):
    checks = [r for r in run["pier_checks"] if r["stress_ratio"]]
    if not checks:
        return None
    fig, (ax,) = _figure(1)
    ax.plot([float(r["stress_ratio"]) for r in checks], [float(r["z_min_m"]) for r in checks], color=COLOURS[0], linewidth=0,
            marker="o", markersize=4, label="One wall pier")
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
        ax.plot(1000 * np.sort(data[2][:, ends].max(axis=1))[::-1], color=COLOURS[0], linewidth=2, label=f"{label}s of the whole building")
        ax.set(xlabel=f"{label}s, highest first", ylabel="Peak plastic rotation (mrad)")
        _legend(ax, loc="upper right")
    return fig


def _yielded(run):
    """Share of the members of each storey whose bars or core passed a strain limit."""
    if not run["state_counts"]:
        return None
    fig, axes = _figure()
    for ax, (label, names) in zip(axes, (("Members with yielded steel (%)", (member_states.YIELDED, member_states.CRUSHED)),
                                         ("Members past the core strain limit (%)", (member_states.CRUSHED,)))):
        for colour, (category, title) in zip(COLOURS, MEMBERS):
            rows = [r for r in run["state_counts"] if r["category"] == category]
            ax.plot([100 * sum(int(r[n]) for n in names) / int(r["members"]) for r in rows], [int(r["storey"]) for r in rows],
                    color=colour, linewidth=2, label=title)
        ax.set(xlabel=label, ylabel="Storey", ylim=(0.5, None), xlim=(0, max(1.0, ax.get_xlim()[1])))
        _legend(ax, loc="best")
    return fig


def _yield_sequence(run):
    found = first_yield(run)
    if not found:
        return None
    fig, (ax,) = _figure(1)
    for colour, (category, title) in zip(COLOURS[1:], YIELD_ORDER):
        if category in found:
            total, when = found[category]
            ax.step([0, *when, run["time"][-1]], [0, *(100 * np.arange(1, len(when) + 1) / total), 100 * len(when) / total],
                    where="post", color=colour, linewidth=2, label=f"{title}, {len(when)} of {total:,}")
    ax.set(xlabel="Time (s)", ylabel="Members past yield (%)", ylim=(0, max(1.0, ax.get_ylim()[1])))
    _legend(ax, loc="best")
    return fig


def _member_loop(run, category, label):
    """Moment against chord rotation at the member end with the widest swing, both bending directions for a column."""
    if run["members"] is None or not len(run["members"].time):
        return None
    try:
        names, channels, data = run["members"].group(category)
    except KeyError:
        return None
    ends_of = {a: [channels.index(f"theta_{a}_{e}") for e in "IJ"] for a in ("y", "z") if f"theta_{a}_I" in channels}
    axes_of = [a for a, ends in ends_of.items() if np.ptp(data[:, :, ends], axis=0).max() > NO_ROTATION]
    if not axes_of:
        return None         # the elastic tower saves no rotations
    fig, axes = _figure(len(axes_of))
    for ax, a in zip(axes, axes_of):
        ends = ends_of[a]
        swing = np.ptp(data[:, :, ends], axis=0)        # the range leaves out the rotation under gravity
        member, end = np.unravel_index(swing.argmax(), swing.shape)
        ax.plot(1000 * data[:, member, ends[end]], data[:, member, channels.index(f"M{a.upper()}_{'IJ'[end]}")], color=COLOURS[0], linewidth=0.9, label=f"{label} {names[member]}, this earthquake")
        ax.set(xlabel="Chord rotation (mrad)", ylabel=f"Moment M{a} (kN·m)", title=f"{label} {names[member]}, end {'IJ'[end]}, widest rotation range")
        ax.title.set(color=INK, fontsize=9)
        _legend(ax, loc="upper left")
    return fig


def _beam_member_loop(run):
    return _member_loop(run, "BEAM", "Beam")


def _column_loop(run):
    return _member_loop(run, "COLUMN", "Column")


def _wall_strain(run):
    if run["members"] is None or not len(run["members"].time):
        return None
    try:
        names, channels, data = run["members"].group("WALL")
    except KeyError:
        return None
    edges = np.array(data[:, :, [channels.index("first_vertical_strain"), channels.index("last_vertical_strain")]])
    fig, (ax,) = _figure(1)
    for colour, label, pick in ((COLOURS[0], "Largest tension", edges.max(axis=0)), (COLOURS[1], "Largest compression", -edges.min(axis=0))):
        wall, side = np.unravel_index(pick.argmax(), pick.shape)
        ax.plot(run["members"].time, 1000 * edges[:, wall, side], color=colour, linewidth=1.2, label=f"{label}, wall element {names[wall]}")
    ax.set(xlabel="Time (s)", ylabel="Vertical strain at the wall edge (‰)")
    _legend(ax)
    return fig


def _pier_path(run):
    if run["members"] is None or not len(run["members"].time):
        return None
    try:
        names, _, data = run["members"].group("PIER")
    except KeyError:
        return None
    fig, axes = _figure()
    for ax, a in zip(axes, AXES):
        own = [k for k, n in enumerate(names) if n.startswith(a)]
        if not own:
            continue
        values = np.array(data[:, own])
        k = int(abs(values[:, :, 2]).max(axis=0).argmax())
        ax.plot(values[:, k, 2] / 1000, values[:, k, 1] / 1000, color=COLOURS[0], linewidth=0.9, label="Path during the earthquake")
        ax.set(xlabel="In-plane moment (MN·m)", ylabel="Axial force, compression positive (MN)", title=f"{names[own[k]]} m")
        ax.title.set(color=INK, fontsize=8)
        _legend(ax, loc="best")
    return fig


def _floor_spectra(run):
    """5 % damped spectra of the floor accelerations. [REF docs/source/components/response_spectrum/site_spectrum_and_scaling.py.md]"""
    from components.response_spectrum.site_spectrum_and_scaling import response_spectrum_5pct

    time = run["time"]
    if len(time) < 20:
        return None
    step = float(np.median(np.diff(time)))
    even, periods = np.arange(time[0], time[-1], step), np.geomspace(max(0.05, 5 * step), 5.0, 60)
    fig, axes = _figure()
    for ax, a in zip(axes, AXES):
        for colour, share in zip(COLOURS, (0.25, 0.5, 1.0)):
            k = max(1, round(share * run["storeys"]))
            motion = np.interp(even, time, run["accel"][a][k - 1]) / GRAVITY_M_S2
            ax.plot(periods, response_spectrum_5pct(motion, step, periods), color=colour, linewidth=1.8,
                    label="Roof" if k == run["storeys"] else f"Floor {k}")
        ax.set(xlabel="Period (s)", ylabel=f"Spectral acceleration {a} (g), 5 % damping", ylim=(0, None), xlim=(0, None))
        _legend(ax)
    return fig


def _residual(run):
    if not run["complete"]:
        return None
    return _profile({"Residual": {a: 100 * run["residual"][a] for a in AXES}}, f"Mean drift of the last {RESIDUAL_S:g} s (%)")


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
    ("17_Residual_Drift", "Residual drift after a full record", _residual),
    ("18_Yielded_Members", "Members past yield and past the core strain limit", _yielded),
    ("19_Yield_Sequence", "Order in which the members yield", _yield_sequence),
    ("20_Beam_Loop", "Moment and rotation of the beam with the widest rotation range", _beam_member_loop),
    ("21_Column_Loop", "Moment and rotation of the column with the widest rotation range", _column_loop),
    ("22_Wall_Edge_Strain", "Vertical strain at the wall edges", _wall_strain),
    ("23_Pier_Force_Path", "Axial force and moment of the pier with the largest moment", _pier_path),
    ("24_Floor_Spectra", "Floor response spectra", _floor_spectra),
    ("25_Softening", "Base shear and base moment against the largest roof displacement of every half cycle", _softening),
)


def _title(run):
    p, r = run["plan"], run["result"]
    word = ("run not finished" if r["status"] == "NOT_FINISHED" else
            "run stopped early" if r["status"].startswith(("FAILED", "STOPPED")) else "trial")
    start = p.get("start_s") or 0.0
    seconds = f"{start:g} to {start + run['time'][-1]:g} s of the record" if start else f"first {run['time'][-1]:g} s only"
    part = "full record" if run["complete"] else f"{word}, {seconds}"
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
    """Write the result book of one run and return its folder. An unfinished run is named so on every figure.

    [REF docs/source/components/nonlinear_time_history/result_book.py.md]
    """
    run = load_run(folder)
    own = target is None
    target = _fresh(target or _next(report_folder.home(run["folder"]), FOLDER))
    drawn, missing = [], []
    for name, title, draw in FIGURES:
        fig = draw(run)
        drawn.append((name, title, fig)) if fig is not None else missing.append(title)
    _publish(target, drawn, _title(run))
    columns = {}
    for a in AXES:
        columns.update({f"drift_{a}": run["drift"][a], f"end_drift_{a}": run["end_drift"][a],
                        **({f"residual_drift_{a}": run["residual"][a]} if run["complete"] else {}),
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
    if run["energy"] is not None:
        with (target / "Energy_By_Part.csv").open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(run["energy"])
            writer.writerows(zip(*run["energy"].values()))
    atomic_json(target / "Result_Book.json", dict(
        run=_title(run), status=run["result"]["status"], figures=[n for n, _, _ in drawn], missing_data_for=missing,
        peak_drift={a: float(run["drift"][a].max()) for a in AXES},
        peak_base_shear_kN={a: float(abs(run["shear"][a]).max()) for a in AXES}, scope=SCOPE,
        design_acceptance="NOT_VERIFIED"))
    if own:
        report_folder.refresh(run["folder"])
    return target


def latest_book(folder):
    """The newest result book of a run, or None. [REF docs/source/components/nonlinear_time_history/result_book.py.md]"""
    places = {Path(folder), report_folder.home(folder)} if (Path(folder) / "Inputs.json").is_file() else {Path(folder)}
    books = sorted((p for place in places for p in place.glob(f"{FOLDER}*/Result_Book.pdf")), key=lambda p: p.stat().st_mtime_ns)
    return books[-1].parent if books else None


def _compare_loops(runs):
    fig, axes = _figure(len(runs), 2, (max(9.2, 2.2 * len(runs)), 5.4))
    far = 1000 * max(abs(r["disp"][a][-1]).max() for r in runs.values() for a in AXES)
    high = max(abs(r["shear"][a]).max() for r in runs.values() for a in AXES) / 1000
    for col, (name, run) in enumerate(runs.items()):
        for row, a in enumerate(AXES):
            ax = axes[row * len(runs) + col]
            ax.plot(1000 * run["disp"][a][-1], run["shear"][a] / 1000, color=COLOURS[0], linewidth=0.6)
            ax.set(xlim=(-1.05 * far, 1.05 * far), ylim=(-1.05 * high, 1.05 * high))
            ax.set_title(f"{name}, direction {a}", fontsize=9, color=INK)
            ax.locator_params(axis="x", nbins=4)
            if row:
                ax.set_xlabel("Roof displacement (mm)")
            if not col:
                ax.set_ylabel("Base shear (MN)")
    return fig


def _compare_softening(curves):
    fig, axes = _figure()
    for ax, a in zip(axes, AXES):
        for colour, (name, curve) in zip(COLOURS, curves.items()):
            ax.plot(1000 * curve[a][:, 0], curve[a][:, 1] / 1e6, "-o", color=colour, linewidth=2, markersize=4, label=name)
        ax.set(xlabel=f"Largest roof displacement {a} (mm)", ylabel="Largest base moment (GN·m)", xlim=(0, None), ylim=(0, None))
    _legend(axes[0], loc="best")
    return fig


def _compare_yielding(found):
    """Share of the members past yield and the time of the first one, by layout and member type."""
    from matplotlib.colors import LinearSegmentedColormap

    fig, (ax,) = _figure(1, 1, (9.2, 3.8))
    share = np.array([[100 * len(f[c][1]) / f[c][0] if c in f else np.nan for f in found.values()] for c, _ in YIELD_ORDER])
    ax.grid(False)
    ax.imshow(np.ma.masked_invalid(share), cmap=LinearSegmentedColormap.from_list("share", ("#eaf2fc", COLOURS[0], "#0f3d73")), vmin=0, vmax=100, aspect="auto")
    for (row, col), value in np.ndenumerate(share):
        when = found[list(found)[col]].get(YIELD_ORDER[row][0], (0, ()))[1]
        text = "none in layout" if np.isnan(value) else f"{value:.0f} %\nfrom {when[0]:.1f} s" if len(when) else "0 %"
        ax.text(col, row, text, ha="center", va="center", fontsize=8, color="white" if value > 45 else INK)
    ax.set_xticks(range(len(found)), list(found))
    ax.set_yticks(range(len(YIELD_ORDER)), [title for _, title in YIELD_ORDER])
    ax.tick_params(length=0, labelsize=9)
    ax.spines[:].set_visible(False)
    return fig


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
    later = dict(hinge_stiffness=1., hinge_pinching="NONE", beam_axial=1.)      # settings that older runs do not name, with the value they had
    keys = {name: (*(r["plan"].get(k) for k in settings), *(r["plan"].get(k, v) for k, v in later.items()), round(float(r["time"][-1]), 6))
            for name, r in runs.items()}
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
    figures.append(("06_Base_Shear_Roof_Comparison", "Base shear against roof displacement by layout", _compare_loops(runs)))
    curves = {n: softening(r) for n, r in runs.items() if r["forces"] is not None}
    if len(curves) == len(runs):
        figures.append(("07_Softening_Comparison", "Base moment against the largest roof displacement by layout", _compare_softening(curves)))
    found = {n: first_yield(r) for n, r in runs.items()}
    if all(found.values()):
        figures.append(("08_Yielding_Comparison", "Members past yield and time of the first one, by layout", _compare_yielding(found)))
    _publish(target, figures, _title(first))
    with (target / "Layout_Comparison.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("layout", "dampers", "drift_X_percent", "drift_Y_percent", "drift_limit_percent", "base_shear_X_kN",
                         "base_shear_Y_kN", "roof_X_mm", "roof_Y_mm", "damper_force_kN", "damper_stroke_mm", "input_energy_kJ", "damper_energy_kJ", "residual_drift_X_percent", "residual_drift_Y_percent",
                         *(f"{t.lower()}_{s}" for _, t in MEMBERS for s in ("yielded", "past_core_strain")),
                         *(f"{t.lower().replace(' ', '_')}_{s}" for _, t in YIELD_ORDER for s in ("past_yield", "first_yield_s")),
                         *(f"stiffness_left_{a}_percent" for a in AXES), "run"))
        for name, r in runs.items():
            writer.writerow((name, len(r["dampers"]), *(100 * float(r["drift"][a].max()) for a in AXES), limit,
                             *(float(abs(r["shear"][a]).max()) for a in AXES),
                             *(1000 * float(abs(r["disp"][a][-1]).max()) for a in AXES),
                             max((float(abs(d[3]).max()) for d in r["dampers"]), default=""),
                             max((1000 * float(abs(d[2]).max()) for d in r["dampers"]), default=""),
                             *(float(r["energy"][n][-1]) if r["energy"] is not None else "" for n in ("input_kJ", "dampers_kJ")),
                             *(100 * float(r["residual"][a].max()) if r["complete"] else "" for a in AXES),
                             *(sum(int(row[n]) for row in r["state_counts"] if row["category"] == c) if r["state_counts"] else ""
                               for c, _ in MEMBERS for n in (member_states.YIELDED, member_states.CRUSHED)),
                             *(v for c, _ in YIELD_ORDER for v in ((len(found[name][c][1]), float(found[name][c][1][0]) if len(found[name][c][1]) else "")
                                                                   if c in found[name] else ("", ""))),
                             *(100 * (stiffness_left(curves[name][a]) or 0) if name in curves else "" for a in AXES), r["folder"].name))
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
