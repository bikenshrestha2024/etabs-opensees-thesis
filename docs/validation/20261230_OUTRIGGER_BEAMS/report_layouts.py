"""Excel workbook, Word report, figures and tables of the Trial 1 building in all layouts M0 to M6.

Every member is checked with the bars it really has, and these bars are the same in all seven layouts. Linear checks only: gravity, ESM and MRSM.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/report_layouts.py <outputs folder> <result folder> <report folder>

[REF README.md beside this file; docs/source/components/nonlinear_time_history/run_report.py.md]
"""
import collections
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import build_trials
import check_trials as members
import nonlinear_setup as setup
from report_trials import SOURCES, table

LAYOUTS = tuple(f"M{i}" for i in range(7))
PLACES = dict(M0="No outrigger", M1="Outrigger at storey 13, braces", M2="Outrigger at storey 13, dampers", M3="Outrigger and belt at storey 13, braces",
              M4="Outrigger and belt at storey 13, outrigger with dampers", M5="As M3, with a cap truss at storey 25", M6="As M4, with a cap truss at storey 25")
KINDS = (("beams", "Beams", "beams_present_bars", "beam"), ("columns", "Columns", "columns_present_bars", "column"), ("joints", "Beam-column joints", "joints", "node"),
         ("walls", "Shear walls", "walls_present_bars", "pier"), ("coupling", "Coupling beams", "coupling_beams_present_bars", "beam"), ("braces", "Steel braces", "braces", "brace"))
USED = {0, 1, 3, 4, 5, 6, 10, 11}                               # rows of the source list that this report uses


def uses(result, kind):
    """[(use, reason, row)] of one kind of member."""
    out = []
    for row in result.get(kind) or []:
        joint = members.joint_result(row) if kind == "joints" else row
        out.append((float(joint["use"]), joint["reason"], row))
    return out


def member_rows(found):
    """The largest use of every kind of member in every layout, with the member and the load case."""
    out = []
    for layout, result in found.items():
        for _, label, kind, name in KINDS:
            values = uses(result, kind)
            if values:
                use, _, row = max(values, key=lambda v: v[0])
                out.append(dict(layout=layout, member=label, checked=len(values), largest_use=use, over=sum(bool(v[1]) or v[0] > 1 for v in values), where=str(row[name]),
                                zone=row.get("zone", ""), z_m=row.get("z_m"), case=row.get("case", "")))
    return out


def layout_rows(found, response, built, trial="T1"):
    """One row for each layout: response and the largest use of each kind."""
    rows, out = member_rows(found), []
    for layout in found:
        uls, sls = (next((r for r in response if (r["trial"], r["state"]) == (f"{trial}_{layout}", s)), None) for s in ("ULS", "SLS"))
        if not uls or not sls:
            raise ValueError(f"{layout}: ULS and SLS are both needed.")
        drift = lambda r: max(r[f"{m}_drift_{a}"] for m in ("ESM", "MRSM") for a in "XY")
        mine = {r["member"]: r for r in rows if r["layout"] == layout}
        over = sum(r["over"] for r in mine.values()) + (drift(uls) > uls["drift_limit_X"]) + (drift(sls) > sls["drift_limit_X"])
        out.append(dict(layout=layout, system=PLACES[layout], steel_legs=built[layout]["steel_legs"], dampers=built[layout]["dampers"], load_kN=uls["load_kN"], T1_s=uls["T1_s"],
                        **{f"{k}_{a}": uls[f"{long}_{a}{unit}"] for a in "XY" for k, long, unit in (("rayleigh", "rayleigh", "_s"), ("esm", "ESM_shear", "_kN"), ("mrsm", "MRSM_shear", "_kN"))},
                        drift_uls=drift(uls), limit_uls=uls["drift_limit_X"], drift_sls=drift(sls), limit_sls=sls["drift_limit_X"],
                        adjacent=min(uls["stiffness_adjacent_X"], uls["stiffness_adjacent_Y"]), three=min(uls["stiffness_three_X"], uls["stiffness_three_Y"]),
                        **{k: mine[label]["largest_use"] if label in mine else None for k, label, *_ in KINDS}, over=over, verdict="Pass" if not over else "NOT PASSED"))
    return out


