"""Size of the fluid viscous dampers on the present buildings of M0 to M6.

The study takes the vibration modes of each saved layout after gravity with P-Delta and cracked members, with the braces taken out
where dampers replace them. It then runs all eight earthquake pairs over their full length with the real force law of the dampers,
F = Cd v^alpha in series with the stiffness K. Beams, columns, walls and braces stay elastic, so the nonlinear building runs must
confirm the result. NBC 105:2025 has no damper rule. The margins and the rating come from damper_sizing and are project assumptions.
[REF docs/source/components/sections/fvd_building_sizing.py.md]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from components.sections import damper_sizing

MODES = 96
STEP_S = .0025                                  # inner step of the integration; a record step is divided into these
FACTORS = (.85, 1., 1.15)                       # spread of the damper constant between devices, temperature and age
SIZES = (4400, 4800, 5000, 5200, 5471, 5800)    # tested Cd in kN(s/m)^0.4
DAMPED = ("M2", "M4", "M6")
FOLDER = "FVD_Sizing"                           # saved modes of the layouts, beside M0 to M6


# --- modes of one saved layout -------------------------------------------------------------------------------------------------

def sizing_links(case, layout):
    """Read the link locations for the elastic sizing sweep without qualifying a device.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    from components.model.common_sections import CASES
    from components.model.damper_hosts import trial_hosts
    from components.nonlinear_time_history import damped_outrigger as runner
    from components.ui.opensees_studio_inputs import _identity
    from components.ui.studio_device_workflow import _receipt

    config = json.loads(case.config_path.read_bytes())
    scope = config.get("member_scope", {})
    depth650 = scope.get("study") in CASES            # both studies replace every assigned brace of M2, M4 and M6 by a proposed damper
    name = layout["variant"]
    if layout != config["outrigger_layout"] or (depth650 and (
            scope.get("layout") != name or layout.get("damped") != (name in DAMPED))):
        raise ValueError("FVD layout differs from the saved case.")
    if not layout.get("damped"):
        return []
    review = json.loads(_receipt(case).read_bytes())
    if not depth650 or review.get("grid") != []:
        return runner.select_devices(case, review)

    # The first sizing sweep has no eligible constant yet. Use the released geometry
    # only here. Full-record selection must still pass the ordinary sizing grid.
    card = damper_card()
    if (review.get("active") is not False or review.get("identity") != _identity(case)
            or review.get("layout") != name or review.get("selected") != card):
        raise ValueError("Depth650 sizing needs the inactive proposal for this model and configuration.")
    hosts = trial_hosts(case.root, case.model_sha256, case.config_sha256, config)
    legs = review["proposed"]
    if not hosts or sorted(str(d["source_frame"]) for d in legs) != sorted(hosts):
        raise ValueError("The proposed FVD legs must replace each assigned brace once.")
    runner._verify_nominated_locations(case, name, legs)
    if len(runner.host_element_tags(case.payload, legs)) != len(legs):
        raise ValueError("Expected one brace element per FVD leg.")
    links = []
    for n, leg in enumerate(legs, 1):
        p = leg["parameters"]
        if any(p.get(k) != v for k, v in card.items()) or p.get("LGap", 0) != 0:
            raise ValueError("The proposed FVD parameters differ from the common sizing card.")
        i, j = leg["node_i"], leg["node_j"]
        if any(type(tag) is not int or str(tag) not in case.payload["nodes"] for tag in (i, j)) or i == j:
            raise ValueError("FVD endpoints must be distinct nodes of the assembled layout.")
        links.append(dict(leg, kind="FVD", tag=runner.DEVICE_TAG_BASE + n, nominal_cd=card["Cd"], cd_factor=1.))
    return links


