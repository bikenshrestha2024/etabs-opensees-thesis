"""Figures of the design report: drawings of the members and charts of the design results.

Every function takes the recalculated values of the design workbook (class ``Values`` of tools/build_design_report.py) and writes
one PNG. No number is typed here except dimensions of the drawings that the workbook does not hold (grid of the building).

[REF docs/source/tools/design_report_figures.py.md]
"""
from __future__ import annotations

import csv
import math

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt                                 # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle         # noqa: E402
import numpy as np                                                                 # noqa: E402

INK, MUTED, GRID, CONCRETE = "#191919", "#5F5E5A", "#E3E2DE", "#D9D8D3"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = "#257DE0", "#F47230", "#00B894", "#F2A600", "#EE7FAC", "#008A17", "#6A4CE2", "#EC4647"
GRID_X = {"A": -6, "B": 0, "C": 6, "D": 12, "F": 18, "G": 24, "H": 30}
GRID_Y = {"2": 0, "3": 6, "4": 12, "5": 18}
VOIDS = ((6, 8), (16, 18))
OPENINGS = ((8, 10), (14, 16))

_KNOWN = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams.update({"font.family": next(n for n in ("Arial", "Liberation Sans", "DejaVu Sans") if n in _KNOWN), "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.7, "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 9.5, "axes.titleweight": "bold", "lines.linewidth": 1.8})


def _save(fig, path):
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def _drawing(width, height):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def _dimension(ax, a, b, text, *, offset=0.0, side="below", size=8):
    """Dimension line between two points on a horizontal or vertical line."""
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<->", mutation_scale=7, color=MUTED, linewidth=0.8, shrinkA=0, shrinkB=0))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if a[1] == b[1]:
        ax.text(mid[0], mid[1] + (offset if side == "above" else -offset), text, ha="center", va="bottom" if side == "above" else "top", fontsize=size, color=INK)
    else:
        ax.text(mid[0] - offset, mid[1], text, ha="right", va="center", rotation=90, fontsize=size, color=INK)


