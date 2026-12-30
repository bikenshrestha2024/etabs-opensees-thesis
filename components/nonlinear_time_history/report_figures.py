"""Extra figures of the run report: member states on the building, material loops, member actions in time.

[REF docs/source/components/nonlinear_time_history/report_figures.py.md]

Each function takes the run of ``result_book.load_run`` after ``report_tables.build`` and returns a figure, or None when
the run did not save what the figure needs.
"""
from __future__ import annotations

import json

import numpy as np

from components.nonlinear_time_history import material_states, report_tables
from components.nonlinear_time_history.result_book import AXES, COLOURS, DESIGNED, GRID, INK, MUTED, _figure, _legend

# Grey for elastic, one blue ramp from light to dark for the order of damage, and the critical red for a crushed core.
RAMP = dict(zip((material_states.ELASTIC, *material_states.EVENTS), ("#d5d9de", "#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#dc3c3d")))


def _bare(ax):
    ax.grid(False)
    ax.spines[:].set_visible(False)
    ax.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)


def elevation(run):
    """Every beam, column and wall panel on its frame line, coloured by the furthest material state.

    [REF docs/source/components/nonlinear_time_history/report_figures.py.md]
    """
    from matplotlib.collections import LineCollection, PolyCollection
    from matplotlib.lines import Line2D

    model, state = run["payload"], {int(r["element"]): r["state"] for r in run["materials"]}
    if model is None or not state:
        return None
    xyz = {int(n): v for n, v in model["nodes"].items()}
    wall_tag = {int(s): t for s, t in run["index"].get("wall_shell_tags", {}).items()}
    base, lines, panels = run["index"]["frame_tag_base"], {}, {}
    for k, frame in enumerate(model["frames"]):
        now = state.get(base + k)
        if now is None or frame["category"] not in ("BEAM", "COLUMN"):
            continue
        a, b = (np.array(xyz[n]) for n in frame["nodes"])
        for along, across in ((0, 1), (1, 0)):
            if abs(a[across] - b[across]) < 1e-3:
                lines.setdefault((along, round(float(a[across]), 2)), []).append(([(a[along], a[2]), (b[along], b[2])], now, frame["category"]))
    for k, tag in wall_tag.items():
        if tag not in state:
            continue
        shape = np.array([xyz[n] for n in model["shells"][k]["nodes"]])
        for along, across in ((0, 1), (1, 0)):
            if np.ptp(shape[:, across]) < 1e-3 and np.ptp(shape[:, along]) > 1e-3:
                panels.setdefault((along, round(float(shape[0, across]), 2)), []).append((shape[:, [along, 2]], state[tag]))
    # A beam always lies in its own direction. A column belongs to both of its frame lines.
    planes = sorted(k for k, some in lines.items() if any(c == "BEAM" for *_, c in some))
    if not planes:
        return None
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    order = [material_states.ELASTIC, *material_states.EVENTS]
    fig = Figure(figsize=(max(7.5, 1.15 * len(planes)), 7.2), dpi=150, facecolor="white", layout="constrained")
    FigureCanvasAgg(fig)
    widths = [max(p[0] for seg, *_ in lines[k] for p in seg) - min(p[0] for seg, *_ in lines[k] for p in seg) for k in planes]
    widths = [max(w, .45 * max(widths)) for w in widths]        # a one-bay frame still needs room for its title
    axes = np.atleast_1d(fig.subplots(1, len(planes), sharey=True, gridspec_kw=dict(width_ratios=widths)))
    for ax, plane in zip(axes, planes):
        if plane in panels:
            ax.add_collection(PolyCollection([p for p, _ in panels[plane]], facecolors=[RAMP[s] for _, s in panels[plane]], edgecolors="none"))
        some = sorted(lines[plane], key=lambda v: order.index(v[1]))
        ax.add_collection(LineCollection([s for s, *_ in some], colors=[RAMP[s] for _, s, _ in some],
                                         linewidths=[2.0 if c == "COLUMN" else 1.6 for *_, c in some]))
        ax.autoscale_view()
        ax.margins(x=.08, y=.01)
        _bare(ax)
        ax.set_title(f"{'YX'[plane[0]]} = {plane[1]:g} m", fontsize=7, color=INK)
    used = [s for s in order if s in set(state.values())]
    fig.legend(handles=[Line2D([], [], color=RAMP[s], linewidth=6, label=material_states.TEXT[s]) for s in used], loc="outside lower center",
               ncols=4, frameon=False, fontsize=7.5, labelcolor=INK)
    return fig