def modal_basis(export, target, *, modes=MODES):
    """Save the modes of one layout with the movement of every floor and damper leg. Needs a process of its own.

    [REF NBC105-2025 §8.1.1.3, printed p. 42 (P-Delta)] [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    import openseespy.opensees as ops

    from components.gravity.solver_stack import run_gravity_stage
    from components.model.assembly import build_complete_model
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.nonlinear_time_history.damped_outrigger import host_element_tags
    from components.shared.eigen_solver import solve_eigen
    from components.ui.opensees_studio_case import load_case

    case, target = load_case(Path(export)), Path(target)
    layout = json.loads(case.config_path.read_bytes())["outrigger_layout"]
    links = sizing_links(case, layout)
    target.mkdir(parents=True, exist_ok=True)
    os.environ.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE")
    native = build_complete_model(case.root, limit_state="ULS", preload=False, element_map_output=target / "Element_Map.json", damper_hosts="KEEP")
    if native["geometric_transformation"] != "PDelta":
        raise ValueError("The modes need P-Delta transformations.")
    hosts = host_element_tags(case.payload, links) if links else []
    for tag in hosts:
        ops.remove("element", tag)
    gravity = run_gravity_stage(ops, sorted(PROJECT_PRIMARY_32), native["applied_vertical_load_kN"], model_nodes=ops.getNodeTags(),
                                nsteps=10, system="UmfPack")
    if not gravity["gravity_frozen"]:
        raise RuntimeError("Gravity did not freeze.")
    periods = 2 * np.pi / np.sqrt(np.asarray(solve_eigen(ops, modes)))
    tags = ops.getNodeTags()
    at = {n: i for i, n in enumerate(tags)}
    mass, xyz = (np.array([read(n) for n in tags]) for read in (ops.nodeMass, ops.nodeCoord))
    floors = sorted(case.payload["diaphragms"], key=lambda f: f["master_xyz"][2])
    masters = [at[f["master_tag"]] for f in floors]
    foot, top = ([at[leg[k]] for leg in links] for k in ("node_i", "node_j"))
    line = (xyz[top] - xyz[foot]) / np.linalg.norm(xyz[top] - xyz[foot], axis=1)[:, None] if links else np.zeros((0, 3))
    gammas, shapes, axial = [], [], []
    for mode in range(1, modes + 1):
        phi = np.array([ops.nodeEigenvector(n, mode) for n in tags])
        phi /= np.sqrt((mass * phi * phi).sum())
        gammas.append((mass[:, :2] * phi[:, :2]).sum(0))
        shapes.append(phi[masters])
        axial.append(((phi[top, :3] - phi[foot, :3]) * line).sum(1) if links else np.zeros(0))
    ops.wipe()
    plan = [np.array([case.payload["nodes"][str(n)] for n in f["slave_node_tags"] if str(n) in case.payload["nodes"]])[:, :2] for f in floors]
    total = mass[:, :2].sum(0)
    share = 100 * np.square(gammas).sum(0) / total
    if share.min() < 90:
        raise ValueError(f"{modes} modes hold only {share.min():.1f}% of the mass.")
    np.savez(target / "Modes.npz", periods=periods, gammas=gammas, shapes=np.array(shapes), axial=np.array(axial).T.reshape(len(links), modes),
             floor_xyz=[f["master_xyz"] for f in floors], bounds=[[p.min(0), p.max(0)] for p in plan], base_z=case.payload["base_z_m"], mass=total, pct=share)
    (target / "Basis.json").write_text(json.dumps(dict(
        layout=layout["variant"], storeys=layout.get("storeys"), model_sha256=case.model_sha256, config_sha256=case.config_sha256, links=links,
        braces_left_out=len(hosts), modes=modes, mass_percent=share.tolist(), first_periods_s=periods[:3].tolist())), encoding="utf-8")
    return target


def load_basis(folder, *, model_sha256=None):
    """Read saved modes and refuse those of another model. [REF docs/source/components/sections/fvd_building_sizing.py.md]"""
    folder = Path(folder)
    info = json.loads((folder / "Basis.json").read_bytes())
    if model_sha256 and info["model_sha256"] != model_sha256:
        raise ValueError(f"The saved modes of {info['layout']} belong to another model.")
    with np.load(folder / "Modes.npz") as saved:
        return dict({k: np.ascontiguousarray(saved[k]) if saved[k].ndim else saved[k] for k in saved}, **info)


def _study_basis(case, folder):
    """A changed proposal can leave the model hash unchanged. Check the links before reuse."""
    basis = load_basis(folder, model_sha256=case.model_sha256)
    from components.model.common_sections import CASES

    config = json.loads(case.config_path.read_bytes())
    if config.get("member_scope", {}).get("study") in CASES:
        layout = config["outrigger_layout"]
        links = sizing_links(case, layout)
        if (basis.get("config_sha256") != case.config_sha256 or basis.get("layout") != layout["variant"]
                or basis.get("links") != links or basis.get("braces_left_out") != len(links)
                or basis.get("modes") != MODES or basis["axial"].shape != (len(links), MODES)):
            raise ValueError("The saved modal basis does not match the Depth650 layout and FVD schedule.")
    return basis


# --- response ------------------------------------------------------------------------------------------------------------------

def _edge_shapes(basis):
    """Storey drift ratio of every mode: mode × direction × storey × plan edge."""
    from components.nonlinear_time_history.damped_outrigger import _edge_drifts

    heights = np.diff(basis["floor_xyz"][:, 2], prepend=float(basis["base_z"]))
    return np.array([[_edge_drifts(p, axis, basis["bounds"], basis["floor_xyz"], heights) for axis in (0, 1)] for p in basis["shapes"]])


def respond(basis, ground, dt, card, *, factor=1., step=STEP_S):
    """Largest response of one layout under one pair of ground accelerations in m/s2 (columns X and Y).

    [REF tools/kobe_recovery/layout_kernel.py.md]
    """
    from tools.kobe_recovery import layout_kernel

    legs, modes = basis["axial"].shape
    omega, inner = 2 * np.pi / basis["periods"], max(1, round(dt / step))
    history, force, stroke, speed, work, _, _, error, supplied = layout_kernel.integrate(
        np.ascontiguousarray(ground, dtype=float), dt, inner, omega, basis["gammas"], basis["axial"], np.full(legs, float(card["K"])),
        np.full(legs, card["Cd"] * factor))
    q, v, f = history[:, :modes], history[:, modes:2 * modes], history[:, 2 * modes:]
    shapes = _edge_shapes(basis)
    drift = np.abs(q @ shapes.reshape(modes, -1)).max(0).reshape(shapes.shape[1:]).max(axis=2)
    base = np.abs((q * omega ** 2 + v * .05 * omega + f @ basis["axial"]) @ basis["gammas"]).max(0)
    found = dict(force=force, stroke=stroke, speed=speed, energy=work, drift=drift, base=base,
                 roof=np.abs(q @ basis["shapes"][:, -1, :2]).max(0), energy_error=error / supplied)
    if not all(np.isfinite(x).all() for x in found.values()) or found["energy_error"] > 1e-3:
        raise RuntimeError("The integration lost energy balance. Use a smaller step.")
    return found


def _one(job):
    """One layout, earthquake, orientation and damper constant in a worker."""
    folder, event, orientation, records, cd, factor = job
    basis = load_basis(folder)
    if cd is None:
        basis["axial"] = basis["axial"][:0]
    waves = [np.loadtxt(r["samples_path"]) for r in (records if orientation == "XY" else records[::-1])]
    from components.nbc105.constants import GRAVITY_M_S2
    n = min(map(len, waves))
    card = dict(damper_card(), Cd=cd or 1.)
    got = respond(basis, np.column_stack([w[:n] for w in waves]) * GRAVITY_M_S2, records[0]["dt"], card, factor=factor)
    return dict(layout=basis["layout"], cd=cd, factor=factor, event=event, orientation=orientation, legs=len(got["force"]),
                force_kN=float(got["force"].max(initial=0)), speed_m_s=float(got["speed"].max(initial=0)), stroke_mm=1e3 * float(got["stroke"].max(initial=0)),
                energy_kJ=float(got["energy"].sum()), roof_X_mm=1e3 * float(got["roof"][0]), roof_Y_mm=1e3 * float(got["roof"][1]),
                base_X_MN=float(got["base"][0]) / 1e3, base_Y_MN=float(got["base"][1]) / 1e3, energy_error=float(got["energy_error"]),
                **{f"drift_{a}_percent": 100 * float(got["drift"][i].max()) for i, a in enumerate("XY")},
                **{f"storey_{a}": int(got["drift"][i].argmax()) + 1 for i, a in enumerate("XY")})


def damper_card():
    """K, Cd and alpha of one leg from the common sections of the project. [REF docs/source/components/model/common_sections.py.md]"""
    from components.model.common_sections import DAMPER

    return dict(DAMPER)


# --- design values and choice --------------------------------------------------------------------------------------------------

def demands(rows):
    """One row per layout and size: the largest force and stroke of all runs with the margins of the project, against the rating.

    [REF docs/source/components/sections/damper_sizing.py.md]
    """
    found = []
    for layout, cd in sorted({(r["layout"], r["cd"]) for r in rows if r["cd"]}):
        mine = [r for r in rows if (r["layout"], r["cd"]) == (layout, cd)]
        card = dict(damper_card(), Cd=cd)
        force, stroke = max(r["force_kN"] for r in mine), max(r["stroke_mm"] for r in mine)
        hard, plain = max(mine, key=lambda r: r["speed_m_s"]), [r for r in mine if r["factor"] == 1]
        design = max(force, damper_sizing.PROPERTY_MARGIN * cd * (damper_sizing.SPEED_SCENARIO * hard["speed_m_s"]) ** card["alpha"])
        travel = damper_sizing.SPEED_SCENARIO * stroke + damper_sizing.ALLOWANCE
        drift = [max(r["drift_X_percent"], r["drift_Y_percent"]) for r in plain]
        found.append(dict(
            layout=layout, cd=cd, legs=mine[0].get("legs"), runs=len(mine), records=len({r["event"] for r in mine}), peak_force_kN=force, peak_speed_m_s=hard["speed_m_s"],
            peak_stroke_mm=stroke, event=hard["event"], orientation=hard["orientation"], design_force_kN=design, design_stroke_mm=travel,
            force_use=design / damper_sizing.FORCE_LIMIT, stroke_use=travel / damper_sizing.STROKE_LIMIT, max_drift_percent=max(drift), mean_drift_percent=float(np.mean(drift)),
            passes=design <= damper_sizing.FORCE_LIMIT and travel <= damper_sizing.STROKE_LIMIT))
    return found


def choose(table):
    """The size that passes in every layout and leaves the smallest drift; the smaller size if two are equal.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    layouts, fit = {r["layout"] for r in table}, []
    for cd in sorted({r["cd"] for r in table}):
        mine = [r for r in table if r["cd"] == cd]
        if {r["layout"] for r in mine} == layouts and all(r["passes"] for r in mine):
            fit.append(dict(cd=cd, max_drift_percent=max(r["max_drift_percent"] for r in mine)))
    if not fit:
        raise ValueError("No tested size passes in every layout.")
    return min(fit, key=lambda r: (round(r["max_drift_percent"], 6), r["cd"]))