def _rows(folder, name):
    with (folder / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


# =========================================================================== building

def plan(v, path):
    """Typical floor: columns, beams, walls, coupling beams, trussed bays."""
    fig, ax = _drawing(7.4, 4.9)
    for r in _rows(v.demands, "Beam_Spans"):
        if r["storey"] != "1":
            continue
        line, a, b = float(r["line_m"]), float(r["from_m"]), float(r["to_m"])
        xy, w, h = ((a, line - 0.3), b - a, 0.6) if r["direction"] == "X" else ((line - 0.3, a), 0.6, b - a)
        ax.add_patch(Rectangle(xy, w, h, facecolor="#EFEEEA", edgecolor="#BDBCB6", linewidth=0.6))
    trussed = sorted({(r["bay"], r["family"]) for r in _rows(v.demands, "Braces")})
    for bay in sorted({b for b, _ in trussed}):
        p, q = (tuple(float(c) for c in part.strip("()").split(",")) for part in bay.split(")-("))
        if p > q:
            continue
        along_x = p[1] == q[1]
        shift = (0, 0.62) if along_x and p[1] >= 9 else (0, -0.62) if along_x else (0.62, 0) if p[0] >= 12 else (-0.62, 0)
        ax.plot([p[0] + shift[0], q[0] + shift[0]], [p[1] + shift[1], q[1] + shift[1]], color=RED, linewidth=1.6, dashes=(4, 2))
    for x in (6, 12, 18):
        ax.add_patch(Rectangle((x - 0.3, 6 - 0.3), 0.6, 6.6, facecolor=VIOLET, linewidth=0))
    for y in (6, 12):
        for a, b in ((5.7, 8), (10, 14), (16, 18.3)):
            ax.add_patch(Rectangle((a, y - 0.3), b - a, 0.6, facecolor=VIOLET, linewidth=0))
        for a, b in OPENINGS:
            ax.add_patch(Rectangle((a, y - 0.3), b - a, 0.6, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.8))
    for a, b in VOIDS:
        ax.plot([a + 0.3, b - 0.3], [6.3, 11.7], color=MUTED, linewidth=0.6)
        ax.plot([a + 0.3, b - 0.3], [11.7, 6.3], color=MUTED, linewidth=0.6)
    for c in v.rows("Columns"):
        if c["storey"] == 1:
            s = c["size_mm"] / 1000
            ax.add_patch(Rectangle((c["x_m"] - s / 2, c["y_m"] - s / 2), s, s, facecolor=INK, linewidth=0))
    for name, x in GRID_X.items():
        ax.add_patch(Circle((x, 21.2), 0.75, facecolor="white", edgecolor=MUTED, linewidth=0.8))
        ax.text(x, 21.2, name, ha="center", va="center", fontsize=8)
    for name, y in GRID_Y.items():
        ax.add_patch(Circle((-9.2, y), 0.75, facecolor="white", edgecolor=MUTED, linewidth=0.8))
        ax.text(-9.2, y, name, ha="center", va="center", fontsize=8)
    for a, b in zip(list(GRID_X.values())[:-1], list(GRID_X.values())[1:]):
        _dimension(ax, (a, -2.0), (b, -2.0), "6.0", offset=0.2, size=7.5)
    for a, b in zip(list(GRID_Y.values())[:-1], list(GRID_Y.values())[1:]):
        _dimension(ax, (32.3, a), (32.3, b), "6.0", offset=-1.0, size=7.5)
    for text, x in (("P1", 5.1), ("P2", 11.1), ("P3", 18.9)):
        ax.text(x, 9, text, color=VIOLET, fontsize=9, fontweight="bold", ha="center", va="center")
    for text, x, y in (("S1", 9, 12.75), ("S2", 15, 12.75), ("S3", 9, 5.25), ("S4", 15, 5.25)):
        ax.text(x, y, "lintel", color=VIOLET, fontsize=7.5, ha="center", va="center")
    for text, x in (("lift", 7), ("lift", 17)):
        ax.text(x, 9, text, fontsize=7.5, ha="center", va="center", color=MUTED, bbox=dict(facecolor="white", edgecolor="none", pad=0.8))
    handles = [Rectangle((0, 0), 1, 1, facecolor=INK), Rectangle((0, 0), 1, 1, facecolor="#EFEEEA", edgecolor="#BDBCB6"), Rectangle((0, 0), 1, 1, facecolor=VIOLET), Rectangle((0, 0), 1, 1, facecolor="#C9BEF5", edgecolor=VIOLET), plt.Line2D([], [], color=RED, linewidth=1.6, dashes=(4, 2))]
    ax.legend(handles, ["Column", "Beam 600 × 800", "Shear wall 600", "Coupling beam (lintel)", "Bay with diagonals, storeys 23 and 25"], loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=3, fontsize=8, handlelength=1.6)
    ax.set_xlim(-10.4, 33.6)
    ax.set_ylim(-3.6, 22.4)
    return _save(fig, path)


def elevation(v, path):
    """Section through grid line 3 (y = 6 m): walls, openings, trusses."""
    fig, ax = _drawing(4.6, 7.4)
    h, n = v("h"), int(v("ns"))
    for s in range(n + 1):
        ax.plot([-6, 30], [s * h, s * h], color="#BDBCB6", linewidth=1.6 if s else 2.4)
    for x in (-6, 0, 24, 30):
        ax.add_patch(Rectangle((x - 0.55, 0), 1.1, n * h, facecolor="#8C8B86", linewidth=0))
    for a, b in ((5.7, 8), (10, 14), (16, 18.3)):
        ax.add_patch(Rectangle((a, 0), b - a, n * h, facecolor=VIOLET, alpha=0.85, linewidth=0))
    for s in range(1, n + 1):
        for a, b in OPENINGS:
            ax.add_patch(Rectangle((a, s * h - 1.5), b - a, 1.5, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.4))
    for r in _rows(v.demands, "Braces"):
        p, q = (tuple(float(c) for c in part.strip("()").split(",")) for part in r["bay"].split(")-("))
        if p[1] == q[1] == 6:
            s = int(r["storey"])
            ax.plot([p[0], q[0]], [(s - 1) * h, s * h], color=RED, linewidth=1.8)
    for s, text in ((25, "cap truss, storey 25"), (23, "outrigger and belt, storey 23"), (1, "storey 1, h = 3.8 m")):
        ax.text(32.4, (s - 0.5) * h, text, fontsize=8, va="center")
        ax.plot([30.8, 32.0], [(s - 0.5) * h] * 2, color=MUTED, linewidth=0.7)
    for name, x in GRID_X.items():
        ax.text(x, -4.2, name, ha="center", fontsize=8)
    _dimension(ax, (-9.5, 0), (-9.5, n * h), f"{n} × {h:g} = {n * h:g} m", offset=1.2)
    ax.text(12, -8.6, "32 supports: 18 columns, 14 wall points", ha="center", fontsize=8, color=MUTED)
    ax.set_xlim(-13, 53)
    ax.set_ylim(-10, n * h + 3)
    return _save(fig, path)


# =========================================================================== earthquake

def spectrum(v, path):
    from components.nbc105.clause_04_seismic_hazard import spectral_shape_factor
    t = np.linspace(0.0, 6.0, 1201)
    scale = v("Z") * v("I")
    dynamic = np.array([spectral_shape_factor(float(x), "C", method="dynamic") for x in t]) * scale
    static = np.array([spectral_shape_factor(float(x), "C", method="equivalent_static") for x in t]) * scale
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    ax.plot(t, static, color=MUTED, linewidth=1.2, dashes=(4, 2), label="Elastic, equivalent static method")
    ax.plot(t, dynamic, color=BLUE, label="Elastic, response spectrum method")
    ax.plot(t, dynamic / v("Ou"), color=AQUA, label="Target of the time histories, C(T)/Ωu")
    ax.plot(t, dynamic / (v("Rmu") * v("Ou")), color=ORANGE, label="Design (ULS), C(T)/(Rμ Ωu)")
    for name, value in (("X", v.cell("Modes", "period_s", 1)), ("Y", v.cell("Modes", "period_s", 0))):
        ax.axvline(value, ymax=0.68, color=INK, linewidth=0.8, dashes=(2, 2))
        ax.text(value + 0.05, 0.57, f"T1 in {name}\n{value:.2f} s", fontsize=8)
    ax.set_xlabel("Period, s")
    ax.set_ylabel("Spectral acceleration, g")
    ax.set_xlim(0, 6)
    ax.set_ylim(0, 0.95)
    ax.legend(fontsize=8, loc="upper right")
    return _save(fig, path)


def _by_height(v, series, path, xlabel, note=None, xlim=None):
    """Two panels, X and Y, a value for each storey. ``series``: (key prefix, label, color, factor, dashes)."""
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.9), sharey=True)
    rows = v.rows("Storeys")
    s = [r["storey"] for r in rows]
    for ax, axis in zip(axes, "XY"):
        for key, label, color, factor, dashes in series:
            ax.plot([r[f"{key}{axis}"] * factor for r in rows], s, color=color, label=label, dashes=dashes or (1, 0), marker="o", markersize=2.6)
        ax.set_title(f"Direction {axis}")
        ax.set_xlabel(xlabel)
        ax.set_yticks([1, 5, 10, 15, 20, 23, 25])
        ax.set_ylim(0.5, 25.5)
        ax.set_xlim(*(xlim or (0, None)))
        if note:
            ax.text(0.98, 0.03, note, transform=ax.transAxes, ha="right", fontsize=7.5, color=MUTED)
    axes[0].set_ylabel("Storey")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=len(series), fontsize=8, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout()
    return _save(fig, path)


