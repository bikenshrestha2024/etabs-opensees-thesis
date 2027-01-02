"""M0 to M6 side by side: tables, drawings and sentences about the outrigger, the belt, the cap and the dampers.

The numbers come from ``components.nonlinear_time_history.layout_effects``. The Results tab, the page on GitHub, the Excel workbook and the
Word report all use this module, so they say the same. A negative change is lower than the reference.
[REF docs/source/components/ui/layout_comparison.py.md]
"""
from __future__ import annotations

import textwrap

from components.nonlinear_time_history import layout_effects as effects

VIEWS = "Layouts M1 to M6 against M0", "Effect of outrigger, belt, cap and dampers", "Balance of the goals, M1 to M6"
REPORT = "Layout_Comparison_M0-M6"                                            # Excel and Word, written by layout_report.py
SHEET = 7.4, 7.2
LOWER, HIGHER, INK, MUTED, PALE = "#257de0", "#f47230", "#1d3a46", "#6b7f89", "#eef2f4"
FULL = 20.                                                                    # percent at which a cell has its full colour
REACH = 40.                                                                   # percent shown on each side in the second drawing
NAMED = 4                                                                     # most measures that a sentence names in one direction
BEST = {"all": "Mean of all goals", "without column force": "Mean without the column force"}


def _show(value):
    return f"{value:+.1f}".replace("+0.0", "0.0").replace("-0.0", "0.0")


def table(rows, view):
    """Heads and rows of one view, as text. [REF docs/source/components/ui/layout_comparison.py.md]"""
    if view == VIEWS[1]:
        return (("System", "Measure", "Mean change (%)", "Lowest (%)", "Highest (%)", "Lower in", "Reading"),
                [(r["system"], r["name"], *(_show(r[k]) for k in ("mean_percent", "lowest_percent", "highest_percent")), f"{r['lower']} of {r['intervals']}", r["reading"]) for r in effects.systems(rows)])
    heads, names, columns, values = _grid(rows, view)
    if view == VIEWS[0]:
        group = {m.name: m.group for m in effects.MEASURES}
        lowest = {m.name: k[0] for m in effects.MEASURES if (k := effects.best(rows).get(m.key))}
        return heads, [(n, group[n], *map(_show, v), lowest[n] if min(0., *v) < -effects.SMALL or min(v) > effects.SMALL else "—") for n, v in zip(names, values)]
    found = effects.balance(rows)
    kinds = {v: k for k, v in BEST.items()}
    return heads, [(n, *map(_show, v), effects.winner(found, kinds.get(n, n))) for n, v in zip(names, values)]


def _grid(rows, view):
    """Heads, line names, column names and numbers of the two views with one column for each layout."""
    columns = effects.LAYOUTS[1:]
    if view == VIEWS[0]:
        found = {(r["system"], r["name"]): r["mean_percent"] for r in effects.layouts(rows)}
        names = [m.name for m in effects.MEASURES if all((k, m.name) in found for k in columns)]
        return ("Measure", "Group", *columns, "Lowest"), names, columns, [[found[k, n] for k in columns] for n in names]
    found = effects.balance(rows)
    goals = [g for g in (*effects.GROUPS, *BEST) if found and all(g in found[k] for k in columns)]
    return ("Goal", *columns, "Best"), [BEST.get(g, g) for g in goals], columns, [[found[k][g] for k in columns] for g in goals]


def sentences(rows):
    """What the finished runs say, in words that renew themselves with the numbers. [REF docs/source/components/ui/layout_comparison.py.md]"""
    full = effects.complete(rows)
    if not full:
        return ["No interval is finished in all seven layouts with equal bars yet."]
    balance, one = effects.balance(rows), _changes(rows)
    change = lambda k, key: _percent(one.get((k, key), 0.))
    names = ", ".join(f"{e} {d}" + (f" part {p}" if p != "1" else "") for e, d, p in full)
    out = [f"Compared are {len(full)} interval{'s' * (len(full) > 1)} that {'are' if len(full) > 1 else 'is'} finished in all seven layouts with equal bars: {names}."]
    for name in effects.SYSTEMS:
        found = sorted((r for r in effects.systems(rows) if r["system"] == name and r["reading"] != "No clear effect" and abs(r["mean_percent"]) >= 1), key=lambda r: -abs(r["mean_percent"]))
        small = lambda text: text if text.startswith("D/C") else text[0].lower() + text[1:]
        said = [f"{word} most: {', '.join(f'{small(r['name'])} ({_percent(r['mean_percent'])})' for r in mine[:NAMED])}"
                for word, mine in (("lowers", [r for r in found if r["mean_percent"] < 0]), ("raises", [r for r in found if r["mean_percent"] > 0])) if mine]
        count = max((r["intervals"] for r in effects.systems(rows) if r["system"] == name), default=0)
        out.append(f"{name}: {'. It '.join(said) if said else 'no clear effect on any measure'}. {count} matched pair{'s' * (count != 1)}.")
    least = effects.winner(balance, "Movement")
    out.append(f"{least} has the lowest movement score. Mean top displacement changes by {change(least, 'top_X_mm')} in X and {change(least, 'top_Y_mm')} in Y against M0, with {change(least, 'column_force_kN')} column axial force from the earthquake.")
    for kind, text in BEST.items():
        name, often = effects.winner(balance, kind), effects.steadiness(rows, kind)
        value = _percent(0. if name == "M0" else balance[name][kind])
        out.append(f"{text}: {name} is best with {value}. Taken one interval at a time it wins {often.get(name, 0)} of {len(full)}.")
    return out