def steel_braces(payload, links):
    """{storey: number of steel braces} that stay in the building beside the dampers.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    floors, hosts, found = sorted(f["master_xyz"][2] for f in payload["diaphragms"]), {str(leg["source_frame"]) for leg in links}, {}
    for frame in payload["frames"]:
        if frame["category"] == "BRACE" and str(frame["object"]) not in hosts:
            top = max(payload["nodes"][str(n)][2] for n in frame["nodes"])
            storey = min(range(len(floors)), key=lambda i: abs(floors[i] - top)) + 1
            found[storey] = found.get(storey, 0) + 1
    return dict(sorted(found.items()))


def layout_rows(rows, bases, cd):
    """One row per layout with its largest elastic response, with the chosen dampers and without any.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    found, words = [], lambda storeys: " and ".join(map(str, sorted(storeys))) or "–"
    for layout, info in sorted(bases.items()):
        mine = [r for r in rows if r["layout"] == layout and r["factor"] == 1]
        own = [r for r in mine if r["cd"] == (cd if info["links"] else None)]
        bare = [r for r in mine if r["cd"] is None]
        top = lambda key, source=own: max(r[key] for r in source)
        found.append(dict(layout=layout, legs=len(info["links"]), storeys=words({leg["storey"] for leg in info["links"]}),
                          braces=sum(info["braces"].values()), brace_storeys=words(info["braces"]),
                          first_period_s=info["first_periods_s"][0], drift_X_percent=top("drift_X_percent"), drift_Y_percent=top("drift_Y_percent"),
                          roof_mm=max(top("roof_X_mm"), top("roof_Y_mm")), base_X_MN=top("base_X_MN"), base_Y_MN=top("base_Y_MN"),
                          bare_drift_percent=max(top("drift_X_percent", bare), top("drift_Y_percent", bare))))
    return found