def storey_shear(v, path):
    return _by_height(v, (("Vesm", "Equivalent static", MUTED, 1e-3, (4, 2)), ("mrsm_shear_kN_", "Response spectrum, as analysed", AQUA, 1e-3, None), ("mrsm_shear_scaled_kN_", "Response spectrum, scaled (design)", BLUE, 1e-3, None), ("ltha_shear_kN_", "Time history mean / Rμ", ORANGE, 1e-3, None)), path, "Storey shear, MN")


def drift(v, path):
    return _by_height(v, (("mrsm_design_drift_", "Response spectrum", BLUE, 100, None), ("ltha_drift_", "Time history, mean of eight pairs", ORANGE, 100, None)), path, "Design storey drift, %", note="limit 2.5 %, outside the chart", xlim=(0, 1.0))


# =========================================================================== load path

def load_path(v, path):
    """Left: members that take a floor load from the slab. Right: members that bring each load to the supports."""
    rows = [r for r in v.rows("Sources") if isinstance(r["C"], (int, float)) and r["C"] + r["W"] > 1 and r["load"] != "Total"]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw={"width_ratios": [1, 2.1]})
    live = next(r for r in rows if r["load"] == "Live")
    parts = (("sb", "Beams", AQUA), ("sc", "Columns", ORANGE), ("sw", "Walls", VIOLET), ("sl", "Coupling\nbeams", YELLOW))
    total = sum(live[k] for k, *_ in parts)
    for i, (k, label, color) in enumerate(parts):
        ax.bar(i, live[k] / total * 100, width=0.62, color=color)
        ax.text(i, live[k] / total * 100 + 1.2, f"{live[k] / total * 100:.0f} %", ha="center", fontsize=8)
    ax.set_xticks(range(4), [label for _, label, _ in parts], fontsize=8)
    ax.set_ylim(0, 55)
    ax.set_ylabel("Share, %")
    ax.set_title("From the slab to")
    ax.grid(axis="x", visible=False)
    y = np.arange(len(rows))[::-1]
    c = np.array([r["C"] / (r["C"] + r["W"]) * 100 for r in rows])
    bx.barh(y, c, color=ORANGE, height=0.6, label="Columns", edgecolor="white", linewidth=1.2)
    bx.barh(y, 100 - c, left=c, color=VIOLET, height=0.6, label="Walls", edgecolor="white", linewidth=1.2)
    for yi, value in zip(y, c):
        if value > 8:
            bx.text(value / 2, yi, f"{value:.0f} %", ha="center", va="center", fontsize=8)
        if value < 92:
            bx.text((value + 100) / 2, yi, f"{100 - value:.0f} %", ha="center", va="center", fontsize=8, color="white")
    names = {"Wall": "Masonry walls", "Wall self-weight": "Shear wall weight", "Shear wall": "Shear wall weight"}
    bx.set_yticks(y, [names.get(str(r["load"]), str(r["load"])) for r in rows], fontsize=8)
    bx.set_xlim(0, 100)
    bx.set_xlabel("Share of the support reaction, %")
    bx.set_title("Into the supports through", pad=18)
    bx.grid(axis="y", visible=False)
    bx.legend(ncol=2, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 0.985))
    fig.tight_layout()
    return _save(fig, path)


def supports(v, path):
    """Reactions of the 32 supports under D + L."""
    fig, ax = _drawing(7.0, 4.2)
    for x in (6, 12, 18):
        ax.plot([x, x], [6, 12], color="#C9BEF5", linewidth=7, solid_capstyle="butt", zorder=1)
    for y in (6, 12):
        for a, b in ((6, 8), (10, 14), (16, 18)):
            ax.plot([a, b], [y, y], color="#C9BEF5", linewidth=7, solid_capstyle="butt", zorder=1)
    for r in v.rows("SupportLoads"):
        x, y = (float(c) for c in r["p"].strip("()").split(","))
        column = r["m"] == "Column"
        ax.add_patch(Circle((x, y), 0.62 * math.sqrt(r["s1"] / 1e4), facecolor=ORANGE if column else VIOLET, edgecolor="white", linewidth=0.8, zorder=2))
        down = (not column and y == 6) or (column and y == 0) or (column and y == 6)
        ax.text(x, y + (-1.35 if down else 1.35), f"{r['s1'] / 1000:.1f}", ha="center", va="center", fontsize=7.5, zorder=3)
    ax.legend([Circle((0, 0), 1, facecolor=ORANGE), Circle((0, 0), 1, facecolor=VIOLET)], ["Column support", "Wall support"], loc="upper center", bbox_to_anchor=(0.5, 0.03), ncol=2, fontsize=8)
    ax.set_xlim(-8, 32)
    ax.set_ylim(-3.2, 20.6)
    return _save(fig, path)