def state_timeline(run):
    """Share of the beams, columns and wall elements that have passed each state, against time.

    [REF docs/source/components/nonlinear_time_history/report_figures.py.md]
    """
    table = run["tables"].get("State timeline")
    if table is None:
        return None
    present = [c for c in report_tables.CATEGORIES if any(k.key.startswith(c + "_") for k in table.columns)]
    fig, axes = _figure(len(present), 1, (9.2, 4.2))
    time = [r["time_s"] for r in table.rows]
    drawn = set()
    for ax, category in zip(axes, present):
        for event in material_states.EVENTS:
            values = [r[f"{category}_{event}"] for r in table.rows]
            if max(values) > 0:
                drawn.add(event)
                ax.plot(time, values, color=RAMP[event], linewidth=2)
        ax.set(xlabel="Time (s)", ylim=(0, 100))
        ax.set_title(report_tables.CATEGORIES[category], fontsize=9, color=INK)
    axes[0].set_ylabel("Members that reached the state (%)")
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], color=RAMP[e], linewidth=2.5, label=material_states.TEXT[e]) for e in material_states.EVENTS if e in drawn],
               loc="outside lower center", ncols=3, frameon=False, fontsize=8, labelcolor=INK)
    return fig


def loops(run, category):
    """Stress and strain of cover, core and steel at the worst end of the critical member: {material: (strain, stress in MPa)}.

    [REF docs/source/components/nonlinear_time_history/report_figures.py.md]
    """
    report, chosen = report_tables._json(run["data"] / DESIGNED), report_tables.critical(run).get(category.lower())
    if report is None or chosen is None:
        return None
    _, k, name, storey, _ = chosen
    _, tags, at, data = report_tables._group(run, category)
    section = next((r for r in report["layouts"] if r.get("section_tag") == report["frame_section"].get(str(tags[k] - run["index"]["frame_tag_base"]))), {})
    if "fibre_points_m" not in section or "EPS_I" not in at:
        return None
    member = {c: np.array(data[:, k, i], dtype=float) for c, i in at.items()}
    end = max("IJ", key=lambda e: np.ptp(member[f"KY_{e}"]) + np.ptp(member.get(f"KZ_{e}", np.zeros(1))))
    laws = dict(COVER=section["cover_law"], CORE=section["core_law"], STEEL=report.get("steel_law"))
    out = {}
    for material, law in laws.items():
        if law is None:
            continue
        y, z = section["fibre_points_m"][material]
        corners = [material_states.strain(member, end, sy * y, sz * z) for sy in (1, -1) for sz in (1, -1)]
        strain = min(corners, key=np.min) if material != "STEEL" else max(corners, key=lambda v: abs(v).max())
        out[material] = strain, material_states.replay(strain, *law) / 1000
    return dict(member=name, storey=storey, end=end, loops=out)


def _material_loops(run, category):
    found = loops(run, category)
    if not found or not found["loops"]:
        return None
    fig, axes = _figure(len(found["loops"]), 1, (9.2, 3.9))
    names = dict(COVER="Unconfined cover", CORE="Confined core", STEEL="Reinforcing steel")
    for ax, (material, (strain, stress)) in zip(axes, found["loops"].items()):
        ax.plot(1000 * strain, stress, color=COLOURS[0], linewidth=1)
        ax.axhline(0, color=MUTED, linewidth=.6)
        ax.set(xlabel="Strain (‰), tension positive")
        ax.set_title(names[material], fontsize=9, color=INK)
    axes[0].set_ylabel("Stress (MPa)")
    return fig