def by_member(found, kind, name, *more):
    """One row for each member with its use in each layout, the largest first."""
    out = {}
    for layout, result in found.items():
        for row in result[kind]:
            key = tuple(row[k] for k in (name, *more))
            out.setdefault(key, dict(zip((name, *more), key)))[layout] = float(row["use"])
    for row in out.values():
        row["largest"] = max(v for k, v in row.items() if k in LAYOUTS)
    return sorted(out.values(), key=lambda r: -r["largest"])


def storeys(case, state="ULS"):
    """Largest drift of every storey in the response spectrum method: {direction: [(height, drift)]}."""
    data = json.loads(max(case.glob(f"05_MRSM/RUNS/{state}/*/02_RESULTS/MRSM_Results_V132.json")).read_bytes())
    return {a: [(rows[0]["height_m"], max(r["design_drift_ratio"] for r in rows)) for rows in zip(*(v["stories"] for k, v in data.items() if k.startswith(a)))] for a in "XY"}


def figures(target, rows, drifts):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from components.nonlinear_time_history.result_book import COLOURS, GRID, INK, MUTED

    plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
    saved = []

    def save(name, title, fig):
        fig.tight_layout()
        fig.savefig(target / f"{name}.png")
        plt.close(fig)
        saved.append((name, title, target / f"{name}.png"))

    fig, ax = plt.subplots(figsize=(6.8, 3.1), dpi=200)
    blue = LinearSegmentedColormap.from_list("use", ("#f3f7fd", "#8fb9ef", "#1b5fae"))
    for y, (key, label, *_) in enumerate(KINDS):
        for x, row in enumerate(rows):
            value = row[key]
            over = value is not None and value > 1
            ax.add_patch(plt.Rectangle((x - .48, y - .46), .96, .92, color="#c62828" if over else "#f2f2f2" if value is None else blue(value)))
            ax.text(x, y, "none" if value is None else f"{value:.3f}", ha="center", va="center", fontsize=8.5, color=MUTED if value is None else "white" if value > .72 else INK)
    ax.set(xlim=(-.5, len(rows) - .5), ylim=(len(KINDS) - .5, -.5), xticks=range(len(rows)), yticks=range(len(KINDS)))
    ax.set_xticklabels([r["layout"] for r in rows]), ax.set_yticklabels([k[1] for k in KINDS])
    ax.tick_params(length=0, labeltop=True, labelbottom=False)
    for side in ax.spines.values():
        side.set_visible(False)
    save("01_Largest_Use", "Demand over strength of the hardest worked member. The limit is 1.000", fig)

    fig, axes = plt.subplots(1, 2, figsize=(6.8, 4.2), dpi=200, sharex=True, sharey=True)
    for ax, way in zip(axes, "XY"):
        for i, (layout, data) in enumerate(drifts.items()):
            height, drift = zip(*data[way])
            ax.plot([100 * d for d in drift], height, lw=1.8, color=MUTED if layout == "M0" else COLOURS[i - 1], ls="--" if layout == "M0" else "-", label=layout)
        for level, text in ((51.8, "Storey 13"), (99.6, "Storey 25")):
            ax.axhline(level, color=GRID, lw=.8, zorder=0)
        ax.set(xlabel=f"Storey drift in {way}, %", ylim=(0, 102))
        ax.grid(axis="x", color=GRID, lw=.6), ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_xlim(0, None)                   # after both plots, because they share the axis
    axes[0].set_ylabel("Height, m")
    axes[1].legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, .5))
    save("02_Storey_Drift", "Storey drift under the ULS response spectrum. The limit is 2.5 %. M0 lies under M2", fig)
    return saved


def wall_rows(tables, present, found):
    """Bars of every wall pier, the bars before, and the use in each layout."""
    now, before = ({w["pier"]: w for w in json.loads((folder / "WallAndHeader.json").read_bytes())["walls"]} for folder in (tables, present))
    text = lambda b: f"{b[0]:.0f} at {b[1]:.0f}"
    out = []
    for row in by_member(found, "walls_present_bars", "pier", "z_m"):
        a, b = now[row["pier"]], before[row["pier"]]
        out.append(dict(row, plate_mm=next(iter(found.values()))["plates"][row["pier"]], web=text(a["web_bars"]), horizontal=text(a["horizontal_bars"]), ends=f"{a['end_bars'][0]} × {a['end_bars'][1]:.0f}" if a["end_bars"] else "as web",
                        web_before=text(b["web_bars"]), horizontal_before=text(b["horizontal_bars"]), changed="yes" if (a["web_bars"], a["horizontal_bars"]) != (b["web_bars"], b["horizontal_bars"]) else ""))
    return sorted(out, key=lambda r: (r["z_m"], r["pier"]))