# =========================================================================== beams and columns

def beam(v, path):
    """Section at the support and link zones of the example beam."""
    b, D, cover, dl, dia = v("bw"), v("bD"), v("cov_b"), v("bx_dl"), v("bx_dia")
    nt, nb, legs = int(v("bx_nt")), int(v("bx_nb")), int(v("bx_legs"))
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.4, 3.0), gridspec_kw={"width_ratios": [1, 2.3]})
    for a in (ax, bx):
        a.set_aspect("equal")
        a.axis("off")
    ax.add_patch(Rectangle((0, 0), b, D, facecolor="#F1F0EC", edgecolor=INK, linewidth=1.2))
    e = cover + dl / 2
    ax.add_patch(Rectangle((e, e), b - 2 * e, D - 2 * e, fill=False, edgecolor=BLUE, linewidth=1.6))
    first, last = cover + dl + dia / 2, b - cover - dl - dia / 2
    for n, y in ((nt, D - cover - dl - dia / 2), (nb, cover + dl + dia / 2)):
        for x in np.linspace(first, last, n):
            ax.add_patch(Circle((x, y), dia / 2, facecolor=INK, linewidth=0))
    inner = np.linspace(first, last, nt)[[3, 6]] if legs == 4 and nt >= 7 else ()
    for x in inner:
        ax.plot([x, x], [e, D - e], color=BLUE, linewidth=1.4)
    ax.text(b / 2, D + 40, f"{nt} T{dia:.0f}", ha="center", va="bottom", fontsize=8.5)
    ax.text(b / 2, -40, f"{nb} T{dia:.0f}", ha="center", va="top", fontsize=8.5)
    _dimension(ax, (0, -150), (b, -150), f"{b:.0f}", offset=15)
    _dimension(ax, (-70, 0), (-70, D), f"{D:.0f}", offset=20)
    ax.text(b + 30, D / 2, f"{legs}-leg links\nT{dl:.0f}", fontsize=8, color=INK, va="center")
    ax.set_xlim(-190, b + 330)
    ax.set_ylim(-260, D + 130)
    row = next(r for r in v.rows("BeamDesign") if r["mark"] == v("bx_mark"))
    ln, zone, s1, s2 = v("bx_ln") * 1000, 2 * v("bx_d"), row["s1"], row["s2"]
    bx.add_patch(Rectangle((-600, -500), 600, D + 1000, facecolor=CONCRETE, linewidth=0))
    bx.add_patch(Rectangle((ln, -500), 600, D + 1000, facecolor=CONCRETE, linewidth=0))
    bx.add_patch(Rectangle((0, 0), ln, D, facecolor="#F1F0EC", edgecolor=INK, linewidth=1.0))
    x = 50.0
    while x <= ln - 50 + 1e-6:
        end = x <= zone or x >= ln - zone
        bx.plot([x, x], [45, D - 45], color=BLUE, linewidth=0.9)
        x += s1 if end else s2
    for y in (60, D - 60):
        bx.plot([-450, ln + 450], [y, y], color=INK, linewidth=1.8)
    _dimension(bx, (0, -190), (zone, -190), f"T{dl:.0f} at {s1:.0f}\n2d = {zone:.0f}", offset=40)
    _dimension(bx, (zone, -190), (ln - zone, -190), f"T{dl:.0f} at {s2:.0f}", offset=40)
    _dimension(bx, (ln - zone, -190), (ln, -190), f"T{dl:.0f} at {s1:.0f}", offset=40)
    _dimension(bx, (0, D + 180), (ln, D + 180), f"clear span {ln:.0f}", offset=40, side="above")
    bx.set_xlim(-650, ln + 650)
    bx.set_ylim(-620, D + 620)
    return _save(fig, path)


def _column(ax, v, t, x0=0.0):
    B, cover, dl, dia, n = v(f"B{t}"), v("cov_c"), v(f"pl{t}"), v(f"ph{t}"), int(v(f"m{t}"))
    ax.add_patch(Rectangle((x0, 0), B, B, facecolor="#F1F0EC", edgecolor=INK, linewidth=1.2))
    e = cover + dl / 2
    ax.add_patch(Rectangle((x0 + e, e), B - 2 * e, B - 2 * e, fill=False, edgecolor=BLUE, linewidth=1.5))
    at = np.linspace(cover + dl + dia / 2, B - cover - dl - dia / 2, n)
    for p in at[1:-1]:
        ax.plot([x0 + p, x0 + p], [e, B - e], color=BLUE, linewidth=0.9)
        ax.plot([x0 + e, x0 + B - e], [p, p], color=BLUE, linewidth=0.9)
    for i, p in enumerate(at):
        for j, q in enumerate(at):
            if i in (0, n - 1) or j in (0, n - 1):
                ax.add_patch(Circle((x0 + p, q), dia / 2 * 1.15, facecolor=INK, linewidth=0, zorder=3))
    _dimension(ax, (x0, -70), (x0 + B, -70), f"{B:.0f} × {B:.0f}", offset=15)
    ax.text(x0 + B / 2, B + 45, f"{int(v(f'nb{t}'))} T{dia:.0f} ({v(f'rho{t}'):.2%})\n{int(v(f'lg{t}'))}-leg links T{dl:.0f} at {v(f's{t}'):.0f}", ha="center", va="bottom", fontsize=8.5)
    return B