def _saved(path, names):
    """Columns of a history that may still grow. A last line that is cut off is left out."""
    if not path.is_file():
        return {n: np.zeros((0, 0)) for n in names}
    lines = path.read_text(encoding="utf-8-sig").split("\n")[:-1] or [""]
    head = lines[0].split(",")
    rows = [r for r in (line.split(",") for line in lines[1:]) if len(r) == len(head)]
    return {n: np.array([[float(r[i]) for i in at] for r in rows]).reshape(len(rows), len(at))
            for n in names for at in [[i for i, h in enumerate(head) if h == n or "*" in n and h.startswith(n.split("*")[0]) and h.endswith(n.split("*")[1])]]}


MOVES = ("Storey_*_UX_m", "Storey_*_UY_m", "Storey_*_RZ_rad")


def trial_rows(root, events):
    """Every layout and earthquake with the state of its nonlinear run and its largest drift, damper force and stroke so far.

    Only runs of the present models count. The margins are those of the sizing. [REF docs/source/components/sections/damper_sizing.py.md]
    """
    from components.model.outrigger_layout import MODEL, PRESETS
    from components.nonlinear_time_history.result_book import floor_edges
    from components.shared.file_hashing import sha256_file

    found, blank = [], dict.fromkeys(("drift_X_percent", "drift_Y_percent", "force_kN", "design_force_kN", "force_use", "stroke_mm", "design_stroke_mm", "stroke_use"))
    for layout in PRESETS:
        case, newest = Path(root) / layout, {}
        sha = sha256_file(case / MODEL) if (case / MODEL).is_file() else None
        for path in sorted(case.glob("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/Inputs.json"), key=lambda p: p.stat().st_mtime_ns):
            card = json.loads(path.read_bytes())
            if card["model_sha256"] == sha and card["plan"]["level"] == "NONLINEAR_RC":
                newest[card["plan"]["event"]] = path.parent, card
        for event in events:
            row = dict(blank, layout=layout, event=event, state="Waiting")
            found.append(row)
            if event not in newest:
                continue
            folder, card = newest[event]
            saved = folder / "NONLINEAR_RC" / card["plan"]["orientation"]
            building = _saved(saved / "Building_Nonlinear_history.csv", ("time_s", *MOVES, "Storey_*_drift_X", "Storey_*_drift_Y"))
            if (folder / "Failed.json").is_file() and not building["time_s"].size:
                continue                    # it never took a step, so it still has to run
            so_far = f", {building['time_s'].max(initial=0):.1f} of {card['plan']['duration_s']:.1f} s"
            row["state"] = "Finished" if (folder / "Completed.json").is_file() else ("Stopped" if (folder / "Failed.json").is_file() else "Running") + so_far
            # The edge of a floor that turns moves more than its centre, and the code limit holds there too.
            moves = {name.replace("*", str(k)): column for name in MOVES for k, column in enumerate(building[name].T, 1)}
            edges = floor_edges(moves, json.loads((case / MODEL).read_bytes())) if moves else {}
            for a in "XY":
                peaks = [float(np.abs(v).max()) for v in (building[f"Storey_*_drift_{a}"], edges.get(a)) if v is not None and v.size]
                if peaks:
                    row[f"drift_{a}_percent"] = 100 * max(peaks)
            legs = _saved(saved / "Device_Accepted_Step_History.csv", ("element_tag", "relative_displacement_m", "signed_force_kN"))
            if card["devices"] and legs["element_tag"].size:
                cards = {d["tag"]: d["parameters"] for d in card["devices"]}
                force, stroke = (np.abs(legs[k][:, 0]) for k in ("signed_force_kN", "relative_displacement_m"))
                row.update(force_kN=float(force.max()), stroke_mm=1e3 * float(stroke.max()), design_stroke_mm=damper_sizing.SPEED_SCENARIO * 1e3 * float(stroke.max()) + damper_sizing.ALLOWANCE,
                           design_force_kN=max(damper_sizing.design_force(float(force[legs["element_tag"][:, 0] == tag].max()), card) for tag, card in cards.items()))
                row.update(force_use=row["design_force_kN"] / damper_sizing.FORCE_LIMIT, stroke_use=row["design_stroke_mm"] / damper_sizing.STROKE_LIMIT)
    return found