def beam_bar_rows(now, before, levels):
    """Bars of every beam zone that changed, now and before. The bar tables hold single bars, so equal bars of one face are counted."""
    def read(folder):
        cages = {r["id"]: r for r in setup.rows(folder / "Sections.csv")}
        return {(r["member"], r["zone"]): cages[r["matched_id"]] for r in setup.rows(folder / "Map.csv") if r["kind"] == "BEAM"}

    def words(cage):
        faces, depth = collections.defaultdict(collections.Counter), float(cage["depth_mm"])
        for _, up, area in json.loads(cage["fibres_y_z_mm_area_mm2"]):
            faces["side" if abs(up) < .31 * depth else "top" if up > 0 else "bottom"][round(math.sqrt(4 * area / math.pi))] += 1
        return dict({f: " + ".join(f"{n} × {size}" for size, n in sorted(faces[f].items())) for f in ("top", "bottom", "side")},
                    hoops=f"{float(cage['link_mm']):.0f} at {float(cage['pitch_mm']):.0f}, {float(cage['legs_y']):.0f} legs")

    new, old, out = read(now), read(before), []
    for (beam, zone), cage in new.items():
        if cage["id"] != old[beam, zone]["id"]:
            size = " × ".join(f"{float(cage[k]):,.0f}" for k in ("width_mm", "depth_mm"))
            out.append(dict(beam=beam, zone=zone, z_m=levels[beam], size=size, **words(cage), **{f"{k}_before": v for k, v in words(old[beam, zone]).items()}))
    return sorted(out, key=lambda r: (r["z_m"], int(r["beam"])))


SIZES = (("Beams, all floors", "650 × 1,050 mm", "M45, Fe550. At the foot of the braces (storey 12) 20 beams are 800 to 1,100 mm wide, and two at storey 13 are 900 mm. All floors else have only this size."),
         ("Beams above the braces, storeys 13 and 25", "950 × 1,150 mm", "56 beams, also in the layouts without braces there"), ("Columns", "1,300 × 1,300 mm", "M45, Fe550"),
         ("Shear walls", "600 mm", "M45, Fe550"), ("Steel plate in the walls", "55 mm in storeys 1 to 5, 36 mm from storey 6 up", "One plate in the middle of every wall pier, 345 MPa"),
         ("Coupling beams", "600 × 1,500 mm", "M45, diagonal bars, modelled as beams"), ("Slab", "140 mm", "M45"), ("Steel braces", "406.4 × 20 mm round tube", "Inverted V, 345 MPa, hinged at both ends, no ribs"),
         ("Dampers", "Cd 5,200 kN·(s/m)^0.4, α 0.4, K 362,478 kN/m", "M2, M4 and M6. They carry force only in time history runs"))


def upper_case(found):
    """Members over in the harder view: a buckled brace holds nothing, and Annex B §6.2 with its factor 2.75 for steel frames counts for the columns."""
    out = []
    for layout, result in found.items():
        over = {kind: [r for r in result[kind] if r["reason"] or r["use"] > 1] for kind in ("beams", "columns")}
        out.append(dict(layout=layout, beams_over=len({r["beam"] for r in over["beams"]}), beams_use=max(r["use"] for r in result["beams"]), columns_over=len({(r["column"], r["storey"]) for r in over["columns"]}),
                        columns_use=max(r["use"] for r in result["columns"]), column_storeys=", ".join(map(str, sorted({r["storey"] for r in over["columns"]})))))
    return out


def upper_words(upper):
    hit = [r for r in upper if r["columns_over"]]
    where = ", ".join(sorted({r["column_storeys"] for r in hit}))
    return "NBC 105:2025 Annex B §6.2, p. 94, has a factor 2.75 for steel frames. With it, some columns at storey " + where + " are over: " + ", ".join(f"{r['layout']} {r['columns_over']} (up to {r['columns_use']:.2f})" for r in hit) + ". This is a question for the supervisor."


