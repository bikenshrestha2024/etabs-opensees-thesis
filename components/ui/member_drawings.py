"""Drawings and curves of one member: section, side view, view from above, 3D bars, place, stress and strain, and hysteresis.

The drawings are to scale and take every size from ``member_details``. They show the bars that the nonlinear model has. They are no shop drawings:
bends, laps and the exact place of the inner hoop legs belong to the detailing.

[REF docs/source/components/ui/member_drawings.py.md]
"""
from __future__ import annotations

import math

import numpy as np

from components.nbc105 import member_details as details

INK, MUTED, COVER, CORE = "#1d3a46", "#6b7f89", "#e3e6e8", "#cfe3ee"
BAR, HOOP, PLATE, BLUE, ORANGE, GREEN = "#7a2e12", "#0b7285", "#e08a1e", "#1f6fb2", "#d9730d", "#2b8a3e"
DEVELOPMENT = 59.4                                                            # bar diameters for the diagonals in Fe550, NBC 105:2025 Annex A Table 4.3, p. 74, and §5.5(3), p. 79
PIECE = 1.5                                                                   # m, length of the piece in the 3D view
VIEWS = {"Beam": ("Overview", "Section", "Side view", "From above", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Column": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Shear wall": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Coupling beam": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Steel brace": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Damper": ("Overview", "Side view", "Place", "Force and speed", "Hysteresis")}
PANELS = {"Beam": (("Section", "3D bars"), ("Side view", "From above"), ("Stress and strain", "Hysteresis")), "Damper": (("Side view", "Place"), ("Force and speed", "Hysteresis"))}
USUAL = (("Section", "3D bars"), ("Side view", "Place"), ("Stress and strain", "Hysteresis"))
SHEET = {"Overview": (9.8, 8.6)}                                              # inches of a drawing. The form scales the whole sheet
ONE = (9.6, 6.2)


def views(family):
    """Names of the drawings that a family has. [REF docs/source/components/ui/member_drawings.py.md]"""
    return VIEWS[family]


# --- small helpers ---

def _bare(ax, equal=True):
    if equal:
        ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ax.spines.values():
        side.set_visible(False)


def _box(ax, x, y, width, height, face, edge=INK, line=.8, **more):
    from matplotlib.patches import Rectangle

    ax.add_patch(Rectangle((x, y), width, height, facecolor=face, edgecolor=edge, linewidth=line, **more))


def _bars(ax, bars):
    from matplotlib.patches import Circle

    for y, z, d in bars:
        ax.add_patch(Circle((y, z), d / 2, facecolor=BAR, edgecolor="none", gid="bar", zorder=4))


def _lines(ax, segments, colour, width=1.):
    from matplotlib.collections import LineCollection

    ax.add_collection(LineCollection(segments, colors=colour, linewidths=width))


def _measure(ax, a, b, text, away=(0, 0), rotate=0):
    a, b = np.add(a, away), np.add(b, away)
    ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=.8, shrinkA=0, shrinkB=0))
    ax.text(*(a + b) / 2, text, ha="center", va="center", fontsize=8, color=INK, rotation=rotate, bbox=dict(facecolor="white", edgecolor="none", pad=1))


def _legs(count, half):
    """Places of the hoop legs: the outer two on the hoop, the others evenly between them, as the confinement formula counts them."""
    return np.linspace(-half, half, count)


def hoop_places(member):
    """Heights or distances of the hoops along a beam or column, in m. [REF docs/source/components/ui/member_drawings.py.md]"""
    found, at, total = [], .05, member["length_m"]
    parts = _zone_parts(member)
    for start, stop, name in parts:
        step = details.sections()[name]["pitch_mm"] / 1e3
        at = max(at, start)
        while at < min(stop, total - .02) - 1e-9:
            found.append(at)
            at += step
    return found


def _zone_parts(member):
    if member["family"] == "Column" or not member["start_m"]:
        return [(0., member["length_m"], member["start"])]
    a, total = member["start_m"], member["length_m"]
    b = total - (member["end_m"] or 0.)
    parts = [(0., a, member["start"])]
    if b - a > .01:
        parts.append((a, b, member["middle"] or member["start"]))
    return parts + ([(max(a, b), total, member["end"])] if member["end"] else [])


# --- sections ---