# --- figures, workbook and report ----------------------------------------------------------------------------------------------

def _figures(table, rows, layouts, chosen):
    from components.nonlinear_time_history.result_book import COLOURS, INK, MUTED, _figure, _legend

    marks, names = ("o", "s", "^"), sorted({r["layout"] for r in table})
    fig, axes = _figure(2, 1, (9.2, 3.9))
    for ax, key, label in zip(axes, ("design_force_kN", "design_stroke_mm"), ("Design force of one leg (kN)", "Design stroke (mm)")):
        for i, name in enumerate(names):
            mine = [r for r in table if r["layout"] == name]
            ax.plot([r["cd"] for r in mine], [r[key] for r in mine], color=COLOURS[i], marker=marks[i], markersize=6, linewidth=2, label=name)
        limit = damper_sizing.FORCE_LIMIT if key == "design_force_kN" else damper_sizing.STROKE_LIMIT
        ax.axhline(limit, color=INK, linestyle="--", linewidth=1.2, label="Assumed rating")
        ax.axvline(chosen, color=MUTED, linewidth=1, linestyle=":", label="Chosen size")
        ax.set(xlabel="Damper constant Cd, kN(s/m)$^{0.4}$", ylabel=label)
        ax.set_ylim(0 if key != "design_force_kN" else None, 1.08 * limit)
    _legend(axes[0], loc="lower right")
    drawn = [("01_Sizes_Tried", "Design force and stroke of one damper leg for every tested size", fig)]
    own = [r for r in rows if r["cd"] == chosen]
    events = list(dict.fromkeys(r["event"] for r in own))
    fig, (ax,) = _figure(1, 1, (9.2, 3.9))
    for i, name in enumerate(names):
        top = [max(r["force_kN"] for r in own if r["layout"] == name and r["event"] == e) for e in events]
        ax.bar(np.arange(len(events)) + .27 * (i - 1), top, .24, color=COLOURS[i], label=name)
    ax.axhline(damper_sizing.FORCE_LIMIT, color=INK, linestyle="--", linewidth=1.2, label="Assumed rating")
    ax.set_xticks(range(len(events)), events)
    ax.set(ylabel="Largest force of one leg (kN)", ylim=(0, 1.25 * damper_sizing.FORCE_LIMIT))
    _legend(ax, ncols=4, loc="upper right")
    drawn.append(("02_Force_by_Earthquake", "Largest damper force in each earthquake with the chosen size, before the design margins", fig))
    fig, (ax,) = _figure(1, 1, (9.2, 3.6))
    place = np.arange(len(layouts))
    for i, (key, label) in enumerate((("drift_X_percent", "X"), ("drift_Y_percent", "Y"))):
        bars = ax.bar(place + .2 * (2 * i - 1), [r[key] for r in layouts], .36, color=COLOURS[i], label=f"Drift {label}")
        ax.bar_label(bars, fmt="%.2f", fontsize=8, padding=2, color=INK)
    ax.set_xticks(place, [r["layout"] for r in layouts])
    ax.set(ylabel="Largest storey drift (%)", ylim=(0, 1.25 * max(max(r["drift_X_percent"], r["drift_Y_percent"]) for r in layouts)))
    _legend(ax, ncols=2, loc="upper right")
    drawn.append(("03_Drift_of_Layouts", "Largest storey drift of the eight full earthquakes, elastic building", fig))
    return drawn