def column_sections(v, path):
    fig, ax = _drawing(5.6, 3.1)
    first = _column(ax, v, "A")
    second = _column(ax, v, "B", first + 700)
    ax.set_xlim(-80, first + 780 + second)
    ax.set_ylim(-230, second + 330)
    return _save(fig, path)


def column_curves(v, path):
    """Capacity curves with the resultant moment of every column and load state."""
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 3.6))
    states = ("EXC", "EXT", "EYC", "EYT", "ETHC", "ETHT")
    for ax, t, size in zip(axes, "AB", (1100, 1250)):
        curve = v.rows(f"Curve{t}")
        ax.plot([r["M"] / 1000 for r in curve], [r["N"] / 1000 for r in curve], color=BLUE, label="Capacity, one axis (IS 456 39.1)")
        ax.axhline(v(f"Pmax{t}") / 1000, color=RED, linewidth=1.2, dashes=(4, 2), label="Axial limit of the design")
        m, p = [], []
        for r in v.rows("Columns"):
            if r["size_mm"] != size:
                continue
            for s in states:
                axis = s[:-1]
                m.append(math.hypot(r[f"X{axis}"], r[f"Y{axis}"]) / 1000)
                p.append(r[f"N{s}"] / 1000)
        ax.scatter(m, p, s=5, color=ORANGE, alpha=0.6, linewidths=0, label="Earthquake states of all storeys")
        ax.set_title(f"Column {size} × {size}")
        ax.set_xlabel("Moment, MN m")
        ax.set_xlim(0, None)
    axes[0].set_ylabel("Axial force, MN (compression +)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout()
    return _save(fig, path)


# =========================================================================== walls

def pier_sections(v, path):
    """Outline of P1 and P2 with the zones of concentrated bars, storeys 1 to 3."""
    fig, ax = _drawing(7.2, 4.6)

    def bars(x0, y0, w, h, n, dia, sides=None):
        """Bars around a zone, two rows along the longer side."""
        c = 60
        if w >= h:
            k = n // 2
            for y in (y0 + c, y0 + h - c):
                for x in np.linspace(x0 + c, x0 + w - c, k):
                    ax.add_patch(Circle((x, y), dia * 0.9, facecolor=INK, linewidth=0, zorder=4))
        else:
            k = n // 2
            for x in (x0 + c, x0 + w - c):
                for y in np.linspace(y0 + c, y0 + h - c, k):
                    ax.add_patch(Circle((x, y), dia * 0.9, facecolor=INK, linewidth=0, zorder=4))

    zone = v("Lc")
    # P1: web 600 x 6600, flanges to x = 2300 from the outer face
    for xy, w, h in (((0, 0), 600, 6600), ((0, 0), 2300, 600), ((0, 6000), 2300, 600)):
        ax.add_patch(Rectangle(xy, w, h, facecolor="#E9E4FB", edgecolor="none"))
    ax.add_patch(Polygon([(0, 0), (2300, 0), (2300, 600), (600, 600), (600, 6000), (2300, 6000), (2300, 6600), (0, 6600)], closed=True, fill=False, edgecolor=VIOLET, linewidth=1.3))
    nc, nf, dc, df = int(v("nc1A")), int(v("nf1A")), v("dc1A"), v("df1A")
    for y0, side in ((0, 1), (6600 - zone, 1)):
        ax.add_patch(Rectangle((0, y0), 600, zone, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.6))
        bars(0, y0, 600, zone, nc, dc)
    for y0 in (0, 6000):
        ax.add_patch(Rectangle((2300 - zone, y0), zone, 600, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.6, alpha=0.9))
        bars(2300 - zone, y0, zone, 600, nf, df)
    ax.text(300, 3300, f"T{v('wv'):.0f} at {v('ws_'):.0f}, both faces", ha="center", va="center", fontsize=7.5, rotation=90)
    ax.text(1150, 7250, "P1 (P3 mirrored)", ha="center", fontsize=9, fontweight="bold")
    ax.text(2500, 5400, f"corner {nc} T{dc:.0f}\nflange end {nf} T{df:.0f}", fontsize=8, va="top")
    _dimension(ax, (0, -350), (2300, -350), "2300", offset=80)
    _dimension(ax, (-350, 0), (-350, 6600), "6600", offset=90)
    # P2: web 600 x 6600 at the middle of 4000 wide flanges
    X = 7000
    for xy, w, h in (((X + 1700, 0), 600, 6600), ((X, 0), 4000, 600), ((X, 6000), 4000, 600)):
        ax.add_patch(Rectangle(xy, w, h, facecolor="#E9E4FB", edgecolor="none"))
    outline = [(X, 0), (X + 4000, 0), (X + 4000, 600), (X + 2300, 600), (X + 2300, 6000), (X + 4000, 6000), (X + 4000, 6600), (X, 6600), (X, 6000), (X + 1700, 6000), (X + 1700, 600), (X, 600)]
    ax.add_patch(Polygon(outline, closed=True, fill=False, edgecolor=VIOLET, linewidth=1.3))
    nc, nf, dc, df = int(v("nc2A")), int(v("nf2A")), v("dc2A"), v("df2A")
    for y0 in (0, 6600 - zone):
        ax.add_patch(Rectangle((X + 1700, y0), 600, zone, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.6))
        bars(X + 1700, y0, 600, zone, nc, dc)
    for y0 in (0, 6000):
        for x0 in (X, X + 4000 - zone):
            ax.add_patch(Rectangle((x0, y0), zone, 600, facecolor="#C9BEF5", edgecolor=VIOLET, linewidth=0.6, alpha=0.9))
            bars(x0, y0, zone, 600, nf, df)
    ax.text(X + 2000, 7250, "P2", ha="center", fontsize=9, fontweight="bold")
    ax.text(X + 4250, 5400, f"web end {nc} T{dc:.0f}\nflange ends {nf} T{df:.0f}", fontsize=8, va="top")
    ax.text(X + 2000, 3300, f"T{v('wv'):.0f} at {v('ws_'):.0f}, both faces", ha="center", va="center", fontsize=7.5, rotation=90)
    _dimension(ax, (X, -350), (X + 4000, -350), "4000", offset=80)
    ax.set_xlim(-900, X + 7600)
    ax.set_ylim(-1000, 7900)
    return _save(fig, path)


def pier_use(v, path):
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.7), sharey=True)
    best, stress = {}, {}
    for r in v.rows("Piers"):
        k = (r["set"], r["storey"])
        best[k], stress[k] = max(best.get(k, 0), r["U"]), max(stress.get(k, 0), r["sg"])
    for name, color in (("P1", VIOLET), ("P2", BLUE), ("P3", AQUA)):
        s = sorted(q for p, q in best if p == name)
        axes[0].plot([best[name, q] for q in s], s, color=color, label=name, marker="o", markersize=2.6, dashes=(4, 2) if name == "P3" else (1, 0))
        axes[1].plot([stress[name, q] for q in s], s, color=color, label=name, marker="o", markersize=2.6, dashes=(4, 2) if name == "P3" else (1, 0))
    axes[0].axvline(1.0, color=RED, linewidth=1.2)
    axes[0].text(0.985, 24.6, "limit", ha="right", va="top", fontsize=8, color=INK)
    axes[0].set_xlim(0, 1.08)
    axes[0].set_xlabel("Use of the pier, axial force and moments")
    axes[0].set_ylabel("Storey")
    axes[1].axvline(0.2 * v("fck"), color=RED, linewidth=1.2)
    axes[1].text(0.2 * v("fck") + 0.4, 24.6, "0.2 fck: boundary\nelement needed", va="top", fontsize=8)
    axes[1].set_xlabel("Largest elastic compression, MPa")
    axes[1].set_xlim(0, None)
    for ax in axes:
        ax.set_yticks([1, 5, 10, 15, 20, 23, 25])
        ax.set_ylim(0.5, 25.5)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout()
    return _save(fig, path)