def beam_material(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _material_loops(run, "BEAM")


def column_material(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _material_loops(run, "COLUMN")


def _actions(run, kind, wanted):
    """Small panels of the actions of one critical member against time."""
    table = run["tables"].get("Histories")
    if table is None:
        return None
    keys = {c.key: c.header for c in table.columns}
    wanted = [(label, [k for k in some if f"{kind}_{k}" in keys]) for label, some in wanted]
    wanted = [(label, some) for label, some in wanted if some]
    if not wanted:
        return None
    fig, axes = _figure(2, (len(wanted) + 1) // 2, (9.2, 2.05 * ((len(wanted) + 1) // 2) + .6))
    time = [r["time_s"] for r in table.rows]
    for ax, (label, some) in zip(axes, wanted):
        for colour, k in zip(COLOURS, some):
            ax.plot(time, [r[f"{kind}_{k}"] for r in table.rows], color=colour, linewidth=1, label=f"End {k[-1]}" if k[-2:] in ("_I", "_J") else k)
        ax.set_ylabel(label.replace(" (", "\n("))
        if len(some) > 1:
            _legend(ax, loc="upper right", ncols=2)
    for ax in axes[len(wanted):]:
        ax.set_visible(False)
    for ax in axes[max(0, len(wanted) - 2):len(wanted)]:
        ax.set_xlabel("Time (s)")
    return fig


def beam_actions(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _actions(run, "beam", (("Axial force (kN)", ["N"]), ("Vertical shear (kN)", ["VZ"]), ("Moment (kN·m)", ["MY_I", "MY_J"]), ("Torsion (kN·m)", ["T"])))


def column_actions(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _actions(run, "column", (("Axial force (kN)", ["N"]), ("Torsion (kN·m)", ["T"]), ("Shear, local y (kN)", ["VY"]), ("Shear, local z (kN)", ["VZ"]),
                                    ("Moment about y (kN·m)", ["MY_I", "MY_J"]), ("Moment about z (kN·m)", ["MZ_I", "MZ_J"])))


def pier_actions(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _actions(run, "pier", (("Axial force (kN)", ["N_kN"]), ("In-plane shear (kN)", ["V_kN"]), ("In-plane moment (kN·m)", ["M_kNm"]),
                                  ("Out-of-plane shear (kN)", ["V_OUT_kN"]), ("Out-of-plane moment (kN·m)", ["M_OUT_kNm"]), ("Torsion (kN·m)", ["T_kNm"])))


def plate_actions(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _actions(run, "pier", (("Plate axial force (kN)", ["N_PLATE_kN"]), ("Plate in-plane shear (kN)", ["V_PLATE_kN"]), ("Plate in-plane moment (kN·m)", ["M_PLATE_kNm"]),
                                  ("Plate out-of-plane shear (kN)", ["V_OUT_PLATE_kN"]), ("Plate out-of-plane moment (kN·m)", ["M_OUT_PLATE_kNm"]), ("Plate torsion (kN·m)", ["T_PLATE_kNm"])))


def _motions(run):
    """[(direction, time, acceleration in g)] of the whole earthquake, from the motions linked to this building."""
    folder = run["folder"].parents[2] / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" / str(run["model_sha256"]) / "Motions"
    card, found = folder / "Linked_Motions.json", []
    known = {r["source_sha256"]: r for r in json.loads(card.read_text(encoding="utf-8"))["records"]} if card.is_file() else {}
    for direction, record in zip("XY", run["records"]):
        path = folder / f"{known.get(record.get('source_sha256'), {}).get('content_hash')}.txt"
        if not path.is_file():
            return []
        values = np.loadtxt(path)
        found.append((direction, np.arange(len(values)) * record["dt"], values))
    return found


def ground_motion(run):
    """The whole earthquake in both directions with the studied seconds marked.

    [REF docs/source/components/nonlinear_time_history/report_figures.py.md]
    """
    total = max((float(r.get("duration", 0.)) for r in run["records"]), default=0.)
    if not total:
        return None
    start = float(run["plan"].get("start_s") or 0.)
    end, motions = min(total, start + float(run["time"][-1])), _motions(run)
    fig, axes = _figure(1, max(1, len(motions)), (9.2, 4.6 if motions else 1.6))
    for ax, motion in zip(axes, motions or [None]):
        ax.axvspan(start, end, color=COLOURS[0], alpha=.22, linewidth=0)
        if motion:
            ax.plot(motion[1], motion[2], color=MUTED, linewidth=.7)
            ax.set_ylabel(f"Ground acceleration {motion[0]} (g)")
        else:
            ax.set_yticks([])
        ax.set_xlim(0., total)
    axes[0].set_title(f"Calculated: {start:g} to {end:g} s of {total:g} s", fontsize=9, color=INK, loc="left")
    axes[-1].set_xlabel("Time of the earthquake (s)")
    return fig


def coupling_actions(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _actions(run, "coupling", (("Shear (kN)", ["V_kN"]), ("Mid-span moment (kN·m)", ["M_kNm"]), ("Axial force (kN)", ["N_kN"]), ("Torsion (kN·m)", ["T_kNm"])))


def brace_loop(run):
    """Axial force of the brace with the largest force, against time and extension.

    [REF docs/source/components/nonlinear_time_history/report_figures.py.md]
    """
    table = run["tables"].get("Histories")
    if table is None or not any(c.key == "brace_N" for c in table.columns):
        return None
    longer = [1000 * r["brace_extension"] for r in table.rows if "brace_extension" in r]
    fig, axes = _figure(2 if longer else 1)
    force = [r["brace_N"] for r in table.rows]
    axes[0].plot([r["time_s"] for r in table.rows], force, color=COLOURS[0], linewidth=1)
    axes[0].set(xlabel="Time (s)", ylabel="Axial force, tension positive (kN)")
    if longer:
        axes[1].plot(longer, force, color=COLOURS[0], linewidth=1)
        axes[1].set(xlabel="Extension (mm)")
    return fig


def _by_storey(run, name, wanted, columns=4):
    table = run["tables"].get(name)
    if table is None or not table.rows:
        return None
    wanted = [(k, label, scale) for k, label, scale in wanted if any(r.get(k) for r in table.rows)]
    rows = -(-len(wanted) // columns)
    fig, axes = _figure(columns, rows, (9.2, 3.4 * rows))
    for ax, (key, label, scale) in zip(axes, wanted):
        best = {}
        for r in table.rows:
            best[r["storey"]] = max(best.get(r["storey"], 0.), (r.get(key) or 0.) * scale)
        level = sorted(best)
        ax.plot([best[s] for s in level], level, color=COLOURS[0], linewidth=2)
        ax.set(xlabel=label, xlim=(0, None), ylim=(.5, max(1.5, level[-1])))
        ax.locator_params(axis="x", nbins=4)
    for ax in axes[len(wanted):]:
        ax.set_visible(False)
    for ax in axes[::columns]:
        ax.set_ylabel("Storey")
    return fig


def storey_peaks(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _by_storey(run, "Storeys", (("drift_X", "Drift X (%)", 100), ("centre_X", "Drift X, floor centre (%)", 100), ("accel_X", "Acceleration X (m/s²)", 1),
                                       ("twist_mrad", "Floor twist (mrad)", 1), ("drift_Y", "Drift Y (%)", 100), ("centre_Y", "Drift Y, floor centre (%)", 100),
                                       ("accel_Y", "Acceleration Y (m/s²)", 1)))


def beam_peaks(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _by_storey(run, "Beams", (("compression_kN", "Axial compression (kN)", 1), ("tension_kN", "Axial tension (kN)", 1), ("VZ_kN", "Vertical shear (kN)", 1),
                                     ("MY_kNm", "Moment (kN·m)", 1), ("T_kNm", "Torsion (kN·m)", 1), ("rotation_mrad", "Chord rotation (mrad)", 1),
                                     ("lengthening_mm", "Lengthening (mm)", 1)))


def column_peaks(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _by_storey(run, "Columns", (("compression_kN", "Axial compression (MN)", 1e-3), ("tension_kN", "Axial tension (MN)", 1e-3), ("VY_kN", "Shear, local y (kN)", 1),
                                       ("VZ_kN", "Shear, local z (kN)", 1), ("MY_kNm", "Moment about y (kN·m)", 1), ("MZ_kNm", "Moment about z (kN·m)", 1),
                                       ("T_kNm", "Torsion (kN·m)", 1), ("rotation_mrad", "Chord rotation (mrad)", 1)))


def pier_peaks(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _by_storey(run, "Wall piers", (("compression_kN", "Axial compression (MN)", 1e-3), ("tension_kN", "Axial tension (MN)", 1e-3), ("shear_kN", "In-plane shear (MN)", 1e-3),
                                          ("M_kNm", "In-plane moment (MN·m)", 1e-3), ("V_OUT_kN", "Out-of-plane shear (kN)", 1), ("M_OUT_kNm", "Out-of-plane moment (kN·m)", 1),
                                          ("T_kNm", "Torsion (kN·m)", 1), ("ratio", "Shear stress / limit", 1)))


def coupling_peaks(run):
    """[REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    return _by_storey(run, "Coupling beams", (("ratio", "Shear / capacity", 1), ("end_moment_kNm", "End moment (kN·m)", 1), ("rotation_mrad", "Hinge rotation (mrad)", 1),
                                              ("N_kN", "Axial force (kN)", 1)))


def beam_fix(run=None):
    """How the soft axial point works: sketch without scale. [REF docs/source/components/nonlinear_time_history/report_figures.py.md]"""
    fig, axes = _figure(1, 2, (9.2, 4.0))
    for ax, title, soft in zip(axes, ("Held by the rigid floor: the cracked beam wants to be longer, so the floor squeezes it",
                                      "With the soft axial point: the beam becomes longer and stays free of false compression"), (False, True)):
        _bare(ax)
        ax.plot([0, 10], [1, 1], color=GRID, linewidth=16, solid_capstyle="butt")
        ax.plot([0, 10], [0, 0], color=INK, linewidth=3)
        for x in (0, 10):
            ax.plot([x, x], [-.75, 1.1], color=INK, linewidth=6)
        for x in (.5, .9, 1.3, 8.7, 9.1, 9.5):
            ax.plot([x, x + .06], [-.3, .3], color=COLOURS[7], linewidth=1.5)
        for x in (0.35, 2.7, 5, 7.3, 9.65):
            ax.plot(x, 0, marker="o", markersize=7, color=COLOURS[0], markeredgecolor="white")
        if soft:
            ax.plot(5, -.42, marker="D", markersize=9, color=COLOURS[1], markeredgecolor="white")
            ax.annotate("Soft point at mid-length: axial stiffness × 0.00001,\nbending, shear and torsion kept stiff", (5.1, -.45), (5.6, -1.05), fontsize=8, color=INK, va="center",
                        arrowprops=dict(arrowstyle="-", color=MUTED))
        else:
            for x, d in ((2.2, -1.5), (7.8, 1.5)):
                ax.annotate("", (x, -.55), (x + d, -.55), arrowprops=dict(arrowstyle="->", color=COLOURS[1], linewidth=2))
            ax.text(5, -.62, "false axial compression", ha="center", va="center", fontsize=8, color=INK)
        ax.text(5, 1, "rigid floor (rigid diaphragm)", ha="center", va="center", fontsize=8, color=INK)
        ax.set(xlim=(-.4, 10.4), ylim=(-1.5, 1.5))
        ax.set_title(title, fontsize=9, color=INK, loc="left")
    return fig


FIGURES = (
    ("29_Storey_Peaks", "Largest drift, floor acceleration and floor twist by storey", storey_peaks),
    ("30_Member_States", "Furthest material state of every beam, column and wall panel", elevation),
    ("31_State_Timeline", "When the members pass each material state", state_timeline),
    ("32_Beam_Materials", "Cover, core and steel at the critical beam end", beam_material),
    ("33_Column_Materials", "Cover, core and steel at the critical column end", column_material),
    ("34_Beam_Peaks", "Largest beam actions by storey", beam_peaks),
    ("35_Beam_Actions", "Actions of the critical beam", beam_actions),
    ("36_Column_Peaks", "Largest column actions by storey", column_peaks),
    ("37_Column_Actions", "Actions of the critical column", column_actions),
    ("38_Pier_Peaks", "Largest wall pier actions by storey", pier_peaks),
    ("39_Pier_Actions", "Actions of the critical wall pier", pier_actions),
    ("44_Earthquake", "Whole earthquake with the calculated seconds marked", ground_motion),
    ("45_Plate_Actions", "Actions of the steel plate in the critical wall pier", plate_actions),
    ("40_Coupling_Peaks", "Largest coupling-beam actions by storey", coupling_peaks),
    ("41_Coupling_Actions", "Actions of the critical coupling beam", coupling_actions),
    ("42_Brace", "Brace with the largest force", brace_loop),
    ("43_Beam_Fix", "Rigid floor and the soft axial point of a beam (sketch without scale)", beam_fix),
)
