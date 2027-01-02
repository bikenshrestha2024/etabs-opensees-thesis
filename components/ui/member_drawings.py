"""Drawings and curves of one member: section, side view, view from above, 3D bars, place, stress and strain, and hysteresis.

The drawings are to scale and take every size from ``member_details``. They show the bars that the nonlinear model has, and around the diagonals
of a coupling beam the main bars, side bars and stirrups that carry no force in the model. The stirrups of a beam are bent around its straight bars. A wall end has one hoop on each side of the steel plate.
They are no shop drawings: hooks, laps and end plates belong to the detailing.

[REF NBC105-2025 Annex A §4.1.3, §4.2.3 and Fig. 5-1, printed pp. 61, 65 and 80]

[REF docs/source/components/ui/member_drawings.py.md]
"""
from __future__ import annotations

import math

import numpy as np

from components.nbc105 import member_details as details

INK, MUTED, COVER, CORE = "#1d3a46", "#6b7f89", "#e3e6e8", "#cfe3ee"
BAR, HOOP, PLATE, BLUE, ORANGE, GREEN = "#7a2e12", "#0b7285", "#e08a1e", "#1f6fb2", "#d9730d", "#2b8a3e"
SECOND = "#8b3fb5"                                                            # the second bar of a pair in a wall
CROSSING = "#d6a08c"                                                          # bars of the crossing beam
DEVELOPMENT = 59.4                                                            # bar diameters for the diagonals in Fe550, NBC 105:2025 Annex A Table 4.3, p. 74, and §5.5(3), p. 79
PIECE = 1.5                                                                   # m, length of the piece in the 3D view
VIEWS = {"Beam": ("Overview", "Section", "Side view", "From above", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Column": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Shear wall": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Coupling beam": ("Overview", "Section", "Side view", "3D bars", "Place", "Stress and strain", "Hysteresis"),
         "Steel brace": ("Overview", "Section", "Side view", "3D view", "Place", "Stress and strain", "Hysteresis"),
         "Damper": ("Overview", "Side view", "Place", "Force and speed", "Hysteresis")}
PANELS = {"Beam": (("Section", "3D bars"), ("Side view", "From above"), ("Stress and strain", "Hysteresis")), "Damper": (("Side view", "Place"), ("Force and speed", "Hysteresis"))}
USUAL = (("Section", "3D bars"), ("Side view", "Place"), ("Stress and strain", "Hysteresis"))
PANELS["Steel brace"] = (("Section", "3D view"), *USUAL[1:])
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


def _bars(ax, bars, name="bar", colour=BAR):
    from matplotlib.patches import Circle

    for y, z, d in bars:
        ax.add_patch(Circle((y, z), d / 2, facecolor=colour, edgecolor="none", gid=name, zorder=4))


def _lines(ax, segments, colour, width=1.):
    from matplotlib.collections import LineCollection

    ax.add_collection(LineCollection(segments, colors=colour, linewidths=width))


def _stirrup(ax, x0, y0, x1, y1, size, name):
    """A closed hoop with its real bar size. The four numbers are the axes of its legs."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    (x0, x1), (y0, y1), rings = sorted((x0, x1)), sorted((y0, y1)), []
    for side, turn in ((size / 2, 1), (-size / 2, -1)):
        ring = [(x0 - side, y0 - side), (x1 + side, y0 - side), (x1 + side, y1 + side), (x0 - side, y1 + side)][::turn]
        rings.append(Path([*ring, ring[0]], [Path.MOVETO, *[Path.LINETO] * 3, Path.CLOSEPOLY]))
    ax.add_patch(PathPatch(Path.make_compound_path(*rings), facecolor=HOOP, edgecolor="none", gid=name, zorder=3.5, snap=False))


def _strips(ax, segments, size, colour=HOOP, name="tie"):
    """Cross ties with their real bar size. They run along X or Y. ``snap=False`` keeps a tie of one pixel, whose edges would be rounded to the same pixel."""
    from matplotlib.patches import Rectangle

    for (xa, ya), (xb, yb) in segments:
        flat = ya == yb
        ax.add_patch(Rectangle((min(xa, xb) - (0 if flat else size / 2), min(ya, yb) - (size / 2 if flat else 0)), abs(xb - xa) or size, abs(yb - ya) or size, facecolor=colour, edgecolor="none", gid=name, zorder=3.4, snap=False))


def _measure(ax, a, b, text, away=(0, 0), rotate=0):
    a, b = np.add(a, away), np.add(b, away)
    ax.annotate("", a, b, arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=.8, shrinkA=0, shrinkB=0))
    ax.text(*(a + b) / 2, text, ha="center", va="center", fontsize=8, color=INK, rotation=rotate, bbox=dict(facecolor="white", edgecolor="none", pad=1))


def _lengths(ax, level, parts, lift, outward=False):
    """Lengths side by side: an arrow for each part and its text above, so that a short part keeps its arrow. ``outward`` leads the text of the outer parts away from the middle."""
    for a, b, text in parts:
        ax.annotate("", (a, level), (b, level), arrowprops=dict(arrowstyle="<->", color=MUTED, linewidth=.8, shrinkA=0, shrinkB=0))
        side = "center" if not outward or (a, b, text) not in (parts[0], parts[-1]) else "right" if (a, b, text) == parts[0] else "left"
        ax.text({"center": (a + b) / 2, "right": b, "left": a}[side], level + lift, text, ha=side, va="bottom", fontsize=7.5, color=INK, linespacing=1.15)


def hoop_places(member):
    """Heights or distances of the hoops along a column, or along a beam between its columns, in m. [REF docs/source/components/ui/member_drawings.py.md]"""
    found, total = [], member["length_m"]
    first, last = (s["half_m"] for s in details.supports(member)) if member["family"] == "Beam" else (0., -.03)
    at = first + .05
    for start, stop, name in _zone_parts(member):
        step = details.sections()[name]["pitch_mm"] / 1e3
        at = max(at, start)
        while at < min(stop, total - last - .05) - 1e-9:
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
    level = details.beam_level(member) if s["kind"] == "BEAM" else (0., 0.)
    across, up = details.leg_places(s, level)
    x, low, high = across[-1], up[0], up[-1]
    _box(ax, -w / 2, -h / 2, w, h, COVER)
    _box(ax, -x, low, 2 * x, high - low, CORE, "none")
    _stirrup(ax, -x, low, x, high, d, "hoop")
    _strips(ax, [((v, low), (v, high)) for v in across[1:-1]] + [((-x, v), (x, v)) for v in up[1:-1]], d)
    small = details.open_corners(s, level)
    _bars(ax, details.drawn_bars(s, level))
    _bars(ax, [(*p, details.SMALL_BAR) for p in small], "small bar", ORANGE)
    end = w / 2
    joint = details.at_the_column(member, zone) if s["kind"] == "BEAM" and zone != "MIDDLE" else None
    if joint and joint["crossing"]:
        end = _column_cut(ax, s, joint, level, w + .28 * h)
        ax.text(0, h / 2 + .03 * h, "in the beam", ha="center", fontsize=7.5, color=MUTED)
    text = details.bar_text(s)
    _measure(ax, (-w / 2, -h / 2), (w / 2, -h / 2), f"{w:,.0f} mm", (0, -.09 * h))
    _measure(ax, (-w / 2, -h / 2), (-w / 2, h / 2), f"{h:,.0f} mm", (-.09 * h, 0), 90)
    notes = [f"top {text['top']}", f"sides {text['side']}", f"bottom {text['bottom']}"] if s["kind"] == "BEAM" else [text["top"], *_groups(s)]
    notes += [f"hoops Ø{d:g} at {s['pitch_mm']:g} mm", f"{s['legs_y']} × {s['legs_z']} legs", f"cover {c:g} mm"]
    ax.text(end + .06 * h, 0, "\n".join(notes), fontsize=8, color=INK, va="center", linespacing=1.5)
    if small:
        ax.text(end + .06 * h, -.5 * h, f"{len(small)}Ø{details.SMALL_BAR:g} small bars (orange)\nin the stirrup corners", fontsize=7.5, color=ORANGE, va="center", linespacing=1.3)
    ax.set_xlim(-w / 2 - .2 * h, end + .62 * h)
    ax.set_ylim(-.66 * h, .64 * h)
    _bare(ax)


def _groups(s):
    """Words for the pairs and single bars of a column."""
    corners = 4 * (s["legs_y"] - 1)
    pairs = len(s["bars"]) - corners
    return ([f"{pairs} pairs"] if pairs else []) + ([f"{corners - pairs} single bars"] if pairs < corners else []) + ["in the stirrup corners"]


def _column_cut(ax, s, joint, level, x0):
    """The same straight bars inside the column, with the bars of the crossing beam. Returns the right edge."""
    w, h = s["width_mm"], s["depth_mm"]
    _box(ax, x0 - w / 2, -h / 2, w, h, COVER, linestyle="--")
    for face, near, far in joint["crossing"]:
        low, high = sorted((face * (h / 2 - near), face * (h / 2 - far)))
        _box(ax, x0 - w / 2 - 45, low, w + 90, high - low, CROSSING, "none", zorder=3, gid="crossing")
    _bars(ax, [(x0 + y, z, d) for y, z, d in details.drawn_bars(s, level)], "bar at the column")
    ax.text(x0, h / 2 + .03 * h, "in the column", ha="center", fontsize=7.5, color=MUTED)
    ax.text(x0, 0, "crossing bars\nof the other beam\nlight brown", ha="center", va="center", fontsize=7, color=MUTED, linespacing=1.3)
    return x0 + w / 2 + 45


def _wall_parts(start, length, end):
    """Both boundary elements and the central part of a wall, as (from, to, text)."""
    return [(start, start + end, f"{end:,.0f} mm\nboundary\nelement"), (start + end, start + length - end, f"{length - 2 * end:,.0f} mm\ncentral part"),
            (start + length - end, start + length, f"{end:,.0f} mm\nboundary\nelement")]


def _whole_wall(ax, left, width, low, member, w):
    """A long wall over its full length at a smaller scale, above its enlarged end. Gives the height of the strip."""
    length, end, scale = w["length_mm"], w["end_zone_mm"], width / w["length_mm"]
    high, plate = scale * w["thickness_mm"], scale * member["plate_mm"]
    _box(ax, left, low, width, high, COVER)
    for x in (left, left + width - scale * end):
        _box(ax, x, low, scale * end, high, CORE, HOOP, 1)
    _box(ax, left, low + high / 2 - plate / 2, width, plate, PLATE, "none", zorder=3)
    _lengths(ax, low + high + 60, [(left + scale * a, left + scale * b, text) for a, b, text in _wall_parts(0, length, end)], 25)
    return high


def _wall_section(ax, member, zone):
    w = details.wall(member["member"])
    length, t, plate, end = w["length_mm"], w["thickness_mm"], member["plate_mm"], w["end_zone_mm"]
    c, hoop, made = details.WALL_COVER, w["end_hoops"], details.wall_end(member)
    whole = min(length, 2000.)                                                # a long pier shows one end, so that the bars can be seen
    left = -whole / 2
    _box(ax, left, -t / 2, whole, t, COVER)
    link, bars, small = hoop["hoop_mm"], [], []
    for place in (lambda x: left + x, lambda x: left + whole - x)[:2 if whole == length else 1]:
        for x0, y0, x1, y1 in made["hoops"]:
            _box(ax, min(place(x0), place(x1)), min(y0, y1), x1 - x0, abs(y1 - y0), CORE, "none")
            _stirrup(ax, place(x0), y0, place(x1), y1, link, "end hoop")
        _strips(ax, [((place(xa), ya), (place(xb), yb)) for (xa, ya), (xb, yb) in made["ties"]], link)
        bars += [(place(x), y, d) for x, y, d in made["bars"]]
        small += [(place(x), y, details.SMALL_BAR) for x, y in made["small"]]
    _box(ax, left, -plate / 2, whole, plate, PLATE, "none", zorder=3)
    count, size = int(w["end_bars"][0]), w["end_bars"][1]
    d, spacing = w["web_bars"]
    level = w["horizontal_bars"][0]
    bars += [(left + x, side * (t / 2 - c - level - d / 2), d) for x in details.web_places(w) if x < whole - d for side in (1, -1)]
    _bars(ax, bars)
    second = [(left + x, y, size) for x, y, size in details.second_bars(member) if x < whole - d]
    if second:
        _bars(ax, second, "second bar", SECOND)
    _bars(ax, small, "small bar", ORANGE)
    ax.text(left + whole / 2, (.66 if whole < length else 1.36) * t, f"{len(made['small'])}Ø{details.SMALL_BAR:g} small bars at the plate (orange)", fontsize=7.5, color=ORANGE, ha="center", va="center")
    _strips(ax, [((left + c, side * (t / 2 - c - level / 2)), (left + whole - c * (whole == length), side * (t / 2 - c - level / 2))) for side in (1, -1)], level, "#b98a76", "horizontal bar")
    _measure(ax, (left, -t / 2), (left + whole, -t / 2), f"{length:,.0f} mm" if whole == length else f"one end enlarged, {whole:,.0f} of {length:,.0f} mm", (0, -.2 * t))
    _measure(ax, (left, -t / 2), (left, t / 2), f"{t:g} mm", (-.18 * t, 0), 90)
    if whole == length:
        _lengths(ax, .64 * t, _wall_parts(left, length, end), .04 * t)
        top = 1.5 * t
    else:
        top = .84 * t + _whole_wall(ax, left, whole, .84 * t, member, w) + .62 * t
    for at in (left + end, *((left + whole - end,) if whole == length else ())):
        ax.plot((at, at), (-t / 2, (.7 if whole == length else .54) * t), color=MUTED, linewidth=.8, linestyle=(0, (4, 3)), zorder=6)
    ax.text(0, -t / 2 - .5 * t, f"ends {count}Ø{size:g}, hoops and a tie at every main bar Ø{link:g} at {hoop['spacing_mm']:g} mm\n vertical Ø{d:g} at {spacing:g} mm · horizontal Ø{level:g} at {w['horizontal_bars'][1]:g} mm\n"
            f"two curtains · steel plate {plate:g} mm (orange) · cover {c:g} mm"
            + ("\nviolet: second bars {}Ø{:g} on each face at each end".format(*w["pair_bars"]) if second else ""), ha="center", va="top", fontsize=8, color=INK, linespacing=1.5)
    ax.set_xlim(left - .45 * t, left + whole + .1 * t)
    ax.set_ylim(-1.6 * t, top)
    _bare(ax)


def cage(member):
    """Cage of one diagonal in mm: two bars side by side with one bar between them. One diagonal stands near each face, just inside the bars of the pier.

    [REF NBC105-2025 Annex A §5.5(2)-(4) and Fig. 5-1, printed pp. 78–80] [REF docs/source/components/ui/member_drawings.py.md]
    """
    b = details.coupling_beam(member["member"])
    (count, size), (hoop, spacing, sets) = b["diagonal_bars"], b["diagonal_hoops_mm"]
    angle, rows = math.radians(b["diagonal_angle_deg"]), int(count) // 2
    wide = 3 * size + 2 * hoop
    return dict(count=int(count), size=float(size), rows=rows, pitch=2. * size, wide_mm=wide, high_mm=(rows - 1) * 2 * size + size + 2 * hoop, hoop=hoop, spacing=spacing, sets=sets,
                angle=angle, tan=math.tan(angle), cos=math.cos(angle), degrees=b["diagonal_angle_deg"], side_mm=300 - details.DIAGONAL_FACE - size, reach_mm=DEVELOPMENT * size)


def _rows_of(c):
    return [(k - (c["rows"] - 1) / 2) * c["pitch"] for k in range(c["rows"])]


def _coupling_section(ax, member, zone):
    c, own, around = cage(member), details.COUPLING_CAGE, details.coupling_bars()
    _box(ax, -300, -750, 600, 1500, COVER)
    for (y, z), face in zip(details.coupling_stirrups(), (CORE, "none")):
        _box(ax, -y, -z, 2 * y, 2 * z, face, GREEN, 1.6, gid="stirrup")
    lift, bars = 500 * member["length_m"] * c["tan"], []                      # height of a diagonal at the face of the wall
    high = (c["high_mm"] - 2 * c["hoop"]) / c["cos"]
    for sign in (1, -1):
        _box(ax, sign * c["side_mm"] - c["wide_mm"] / 2, sign * lift - high / 2 - c["hoop"], c["wide_mm"], high + 2 * c["hoop"], "#b9d5e3", HOOP, 1.6, zorder=3)
        bars += [(sign * c["side_mm"] + k * c["size"], sign * lift + v / c["cos"], c["size"]) for k in (-1, 1) for v in _rows_of(c)]
    for kind in ("main", "side"):
        _bars(ax, [b[:3] for b in around if b[3] == kind], kind + " bar", GREEN)
    _bars(ax, bars)
    main, side = (sum(b[3] == kind for b in around) // 2 for kind in ("main", "side"))
    _measure(ax, (-300, -750), (300, -750), "600 mm", (0, -110))
    _measure(ax, (-300, -750), (-300, 750), "1,500 mm", (-110, 0), 90)
    ax.text(380, 0, f"cut at the wall face\n\ngreen, around the beam:\n{main}Ø{own['main_mm']:g} main bars top, {main}Ø{own['main_mm']:g} bottom\n{side}Ø{own['side_mm']:g} side bars at each face\n"
            f"stirrups Ø{own['stirrup_mm']:g} at {own['stirrup_spacing_mm']:g} mm, 4 legs\ncover {details.WALL_COVER:g} mm\n\nbrown, one near each face:\neach diagonal {c['count']}Ø{c['size']:g}\nangle {c['degrees']:.1f}°\nhoops Ø{c['hoop']:g} at {c['spacing']:g} mm" + ("\ntwo overlapping hoops" if c["sets"] == 2 else "")
            + f"", fontsize=8, color=INK, va="center", linespacing=1.4)
    ax.set_xlim(-560, 1250)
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

def _frame_side(ax, member, zone, above=False):
    if member["family"] == "Beam":
        return _beam_side(ax, member, above)
    total, s = member["length_m"] * 1e3, details.sections()[member["start"]]
    size = s["depth_mm"]
    _box(ax, -size / 2, 0, size, total, COVER)
    half = size / 2 - s["cover_mm"] - s["link_mm"] / 2
    _lines(ax, [((-half, 1e3 * at), (half, 1e3 * at)) for at in hoop_places(member)], HOOP, .8)
    rows = {}
    for _, z, d in details.drawn_bars(s):
        rows[round(z, 1)] = max(d, rows.get(round(z, 1), 0))
    _lines(ax, [((v, 0), (v, total)) for v in rows], BAR, max(1., 1.6 * max(rows.values()) / 40))
    _measure(ax, (-size / 2, 0), (-size / 2, total), f"{total:,.0f} mm", (-.22 * size, 0), 90)
    ax.text(size / 2 + .12 * size, total / 2, f"{details.bar_text(s)['top']}\nhoops Ø{s['link_mm']:g}\nat {s['pitch_mm']:g} mm\nover the full height", fontsize=8, color=INK, va="center", linespacing=1.5)
    ax.set_xlim(-size, 1.6 * size)
    ax.set_ylim(-.05 * total, 1.05 * total)
    _bare(ax)


def _beam_side(ax, member, above):
    """A beam between the axes of its columns. The main bars are straight, the small bars of the stirrup corners end at the columns."""
    total, first, ends = member["length_m"] * 1e3, details.sections()[member["start"]], details.supports(member)
    size, level = first["width_mm"] if above else first["depth_mm"], details.beam_level(member)
    _box(ax, 0, -size / 2, total, size, COVER)
    for k, end in enumerate(ends):
        reach = 1e3 * end["half_m"]
        _box(ax, 0 if k == 0 else total - reach, -.62 * size, reach, 1.24 * size, "#d3dade", "none", zorder=1.5, gid="support")
    parts, places = _zone_parts(member), hoop_places(member)
    for a, b, name in parts:
        legs = details.leg_places(details.sections()[name], level)[0 if above else 1]
        _lines(ax, [((1e3 * at, legs[0]), (1e3 * at, legs[-1])) for at in places if a <= at < b], HOOP, .8)
    for k, (a, b, name) in enumerate(parts):
        s, rows = details.sections()[name], {}
        reach = max(abs(z) for _, z, _ in s["bars"]) - 100
        for y, z, d in details.drawn_bars(s, level):
            if not above or z >= reach - level[0]:
                rows[round(y if above else z, 1)] = max(d, rows.get(round(y if above else z, 1), 0))
        wide = max(1., 1.6 * max(rows.values()) / 40)
        for v in rows:
            ax.plot([1e3 * a, 1e3 * b], [v, v], color=BAR, linewidth=wide, solid_capstyle="butt", gid="bar")
        free = max(1e3 * a, 1e3 * ends[0]["half_m"]), min(1e3 * b, total - 1e3 * ends[1]["half_m"])
        for v in {round(y if above else z, 1) for y, z in details.open_corners(s, level) if not above or z > reach - level[0]}:
            ax.plot(free, [v, v], color=ORANGE, linewidth=.8, solid_capstyle="butt", gid="small bar")
        text = details.bar_text(s)
        words = f"{text['top']}\nØ{s['link_mm']:g} at {s['pitch_mm']:g}" if above else f"top {text['top']}\nbottom {text['bottom']}\nØ{s['link_mm']:g} at {s['pitch_mm']:g}"
        ax.text(500 * (a + b), .66 * size, words, ha="center", va="bottom", fontsize=7.5, color=INK, linespacing=1.35)
        if a:
            ax.plot([1e3 * a] * 2, [-size / 2, .64 * size], color=ORANGE, linewidth=1, linestyle="--")
    if not above:
        for k, end in enumerate(("START", "END")):
            places = [(1e3 * v, face * (size / 2 - (a + b) / 2)) for face, a, b in details.at_the_column(member, end)["crossing"] for v in ((.15, .4) if k == 0 else (total / 1e3 - .15, total / 1e3 - .4))]
            if places:
                ax.scatter(*zip(*places), s=9, color=CROSSING, edgecolors=BAR, linewidths=.4, zorder=5)
    for k, end in enumerate(ends):
        ax.text(500 * end["half_m"] if k == 0 else total - 500 * end["half_m"], -.68 * size, end["kind"], ha="center", va="top", fontsize=7, color=MUTED)
    _measure(ax, (0, -size / 2), (total, -size / 2), f"{total:,.0f} mm", (0, -.42 * size))
    ax.set_xlim(-.03 * total, 1.03 * total)
    ax.set_ylim(-1.25 * size, 1.55 * size)
    _bare(ax, equal=False)
    note = f"{'width' if above else 'height'} drawn larger than length" + (" · light dots: bars of the crossing beam, these bars run straight under them" if any(level) and not above else "")
    ax.text(.5, .0, note, transform=ax.transAxes, ha="center", fontsize=7, color=MUTED)


def _wall_side(ax, member, zone):
    w = details.wall(member["member"])
    length, high, end, c = w["length_mm"], 1e3 * (member["z2_m"] - member["z1_m"]), w["end_zone_mm"], details.WALL_COVER
    _box(ax, 0, 0, length, high, COVER)
    level, step = w["horizontal_bars"]
    _lines(ax, [((c, y), (length - c, y)) for y in np.arange(step / 2, high, step)], "#b98a76", .6)
    _lines(ax, [((x, 0), (x, high)) for x in details.web_places(w)], BAR, 1)
    hoop, bars = w["end_hoops"], sorted({x for x, _, _ in details.wall_end(member)["bars"]})
    for start in (0, length - end):
        _box(ax, start + c, 0, end - 2 * c, high, CORE, HOOP, 1, alpha=.8)
        _lines(ax, [((start + c, y), (start + end - c, y)) for y in np.arange(hoop["spacing_mm"] / 2, high, hoop["spacing_mm"])], HOOP, .7)
        _lines(ax, [((x, 0), (x, high)) for x in (start + v for v in bars)], BAR, 2)
    second = sorted({x for x, _, _ in details.second_bars(member)})
    _lines(ax, [((x, 0), (x, high)) for x in second], SECOND, 1)
    _measure(ax, (0, 0), (length, 0), f"{length:,.0f} mm", (0, -.07 * high))
    _lengths(ax, 1.05 * high, _wall_parts(0, length, end), .015 * high, outward=length < .9 * high)
    _measure(ax, (0, 0), (0, high), f"{high:,.0f} mm", (-.07 * high, 0), 90)
    ax.text(length / 2, -.15 * high, f"steel plate {member['plate_mm']:g} mm behind the front curtain, over the full face"
            + (f"\nviolet: second bar beside the first {len(second) // 2} bars at each end" if second else ""), ha="center", va="top", fontsize=8, color=INK)
    ax.set_xlim(-.14 * high, max(length, .8 * high) * 1.03)
    ax.set_ylim(-.24 * high, 1.3 * high)
    _bare(ax)


def _coupling_side(ax, member, zone):
    c, span, own, around = cage(member), 1e3 * member["length_m"], details.COUPLING_CAGE, details.coupling_bars()
    run_in, roof = 2000., member["storey"] == 25                              # the piers beside a door are 2 m long. No wall goes on above the roof
    for x in (-run_in, span):
        _box(ax, x, -1500, run_in, 2250 if roof else 3000, "#e9eef0", "none")
    _box(ax, 0, -750, span, 1500, COVER)
    into, edge = own["into_wall_mm"], details.coupling_stirrups()[0][1]
    for kind, wide in (("side", .9), ("main", 2.4)):
        _lines(ax, [((-into, z), (span + into, z)) for z in sorted({z for _, z, _, k in around if k == kind})], GREEN, wide)
    _lines(ax, [((x, -edge), (x, edge)) for x in _coupling_hoops(span)], GREEN, .9)
    main, side = (sum(b[3] == kind for b in around) // 2 for kind in ("main", "side"))
    long = span / 2 / c["cos"] + c["reach_mm"]
    along, up = np.array([c["cos"], math.sin(c["angle"])]), np.array([-math.sin(c["angle"]), c["cos"]])
    middle, half = np.array([span / 2, 0.]), c["high_mm"] / 2
    held = (span / 2 - 50) / c["cos"]                                         # the hoops of the diagonals end at the wall. There the hoops of the pier hold the bars
    for flip in (1, -1):
        m = np.array([1, flip])
        _lines(ax, [(middle + m * (along * v - up * half), middle + m * (along * v + up * half)) for v in np.arange(-held, held, 2 * c["spacing"])], HOOP, .6)
        _lines(ax, [(middle + m * (-along * long + up * v), middle + m * (along * long + up * v)) for v in _rows_of(c)], BAR, 1.3)
    _measure(ax, (0, -750), (span, -750), f"{span:,.0f} mm clear", (0, -130))
    _measure(ax, (0, -750), (0, 750), "1,500", (-260, 0), 90)
    ax.text(span / 2, -1640, f"brown: diagonals {c['count']}Ø{c['size']:g}, {c['reach_mm']:,.0f} mm into the wall, every second hoop drawn\n"
            f"green: main bars {main}Ø{own['main_mm']:g}, side bars {side}Ø{own['side_mm']:g}, stirrups Ø{own['stirrup_mm']:g} at {own['stirrup_spacing_mm']:g} mm\n"
            f"green bars end {into:g} mm inside the wall, no strength counted", ha="center", va="top", fontsize=7.5, color=INK, linespacing=1.4)
    ax.set_xlim(-run_in, span + run_in)
    ax.set_ylim(-2150, 1520)
    _bare(ax)


def _coupling_hoops(span):
    """Places of the stirrups of a coupling beam in mm, 50 mm off both walls."""
    return np.linspace(50, span - 50, math.ceil((span - 100) / details.COUPLING_CAGE["stirrup_spacing_mm"]) + 1)


def _leg_side(ax, member, zone):
    """One inverted V to scale between the axes of beams and columns. The tube or damper is drawn where it is clear of both, with a sketch of the end plates."""
    f, damper = details.brace_frame(member), member["family"] == "Damper"
    high, bay, half = f["high_m"], f["bay_m"], f["bay_m"] / 2
    lower, upper = f["lower_mm"][1] / 1e3, f["upper_mm"][1] / 1e3
    for k, end in enumerate(f["ends"]):
        wide = 2 * end["half_m"] if end["kind"] == "column" else 1.3 + end["half_m"]        # a wall goes on behind its face
        inner = end["half_m"] if k == 0 else bay - end["half_m"]
        _box(ax, inner - wide if k == 0 else inner, -lower / 2 - .5, wide, high + (lower + upper) / 2 + 1., "#d3dade" if end["kind"] == "wall" else COVER, gid="support")
        ax.text(inner - wide / 2 if k == 0 else inner + wide / 2, high + upper / 2 + .6, end["kind"], ha="center", fontsize=7.5, color=MUTED)
    _box(ax, 0, high - upper / 2, bay, upper, COVER, gid="beam", zorder=2)
    _box(ax, 0, -lower / 2, bay, lower, COVER, gid="beam", zorder=2)
    ax.text(half, high + upper / 2 + .12, "beam {:,.0f} × {:,.0f} mm".format(*f["upper_mm"]), ha="center", fontsize=7.5, color=MUTED)
    length, tube, plates = member["length_m"], details.curves()["brace"]["width_m"], .3
    along = np.array([half, high]) / length
    for side in (0, 1):
        other = f["ends"][side]["half_m"] / half * length if side != f["foot"] else 0.
        first = max(f["first_m"], other)
        last = f["first_m"] + f["clear_m"]
        turn = lambda v: v if side == 0 else np.array([bay - v[0], v[1]])
        strip = lambda a, b, wide, colour, z: ax.add_patch(_strip(turn, along, a, b, wide, colour, z))
        ax.plot(*zip(turn(np.zeros(2)), turn(np.array([half, high]))), color=MUTED, linewidth=.7, linestyle="-.", zorder=3)
        strip(first - .15, first + plates, .34, "#aab6bc", 3)
        strip(last - plates, last + .15, .34, "#aab6bc", 3)
        a, b = first + plates - .05, last - plates + .05
        strip(a, b, .20 if damper else tube, "#5f7480" if damper else "#8aa1ad", 4)
        if damper:
            strip(a, a + .62 * (b - a), .38, ORANGE, 5)
        for v in (first + plates / 2, last - plates / 2):
            ax.plot(*turn(along * v), marker="o", markersize=4, markerfacecolor="white", markeredgecolor=INK, zorder=6)
    _measure(ax, (0, 0), (0, high), f"{1e3 * high:,.0f} mm", (-1.05, 0), 90)
    _measure(ax, (0, 0), (bay, 0), f"{1e3 * bay:,.0f} mm", (0, -lower / 2 - .3))
    name = "dampers" if damper else "steel braces"
    ax.text(half, -lower / 2 - .85, f"{name} in inverted V, angle {math.degrees(math.atan2(high, half)):.0f}°, hinged at both ends\n{length:.2f} m between the axes, {f['clear_m']:.2f} m clear of column and beam\n"
            "end plates and pins are a sketch", ha="center", va="top", fontsize=8, color=INK, linespacing=1.35)
    ax.set_xlim(-1.75, bay + 1.75)
    ax.set_ylim(-lower / 2 - 2.35, high + upper / 2 + 1.)
    _bare(ax)


def _strip(turn, along, a, b, wide, colour, order):
    """A straight piece of the given width along a leg."""
    from matplotlib.patches import Polygon

    up = np.array([-along[1], along[0]]) * wide / 2
    return Polygon([turn(along * a - up), turn(along * b - up), turn(along * b + up), turn(along * a + up)], closed=True, facecolor=colour, edgecolor=INK, linewidth=.6, zorder=order)


# --- 3D ---

def _cage3d(ax, member, zone):
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

    family = member["family"]
    put = lambda segments, colour, width: len(segments) and ax.add_collection3d(Line3DCollection(segments, colors=colour, linewidths=width))
    if family == "Steel brace":
        b = details.curves()["brace"]
        turn, along = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, PIECE, 2))
        for radius, colour in ((b["width_m"] / 2, "#8aa1ad"), (b["width_m"] / 2 - b["wall_m"], "#566b76")):
            ax.plot_surface(along, radius * np.cos(turn), radius * np.sin(turn), color=colour, alpha=.75, linewidth=0)
        size, title = (PIECE, .5, .5), f"{PIECE:g} m of the tube"
        ax.set(xlim=(0, PIECE), ylim=(-.25, .25), zlim=(-.25, .25))
    elif family == "Shear wall":
        w, c = details.wall(member["member"]), details.WALL_COVER / 1e3
        length, t, end = (w[k] / 1e3 for k in ("length_mm", "thickness_mm", "end_zone_mm"))      # the true length, so that the parts compare as they are
        level, step = (v / 1e3 for v in w["horizontal_bars"])
        face = t / 2 - c - level / 2
        put([[(c, s * face, z), (length - c, s * face, z)] for s in (1, -1) for z in np.arange(step / 2, PIECE, step)], "#c79a86", .7)
        put([[(x / 1e3, s * (face - level), 0), (x / 1e3, s * (face - level), PIECE)] for s in (1, -1) for x in details.web_places(w)], BAR, 1.2)
        put([[(x / 1e3, y / 1e3, 0), (x / 1e3, y / 1e3, PIECE)] for x, y, _ in details.second_bars(member)], SECOND, 1.2)
        made, hoop = details.wall_end(member), w["end_hoops"]
        heights = np.arange(hoop["spacing_mm"] / 2e3, PIECE, hoop["spacing_mm"] / 1e3)
        for start in (0, length - end):
            at = lambda x, y, z: (x / 1e3 if not start else length - x / 1e3, y / 1e3, z)      # the far end is the mirror image
            put([[at(x, y, 0), at(x, y, PIECE)] for x, y, _ in made["bars"]], BAR, 2.6)
            put([[at(x, y, 0), at(x, y, PIECE)] for x, y in made["small"]], ORANGE, .8)
            put([[at(x, y, z) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))] for x0, y0, x1, y1 in made["hoops"] for z in heights], HOOP, .8)
            put([[at(*a, z), at(*b, z)] for a, b in made["ties"] for z in heights], "#7fb3bf", .5)
        ax.add_collection3d(Poly3DCollection([[(0, 0, 0), (length, 0, 0), (length, 0, PIECE), (0, 0, PIECE)]], facecolors=PLATE, alpha=.35))
        size, title = (length, t, PIECE), f"{1e3 * end:,.0f} + {1e3 * (length - 2 * end):,.0f} + {1e3 * end:,.0f} mm, {PIECE:g} m high piece, plate in orange"
        ax.set(xlim=(0, length), ylim=(-t / 2, t / 2), zlim=(0, PIECE))
    elif family == "Coupling beam":
        c, span = cage(member), member["length_m"]
        long, held = (span / 2) / c["cos"] + .7, (span / 2 - .05) / c["cos"]
        into = details.COUPLING_CAGE["into_wall_mm"] / 1e3
        for x, z in ((y / 1e3, up / 1e3) for y, up in details.coupling_stirrups()):
            put([[(at, -x, -z), (at, x, -z), (at, x, z), (at, -x, z), (at, -x, -z)] for at in _coupling_hoops(1e3 * span) / 1e3], GREEN, .7)
        for kind, thick in (("side", .7), ("main", 1.8)):
            put([[(-into, y / 1e3, v / 1e3), (span + into, y / 1e3, v / 1e3)] for y, v, _, k in details.coupling_bars() if k == kind], GREEN, thick)
        for flip in (1, -1):
            at = lambda v, o, y: (span / 2 + v * c["cos"] - o * math.sin(c["angle"]), y, flip * (v * math.sin(c["angle"]) + o * c["cos"]))
            y0, wide, h = flip * c["side_mm"] / 1e3, c["wide_mm"] / 2e3, c["high_mm"] / 2e3
            put([[at(-long, o / 1e3, y0 + k * c["size"] / 1e3), at(long, o / 1e3, y0 + k * c["size"] / 1e3)] for o in _rows_of(c) for k in (-1, 1)], BAR, 1.8)
            put([[at(v, -h, y0 - wide), at(v, h, y0 - wide), at(v, h, y0 + wide), at(v, -h, y0 + wide), at(v, -h, y0 - wide)] for v in np.arange(-held, held, 2e-3 * c["spacing"])], HOOP, .7)
        corners = [(x, y, z) for x in (0, span) for y in (-.3, .3) for z in (-.75, .75)]
        put([[p, q] for i, p in enumerate(corners) for q in corners[i + 1:] if sum(a != b for a, b in zip(p, q)) == 1], MUTED, .8)
        size, title = (span + 1.8, .6, 1.9), "every second diagonal hoop drawn, bars around the beam in green"
        ax.set(xlim=(-.9, span + .9), ylim=(-.3, .3), zlim=(-.95, .95))
    else:
        s = details.sections()[details.section_of(member, zone)]
        upright = family == "Column"
        level = (0., 0.) if upright else details.beam_level(member)
        across, up = (np.array(v) / 1e3 for v in details.leg_places(s, level))
        x, low, high = across[-1], up[0], up[-1]
        at = (lambda v, a, b: (a, b, v)) if upright else (lambda v, a, b: (v, a, b))
        for a, b, d in details.drawn_bars(s, level):
            put([[at(0, a / 1e3, b / 1e3), at(PIECE, a / 1e3, b / 1e3)]], BAR, max(1., d / 14))
        small = [[at(0, a / 1e3, b / 1e3), at(PIECE, a / 1e3, b / 1e3)] for a, b in details.open_corners(s, level)]
        if small:
            put(small, ORANGE, .8)
        places = np.arange(.05, PIECE, s["pitch_mm"] / 1e3)
        put([[at(v, *p) for p in ((-x, low), (x, low), (x, high), (-x, high), (-x, low))] for v in places], HOOP, 1)
        put([[at(v, a, low), at(v, a, high)] for v in places for a in across[1:-1]] + [[at(v, -x, b), at(v, x, b)] for v in places for b in up[1:-1]], "#7fb3bf", .4)
        w, h = s["width_mm"] / 2e3, s["depth_mm"] / 2e3
        corners = [at(v, a, b) for v in (0, PIECE) for a in (-w, w) for b in (-h, h)]
        put([[p, q] for i, p in enumerate(corners) for q in corners[i + 1:] if sum(abs(a - b) > 1e-9 for a, b in zip(p, q)) == 1], MUTED, .8)
        size, title = (2 * w, 2 * h, PIECE) if upright else (PIECE, 2 * w, 2 * h), f"{PIECE:g} m long piece"
        ax.set(xlim=(-w, w) if upright else (0, PIECE), ylim=(-h, h) if upright else (-w, w), zlim=(0, PIECE) if upright else (-h, h))
    ax.set_box_aspect(size, zoom=1.3 if family == "Shear wall" and size[0] > 3 else 1.05)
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
        name = details.scheduled(member, zone, member["schedule"] if member.get("schedule") in details.SCHEDULES else details.DESIGN)["id"]
        return saved["sections"].get(member.get("installed_section", name))
    return saved["walls"][member["member"]] if member["family"] == "Shear wall" else None


def _concrete_curve(ax, member, zone):
    core, plain = core_of(member, zone), details.law("wall web" if member["family"] == "Shear wall" else "cover")
    ax.plot(100 * np.array(plain["strain"]), plain["stress"], color=MUTED, linewidth=2, label=f"Unconfined, cylinder {max(plain['stress']):.0f} MPa")
    top = details.CUBE
    if core:
        held = details.law(core["law"])
        kind = member.get("wall_assignment", "Reference") + " wall end law" if member["family"] == "Shear wall" else "Confined by hoops"
        ax.plot(100 * np.array(held["strain"]), held["stress"], color=BLUE, linewidth=2, label=f"{kind}, {core['fcc']:.1f} MPa")
        ax.plot(100 * core["ecc"], core["fcc"], marker="o", color=BLUE, markersize=5)
        ax.annotate(f"{core['fcc']:.1f} MPa at {100 * core['ecc']:.2f} %", (100 * core["ecc"], core["fcc"]), (0, 6), textcoords="offset points", ha="center", fontsize=7.5, color=INK)
        ax.axvline(100 * core["ecu"], color=BLUE, linewidth=.8, linestyle="--", label=f"Strain limit {100 * core['ecu']:.2f} %")
        top = core["fcc"]
    elif "installed_core" in member:
        point = member["installed_core"]
        top = point["fcc_MPa"]
        ax.plot(100 * point["eps_cc"], top, "o", color=BLUE, label=f"Recorded input peak {top:.1f} MPa · curve unavailable")
        ax.axvline(100 * point["eps_cu"], color=BLUE, linestyle="--", label=f"Limit {100*point['eps_cu']:.3f} %")
    note = "grade reference" if member["family"] != "Coupling beam" else "reference only, shear hinge model"
    ax.axhline(details.CUBE, color=ORANGE, linewidth=1, linestyle=":", label=f"M45 cube {details.CUBE:g} MPa · {note}")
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


def calculated(member, zone="START", schedule=details.DESIGN):
    """Calculated loop of a member: x, y, names of both axes and a short text. ``schedule`` takes the bars of an older run.

    [REF docs/source/components/ui/member_drawings.py.md]
    """
    family, saved = member["family"], details.curves()
    if family in ("Beam", "Column"):
        name = details.scheduled(member, zone, schedule)["id"]
        found = saved["loops"][member.get("installed_section", name)]
        text = f"Section about local Y, constant compression {found['axial_kN']:,.1f} kN"
        return 1e3 * np.array(found["curvature"]), found["moment"], "Local Y curvature (1/km)", "Moment (kN·m)", text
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
    return 1e3 * np.array(found["movement_m"]), found["force_kN"], "Terminal movement (mm)", "Force (kN)", f"Sine movement, period {found['period_s']:.2f} s"


def _hysteresis(ax, member, zone, loop):
    schedule = member.get("schedule", (loop or {}).get("schedule"))
    available = "installed_section" not in member or member["installed_section"] in details.curves()["loops"]
    if available:
        x, y, xlabel, ylabel, text = calculated(member, zone, schedule if schedule in details.SCHEDULES else details.DESIGN)
    elif not loop:
        ax.text(.5, .5, "No calculated or recorded loop for this section", ha="center", transform=ax.transAxes)
        ax.set_axis_off()
        return
    # A Y-axis section cycle cannot represent Z-axis bending. A wall panel includes reinforcing bars.
    same = (available and loop and member["family"] != "Shear wall"
            and (member["family"] not in ("Beam", "Column") or loop.get("axis") == "Y")
            and (loop.get("xlabel"), loop.get("ylabel")) == (xlabel, ylabel))
    if available and (not loop or same):
        if member["family"] == "Damper":
            for k, found in enumerate(details.curves()["damper"]["loops"]):
                _loop_axis(ax, 1e3 * np.array(found["movement_m"]), found["force_kN"], ("#a9cbe4", "#5b9bc8", BLUE)[k],
                           f"Calculated sine, ±{1e3 * found['stroke_m']:.0f} mm, {found['period_s']:.2f} s")
        else:
            _loop_axis(ax, x, y, "#9db8c6" if loop else BLUE, "Calculated: " + text[0].lower() + text[1:])
        _axes(ax, xlabel, ylabel)
    if loop:
        scale = loop.get("scale", 1.)
        label = f"Earthquake run {loop['run']}, {loop['where']}"
        if "source" in loop:
            kind = "samples" if loop["source"] == "Member_History.f32" else "accepted steps"
            label += f"\n{loop['samples']:,} {kind} · {loop['source']}"
        _loop_axis(ax, scale * np.array(loop["x"]), loop["y"], ORANGE, label, 1.3)
        _axes(ax, loop["xlabel"], loop["ylabel"])
    _legend(ax, loc="upper left")
    bottom, top = ax.get_ylim()
    ax.set_ylim(bottom, top + .23 * (top - bottom))
    if loop and same and np.ptp(scale * np.array(loop["x"])) < .5 * np.ptp(ax.get_xlim()):
        _enlarged(ax, scale * np.array(loop["x"]), np.array(loop["y"]))


def _enlarged(ax, x, y):
    """The loop of the earthquake alone in the free corner, when it is small beside the calculated cycles."""
    inset = ax.inset_axes((.6, .07, .38, .36))
    inset.plot(x, y, color=ORANGE, linewidth=1)
    inset.set_title(f"Earthquake, enlarged\n{x.min():.3g} to {x.max():.3g}, {y.min():.3g} to {y.max():.3g}", fontsize=6.5, color=INK, loc="left", pad=2)
    inset.tick_params(labelsize=6, colors=INK, length=2)
    inset.grid(color="#e6ecef", linewidth=.6)
    inset.patch.set_alpha(.93)


def _bar_cycles(ax, member):
    line = details.law("wall bar, ends" if member["family"] == "Shear wall" else "brace" if member["family"] == "Steel brace" else "bar")
    _loop_axis(ax, 100 * np.array(line["cycle_strain"]), line["cycle_stress"], BAR, "Calculated: steel under growing cycles")
    _axes(ax, "Strain (%)", "Steel stress (MPa)")
    _legend(ax, loc="upper left")
    ax.set_ylim(ax.get_ylim()[0], ax.get_ylim()[1] * 1.25)


def _force_speed(ax, member):
    d = details.curves()["damper"]
    v = np.linspace(-.4, .4, 401)
    force = d["Cd"] * np.sign(v) * np.abs(v) ** d["alpha"]
    ax.plot(v, force, color=ORANGE, linewidth=2, label=f"F = {d['Cd']:,.0f} · sign(v) · |v|^{d['alpha']:g}")
    ax.axhline(details.RATED_KN, color=INK, linestyle="--", linewidth=1, label=f"Design target ±{details.RATED_KN:,.0f} kN")
    ax.axhline(-details.RATED_KN, color=INK, linestyle="--", linewidth=1)
    ax.set_xlim(-.4, .4)
    _axes(ax, "Dashpot velocity (m/s)", "Force (kN)")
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
    elif view in ("3D bars", "3D view"):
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
    from components.nonlinear_time_history import bar_pack
    schedule = member.get("schedule")
    caption = " · Design reference only" if schedule == "unverified" else ""
    if schedule in ("earlier", "latest", "new", "original"):
        caption = f" · {bar_pack.display_name(schedule)} curves · Paired detailing"
    if family == "Shear wall" and view in ("Overview", "3D bars", "Side view", "Section"):
        caption += " · Two-hoop detail for reference"
    fig.suptitle(title(member, layout, zone) + caption, fontsize=11, color=INK, x=.01, ha="left", fontweight="bold")
    columns = len(grid[0])
    for r, line in enumerate(grid):
        for c, name in enumerate(line):
            ax = fig.add_subplot(len(grid), columns, r * columns + c + 1, label=name, projection="3d" if name in ("3D bars", "3D view") else None)
            if name == "Steel":
                _steel_curve(ax, member)
            elif name == "Steel cycles":
                _bar_cycles(ax, member)
            else:
                _draw(ax, member, layout, name, zone, loop)
            if view == "Overview":
                ax.set_title({"Place": "Place in the building", "From above": "View from above, top bars"}.get(name, name), fontsize=9, color=INK, loc="left", fontweight="bold")
    return fig