def sheets(rows, all_members, walls, found, response, bars, upper):
    from components.nonlinear_time_history.report_tables import Column as C, Table

    n, u, p = "#,##0", "0.000", "0.00%"
    layouts = tuple(C(m, m, u) for m in found)
    note = "Use is demand over strength with the bars that are really in the model, the same in all layouts. 1.000 is the limit."
    listed = lambda kind, name, *more: by_member(found, kind, name, *more)
    return [
        Table("Result", "Trial 1 building in all layouts", (C("layout", "Layout", "@"), C("system", "Outrigger system", "@"), C("steel_legs", "Braces", "0"), C("dampers", "Dampers", "0"), C("load_kN", "Load 1.0D + 1.0L (kN)", n),
              C("T1_s", "First period (s)", u), C("rayleigh_X", "Rayleigh period X (s)", u), C("rayleigh_Y", "Rayleigh period Y (s)", u), C("esm_X", "ESM base shear X (kN)", n), C("esm_Y", "ESM base shear Y (kN)", n),
              C("mrsm_X", "MRSM base shear X (kN)", n), C("mrsm_Y", "MRSM base shear Y (kN)", n), C("drift_uls", "Drift ULS", p), C("limit_uls", "Limit ULS", p), C("drift_sls", "Drift SLS", p), C("limit_sls", "Limit SLS", p),
              C("adjacent", "Lowest storey stiffness over the storey above (0.70)", u), C("three", "Lowest storey stiffness over the mean of three above (0.80)", u), *(C(k, f"Use, {label[0].lower()}{label[1:]}", u) for k, label, *_ in KINDS),
              C("over", "Over", "0"), C("verdict", "Result", "@")), rows, note + " The two stiffness ratios class the building as regular or not. They are no strength check."),
        Table("Members", "Hardest worked member of every kind", (C("layout", "Layout", "@"), C("member", "Member", "@"), C("checked", "Checked", "0"), C("largest_use", "Largest use", u), C("over", "Over", "0"), C("where", "Where", "@"),
              C("zone", "Zone", "@"), C("z_m", "Height (m)", "0.0"), C("case", "Load case", "@")), all_members, note),
        Table("Sizes", "Sizes and materials, the same in all layouts", (C("part", "Part", "@"), C("size", "Size", "@"), C("note", "Note", "@")), [dict(zip(("part", "size", "note"), s)) for s in SIZES], ""),
        Table("Walls", "Bars and use of the 225 wall piers", (C("pier", "Pier", "@"), C("z_m", "Bottom (m)", "0.0"), C("plate_mm", "Plate (mm)", "0"), C("web", "Web bars, each face (mm)", "@"), C("horizontal", "Horizontal bars, each face (mm)", "@"),
              C("ends", "End bars", "@"), C("web_before", "Web bars before", "@"), C("horizontal_before", "Horizontal bars before", "@"), C("changed", "Changed", "@"), *layouts, C("largest", "Largest", u)), walls, note),
        Table("Beam bars", "Beam zones with other bars than in the first M5 run", (C("beam", "Beam", "@"), C("zone", "Zone", "@"), C("z_m", "Height (m)", "0.0"), C("size", "Size (mm)", "@"), *(C(f"{k}{end}", f"{word}{after}", "@")
              for end, after in (("", ""), ("_before", " before")) for k, word in (("top", "Top bars (mm)"), ("bottom", "Bottom bars (mm)"), ("side", "Side bars (mm)"), ("hoops", "Hoops (mm)")))), bars,
              "All bars Fe550. The same bars in all layouts. Splices and laps need drawings.") if bars else None,
        Table("Beams", "Use of every beam zone", (C("beam", "Beam", "@"), C("zone", "Zone", "@"), C("z_m", "Height (m)", "0.0"), *layouts, C("largest", "Largest", u)), listed("beams_present_bars", "beam", "zone", "z_m"), note),
        Table("Columns", "Use of every column", (C("column", "Column", "@"), C("storey", "Storey", "0"), *layouts, C("largest", "Largest", u)), listed("columns_present_bars", "column", "storey"), note),
        Table("Coupling beams", "Use of the diagonal bars", (C("beam", "Coupling beam", "@"), C("z_m", "Height (m)", "0.0"), *layouts, C("largest", "Largest", u)), listed("coupling_beams_present_bars", "beam", "z_m"), note),
        Table("Braces", "Use of every steel brace", (C("brace", "Brace", "@"), C("z_m", "Height (m)", "0.0"), *layouts, C("largest", "Largest", u)), listed("braces", "brace", "z_m"), "Axial force with buckling, IS 800:2007 §7.1.2, curve b. M0 and M2 have no steel brace."),
        Table("Upper case", "Members over if a buckled brace held nothing", (C("layout", "Layout", "@"), C("beams_over", "Beams over", "0"), C("beams_use", "Largest use, beams", u), C("columns_over", "Columns over with factor 2.75", "0"),
              C("columns_use", "Largest use, columns", u), C("column_storeys", "Storeys", "@")), upper, "This is not the rule used for the result. ANSI/AISC 341-22 §F2.3(b), p. 9.1-69, lets the buckled brace hold 0.3 of its expected strength. The factor 2.75 of NBC 105:2025 Annex B §6.2, p. 94, is for steel frames. Bars may be chosen freely here."),
        Table("Response", "Periods, base shears, drifts and stiffness", tuple(C(k, k.replace("_", " "), "@" if k in ("trial", "state") else "0" if "storey" in k else "0.00000" if "drift" in k or "theta" in k else u if k.endswith("_s") or "stiff" in k or "pct" in k else n)
              for k in response[0]), response, ""),
        Table("Sources", "Codes, documentation and papers", (C("source", "Source", "@"), C("place", "Clause, table and page", "@"), C("used", "Used for", "@"), C("link", "Link", "@")),
              [dict(zip(("source", "place", "used", "link"), s)) for i, s in enumerate(SOURCES) if i in USED], ""),
    ]