def _percent(value):
    """A change inside a sentence, with a real minus and no line break before the percent sign."""
    return f"{_show(value)} %".replace("-", "\u2212").replace(" ", "\u00a0")


def _changes(rows):
    return {(r["system"], r["measure"]): r["mean_percent"] for r in effects.layouts(rows)}


def proposal(rows):
    """The proposed layout, its price and the layout with the smallest movement beside it. Empty without a complete set. [REF docs/source/components/ui/layout_comparison.py.md]"""
    found = effects.balance(rows)
    if not found:
        return []
    least, whole, chosen = (effects.winner(found, k) for k in ("Movement", *BEST))
    at = _changes(rows)
    words = lambda k: (f"top displacement {_percent(at[k, 'top_X_mm'])} in X and {_percent(at[k, 'top_Y_mm'])} in Y, overturning moment Y {_percent(at[k, 'overturning_Y_kNm'])}, "
                       f"column force increment {_percent(at[k, 'column_force_kN'])}, net member work {_percent(at[k, 'members_energy_kJ'])}")
    out = [f"Proposed optimum (preliminary) · {chosen} when the separate column force goal is omitted. "
           f"Weight sensitivity. With all seven goals {whole} ranks first. "
           "These scores compare short intervals. Foundation capacity and full-record performance remain open."]
    if chosen != "M0":
        out.append(f"{chosen} against M0 gives {words(chosen)}.")
    if least not in (chosen, "M0"):
        out.append(f"{least} has the lowest movement score. It gives {words(least)}. Coupling beam D/C changes by {_percent(at[least, 'use_Coupling beams'])}.")
    if whole not in (chosen, "M0"):
        out.append(f"{whole} against M0 gives {words(whole)}.")
    return out


def _tint(value):
    """Blue for lower, orange for higher, pale grey in the middle."""
    from matplotlib.colors import to_rgb

    share = .62 * min(1., abs(value) / FULL)
    return tuple((1 - share) * a + share * b for a, b in zip(to_rgb(PALE), to_rgb(LOWER if value < 0 else HIGHER)))


def _legend(fig, marks):
    fig.legend(handles=marks, loc="outside lower center", ncols=len(marks), frameon=False, fontsize=8, labelcolor=INK)


def figure(rows, view):
    """The drawing of one view. Empty without a complete set. [REF docs/source/components/ui/layout_comparison.py.md]"""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Rectangle

    fig = Figure(figsize=SHEET, layout="constrained", facecolor="white")
    FigureCanvasAgg(fig)
    if not effects.complete(rows):
        return fig
    if view == VIEWS[1]:
        found = {(r["system"], r["name"]): r for r in effects.systems(rows)}
        names = [m.name for m in effects.MEASURES if all((s, m.name) in found for s in effects.SYSTEMS)]
        for ax, system in zip(fig.subplots(1, len(effects.SYSTEMS), sharey=True), effects.SYSTEMS):
            ax.axvline(0, color=MUTED, lw=.8)
            for line, name in enumerate(names):
                r = found[system, name]
                colour = MUTED if r["reading"] in ("No clear effect", "One interval only") else LOWER if r["mean_percent"] < 0 else HIGHER
                ax.plot([r["lowest_percent"], r["highest_percent"]], [line, line], color=colour, lw=1.4, alpha=.55, solid_capstyle="round")
                ax.plot([max(-REACH, min(REACH, r["mean_percent"]))], [line], "o", color=colour, ms=5.5, mec="white", mew=.8)
            ax.set_title(textwrap.fill(system, 13), fontsize=7.5, color=INK, fontweight="bold", va="bottom")
            ax.set(xlim=(-REACH, REACH), xticks=(-30, 0, 30))
            ax.tick_params(labelsize=7.5, colors=INK, length=0)
            ax.grid(axis="both", color=PALE, lw=.8)
            ax.set_axisbelow(True)
            for side in ax.spines.values():
                side.set_visible(False)
        ax.set_yticks(range(len(names)), names)
        ax.set_ylim(len(names) - .4, -.6)
        fig.suptitle(f"Change by each system in percent. Dot: mean, line: lowest to highest, cut at {REACH:.0f} %", fontsize=9.5, fontweight="bold", color=INK)
        _legend(fig, [Line2D([], [], marker="o", color=c, lw=1.4, label=t) for c, t in ((LOWER, "Lower"), (HIGHER, "Higher"), (MUTED, "No clear effect"))])
        return fig
    _, names, columns, values = _grid(rows, view)
    ax = fig.subplots()
    for line, row in enumerate(values):
        for k, value in enumerate(row):
            ax.add_patch(Rectangle((k + .03, line + .05), .94, .9, color=_tint(value), lw=0))
            ax.text(k + .5, line + .5, _show(value), ha="center", va="center", fontsize=8, color=INK)
    ax.set(xlim=(0, len(columns)), ylim=(len(names), 0))
    ax.set_xticks([k + .5 for k in range(len(columns))], columns)
    ax.set_yticks([k + .5 for k in range(len(names))], names)
    ax.xaxis.tick_top()
    ax.tick_params(length=0, labelsize=8.5, colors=INK)
    for side in ax.spines.values():
        side.set_visible(False)
    count = len(effects.complete(rows))
    ax.set_title(f"{'Mean change against M0' if view == VIEWS[0] else 'Mean change of each goal against M0'} in percent, {count} interval{'s' * (count > 1)}", fontsize=10, fontweight="bold", loc="left", color=INK, pad=22)
    _legend(fig, [Patch(color=_tint(v), label=t) for v, t in ((-FULL, f"{FULL:.0f} % lower or more"), (0., "No change"), (FULL, f"{FULL:.0f} % higher or more"))])
    return fig