def _frame_section(ax, member, zone):
    s = details.sections()[details.section_of(member, zone)]
    w, h, c, d = s["width_mm"], s["depth_mm"], s["cover_mm"], s["link_mm"]
    _box(ax, -w / 2, -h / 2, w, h, COVER)
    _box(ax, -w / 2 + c, -h / 2 + c, w - 2 * c, h - 2 * c, CORE, "none")
    x, y = w / 2 - c - d / 2, h / 2 - c - d / 2
    points = lambda size: max(1.2, size / 7)
    _box(ax, -x, -y, 2 * x, 2 * y, "none", HOOP, points(d))
    _lines(ax, [((v, -y), (v, y)) for v in _legs(s["legs_y"], x)[1:-1]] + [((-x, v), (x, v)) for v in _legs(s["legs_z"], y)[1:-1]], HOOP, points(d) * .8)
    _bars(ax, s["bars"])
    text = details.bar_text(s)
    _measure(ax, (-w / 2, -h / 2), (w / 2, -h / 2), f"{w:,.0f} mm", (0, -.09 * h))
    _measure(ax, (-w / 2, -h / 2), (-w / 2, h / 2), f"{h:,.0f} mm", (-.09 * h, 0), 90)
    notes = [f"top {text['top']}", f"sides {text['side']}", f"bottom {text['bottom']}"] if s["kind"] == "BEAM" else [text["top"], "around the edge"]
    notes += [f"hoops Ø{d:g} at {s['pitch_mm']:g} mm", f"{s['legs_y']} × {s['legs_z']} legs", f"cover {c:g} mm"]
    ax.text(w / 2 + .06 * h, 0, "\n".join(notes), fontsize=8, color=INK, va="center", linespacing=1.5)
    ax.set_xlim(-w / 2 - .2 * h, w / 2 + .62 * h)
    ax.set_ylim(-.66 * h, .56 * h)
    _bare(ax)