def word(path, rows, all_members, walls, pictures, bars, upper):
    from components.nonlinear_time_history.run_report import _Word

    w, over = _Word(dict(tables={}), pictures), [r for r in rows if r["over"]]
    changed = [r for r in walls if r["changed"]]
    top = {k: max((r[k], r["layout"]) for r in rows if r[k] is not None) for k, *_ in KINDS}
    w.text("One building for M0 to M6: gravity, ESM and MRSM", "Title")
    w.text("Trial 1 building, 30 December 2026. Linear checks. The nonlinear time history runs of this building are a separate step.")
    w.heading("Result")
    w.bullets(["Every member passes gravity, the equivalent static method and the response spectrum method in all seven layouts." if not over else
               f"Not every member passes yet: {', '.join(f'{r['layout']} has {r['over']} over' for r in over)}.",
               "All layouts have the same sizes and the same bars, so they can be compared directly. Each layout has its own period and its own earthquake forces.",
               "The largest uses are " + ", ".join(f"{label.lower()} {top[k][0]:.3f} ({top[k][1]})" for k, label, *_ in KINDS) + ".",
               "Dampers carry no force in these two methods. They and the behaviour after yielding are checked only by the nonlinear runs."])
    w.table("The seven layouts", ("", *(r["layout"] for r in rows)), [(label, *(show(r) for r in rows)) for label, show in (
        ("Braces / dampers", lambda r: f"{r['steel_legs']:.0f} / {r['dampers']:.0f}"), ("First period (s)", lambda r: f"{r['T1_s']:.3f}"), ("Rayleigh period X / Y (s)", lambda r: f"{r['rayleigh_X']:.2f} / {r['rayleigh_Y']:.2f}"),
        ("Base shear X (kN)", lambda r: f"{r['esm_X']:,.0f}"), ("Base shear Y (kN)", lambda r: f"{r['esm_Y']:,.0f}"), ("Drift ULS, limit 2.5 %", lambda r: f"{r['drift_uls']:.2%}"), ("Drift SLS, limit 0.6 %", lambda r: f"{r['drift_sls']:.2%}"),
        *((f"Use, {label[0].lower()}{label[1:]}", lambda r, k=k: "none" if r[k] is None else f"{r[k]:.3f}") for k, label, *_ in KINDS), ("Over", lambda r: f"{r['over']:.0f}"))], widths=(1.7, *[.78] * len(rows)))
    w.figure("01_Largest_Use", note="Use is demand over strength.")
    w.figure("02_Storey_Drift")
    w.heading("Sizes")
    w.table("Sizes and materials", ("Part", "Size", "Note"), SIZES, widths=(1.7, 2.2, 3.1), words=(0, 1, 2))
    w.heading("Wall bars")
    w.text(f"The wall bars were first chosen for 36 mm plates everywhere. With 55 mm plates in storeys 1 to 5 the concrete beside the plate is thinner, and some piers were short of bars. {len(changed)} of {len(walls)} piers now have more web or "
           "horizontal bars. No pier has fewer and no size changed. The workbook lists the bars of every pier before and now.")
    if bars:
        names = {r["beam"] for r in bars}
        w.heading("Beam bars")
        w.text(f"{len(names)} beams have stronger bars than in the first set, which was made for M5. Without braces the wide beams take more bending of the frame, so M0 needs more steel there. The other layouts then have some reserve. "
               "The sizes are the same, and the workbook lists the bars of every changed zone.")
    w.heading("What the brace pull means for the beams")
    w.text("When one brace of a pair buckles, the other pulls the beam down. The beams above the braces are checked with the full expected tension of one brace and 0.3 of the expected compression strength of the other, ANSI/AISC 341-22 §F2.3(b), p. 9.1-69. "
           "If the buckled brace held nothing, some of them would be over: " + ", ".join(f"{r['layout']} {r['beams_over']} (up to {r['beams_use']:.2f})" for r in upper if r["beams_over"]) + ". The nonlinear runs show how much it really holds.")
    w.heading("Storey stiffness")
    w.text("NBC 105:2025 main code §5.4.1.2, p. 33, calls a storey soft below 0.70 of the storey above or below 0.80 of the mean of the three above. This classes the building and is no strength check. The lowest ratios are " +
           ", ".join(f"{r['layout']} {r['adjacent']:.3f} and {r['three']:.3f}" for r in rows) + ". For an irregular building the response spectrum method is allowed (§3.2.2, p. 17), and it was run.")
    w.heading("Still open")
    w.bullets(["The nonlinear runs of this building in all layouts. One run of M5, Gorkha XY, was started with the first set of bars, so it has to be repeated with this set.", upper_words(upper),
               "Brace ends, studs of the plates, bar splices and the anchorage at the base need drawings."])
    w.heading("Sources")
    w.table("Codes, documentation and papers", ("Source", "Place", "Used for"), [s[:3] for i, s in enumerate(SOURCES) if i in USED], widths=(2.2, 2, 3), words=(0, 1, 2))
    w.doc.save(str(path))