def _tables(table, rows, layouts, trials, chosen, current):
    from components.nonlinear_time_history.report_tables import Column, Table

    card, use = damper_card(), lambda key, over, header: Column(key, header, "0.00", "{%s}/{%s}" % over)
    own = [dict(r, alpha=card["alpha"], K=card["K"], rated_force=damper_sizing.FORCE_LIMIT, rated_stroke=damper_sizing.STROKE_LIMIT,
                state="Passes" if r["passes"] else "Does not pass") for r in table]
    margin = (Column("peak_speed_m_s", "Largest piston speed (m/s)", "0.000"), Column("peak_force_kN", "Largest force (kN)", "#,##0"), Column("peak_stroke_mm", "Largest stroke (mm)", "0.0"),
              Column("design_force_kN", "Design force (kN)", "#,##0", "MAX({peak_force_kN},%g*{cd}*(%g*{peak_speed_m_s})^{alpha})" % (damper_sizing.PROPERTY_MARGIN, damper_sizing.SPEED_SCENARIO)),
              Column("rated_force", "Assumed rated force (kN)", "#,##0"), use("force_use", ("design_force_kN", "rated_force"), "Force use"),
              Column("design_stroke_mm", "Design stroke (mm)", "0.0", "%g*{peak_stroke_mm}+%g" % (damper_sizing.SPEED_SCENARIO, damper_sizing.ALLOWANCE)),
              Column("rated_stroke", "Assumed rated stroke (mm)", "0"), use("stroke_use", ("design_stroke_mm", "rated_stroke"), "Stroke use"))
    head = (Column("layout", "Layout", "@"), Column("legs", "Damper legs", "0"), Column("cd", "Cd, kN(s/m)^0.4", "#,##0"), Column("alpha", "alpha", "0.0"), Column("K", "K (kN/m)", "#,##0"))
    tail = (Column("event", "Governing earthquake", "@"), Column("orientation", "Directions", "@"), Column("state", "Result", "@"))
    note = "Design force = the larger of the recorded force and 1.15 Cd (1.3 v)^alpha. Design stroke = 1.3 × stroke + 10 mm. Margins and rating are project assumptions."
    result = Table("Result", f"Chosen damper: Cd {chosen:,.0f}", (*head, *margin, *tail), [r for r in own if r["cd"] == chosen], note)
    every = Table("Sizes tried", "Every tested size", (*head, *margin, Column("max_drift_percent", "Largest drift (%)", "0.000"), Column("mean_drift_percent", "Mean drift of the earthquakes (%)", "0.000"), *tail), own, note)
    whole = Table("Layouts", "All seven layouts under the eight full earthquakes, elastic members", (
        Column("layout", "Layout", "@"), Column("legs", "Damper legs", "0"), Column("storeys", "Damper storeys", "@"), Column("braces", "Steel braces", "0"), Column("brace_storeys", "Brace storeys", "@"),
        Column("first_period_s", "First period without dampers (s)", "0.000"),
        Column("drift_X_percent", "Largest drift X (%)", "0.00"), Column("drift_Y_percent", "Largest drift Y (%)", "0.00"), Column("bare_drift_percent", "Largest drift without dampers (%)", "0.00"),
        Column("roof_mm", "Largest roof movement (mm)", "#,##0"), Column("base_X_MN", "Largest base shear X (MN)", "0.0"), Column("base_Y_MN", "Largest base shear Y (MN)", "0.0")),
        layouts, "M0, M1, M3 and M5 have no dampers. M2, M4 and M6 have the brace places of M1, M3 and M5, with dampers in the 20 outrigger places of each storey.")
    runs = Table("Every run", "Every earthquake, orientation and damper constant", (
        Column("layout", "Layout", "@"), Column("cd", "Cd (blank: no dampers)", "#,##0"), Column("factor", "Factor on Cd", "0.00"), Column("event", "Earthquake", "@"), Column("orientation", "Directions", "@"),
        Column("force_kN", "Force (kN)", "#,##0"), Column("speed_m_s", "Speed (m/s)", "0.000"), Column("stroke_mm", "Stroke (mm)", "0.0"), Column("energy_kJ", "Work of all dampers (kJ)", "#,##0"),
        Column("drift_X_percent", "Drift X (%)", "0.000"), Column("storey_X", "At storey", "0"), Column("drift_Y_percent", "Drift Y (%)", "0.000"), Column("storey_Y", "At storey", "0"),
        Column("roof_X_mm", "Roof X (mm)", "#,##0"), Column("roof_Y_mm", "Roof Y (mm)", "#,##0"), Column("base_X_MN", "Base shear X (MN)", "0.0"), Column("base_Y_MN", "Base shear Y (MN)", "0.0")), rows)
    nonlinear = Table("Trials", "State of the nonlinear building runs and their dampers", (
        Column("layout", "Layout", "@"), Column("event", "Earthquake", "@"), Column("state", "State", "@"), Column("drift_X_percent", "Largest drift X (%)", "0.00"),
        Column("drift_Y_percent", "Largest drift Y (%)", "0.00"), Column("force_kN", "Largest damper force (kN)", "#,##0"), Column("design_force_kN", "Design force (kN)", "#,##0"),
        Column("force_use", "Force use", "0.00"), Column("stroke_mm", "Largest stroke (mm)", "0.0"), Column("design_stroke_mm", "Design stroke (mm)", "0.0"), Column("stroke_use", "Stroke use", "0.00")), trials,
        f"Short runs around the largest demands with nonlinear members and Cd {current:,.0f}. A running run shows its largest values so far.")
    basis = Table("Basis", "Method, assumptions and sources", (Column("item", "Item", "@"), Column("value", "Value", "@"), Column("source", "Source", "@")), [
        dict(zip(("item", "value", "source"), row)) for row in BASIS])
    return [result, whole, every, runs, nonlinear, basis]