def _wall_section(ax, member, zone):
    w = details.wall(member["member"])
    length, t, plate, end = w["length_mm"], w["thickness_mm"], member["plate_mm"], w["end_zone_mm"]
    c, hoop = details.WALL_COVER, w["end_hoops"]
    whole = min(length, 2000.)                                                # a long pier shows one end, so that the bars can be seen
    left = -whole / 2
    _box(ax, left, -t / 2, whole, t, COVER)
    ends = [left] + ([left + whole - end] if whole == length else [])
    for x in ends:
        _box(ax, x + c, -t / 2 + c, end - 2 * c, t - 2 * c, CORE, HOOP, 1.6)
        legs = max(2, math.ceil((t - 2 * c) / hoop["link_mm"]) + 1), max(2, math.ceil((end - 2 * c) / hoop["link_mm"]) + 1)
        _lines(ax, [((x + end / 2 + v, -t / 2 + c), (x + end / 2 + v, t / 2 - c)) for v in _legs(legs[1], end / 2 - c)[1:-1]]
               + [((x + c, v), (x + end - c, v)) for v in _legs(legs[0], t / 2 - c)[1:-1]], HOOP, 1.1)
    _box(ax, left, -plate / 2, whole, plate, PLATE, "none", zorder=3)
    count, size = int(w["end_bars"][0]), w["end_bars"][1]
    inside = c + hoop["hoop_mm"]
    face = t / 2 - inside - size / 2
    bars = [(x + inside + size / 2 + (end - 2 * inside - size) * k / (count // 2 - 1), side * face, size) for x in ends for k in range(count // 2) for side in (1, -1)]
    d, spacing = w["web_bars"]
    level = w["horizontal_bars"][0]
    x = left + end + spacing / 2
    stop = left + whole - (end if whole == length else 0)
    while x < stop - d:
        bars += [(x, side * (t / 2 - c - level - d / 2), d) for side in (1, -1)]
        x += spacing
    _bars(ax, bars)
    _lines(ax, [((left + c, side * (t / 2 - c - level / 2)), (left + whole - c, side * (t / 2 - c - level / 2))) for side in (1, -1)], BAR, 1.2)
    _measure(ax, (left, -t / 2), (left + whole, -t / 2), f"{length:,.0f} mm" if whole == length else f"first {whole:,.0f} of {length:,.0f} mm", (0, -.2 * t))
    _measure(ax, (left, -t / 2), (left, t / 2), f"{t:g} mm", (-.18 * t, 0), 90)
    _measure(ax, (left, t / 2), (left + end, t / 2), f"end {end:g} mm", (0, .2 * t))
    ax.text(0, -t / 2 - .5 * t, f"ends {count}Ø{size:g} with hoops Ø{hoop['hoop_mm']:g} at {hoop['spacing_mm']:g} mm · vertical Ø{d:g} at {spacing:g} mm · horizontal Ø{level:g} at {w['horizontal_bars'][1]:g} mm\n"
            f"two curtains · steel plate {plate:g} mm (orange) · cover {c:g} mm", ha="center", va="top", fontsize=8, color=INK, linespacing=1.5)
    ax.set_xlim(left - .45 * t, left + whole + .1 * t)
    ax.set_ylim(-1.6 * t, .95 * t)
    _bare(ax)


def cage(member):
    """Cage of one diagonal in mm: two bars side by side with one bar between them, and one diagonal on each side of the wall plate.

    [REF NBC105-2025 Annex A §5.5(2)-(4) and Fig. 5-1, printed pp. 78–80] [REF docs/source/components/ui/member_drawings.py.md]
    """
    b = details.coupling_beam(member["member"])
    (count, size), (hoop, spacing, sets) = b["diagonal_bars"], b["diagonal_hoops_mm"]
    angle, rows = math.radians(b["diagonal_angle_deg"]), int(count) // 2
    wide = 3 * size + 2 * hoop
    return dict(count=int(count), size=float(size), rows=rows, pitch=2. * size, wide_mm=wide, high_mm=(rows - 1) * 2 * size + size + 2 * hoop, hoop=hoop, spacing=spacing, sets=sets,
                angle=angle, tan=math.tan(angle), cos=math.cos(angle), degrees=b["diagonal_angle_deg"], side_mm=55 / 2 + max(25., size) + wide / 2, reach_mm=DEVELOPMENT * size)


def _rows_of(c):
    return [(k - (c["rows"] - 1) / 2) * c["pitch"] for k in range(c["rows"])]


def _coupling_section(ax, member, zone):
    c = cage(member)
    _box(ax, -300, -750, 600, 1500, COVER)
    lift, bars = 500 * member["length_m"] * c["tan"], []                      # height of a diagonal at the face of the wall
    for sign in (1, -1):
        high = c["high_mm"] / c["cos"]
        _box(ax, sign * c["side_mm"] - c["wide_mm"] / 2, sign * lift - high / 2, c["wide_mm"], high, CORE, HOOP, 1.6)
        bars += [(sign * c["side_mm"] + k * c["size"], sign * lift + v / c["cos"], c["size"]) for k in (-1, 1) for v in _rows_of(c)]
    _bars(ax, bars)
    _measure(ax, (-300, -750), (300, -750), "600 mm", (0, -110))
    _measure(ax, (-300, -750), (-300, 750), "1,500 mm", (-110, 0), 90)
    ax.text(380, 0, f"cut at the wall face\neach diagonal {c['count']}Ø{c['size']:g}\nangle {c['degrees']:.1f}°\nhoops Ø{c['hoop']:g} at {c['spacing']:g} mm" + ("\ntwo overlapping hoops" if c["sets"] == 2 else "")
            + "\none diagonal on each\nside of the wall plate", fontsize=8, color=INK, va="center", linespacing=1.5)
    ax.set_xlim(-560, 1150)
    ax.set_ylim(-980, 800)
    _bare(ax)


def _tube_section(ax, member, zone):
    from matplotlib.patches import Annulus

    b = details.curves()["brace"]
    outer, wall = 1e3 * b["width_m"], 1e3 * b["wall_m"]
    ax.add_patch(Annulus((0, 0), outer / 2, wall, facecolor="#8aa1ad", edgecolor=INK, linewidth=.8))
    _measure(ax, (-outer / 2, 0), (outer / 2, 0), f"Ø{outer:g} mm", (0, -.62 * outer))
    ax.text(0, 0, f"round tube\nwall {wall:g} mm\nyield {details.BRACE_FY:g} MPa", ha="center", va="center", fontsize=8, color=INK, linespacing=1.5)
    ax.set_xlim(-.8 * outer, .8 * outer)
    ax.set_ylim(-.8 * outer, .65 * outer)
    _bare(ax)


# --- side views ---

def _levels(section):
    """Height, diameter and number of the bar layers that can be seen from the side."""
    rows = {}
    for _, z, d in section["bars"]:
        rows.setdefault(round(z, 1), []).append(d)
    return [(z, max(v), len(v)) for z, v in sorted(rows.items())]


def _frame_side(ax, member, zone, above=False):
    upright = member["family"] == "Column"
    total, first = member["length_m"] * 1e3, details.sections()[member["start"]]
    size, key = (first["width_mm"], "legs_y") if above else (first["depth_mm"], "legs_z")
    turn = (lambda along, over: (over, along)) if upright else (lambda along, over: (along, over))
    corner, extent = turn(0, -size / 2), turn(total, size)
    _box(ax, *corner, *extent, COVER)
    half = size / 2 - first["cover_mm"] - first["link_mm"] / 2
    _lines(ax, [(turn(1e3 * at, -half), turn(1e3 * at, half)) for at in hoop_places(member)], HOOP, .8)
    for a, b, name in _zone_parts(member):
        s = details.sections()[name]
        rows = {}
        for y, z, d in s["bars"]:
            if above and z < max(v for _, v, _ in s["bars"]) - 100:
                continue
            rows[round(y if above else z, 1)] = max(d, rows.get(round(y if above else z, 1), 0))
        _lines(ax, [(turn(1e3 * a, v), turn(1e3 * b, v)) for v in rows], BAR, max(1., 1.6 * max(rows.values()) / 40))
        if not upright:
            text = details.bar_text(s)
            words = f"{text['top']}\nØ{s['link_mm']:g} at {s['pitch_mm']:g}" if above else f"top {text['top']}\nbottom {text['bottom']}\nØ{s['link_mm']:g} at {s['pitch_mm']:g}"
            ax.text(500 * (a + b), size / 2 + .12 * size, words, ha="center", va="bottom", fontsize=7.5, color=INK, linespacing=1.35)
            if a:
                ax.plot([1e3 * a] * 2, [-size / 2, size / 2 + .1 * size], color=ORANGE, linewidth=1, linestyle="--")
    if upright:
        _measure(ax, (-size / 2, 0), (-size / 2, total), f"{total:,.0f} mm", (-.22 * size, 0), 90)
        ax.text(size / 2 + .12 * size, total / 2, f"{details.bar_text(first)['top']}\nhoops Ø{first['link_mm']:g}\nat {first['pitch_mm']:g} mm\nover the full height", fontsize=8, color=INK, va="center", linespacing=1.5)
        ax.set_xlim(-size, 1.6 * size)
        ax.set_ylim(-.05 * total, 1.05 * total)
        _bare(ax)
    else:
        _measure(ax, (0, -size / 2), (total, -size / 2), f"{total:,.0f} mm", (0, -.28 * size))
        ax.set_xlim(-.03 * total, 1.03 * total)
        ax.set_ylim(-1.1 * size, 1.55 * size)
        _bare(ax, equal=False)
        ax.text(.5, .01, "height drawn larger than length", transform=ax.transAxes, ha="center", fontsize=7, color=MUTED)


def _wall_side(ax, member, zone):
    w = details.wall(member["member"])
    length, high, end, c = w["length_mm"], 1e3 * (member["z2_m"] - member["z1_m"]), w["end_zone_mm"], details.WALL_COVER
    _box(ax, 0, 0, length, high, COVER)
    d, spacing = w["web_bars"]
    level, step = w["horizontal_bars"]
    _lines(ax, [((c, y), (length - c, y)) for y in np.arange(step / 2, high, step)], "#b98a76", .6)
    _lines(ax, [((x, 0), (x, high)) for x in np.arange(end + spacing / 2, length - end - d, spacing)], BAR, 1)
    count, size = int(w["end_bars"][0]) // 2, w["end_bars"][1]
    hoop = w["end_hoops"]
    for start in (0, length - end):
        _box(ax, start + c, 0, end - 2 * c, high, CORE, HOOP, 1, alpha=.8)
        _lines(ax, [((start + c, y), (start + end - c, y)) for y in np.arange(hoop["spacing_mm"] / 2, high, hoop["spacing_mm"])], HOOP, .7)
        _lines(ax, [((x, 0), (x, high)) for x in np.linspace(start + c + 12 + size / 2, start + end - c - 12 - size / 2, count)], BAR, 2)
    _measure(ax, (0, 0), (length, 0), f"{length:,.0f} mm", (0, -.07 * high))
    _measure(ax, (0, 0), (0, high), f"{high:,.0f} mm", (-.07 * high, 0), 90)
    ax.text(length / 2, -.15 * high, f"steel plate {member['plate_mm']:g} mm behind the front curtain, over the full face", ha="center", va="top", fontsize=8, color=INK)
    ax.set_xlim(-.14 * high, max(length, .8 * high) * 1.03)
    ax.set_ylim(-.24 * high, 1.03 * high)
    _bare(ax)


def _coupling_side(ax, member, zone):
    c, span = cage(member), 1e3 * member["length_m"]
    run_in, roof = 2000., member["storey"] == 25                              # the piers beside a door are 2 m long. No wall goes on above the roof
    for x in (-run_in, span):
        _box(ax, x, -1500, run_in, 2250 if roof else 3000, "#e9eef0", "none")
    _box(ax, 0, -750, span, 1500, COVER)
    long = span / 2 / c["cos"] + c["reach_mm"]
    along, up = np.array([c["cos"], math.sin(c["angle"])]), np.array([-math.sin(c["angle"]), c["cos"]])
    middle, half = np.array([span / 2, 0.]), c["high_mm"] / 2
    for flip in (1, -1):
        m = np.array([1, flip])
        _lines(ax, [(middle + m * (along * v - up * half), middle + m * (along * v + up * half)) for v in np.arange(-long + c["spacing"], long, 2 * c["spacing"])], HOOP, .6)
        _lines(ax, [(middle + m * (-along * long + up * v), middle + m * (along * long + up * v)) for v in _rows_of(c)], BAR, 1.3)
    _measure(ax, (0, -750), (span, -750), f"{span:,.0f} mm clear", (0, -130))
    _measure(ax, (0, -750), (0, 750), "1,500", (-150, 0), 90)
    ax.text(span / 2, -1640, f"each diagonal {c['count']}Ø{c['size']:g} at {c['degrees']:.1f}°, {c['reach_mm']:,.0f} mm into the wall\nhoops Ø{c['hoop']:g} at {c['spacing']:g} mm, every second one drawn", ha="center", va="top", fontsize=8, color=INK, linespacing=1.4)
    ax.set_xlim(-run_in, span + run_in)
    ax.set_ylim(-2150, 1520)
    _bare(ax)


def _leg_side(ax, member, zone):
    """One inverted V: both legs meet under the beam above."""
    horizontal = math.hypot(member["x2_m"] - member["x1_m"], member["y2_m"] - member["y1_m"])
    high = abs(member["z2_m"] - member["z1_m"])
    for side in (0, 1):
        _box(ax, side * 2 * horizontal - .65, -.6, 1.3, high + 1.4, COVER)
    _box(ax, -.65, high, 2 * horizontal + 1.3, .8, COVER)
    _box(ax, -.65, -1.1, 2 * horizontal + 1.3, .8, COVER)
    damper = member["family"] == "Damper"
    for foot in (0, 2 * horizontal):
        a, b = np.array([foot, 0.]), np.array([horizontal, high])
        ax.plot(*zip(a, b), color="#8aa1ad" if not damper else INK, linewidth=7 if not damper else 2.5, solid_capstyle="round", zorder=3)
        if damper:
            c, d = a + (b - a) * .38, a + (b - a) * .62
            ax.plot(*zip(c, d), color=ORANGE, linewidth=11, solid_capstyle="butt", zorder=4)
        ax.plot(*zip(a, b), linestyle="", marker="o", markersize=5, markerfacecolor="white", markeredgecolor=INK, zorder=5)
    text = f"length {member['length_m']:.2f} m, angle {math.degrees(math.atan2(high, horizontal)):.0f}°, hinged at both ends"
    ax.text(horizontal, -1.45, ("dampers in inverted V: " if damper else "steel braces in inverted V: ") + text, ha="center", fontsize=8, color=INK)
    ax.set_xlim(-1.2, 2 * horizontal + 1.2)
    ax.set_ylim(-1.9, high + 1.2)
    _bare(ax)


# --- 3D ---

def _cage3d(ax, member, zone):
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

    family = member["family"]
    put = lambda segments, colour, width: ax.add_collection3d(Line3DCollection(segments, colors=colour, linewidths=width))
    if family == "Steel brace":
        b = details.curves()["brace"]
        turn, along = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, PIECE, 2))
        for radius, colour in ((b["width_m"] / 2, "#8aa1ad"), (b["width_m"] / 2 - b["wall_m"], "#566b76")):
            ax.plot_surface(along, radius * np.cos(turn), radius * np.sin(turn), color=colour, alpha=.75, linewidth=0)
        size, title = (PIECE, .5, .5), f"{PIECE:g} m of the tube"
        ax.set(xlim=(0, PIECE), ylim=(-.25, .25), zlim=(-.25, .25))
    elif family == "Shear wall":
        w, c = details.wall(member["member"]), details.WALL_COVER / 1e3
        length, t, end = min(w["length_mm"], 2000.) / 1e3, w["thickness_mm"] / 1e3, w["end_zone_mm"] / 1e3
        d, spacing = (v / 1e3 for v in w["web_bars"])
        level, step = (v / 1e3 for v in w["horizontal_bars"])
        face = t / 2 - c - level / 2
        put([[(c, s * face, z), (length - c, s * face, z)] for s in (1, -1) for z in np.arange(step / 2, PIECE, step)], "#c79a86", .7)
        put([[(x, s * (face - level), 0), (x, s * (face - level), PIECE)] for s in (1, -1) for x in np.arange(end + spacing / 2, length - end, spacing)], BAR, 1.2)
        count, big = int(w["end_bars"][0]) // 2, w["end_bars"][1] / 1e3
        hoop = w["end_hoops"]
        inside = c + hoop["hoop_mm"] / 1e3 + big / 2
        for start in (0, length - end):
            put([[(x, s * (t / 2 - inside), 0), (x, s * (t / 2 - inside), PIECE)] for s in (1, -1) for x in np.linspace(start + inside, start + end - inside, count)], BAR, 2.6)
            ring = [(start + c, -t / 2 + c), (start + end - c, -t / 2 + c), (start + end - c, t / 2 - c), (start + c, t / 2 - c), (start + c, -t / 2 + c)]
            put([[(*p, z) for p in ring] for z in np.arange(hoop["spacing_mm"] / 2e3, PIECE, hoop["spacing_mm"] / 1e3)], HOOP, .8)
        ax.add_collection3d(Poly3DCollection([[(0, 0, 0), (length, 0, 0), (length, 0, PIECE), (0, 0, PIECE)]], facecolors=PLATE, alpha=.35))
        size, title = (length, t, PIECE), f"{PIECE:g} m high piece, plate in orange"
        ax.set(xlim=(0, length), ylim=(-t / 2, t / 2), zlim=(0, PIECE))
    elif family == "Coupling beam":
        c, span = cage(member), member["length_m"]
        long = (span / 2) / c["cos"] + .7
        for flip in (1, -1):
            at = lambda v, o, y: (span / 2 + v * c["cos"] - o * math.sin(c["angle"]), y, flip * (v * math.sin(c["angle"]) + o * c["cos"]))
            y0, wide, h = flip * c["side_mm"] / 1e3, c["wide_mm"] / 2e3, c["high_mm"] / 2e3
            put([[at(-long, o / 1e3, y0 + k * c["size"] / 1e3), at(long, o / 1e3, y0 + k * c["size"] / 1e3)] for o in _rows_of(c) for k in (-1, 1)], BAR, 1.8)
            put([[at(v, -h, y0 - wide), at(v, h, y0 - wide), at(v, h, y0 + wide), at(v, -h, y0 + wide), at(v, -h, y0 - wide)] for v in np.arange(-long + .05, long, 2e-3 * c["spacing"])], HOOP, .7)
        corners = [(x, y, z) for x in (0, span) for y in (-.3, .3) for z in (-.75, .75)]
        put([[p, q] for i, p in enumerate(corners) for q in corners[i + 1:] if sum(a != b for a, b in zip(p, q)) == 1], MUTED, .8)
        size, title = (span + 1.8, .6, 1.9), "both diagonals with their hoops, every second hoop drawn"
        ax.set(xlim=(-.9, span + .9), ylim=(-.3, .3), zlim=(-.95, .95))
    else:
        s = details.sections()[details.section_of(member, zone)]
        x, y = s["width_mm"] / 2e3 - (s["cover_mm"] + s["link_mm"] / 2) / 1e3, s["depth_mm"] / 2e3 - (s["cover_mm"] + s["link_mm"] / 2) / 1e3
        upright = family == "Column"
        at = (lambda v, a, b: (a, b, v)) if upright else (lambda v, a, b: (v, a, b))
        for a, b, d in s["bars"]:
            put([[at(0, a / 1e3, b / 1e3), at(PIECE, a / 1e3, b / 1e3)]], BAR, max(1., d / 14))
        places = np.arange(.05, PIECE, s["pitch_mm"] / 1e3)
        put([[at(v, *p) for p in ((-x, -y), (x, -y), (x, y), (-x, y), (-x, -y))] for v in places], HOOP, 1)
        put([[at(v, a, -y), at(v, a, y)] for v in places for a in _legs(s["legs_y"], x)[1:-1]] + [[at(v, -x, b), at(v, x, b)] for v in places for b in _legs(s["legs_z"], y)[1:-1]], "#7fb3bf", .4)
        w, h = s["width_mm"] / 2e3, s["depth_mm"] / 2e3
        corners = [at(v, a, b) for v in (0, PIECE) for a in (-w, w) for b in (-h, h)]
        put([[p, q] for i, p in enumerate(corners) for q in corners[i + 1:] if sum(abs(a - b) > 1e-9 for a, b in zip(p, q)) == 1], MUTED, .8)
        size, title = (2 * w, 2 * h, PIECE) if upright else (PIECE, 2 * w, 2 * h), f"{PIECE:g} m long piece"
        ax.set(xlim=(-w, w) if upright else (0, PIECE), ylim=(-h, h) if upright else (-w, w), zlim=(0, PIECE) if upright else (-h, h))
    ax.set_box_aspect(size, zoom=1.05)
    ax.set_axis_off()
    ax.view_init(elev=20, azim=-55)
    ax.text2D(.5, .0, title, transform=ax.transAxes, ha="center", fontsize=8, color=MUTED)


# --- place ---

def _place(ax, member, layout):
    """Floor plan of the storey with the member marked, and its height in the building at the side."""
    k = member["storey"]
    colour = {"Beam": "#9fb3bd", "Shear wall": INK, "Coupling beam": MUTED, "Steel brace": BLUE, "Damper": ORANGE}
    for m in details.members(layout, storey=k):
        x, y = (m["x1_m"], m["x2_m"]), (m["y1_m"], m["y2_m"])
        mine = m is member or (m["member"], m["family"]) == (member["member"], member["family"])
        if m["family"] == "Column":
            _box(ax, x[0] - .65, y[0] - .65, 1.3, 1.3, "#d6336c" if mine else "#9fb3bd", "none", zorder=6 if mine else 2)
        else:
            shift = .35 if m["family"] in ("Steel brace", "Damper") else 0.
            ax.plot([v + shift * (x[0] == x[1]) for v in x], [v + shift * (y[0] == y[1]) for v in y], color="#d6336c" if mine else colour[m["family"]], zorder=6 if mine else 3,
                    linewidth=5 if mine else 4 if m["family"] == "Shear wall" else 1.4, solid_capstyle="butt")
    plan = [m for m in details.members(layout, "Column", k)]
    left, right = min(m["x1_m"] for m in plan), max(m["x1_m"] for m in plan)
    low, high = min(m["y1_m"] for m in plan), max(m["y1_m"] for m in plan)
    for v in sorted({m["x1_m"] for m in plan}):
        ax.text(v, low - 1.6, f"{v:g}", ha="center", fontsize=7, color=MUTED)
    for v in sorted({m["y1_m"] for m in plan}):
        ax.text(left - 1.6, v, f"{v:g}", ha="center", va="center", fontsize=7, color=MUTED)
    ax.text((left + right) / 2, low - 3.1, f"storey {k}, X and Y in m · walls dark, braces blue, dampers orange, this member red", ha="center", fontsize=7.5, color=INK)
    tower, scale = right + 3., (high - low) / 25
    for j in range(25):
        _box(ax, tower, low + j * scale, 2.2, scale, "#d6336c" if j + 1 == k else "#eef1f3", "white", .6)
    ax.text(tower + 1.1, high + .5, f"{k} of 25", ha="center", fontsize=7.5, color=INK)
    ax.set_xlim(left - 3, tower + 3)
    ax.set_ylim(low - 4, high + 2)
    _bare(ax)


# --- curves ---

def _axes(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, fontsize=8, color=INK)
    ax.set_ylabel(ylabel, fontsize=8, color=INK)
    ax.tick_params(labelsize=7.5, colors=MUTED)
    ax.grid(True, color="#e6ecef", linewidth=.7)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def _legend(ax, **more):
    ax.legend(**{"fontsize": 7.5, "frameon": False, "labelcolor": INK, "loc": "best", **more})


def core_of(member, zone="START"):
    """Law and strengths of the confined concrete of a member, or None. [REF docs/source/components/ui/member_drawings.py.md]"""
    saved = details.curves()
    if member["family"] in ("Beam", "Column"):
        return saved["sections"][details.section_of(member, zone)]
    return saved["walls"][member["member"]] if member["family"] == "Shear wall" else None


def _concrete_curve(ax, member, zone):
    core, plain = core_of(member, zone), details.law("wall web" if member["family"] == "Shear wall" else "cover")
    ax.plot(100 * np.array(plain["strain"]), plain["stress"], color=MUTED, linewidth=2, label=f"Unconfined, cylinder {max(plain['stress']):.0f} MPa")
    top = details.CUBE
    if core:
        held = details.law(core["law"])
        ax.plot(100 * np.array(held["strain"]), held["stress"], color=BLUE, linewidth=2, label=f"Confined by hoops, {core['fcc']:.1f} MPa")
        ax.plot(100 * core["ecc"], core["fcc"], marker="o", color=BLUE, markersize=5)
        ax.annotate(f"{core['fcc']:.1f} MPa at {100 * core['ecc']:.2f} %", (100 * core["ecc"], core["fcc"]), (0, 6), textcoords="offset points", ha="center", fontsize=7.5, color=INK)
        ax.axvline(100 * core["ecu"], color=BLUE, linewidth=.8, linestyle="--", label=f"Strain limit {100 * core['ecu']:.2f} %")
        top = core["fcc"]
    ax.axhline(details.CUBE, color=ORANGE, linewidth=1, linestyle=":", label="Grade M45, cube 45 MPa, not used in NLTHA")
    ax.set_ylim(0, 1.6 * top)
    ax.set_xlim(0, None)
    _axes(ax, "Compression strain (%)", "Concrete stress (MPa)")
    _legend(ax, loc="upper left")


def _steel_curve(ax, member):
    family = member["family"]
    names = {"Shear wall": (("wall bar, ends", "Bars Fe550", BAR), ("plate", "Steel plate, 345 MPa", PLATE)), "Steel brace": (("brace", "Tube steel, 345 MPa", "#566b76"),)}.get(family, (("bar", "Bars Fe550", BAR),))
    for name, label, colour in names:
        line = details.law(name)
        ax.plot(100 * np.array(line["strain"]), line["stress"], color=colour, linewidth=2, label=label)
    ax.set_ylim(0, None)
    ax.set_xlim(0, 5)
    _axes(ax, "Strain (%)", "Steel stress (MPa)")
    _legend(ax, loc="lower right")


def _loop_axis(ax, x, y, colour, label, width=1.1):
    ax.plot(x, y, color=colour, linewidth=width, label=label)
    ax.axhline(0, color="#c2ccd1", linewidth=.8)
    ax.axvline(0, color="#c2ccd1", linewidth=.8)


def calculated(member, zone="START"):
    """Calculated loop of a member: x, y, names of both axes and a short text. [REF docs/source/components/ui/member_drawings.py.md]"""
    family, saved = member["family"], details.curves()
    if family in ("Beam", "Column"):
        found = saved["loops"][details.section_of(member, zone)]
        return 1e3 * np.array(found["curvature"]), found["moment"], "Curvature (1/km), top in tension positive", "Moment (kN·m)", "Section under growing cycles"
    if family == "Shear wall":
        found = details.law(core_of(member)["law"])
        return -100 * np.array(found["cycle_strain"]), -np.array(found["cycle_stress"]), "Strain (%), tension positive", "Stress (MPa)", "Confined concrete of the wall ends"
    if family == "Coupling beam":
        found = details.law(saved["hinges"][member["member"]]["law"])
        return 1e3 * np.array(found["cycle_strain"]), found["cycle_stress"], "Slip at midspan (mm)", "Shear (kN)", "Shear hinge under growing cycles"
    if family == "Steel brace":
        found = saved["brace"]["loop"]
        return 1e3 * np.array(found["extension_m"]), found["force_kN"], "Extension (mm)", "Axial force (kN), tension positive", "Buckling brace under growing cycles"
    found = saved["damper"]["loops"][-1]
    return 1e3 * np.array(found["movement_m"]), found["force_kN"], "Movement (mm)", "Force (kN)", f"Sine movement, period {found['period_s']:.2f} s"


def _hysteresis(ax, member, zone, loop):
    x, y, xlabel, ylabel, text = calculated(member, zone)
    same = loop and loop.get("ylabel", "").split(" (")[0] == ylabel.split(" (")[0]
    if not loop or same:
        if member["family"] == "Damper":
            for k, found in enumerate(details.curves()["damper"]["loops"]):
                _loop_axis(ax, 1e3 * np.array(found["movement_m"]), found["force_kN"], ("#a9cbe4", "#5b9bc8", BLUE)[k], f"±{1e3 * found['stroke_m']:.0f} mm")
        else:
            _loop_axis(ax, x, y, "#9db8c6" if loop else BLUE, "Calculated: " + text[0].lower() + text[1:])
        _axes(ax, xlabel, ylabel)
    if loop:
        scale = loop.get("scale", 1.)
        _loop_axis(ax, scale * np.array(loop["x"]), loop["y"], ORANGE, f"Earthquake run {loop['run']}, {loop['where']}", 1.3)
        _axes(ax, loop["xlabel"], loop["ylabel"])
    _legend(ax, loc="upper left")
    ax.set_ylim(ax.get_ylim()[0], ax.get_ylim()[1] * 1.25)


def _bar_cycles(ax, member):
    line = details.law("wall bar, ends" if member["family"] == "Shear wall" else "brace" if member["family"] == "Steel brace" else "bar")
    _loop_axis(ax, 100 * np.array(line["cycle_strain"]), line["cycle_stress"], BAR, "Calculated: steel under growing cycles")
    _axes(ax, "Strain (%)", "Steel stress (MPa)")
    _legend(ax, loc="upper left")
    ax.set_ylim(ax.get_ylim()[0], ax.get_ylim()[1] * 1.25)


def _force_speed(ax, member):
    d = details.curves()["damper"]
    v = np.linspace(0, .4, 200)
    ax.plot(v, d["Cd"] * v ** d["alpha"], color=ORANGE, linewidth=2, label=f"F = {d['Cd']:,.0f} · v^{d['alpha']:g}")
    ax.axhline(details.RATED_KN, color=INK, linestyle="--", linewidth=1, label=f"Rated force {details.RATED_KN:,.0f} kN")
    ax.set_xlim(0, .4)
    ax.set_ylim(0, None)
    _axes(ax, "Speed (m/s)", "Force (kN)")
    _legend(ax, loc="lower right")


# --- figures ---

SECTIONS = {"Beam": _frame_section, "Column": _frame_section, "Shear wall": _wall_section, "Coupling beam": _coupling_section, "Steel brace": _tube_section}
SIDES = {"Beam": _frame_side, "Column": _frame_side, "Shear wall": _wall_side, "Coupling beam": _coupling_side, "Steel brace": _leg_side, "Damper": _leg_side}


def _draw(ax, member, layout, view, zone, loop):
    family = member["family"]
    if view == "Section":
        SECTIONS[family](ax, member, zone)
    elif view == "Side view":
        SIDES[family](ax, member, zone)
    elif view == "From above":
        _frame_side(ax, member, zone, above=True)
    elif view == "3D bars":
        _cage3d(ax, member, zone)
    elif view == "Place":
        _place(ax, member, layout)
    elif view == "Stress and strain":
        (_steel_curve(ax, member) if family == "Steel brace" else _concrete_curve(ax, member, zone))
    elif view == "Force and speed":
        _force_speed(ax, member)
    else:
        _hysteresis(ax, member, zone, loop)


def title(member, layout, zone="START"):
    """Headline of a drawing. [REF docs/source/components/ui/member_drawings.py.md]"""
    where = f", {zone.lower()} zone" if member["family"] == "Beam" and member["start_m"] else ""
    return f"{member['family']} {member['member']}{where} · storey {member['storey']} · {layout}"


def figure(member, layout, view="Overview", zone="START", loop=None, size=None):
    """One drawing, or all of them on one sheet. ``loop`` is a recorded loop of ``member_loops``. [REF docs/source/components/ui/member_drawings.py.md]"""
    from matplotlib.figure import Figure

    family = member["family"]
    second = {"Stress and strain": "Steel", "Hysteresis": "Steel cycles"}.get(view) if family not in ("Steel brace", "Damper") else None
    grid = PANELS.get(family, USUAL) if view == "Overview" else ((view, second) if second else (view,),)
    fig = Figure(figsize=size or SHEET.get(view, ONE), layout="constrained", facecolor="white")
    fig.suptitle(title(member, layout, zone), fontsize=11, color=INK, x=.01, ha="left", fontweight="bold")
    columns = len(grid[0])
    for r, line in enumerate(grid):
        for c, name in enumerate(line):
            ax = fig.add_subplot(len(grid), columns, r * columns + c + 1, projection="3d" if name == "3D bars" else None)
            if name == "Steel":
                _steel_curve(ax, member)
            elif name == "Steel cycles":
                _bar_cycles(ax, member)
            else:
                _draw(ax, member, layout, name, zone, loop)
            if view == "Overview":
                ax.set_title({"Place": "Place in the building", "From above": "View from above, top bars"}.get(name, name), fontsize=9, color=INK, loc="left", fontweight="bold")
    return fig