def main(outputs, source, target, layouts=LAYOUTS):
    from components.nonlinear_time_history.record_demands import _workbook

    root, response, found, built = outputs / "OutriggerBeams/T1", [], {}, {}
    for layout in layouts:
        result = json.loads((source / layout / f"T1_{layout}_AISC.json").read_text("utf8"))
        case = root / "Cases" / layout
        receipt = json.loads((root / ("Built.json" if layout == "M5" else f"Built_{layout}.json")).read_bytes())
        if result["model_sha256"] != receipt["model_sha256"] or receipt["steel_legs" if layout != "M5" else "beams"] != (build_trials.LEGS[layout] if layout != "M5" else 56):
            raise ValueError(f"{layout}: the result belongs to another model.")
        built[layout] = dict(steel_legs=build_trials.LEGS[layout], dampers=receipt.get("dampers", 0))
        found[layout] = dict(result, plates={r["pier"]: r["plate_mm"] for r in result["walls_present_bars"]})
        response += table(source / layout / "Response.csv")
    target.mkdir(parents=True, exist_ok=True)
    rows, all_members = layout_rows(found, response, built), member_rows(found)
    walls = wall_rows(source / "Tables", outputs / members.PRESENT, found)
    bars = beam_bar_rows(source / "Tables", source / "Tables_before", {b["beam"]: b["z_m"] for b in found[layouts[0]]["beams_present_bars"]})
    upper = upper_case({m: json.loads((source / m / f"T1_{m}_ZERO.json").read_text("utf8")) for m in layouts})
    pictures = figures(target, rows, {m: storeys(root / "Cases" / m) for m in layouts})
    _workbook(target / "Trial1_All_Layouts.xlsx", [s for s in sheets(rows, all_members, walls, found, response, bars, upper) if s])
    word(target / "Trial1_All_Layouts.docx", rows, all_members, walls, pictures, bars, upper)
    for name, data in dict(Result=rows, Members=all_members, Walls=walls, **({"Beam_Bars": bars} if bars else {}), Upper_Case=upper, Response=response, Beams=by_member(found, "beams_present_bars", "beam", "zone", "z_m"), Columns=by_member(found, "columns_present_bars", "column", "storey"),
                           Coupling_Beams=by_member(found, "coupling_beams_present_bars", "beam", "z_m")).items():
        members.write(target / f"{name}.csv", data)
    return rows


if __name__ == "__main__":
    for line in main(*(Path(v).resolve() for v in sys.argv[1:4])):
        print({k: round(v, 4) if isinstance(v, float) else v for k, v in line.items()})
