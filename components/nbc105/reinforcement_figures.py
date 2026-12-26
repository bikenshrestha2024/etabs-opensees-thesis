"""Force diagrams of the design combinations with the strength of the designed bars.

[REF docs/source/components/nbc105/reinforcement_figures.py.md]
Each diagram shows the envelope of all strength combinations. One axis per quantity.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np

INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"
DEMAND, GRAVITY, STRENGTH = "#2a78d6", "#1baf7a", "#eb6834"      # validated categorical slots 1-3


def _axes(count, title, size, share_x=True):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=size, dpi=150, facecolor=SURFACE, layout="constrained")
    FigureCanvasAgg(figure)
    rows, columns = count
    axes = np.atleast_1d(figure.subplots(rows, columns, sharex=share_x and rows > 1, sharey=columns > 1)).ravel()
    figure.suptitle(title, x=.01, ha="left", fontsize=11, color=INK)
    for ax in axes:
        ax.set_facecolor(SURFACE)
        ax.grid(color=GRID, linewidth=.6)
        ax.set_axisbelow(True)
        for side in ax.spines.values():
            side.set_visible(False)
        ax.tick_params(colors=MUTED, labelsize=8, length=0)
    return figure, axes


def _finish(figure, axes, path):
    lines = {}
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            lines.setdefault(label, handle)
    figure.legend(lines.values(), lines.keys(), loc="outside lower left", ncols=3, frameon=False, fontsize=8, labelcolor=INK)
    figure.savefig(path, facecolor=SURFACE)
    return path


def _envelope(g, e):
    """Largest and smallest value over the combinations."""
    return (g + np.abs(e)).max(0), (g - np.abs(e)).min(0)


def beam_line(payload, design, actions, place, path):
    """Axial force, shear, moment and torsion along the floor line of the most used beam. [REF docs/source/components/nbc105/reinforcement_figures.py.md]"""
    worst = max(design["beams"], key=lambda b: abs(b["M_kNm"]))
    first = payload["frames"][worst["segments"][0]]
    axis = 0 if abs(first["basis"][0][0]) > .5 else 1
    point = lambda n: payload["nodes"][str(n)]
    home = point(first["nodes"][0])
    rows = []
    for row in design["beams"]:
        for i in row["segments"]:
            a, b = (point(n) for n in payload["frames"][i]["nodes"])
            if abs(a[2] - home[2]) < 1e-6 and all(abs(p[1 - axis] - home[1 - axis]) < 1e-6 for p in (a, b)):
                rows.append((a[axis], b[axis], i, row))
    rows.sort(key=lambda r: r[0])
    figure, axes = _axes((4, 1), f"Beam line at level {home[2]:.1f} m, {'XY'[1 - axis]} = {home[1 - axis]:.1f} m", (9, 8.5))
    for ax, (label, k) in zip(axes, (("Axial force N (kN)", 0), ("Shear V (kN)", 2), ("Moment M (kN·m), hogging up", 4), ("Torsion T (kN·m)", 3))):
        for n, (a, b, i, row) in enumerate(rows):
            top, low = _envelope(actions.frame_g[:, place[i], :, k], actions.frame_e[:, place[i], :, k])
            name = (lambda text: text if n == 0 else "_")
            ax.fill_between([a, b], low, top, color=DEMAND, alpha=.18, linewidth=0)
            ax.plot([a, b], top, color=DEMAND, linewidth=1.6, label=name("Envelope of all combinations"))
            ax.plot([a, b], low, color=DEMAND, linewidth=1.6)
            ax.plot([a, b], actions.frame_g[0, place[i], :, k], color=GRAVITY, linewidth=1.4, label=name("1.2D + 1.5L"))
            if k == 4:
                for value in (row["Mr_hogging_kNm"], -row["Mr_sagging_kNm"]):
                    ax.plot([a, b], [value] * 2, color=STRENGTH, linewidth=1.6, label=name("Strength of the designed bars"))
        ax.set_ylabel(label, fontsize=8, color=INK)
    axes[-1].set_xlabel(f"{'XY'[axis]} (m). Moments are designed at the column face, not at the joint centre.", fontsize=8, color=INK)
    return _finish(figure, axes, path)


def column_line(payload, design, actions, place, path):
    """Actions up the column line that carries the largest axial force. [REF docs/source/components/nbc105/reinforcement_figures.py.md]"""
    worst = max(design["columns"], key=lambda c: c["N_max_kN"])
    rows = sorted((c for c in design["columns"] if (c["x_m"], c["y_m"]) == (worst["x_m"], worst["y_m"])), key=lambda c: c["z_m"])
    figure, axes = _axes((1, 5), f"Column line X = {worst['x_m']:.1f} m, Y = {worst['y_m']:.1f} m", (11, 6.5))
    parts = (("Axial force N (kN)\ncompression negative", 0), ("Shear V (kN)\nlocal z", 2), ("Moment M (kN·m)\nabout local y", 4),
             ("Moment M (kN·m)\nabout local z", 5), ("Torsion T (kN·m)", 3))
    for ax, (label, k) in zip(axes, parts):
        for n, row in enumerate(rows):
            at, z = place[row["segment"]], [row["z_m"], row["z_m"] + payload["frames"][row["segment"]]["length"]]
            top, low = _envelope(actions.frame_g[:, at, :, k], actions.frame_e[:, at, :, k])
            name = (lambda text: text if n == 0 else "_")
            ax.fill_betweenx(z, low, top, color=DEMAND, alpha=.18, linewidth=0)
            ax.plot(top, z, color=DEMAND, linewidth=1.6, label=name("Envelope of all combinations"))
            ax.plot(low, z, color=DEMAND, linewidth=1.6)
            ax.plot(actions.frame_g[0, at, :, k], z, color=GRAVITY, linewidth=1.4, label=name("1.2D + 1.5L"))
            if k in (4, 5):
                for sign in (1, -1):
                    ax.plot([sign * row["Mr_kNm"]] * 2, z, color=STRENGTH, linewidth=1.6, label=name("Lowest strength of the designed bars"))
        ax.set_xlabel(label, fontsize=8, color=INK)
        ax.locator_params(axis="x", nbins=4)
    axes[0].set_ylabel("Height (m)", fontsize=8, color=INK)
    return _finish(figure, axes, path)


def wall_stacks(design, path):
    """N, V, M and vertical steel up each distinct wall stack. [REF docs/source/components/nbc105/reinforcement_figures.py.md]"""
    stacks = defaultdict(list)
    for row in design["walls"]:
        stacks[row["stack"]].append(row)
    seen, chosen = set(), []
    for name, rows in stacks.items():
        rows.sort(key=lambda r: r["z_m"])
        mark = tuple(round(r["M_max_kNm"], 0) for r in rows)
        if mark not in seen:
            seen.add(mark)
            chosen.append((name, rows))
    chosen = sorted(chosen, key=lambda c: -c[1][0]["M_max_kNm"])[:4]
    figure, axes = _axes((len(chosen), 4), "Wall piers: envelope of all combinations and designed steel", (10, 2.7 * len(chosen) + 1), share_x=False)
    for r, (name, rows) in enumerate(chosen):
        z = np.array([w["z_m"] for w in rows])
        get = lambda key: np.array([w[key] for w in rows], float)
        panel = axes[4 * r:4 * r + 4]
        panel[0].fill_betweenx(z, get("N_min_kN"), get("N_max_kN"), color=DEMAND, alpha=.18, linewidth=0)
        for key in ("N_min_kN", "N_max_kN"):
            panel[0].plot(get(key), z, color=DEMAND, linewidth=1.6, label="Envelope of all combinations")
        panel[1].plot(get("V_kN"), z, color=DEMAND, linewidth=1.6)
        panel[1].plot(get("shear_stress_limit_MPa") * .8 * get("length_mm") * np.array([r.get("net_mm", r["thickness_mm"]) for r in rows]) / 1e3, z, color=STRENGTH, linewidth=1.6,
                      label="Largest permitted")
        panel[2].plot(get("M_max_kNm"), z, color=DEMAND, linewidth=1.6)
        panel[3].step(100 * get("vertical_steel_mm2") / (get("length_mm") * get("thickness_mm")), z, color=GRAVITY, linewidth=1.8, where="post",
                      label="Designed vertical steel")
        axis, (plane, reach) = name[0], (part[1:] for part in name.split("_"))
        panel[0].set_ylabel(f"Along {axis}, {axis} = {reach} m\nat {'YX'['XY'.index(axis)]} = {plane} m\nHeight (m)", fontsize=8, color=INK)
        for ax, label in zip(panel, ("N (kN), compression +", "V (kN)", "M (kN·m)", "Steel (% of area)")):
            ax.set_title(label if r == 0 else "", fontsize=8, color=INK, loc="left")
            ax.locator_params(axis="x", nbins=4)
    return _finish(figure, axes, path)


def design_use(design, path):
    """Highest use by level of each member group. [REF docs/source/components/nbc105/reinforcement_figures.py.md]"""
    groups = [(g, t) for g, t in (("beams", "Beams"), ("columns", "Columns"), ("walls", "Wall piers"), ("coupling_beams", "Coupling beams"),
                                  ("braces", "Steel braces")) if design[g]]
    figure, axes = _axes((1, len(groups)), "Highest demand over strength at each level", (10, 5.5))
    for ax, (group, title) in zip(axes, groups):
        worst = defaultdict(float)
        for row in design[group]:
            worst[round(row["z_m"], 2)] = max(worst[round(row["z_m"], 2)], row["use"])
        z = sorted(worst)
        ax.barh(z, [min(worst[v], 1.5) for v in z], height=2.4, color=DEMAND)
        ax.axvline(1, color=STRENGTH, linewidth=1.6, label="Limit")
        ax.set_xlim(0, max(1.1, 1.05 * min(max(worst.values()), 1.5)))
        ax.set_title(title, fontsize=9, color=INK, loc="left")
    axes[0].set_ylabel("Height (m)", fontsize=8, color=INK)
    return _finish(figure, axes, path)


def draw(payload, design, actions, place, folder):
    """Save the four figures and return their paths. [REF docs/source/components/nbc105/reinforcement_figures.py.md]"""
    folder = Path(folder)
    return [beam_line(payload, design, actions, place, folder / "Beam_Line_Diagrams.png"),
            column_line(payload, design, actions, place, folder / "Column_Line_Diagrams.png"),
            wall_stacks(design, folder / "Wall_Pier_Diagrams.png"),
            design_use(design, folder / "Design_Use.png")]