def coupling_beam(v, path):
    """Diagonally reinforced lintel: elevation and section."""
    ln, D, tw, la, angle = 2000.0, v("lD"), v("tw"), v("lx_la"), math.radians(v("cb_al"))
    n, dia, a = int(v("lx_n")), v("lx_d"), v("cb_a")
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.4, 3.3), gridspec_kw={"width_ratios": [2.6, 1]})
    for q in (ax, bx):
        q.set_aspect("equal")
        q.axis("off")
    room = 2100
    for x0 in (-room, ln):
        ax.add_patch(Rectangle((x0, -2300), room, 2300 + D + 1000, facecolor="#E9E4FB", edgecolor="none"))
    ax.add_patch(Rectangle((0, 0), ln, D, facecolor="#F1F0EC", edgecolor=INK, linewidth=1.0))
    ax.text(ln / 2, -900, "opening\n2.0 × 2.3 m", ha="center", va="center", fontsize=8, color=MUTED)
    for sign in (1, -1):
        y1, y2 = (a, D - a) if sign == 1 else (D - a, a)
        slope = (y2 - y1) / ln
        x = np.array([-la * math.cos(angle), ln + la * math.cos(angle)])
        y = y1 + slope * x
        for shift in (-55, 0, 55):
            ax.plot(x, y + shift, color=INK, linewidth=1.3, zorder=3)
        for s in np.arange(-la * math.cos(angle) + 100, ln + la * math.cos(angle) - 60, 140):
            cx, cy = s, y1 + slope * s
            nx, ny = -math.sin(math.atan(slope)), math.cos(math.atan(slope))
            ax.plot([cx - 95 * nx, cx + 95 * nx], [cy - 95 * ny, cy + 95 * ny], color=BLUE, linewidth=0.8, zorder=2)
    for y in np.arange(120, D - 60, 180):
        ax.plot([-250, ln + 250], [y, y], color=AQUA, linewidth=0.6, zorder=1)
    ax.text(ln / 2, D + 330, f"2 × {n} T{dia:.0f}\nlinks T{v('cb_dl'):.0f} at {v('cb_s'):.0f}", ha="center", va="bottom", fontsize=8.5)
    ax.text(ln + 420, D / 2, f"{v('cb_al'):.1f}°", fontsize=8, va="center")
    _dimension(ax, (-la * math.cos(angle), -1500), (0, -1500), f"anchorage {la:.0f}", offset=40, size=7.5)
    _dimension(ax, (0, -260), (ln, -260), f"{ln:.0f}", offset=30)
    ax.set_xlim(-room - 50, ln + room + 50)
    ax.set_ylim(-2350, D + 1050)
    bx.add_patch(Rectangle((0, 0), tw, D, facecolor="#F1F0EC", edgecolor=INK, linewidth=1.0))
    b1, b2 = v("cb_b1"), v("cb_b2")
    for cy in (a, D - a):
        bx.add_patch(Rectangle((tw / 2 - b1 / 2, cy - b2 / 2), b1, b2, fill=False, edgecolor=BLUE, linewidth=1.4))
        across, rows = max(2, n // 3), 3
        for y in np.linspace(cy - b2 / 2 + 34, cy + b2 / 2 - 34, rows):
            for x in np.linspace(tw / 2 - b1 / 2 + 34, tw / 2 + b1 / 2 - 34, across):
                bx.add_patch(Circle((x, y), dia / 2, facecolor=INK, linewidth=0))
    bx.add_patch(Rectangle((32, 32), tw - 64, D - 64, fill=False, edgecolor=AQUA, linewidth=1.0))
    _dimension(bx, (0, -60), (tw, -60), f"{tw:.0f}", offset=20)
    _dimension(bx, (-70, 0), (-70, D), f"{D:.0f}", offset=20)
    bx.text(tw / 2, D + 60, "section at the wall face", ha="center", va="bottom", fontsize=8.5)
    bx.set_xlim(-230, tw + 120)
    bx.set_ylim(-240, D + 230)
    return _save(fig, path)


def lintel_height(v, path):
    rows = v.rows("LintelBars")
    s = [r["storey"] for r in rows]
    fig, ax = plt.subplots(figsize=(5.6, 3.7))
    ax.plot([r["VR"] / 1000 for r in rows for _ in (0, 1)], [q + d for q in s for d in (-0.5, 0.5)], color=BLUE, label="Shear that the diagonals carry")
    ax.plot([r["V"] / 1000 for r in rows], s, color=ORANGE, marker="o", markersize=3, label="Largest design shear of the storey")
    ax.set_xlabel("Shear of one coupling beam, MN")
    ax.set_ylabel("Storey")
    ax.set_yticks([1, 5, 10, 15, 20, 25])
    ax.set_xlim(0, 5)
    ax.set_ylim(0.5, 25.5)
    ax.legend(fontsize=8, loc="upper right")
    return _save(fig, path)


# =========================================================================== steel, dampers

def braces(v, path):
    """Largest factored forces of the diagonals against their strength."""
    rows = v.rows("Braces")
    names = ("Outrigger", "Belt truss", "Cap truss")
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    y = np.arange(3)[::-1]
    comp = [max(r["Nc"] for r in rows if r["name"] == n) / 1000 for n in names]
    tens = [max(r["Nt"] for r in rows if r["name"] == n) / 1000 for n in names]
    big = [max(r["Na"] for r in rows if r["name"] == n) / 1000 for n in names]
    for shift, values, color, label in ((0.26, comp, BLUE, "Compression, design"), (0.0, tens, AQUA, "Tension, design"), (-0.26, big, YELLOW, "2.75 times the earthquake (Annex B 6.2)")):
        ax.barh(y + shift, values, height=0.22, color=color, label=label)
        for yi, value in zip(y + shift, values):
            ax.text(value + 0.05, yi, f"{value:.2f}", va="center", fontsize=8)
    for value, text, side in ((v("br_Pd") / 1000, "compression\nstrength", -1), (v("br_Td") / 1000, "tension\nstrength", 1)):
        ax.axvline(value, color=RED, linewidth=1.3)
        ax.text(value + 0.07 * side, 2.5, text, fontsize=8, va="top", ha="left" if side > 0 else "right")
    ax.set_yticks(y, names)
    ax.set_xlim(0, 7.6)
    ax.set_ylim(-0.5, 2.6)
    ax.set_xlabel("Axial force of one diagonal, MN")
    ax.grid(axis="y", visible=False)
    ax.legend(fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3)
    return _save(fig, path)


def dampers(v, path):
    """Response with dampers divided by the response with steel diagonals."""
    keep = (("base_shear_X_kN", "Base shear X"), ("base_shear_Y_kN", "Base shear Y"), ("roof_uy_m", "Roof displacement Y"), ("drift_X", "Drift X"), ("drift_Y", "Drift Y"), ("support_uplift_kN", "Support uplift"), ("lintel_shear_kN", "Coupling beam shear"), ("pier_P2_M_X_kNm", "Pier P2, moment"),
            ("diagonals_conventional_outrigger_N_kN", "Outrigger diagonals\nthat stay steel"), ("diagonals_belt_truss_N_kN", "Belt diagonals"))
    rows = {r["q"]: r for r in v.rows("SuiteResponse")}
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    y = np.arange(len(keep))[::-1]
    for shift, key, color, label in ((0.19, "r_C100", BLUE, "5 % damping of the building"), (-0.19, "r_C100_D25", ORANGE, "2.5 % damping of the building")):
        values = [(rows[q][key] - 1) * 100 for q, _ in keep]
        ax.barh(y + shift, values, height=0.34, color=color, label=label)
        for yi, value in zip(y + shift, values):
            ax.text(value + (0.4 if value > 0 else -0.4), yi, f"{value:+.0f} %", va="center", ha="left" if value > 0 else "right", fontsize=7.5)
    ax.axvline(0, color=INK, linewidth=0.9)
    ax.set_yticks(y, [label for _, label in keep])
    ax.set_xlim(-22, 30)
    ax.set_xlabel("Change by the 40 dampers against steel diagonals, %")
    ax.grid(axis="y", visible=False)
    ax.legend(fontsize=8, loc="lower center", bbox_to_anchor=(0.42, 1.0), ncol=2)
    return _save(fig, path)


# =========================================================================== floor, concrete, sensitivity

def diaphragm(v, path):
    """Change of the wall shear at a floor, equal storey forces: rigid floor, slab stiffness, half of it."""
    shear = {(r["floor_model"], r["direction"], int(r["floor"])): float(r["wall_storey_shear_kN"]) for r in _rows(v.demands, "Rigid_Floor_Forces")}
    floors = (1, 22, 23, 24, 25)
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.9), sharey=True)
    for ax, axis in zip(axes, "XY"):
        x = np.arange(len(floors))
        for i, (model, label, color) in enumerate((("RIGID", "Rigid floor", BLUE), ("SLAB_1", "Slab with its stiffness", ORANGE), ("SLAB_0p5", "Slab with half of its stiffness", YELLOW))):
            change = [abs(shear[model, axis, f] - shear.get((model, axis, f + 1), 0.0)) / 1000 for f in floors]
            ax.bar(x + (i - 1) * 0.27, change, width=0.25, color=color, label=label)
        ax.set_xticks(x, [str(f) for f in floors])
        ax.set_title(f"Direction {axis}")
        ax.set_xlabel("Floor")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Change of the wall shear, MN")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout()
    return _save(fig, path)