BASIS = (
    ("Building", "Saved models of M0 to M6 with the common sections, 32 supports, cracked members at ULS, P-Delta, seismic gravity", "NBC 105:2025 §5.2 p. 30 and §8.1.1.3 p. 42"),
    ("Modes", f"{MODES} modes of each layout with at least 90% of the mass in X and Y", "OpenSeesPy eigen solution"),
    ("Structural damping", "2.5% in every mode, below the 5% cap", "NBC 105:2025 §8.1.1, p. 42"),
    ("Earthquakes", "Eight registered pairs over their full length, both components together, in both orientations", "NBC 105:2025 §9.3, pp. 45–48"),
    ("Damper law", "F = Cd v^0.4 in series with K = 362,478 kN/m per leg; also run with 0.85 and 1.15 times Cd", "Akcelyan, Lignos and Hikino (2018), doi:10.1016/j.soildyn.2018.06.021"),
    ("Placement", "Inverted V: two legs meet at the middle of the upper beam", "Project decision; the saved models"),
    ("Design margins", "15% on Cd, 30% on piston speed and stroke, 10 mm spare travel", "Project assumption; the 30% on speed draws on 2015 NEHRP Provisions §18.2.4.6, p. 126"),
    ("Rating of one leg", "3,000 kN and 125 mm", "Project assumption. A maker must confirm it"),
    ("Not covered", "Yielding of the building, temperature, fatigue, pins, clevises, gusset plates and the anchorage to the beam", "Nonlinear runs and the maker"),
)