def confinement(v, path):
    rows = v.rows("ConfinedCurve")
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    for key, label, color, dashes in (("u", "Plain concrete", MUTED, (4, 2)), ("a", "Column 1100", ORANGE, None), ("w", "Wall end P2", VIOLET, None), ("l", "Lintel diagonal", BLUE, None), ("g", "Beam end", AQUA, None)):
        ax.plot([r[f"e{key}"] * 100 for r in rows], [r[f"f{key}"] for r in rows], color=color, dashes=dashes or (1, 0), label=label)
    ax.set_xlabel("Strain, %")
    ax.set_ylabel("Stress, MPa")
    ax.set_xlim(0, None)
    ax.set_ylim(0, None)
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=5, fontsize=8, bbox_to_anchor=(0.5, -0.14), columnspacing=1.2, handlelength=1.6)
    return _save(fig, path)


def sensitivity(v, path):
    """Change of the largest drift in Y by one setting at a time."""
    modal = {r["v"]: r for r in v.rows("ModalStudy")}
    stiff = v.rows("StiffnessStudy")
    bars = [("Damping 2.5 % instead of 5 %", modal["damping 2.5 %"]["q3"]), ("Rayleigh instead of modal damping", next(r["q3"] for k, r in modal.items() if k.startswith("Rayleigh"))), ("Gross wall stiffness", (stiff[0]["rd"] - 1) * 100), ("Uncracked wall stiffness, 0.80", (stiff[2]["rd"] - 1) * 100),
            ("Wall mesh 1 m", (stiff[4]["rd"] - 1) * 100), ("Six modes instead of thirty", next(r["q3"] for k, r in modal.items() if k == "6 modes")), ("Time step 0.02 s", next(r["q3"] for k, r in modal.items() if k.startswith("step 0.02")))]
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    y = np.arange(len(bars))[::-1]
    values = [b for _, b in bars]
    ax.barh(y, values, height=0.55, color=[ORANGE if q > 0 else BLUE for q in values])
    for yi, value in zip(y, values):
        ax.text(value + (0.8 if value >= 0 else -0.8), yi, f"{value:+.1f} %" if abs(value) >= 0.05 else "0.0 %", va="center", ha="left" if value >= 0 else "right", fontsize=8)
    ax.axvline(0, color=INK, linewidth=0.9)
    ax.set_yticks(y, [a for a, _ in bars])
    ax.set_xlim(-32, 48)
    ax.set_xlabel("Change of the largest storey drift in Y, %")
    ax.grid(axis="y", visible=False)
    return _save(fig, path)


FIGURES = {f.__name__: f for f in (plan, elevation, spectrum, storey_shear, drift, load_path, supports, beam, column_sections, column_curves, pier_sections, pier_use, coupling_beam, lintel_height, braces, dampers, diaphragm, confinement, sensitivity)}