def report(target, rows, layouts, *, trials=(), current=None):
    """Write figures, workbook, table and Word report into a new folder. [REF docs/source/components/sections/fvd_building_sizing.py.md]"""
    from components.nonlinear_time_history.record_demands import _captioned, _workbook
    from components.nonlinear_time_history.result_book import _fresh
    from components.nonlinear_time_history.run_report import _Word

    target, table = _fresh(Path(target)), demands(rows)
    best, current = choose(table), current or damper_card()["Cd"]
    passing = {r["cd"] for r in table if all(q["passes"] for q in table if q["cd"] == r["cd"])}
    chosen = current if current in passing else best["cd"]
    figures = []
    for name, title, figure in _figures(table, rows, layouts, chosen):
        _captioned(figure, title).savefig(target / f"{name}.png")
        figures.append((name, title, target / f"{name}.png"))
    _workbook(target / "FVD_Sizing.xlsx", _tables(table, rows, layouts, list(trials), chosen, current))
    with (target / "FVD_Sizing.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    own, card = [r for r in table if r["cd"] == chosen], damper_card()
    word = _Word(dict(tables={}), figures)
    word.text("Damper sizing for the present buildings", "Title")
    word.heading("Result")
    word.text(f"One damper size passes in M2, M4 and M6: Cd {chosen:,.0f} kN(s/m)^{card['alpha']:g} with K {card['K']:,.0f} kN/m for each leg. "
              "M0, M1, M3 and M5 have no dampers.")
    word.table("Chosen damper in each layout", ("Layout", "Legs", "Design force (kN)", "Force use", "Design stroke (mm)", "Stroke use", "Earthquake"),
               [(r["layout"], r["legs"] or "–", f"{r['design_force_kN']:,.0f}", f"{r['force_use']:.2f}", f"{r['design_stroke_mm']:.0f}", f"{r['stroke_use']:.2f}", r["event"]) for r in own],
               words=(0, 6))
    word.text(f"A use of 1.00 is the assumed rating of {damper_sizing.FORCE_LIMIT:,.0f} kN and {damper_sizing.STROKE_LIMIT:.0f} mm.")
    if best["cd"] != chosen:
        now = max(r["max_drift_percent"] for r in own)
        word.text(f"A larger constant of {best['cd']:,.0f} also passes, but it lowers the largest drift only from {now:.2f}% to {best['max_drift_percent']:.2f}%. "
                  f"The size stays at {chosen:,.0f}, which the nonlinear runs use.")
    word.heading("Sizes tried")
    word.figure("01_Sizes_Tried", "02_Force_by_Earthquake")
    word.table("Largest force use of every tested size", ("Cd", *DAMPED, "Passes in all"),
               [(f"{cd:,.0f}", *(f"{next(r['force_use'] for r in table if (r['layout'], r['cd']) == (m, cd)):.2f}" for m in DAMPED), "Yes" if cd in passing else "No")
                for cd in sorted({r["cd"] for r in table})], words=(0, 4))
    word.heading("All seven layouts")
    word.figure("03_Drift_of_Layouts")
    word.table("Largest elastic response of the eight full earthquakes", ("Layout", "Damper legs", "Steel braces", "Drift X (%)", "Drift Y (%)", "Roof (mm)", "Base shear X (MN)", "Base shear Y (MN)"),
               [(r["layout"], r["legs"] or "none", r["braces"] or "none", f"{r['drift_X_percent']:.2f}", f"{r['drift_Y_percent']:.2f}", f"{r['roof_mm']:,.0f}", f"{r['base_X_MN']:.0f}", f"{r['base_Y_MN']:.0f}") for r in layouts],
               words=(0,))
    word.heading("Nonlinear runs")
    done, going = (sum(r["state"].startswith(k) for r in trials) for k in ("Finished", "Running"))
    word.text(f"{done} of {len(trials)} nonlinear runs of the present buildings have finished and {going} are running. The other {len(trials) - done - going} wait or were stopped. "
              "They cover the seconds with the largest demands and must confirm this size.")
    word.table("Dampers in the nonlinear runs. A running run shows its largest values so far", ("Layout", "Earthquake", "State", "Design force (kN)", "Force use", "Design stroke (mm)", "Stroke use"),
               [(r["layout"], r["event"], r["state"], f"{r['design_force_kN']:,.0f}", f"{r['force_use']:.2f}", f"{r['design_stroke_mm']:.0f}", f"{r['stroke_use']:.2f}") for r in trials if r["force_kN"]],
               widths=(.8, 1.3, 2, 1.2, 1, 1.3, 1), words=(0, 1, 2))
    word.heading("Method and assumptions")
    word.table("Basis of the sizing", ("Item", "Value", "Source"), BASIS, widths=(1.2, 3.2, 2.6), words=(0, 1, 2))
    word.doc.save(str(target / "FVD_Sizing.docx"))
    return target


# --- whole study ---------------------------------------------------------------------------------------------------------------

def _pairs(root):
    """{event: [first, second record]} of the study, linked to its first layout."""
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions
    from components.model.outrigger_layout import PRESETS

    for name in PRESETS:
        found = {}
        for row in _linked_motions(load_case(Path(root) / name)):
            found.setdefault(row["event"], []).append({k: row[k] for k in ("samples_path", "dt")})
        if found:
            return found
    raise ValueError("Link the eight earthquake pairs to a layout first.")


def run(root, target=None, *, sizes=SIZES, workers=4, modes=None):
    """Modes, sweep and report of a study folder with M0 to M6. ``modes`` may name a folder with saved modes of the same models.

    [REF NBC105-2025 §9.3, printed pp. 45–48] [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    from components.model import common_sections
    from components.model.outrigger_layout import MODEL, PRESETS
    from components.ui.opensees_studio_case import load_case
    from components.validation import report_folder

    root = Path(root).resolve(strict=True)
    common_sections.require_current_study(root)
    target = Path(target) if target else report_folder.comparison(root / "M0", report_folder.DAMPERS, "Dampers")
    modes = Path(modes) if modes else root / FOLDER / "Modes"
    waiting, bases = [], {}
    for name in PRESETS:
        case = load_case(root / name)
        try:
            bases[name] = _study_basis(case, modes / name)
        except (OSError, ValueError):
            waiting.append(name)
    while waiting:                                          # OpenSees keeps one model per process, and two at a time fit in the memory
        batch, waiting = waiting[:2], waiting[2:]
        print("[MODES]", *batch, flush=True)
        jobs = [subprocess.Popen([sys.executable, "-u", "-m", __spec__.name if __spec__ else "components.sections.fvd_building_sizing", str(root / name), str(modes / name), "--modes-only"],
                                 stdout=subprocess.DEVNULL) for name in batch]
        if any([job.wait() for job in jobs]):
            raise RuntimeError("The modes of " + " or ".join(batch) + " could not be found.")
    for name in PRESETS:
        if name not in bases:
            bases[name] = _study_basis(load_case(root / name), modes / name)
        info = bases[name]
        info["braces"] = steel_braces(json.loads((root / name / MODEL).read_bytes()), info["links"])
    pairs = _pairs(root)
    sweep = [(str(modes / m), e, o, p, cd, f) for m in PRESETS if bases[m]["links"] for cd in sizes for f in FACTORS for o in ("XY", "YX") for e, p in pairs.items()]
    bare = [(str(modes / m), e, o, p, None, 1.) for m in PRESETS for o in ("XY", "YX") for e, p in pairs.items()]
    print(f"[SWEEP] {len(sweep) + len(bare)} runs", flush=True)
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(_one, bare + sweep, chunksize=4))
    current = damper_card()["Cd"]
    made = report(target, rows, layout_rows(rows, bases, current), trials=trial_rows(root, list(pairs)), current=current)
    if made.is_relative_to(report_folder.reports_root(root / "M0")):
        report_folder.write_index(report_folder.reports_root(root / "M0"))
    print("[OUTPUT]", made, flush=True)
    return made


def main(argv=None):
    """[REF docs/source/components/sections/fvd_building_sizing.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", type=Path, help="Folder that holds M0 to M6")
    parser.add_argument("output", type=Path, nargs="?", help="New folder for the report; the study's REPORTS folder if left out")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--modes", type=Path, help="Folder with saved modes of the same models")
    parser.add_argument("--modes-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.modes_only:
        modal_basis(args.study, args.output)
    else:
        run(args.study, args.output, workers=args.workers, modes=args.modes)


if __name__ == "__main__":
    main()
