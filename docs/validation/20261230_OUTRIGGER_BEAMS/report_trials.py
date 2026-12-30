"""Excel workbook, Word report, figures and tables of the two beam trials. Reads the result folder of the other scripts.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/report_trials.py <outputs folder> <result folder> <report folder>

[REF README.md beside this file; docs/source/components/nonlinear_time_history/run_report.py.md]
"""
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import check_trials as members
import screen_sizes

ORDER = "Present", "T1", "T2", "Codex_A", "Codex_B"
NAMES = dict(Present="Present building", T1="Trial 1", T2="Trial 2", Codex_A="Codex assembly A", Codex_B="Codex assembly B")
BRACES = dict(Present="406.4 × 20", T1="406.4 × 20", T2="457 × 22.2", Codex_A="406.4 × 20", Codex_B="508 × 18")
KINDS = dict(beams="Beams", columns="Columns", joints="Joints", walls="Shear walls", coupling_beams="Coupling beams, bars chosen by the program", braces="Steel braces",
             columns_present_bars="Columns with the bars they have now", coupling_beams_present_bars="Coupling beams with the diagonals they have now")
SOURCES = (
    ("NBC 105:2025", "Annex A §4.1.1(a), (c), (d), p. 60", "Beam width, depth at most a quarter of the clear span, width beside the column", ""),
    ("NBC 105:2025", "Annex A §4.1.2 to §4.1.3, pp. 60–64; §4.3, pp. 67–70", "Bars and hoops of beams and columns", ""),
    ("NBC 105:2025", "Annex B §2.2, p. 86; §6.1, p. 93; §6.2, p. 94", "Overstrength 1.25, braces yield before beams and columns, factor 2.75 for steel frames", ""),
    ("NBC 105:2025", "Main code §5.5.3, p. 37", "Drift limits 2.5 % (ULS) and 0.6 % (SLS)", ""),
    ("NBC 105:2025", "Main code §5.4.1.2, p. 33; §3.2.1 to §3.2.2, p. 17", "Soft storey and the analysis methods allowed for it", ""),
    ("NBC 105:2025", "§1.3, p. 3; §7.5, p. 41", "Frame alone under 25 % of the base shear in a dual system", ""),
    ("ANSI/AISC 341-22", "§F2.3(b), p. 9.1-69", "Force on the beam: full expected tension in one brace, 0.3 of the expected compression strength in the other", ""),
    ("ANSI/AISC 341-22", "Table D1.1a, p. 9.1-17", "Largest diameter over wall thickness of a highly ductile round brace", ""),
    ("ANSI/AISC 341-22", "§F2.6c, pp. 9.1-74 to 76", "End connections that let the brace buckle", ""),
    ("ANSI/AISC 342-22", "Table C3.4, pp. 38–39", "Shortening and extension limits of braces", ""),
    ("IS 800:2007", "§7.1.2, buckling curve b", "Design strength of the brace in compression", ""),
    ("IS 456:2000", "§§39.6, 40, 41", "Bending with axial force, shear and torsion of concrete members", ""),
    ("OpenSees documentation", "elasticBeamColumn, -releasey and -releasez", "Code 3 releases both ends", "https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html"),
    ("Uriz and Mahin 2008, PEER 2008/08", "Chapter 4", "Fibre brace with an initial bow and pinned ends (project paper L053)", ""),
    ("Lehman, Roeder, Herman, Johnson and Kotulka 2008, J. Struct. Eng. 134, 890–901", "Whole paper", "Gusset plates that let the brace end rotate (project paper L326)", "https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)"),
)


def table(path):
    with path.open(encoding="utf-8") as f:
        out = list(csv.DictReader(f))
    for row in out:
        for k, v in row.items():
            try:
                row[k] = float(v)
            except ValueError:
                pass
    return out


def beam_rows(result):
    """One row for each of the 56 beams above the braces."""
    text = lambda bars: f"{bars[0]:.0f} × {bars[1]:.0f}"
    out = []
    for beam, clear in sorted(result["clear_spans_m"].items(), key=lambda x: int(x[0])):
        zones = [r for r in result["beams"] if r["beam"] == beam]
        middle, ends = next(r for r in zones if r["zone"] == "MIDDLE"), [r for r in zones if r["zone"] != "MIDDLE"]
        hoops, steel = max((r["hoops"] for r in zones), key=lambda h: h["use"]), lambda bars: bars[0] * bars[1] ** 2
        out.append(dict(trial=NAMES[result["name"]], beam=beam, storey=members.LEVELS[round(middle["z_m"], 3)], width_mm=middle["width_mm"], depth_mm=middle["depth_mm"],
                        clear_m=clear, depth_limit_mm=250 * clear, pull_kN=middle["brace_pull_kN"], top_ends=text(max((r["top"] for r in ends), key=steel)),
                        bottom_middle=text(max((r["bottom"] for r in zones), key=steel)),
                        hoops=f"{hoops['legs']} legs {hoops['hoop_mm']:.0f} at {hoops['spacing_mm']:.0f}", shear_use=max(r["hoops"]["use"] for r in zones),
                        bending_use=max(r["bending_use"] for r in zones), pull_use=max(r.get("brace_pull_use") or 0. for r in zones), use=max(r["use"] for r in zones)))
    return out


def result_rows(found, response, summary):
    """The buildings side by side."""
    out, base = [], next(r for r in response if r["trial"] == "Present" and r["state"] == "ULS")
    for name in [n for n in ORDER if n in found]:
        beams = beam_rows(found[name])
        uls = next(r for r in response if r["trial"] == name and r["state"] == "ULS")
        sls = next((r for r in response if r["trial"] == name and r["state"] == "SLS"), None)
        top = lambda kind, share=members.SHARE: next(r["largest_use"] for r in summary if (r["trial"], r["kind"], r["share_after_buckling"]) == (name, kind, share))
        over = sum(r["over"] for r in summary if r["trial"] == name and r["share_after_buckling"] == members.SHARE and r["kind"] != "coupling_beams")
        drift = lambda r: max(r[f"{m}_drift_{a}"] for m in ("ESM", "MRSM") for a in "XY") if r else None
        out.append(dict(building=NAMES[name], brace=BRACES[name], beams=", ".join(sorted({f"{b['width_mm']:,.0f} × {b['depth_mm']:,.0f}" for b in beams})), weight_kN=uls["load_kN"],
                        weight_change_kN=uls["load_kN"] - base["load_kN"], T1_s=uls["T1_s"], shear_X_kN=uls["ESM_shear_X_kN"], shear_Y_kN=uls["ESM_shear_Y_kN"], drift_uls=drift(uls),
                        limit_uls=uls["drift_limit_X"], drift_sls=drift(sls), limit_sls=sls["drift_limit_X"] if sls else None, adjacent=uls["stiffness_adjacent_X"], three=uls["stiffness_three_X"], brace_beams=max(b["use"] for b in beams), beams_use=top("beams"),
                        columns=top("columns_present_bars"), walls=top("walls"), coupling=top("coupling_beams_present_bars"), braces=top("braces"), over=over,
                        no_credit=max(r["largest_use"] for r in summary if (r["trial"], r["kind"], r["share_after_buckling"]) == (name, "beams", 0.))))
    return out


def figures(target, screen, pulls, tubes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from components.nonlinear_time_history.result_book import COLOURS, GRID, INK, MUTED

    plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                         "axes.spines.right": False})
    out = []
    fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=200)
    for colour, tube in zip(COLOURS, ("406.4 x 20", "457 x 20", "457 x 22.2", "508 x 22")):
        line = sorted((r["width_mm"], max(r["shear_and_torsion_use"], r["brace_pull_use"])) for r in screen if r["tube"] == tube and r["depth_mm"] == 1150)
        ax.plot(*zip(*line), color=colour, lw=2, marker="o", ms=5, label=f"Brace {tube.replace('x', '×')} mm")
    ax.axhline(1, color=INK, lw=1)
    ax.text(652, 1.008, "Limit", color=INK, fontsize=8)
    ax.set(xlabel="Beam width in mm, all beams 1,150 mm deep", ylabel="Largest use of the 56 beams", xlim=(640, 1270))
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.grid(axis="y", color=GRID, lw=.6), ax.set_axisbelow(True), ax.legend(frameon=False, fontsize=8)
    out.append(("01_Beam_Width", "Beam width needed above the braces, with the forces of the present building", fig))
    fig, ax = plt.subplots(figsize=(6.8, 2.9), dpi=200)
    layouts = sorted({r["layout"] for r in pulls})
    for k, layout in enumerate(layouts):
        mine = [r["largest_pull_kN"] for r in pulls if r["layout"] == layout]
        ax.scatter(mine, [k] * len(mine), s=42, color=COLOURS[0], edgecolor="white", lw=1, zorder=3)
    present = tubes[0]
    for value, text in ((present["apex_AISC_kN"], "Used for Trial 1\nAISC 341-22 §F2.3(b)"), (present["apex_no_credit_kN"], "Upper case\nno push left")):
        ax.axvline(value, color=INK, lw=1)
        ax.text(value - 60, len(layouts) - .5, f"{text}\n{value:,.0f} kN", ha="right", va="bottom", fontsize=8, color=INK)
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.set(yticks=range(len(layouts)), yticklabels=layouts, xlim=(0, 8600), ylim=(len(layouts) - .4, -.6), xlabel="Largest downward pull of a brace pair on its beam in kN, one dot for each run")
    ax.grid(axis="x", color=GRID, lw=.6), ax.set_axisbelow(True)
    out.append(("02_Recorded_Pulls", f"Brace pull recorded in {len(pulls)} finished nonlinear runs beside the design values", fig))
    saved = []
    for name, title, fig in out:
        fig.tight_layout()
        fig.savefig(target / f"{name}.png")
        plt.close(fig)
        saved.append((name, title, target / f"{name}.png"))
    return saved


def sheets(rows, beams, summary, response, screen, tubes, pulls, hinges, buckling):
    from components.nonlinear_time_history.report_tables import Column as C, Table

    held = "Forces of the present building held fixed. The chosen sizes were then solved again with their own stiffness and weight."
    n, u, p = "#,##0", "0.000", "0.00%"
    plain = lambda r: dict(r, trial=NAMES.get(r["trial"], r["trial"]))
    return [
        Table("Result", "M5 with other beams above the steel braces", (C("building", "Building", "@"), C("brace", "Brace (mm)", "@"), C("beams", "Beams above the braces (mm)", "@"), C("weight_kN", "Load on the supports (kN)", n),
              C("weight_change_kN", "Change (kN)", n), C("T1_s", "First period (s)", u), C("shear_X_kN", "Base shear X (kN)", n), C("shear_Y_kN", "Base shear Y (kN)", n), C("drift_uls", "Drift ULS", p),
              C("limit_uls", "Limit ULS", p), C("drift_sls", "Drift SLS", p), C("limit_sls", "Limit SLS", p), C("adjacent", "Storey 12 stiffness in X over storey 13 (limit 0.70)", u), C("three", "Storey 11 stiffness in X over the mean of three above (limit 0.80)", u), C("brace_beams", "Use, 56 beams above braces", u), C("beams_use", "Use, all beams", u),
              C("columns", "Use, columns", u), C("walls", "Use, shear walls", u), C("coupling", "Use, coupling beams", u), C("braces", "Use, braces", u), C("over", "Members over", "0"),
              C("no_credit", "Upper case: beams if the buckled brace holds nothing", u)), rows, "Gravity, equivalent static method and response spectrum. Use is demand over strength. Columns and coupling beams keep their present bars."),
        Table("Beams above braces", "Sizes and bars of the 56 beams", (C("trial", "Building", "@"), C("beam", "Beam", "@"), C("storey", "Storey", "0"), C("width_mm", "Width (mm)", n), C("depth_mm", "Depth (mm)", n),
              C("clear_m", "Clear span (m)", "0.00"), C("depth_limit_mm", "Depth limit (mm)", n, "250*{clear_m}"), C("pull_kN", "Brace pull (kN)", n), C("top_ends", "Top bars at the ends", "@"),
              C("bottom_middle", "Bottom bars", "@"), C("hoops", "Hoops", "@"), C("shear_use", "Use, shear and torsion", u), C("bending_use", "Use, bending", u), C("pull_use", "Use, brace pull", u), C("use", "Largest use", u)), beams,
              "Bars Fe550, hoops Fe500 limited to 415 MPa, concrete M45. Bars are the smallest that pass. They are not the final common bars of M0 to M6."),
        Table("All members", "Largest use of every kind of member", (C("trial", "Building", "@"), C("share_after_buckling", "Share of strength left in the buckled brace", "0.0"), C("member", "Members", "@"), C("checked", "Checked", "0"),
              C("largest_use", "Largest use", u), C("over", "Over", "0"), C("reasons", "Reason", "@")), [dict(plain(r), member=KINDS[r["kind"]], largest_use=None if r["largest_use"] in (float("inf"), 0.) else r["largest_use"]) for r in summary],
              "0.3 is ANSI/AISC 341-22 §F2.3(b). 0.0 is the upper case and also keeps the factor 2.75 of NBC 105 Annex B §6.2 for steel frames. Joints are pass or fail checks."),
        Table("Response", "Periods, base shears and drifts", tuple(C(k, k.replace("_", " "), "@" if k in ("trial", "state") else "0" if "storey" in k else "0.00000" if "drift" in k or "theta" in k else "#,##0.000") for k in response[0]), [plain(r) for r in response]),
        Table("Size screen", "Which beam size works", (C("tube", "Brace (mm)", "@"), C("width_mm", "Width (mm)", n), C("depth_mm", "Depth (mm)", n), C("apex_kN", "Brace pull (kN)", n), C("beams", "Beams", "0"), C("beams_over", "Beams over", "0"),
              C("shear_and_torsion_use", "Use, shear and torsion", u), C("brace_pull_use", "Use, brace pull", u)), screen, held),
        Table("Brace sizes", "Round tubes of the project steel, 345 MPa, 4.84 m between the joints", (C("tube", "Tube (mm)", "@"), C("D_over_t", "D/t", "0.0"), C("width_limit", "Limit", "0.0"), C("ratio", "D/t over limit", u, "{D_over_t}/{width_limit}"),
              C("mass_kg_m", "Mass (kg/m)", "0.0"), C("slenderness", "KL/r", "0.0"), C("design_tension_kN", "Design tension (kN)", n), C("design_compression_kN", "Design compression (kN)", n), C("expected_tension_kN", "Expected tension (kN)", n),
              C("apex_AISC_kN", "Pull on the beam, AISC (kN)", n), C("apex_no_credit_kN", "Pull on the beam, upper case (kN)", n)), tubes, "Limit 24.6 for A1085 steel, ANSI/AISC 341-22 Table D1.1a. 508 × 18 mm is above it."),
        Table("Recorded pulls", "Largest pull on a beam in the finished nonlinear runs", (C("layout", "Layout", "@"), C("record", "Earthquake", "@"), C("direction", "Direction", "@"), C("building", "Building", "@"), C("largest_pull_kN", "Largest pull (kN)", n),
              C("design_kN", "Design value (kN)", n), C("share", "Pull over design value", u, "{largest_pull_kN}/{design_kN}"), C("storey", "Storey", "0"), C("time_s", "Time (s)", "0.00"), C("brace_a", "Brace", "0"), C("force_a_kN", "Force (kN)", n), C("brace_b", "Brace ", "0"),
              C("force_b_kN", "Force  (kN)", n), C("largest_compression_kN", "Largest compression (kN)", n), C("brace_shortening_use", "Shortening over limit", u), C("brace_extension_use", "Extension over limit", u)),
              [dict(r, design_kN=tubes[0]["apex_AISC_kN"], share=r["largest_pull_kN"] / tubes[0]["apex_AISC_kN"]) for r in pulls], "Peak-time intervals, saved every 0.02 s. All of these runs have 406.4 × 20 mm braces and the former beams."),
        Table("Brace ends", "Are the brace ends hinges in OpenSeesPy?", (C("model", "Model", "@"), C("brace_force_kN", "Brace force (kN)", "0.00"), C("end_moment_kNm", "End moment (kN·m)", "0.000"), C("sideways_mm", "Sideways movement (mm)", "0.0000")), hinges,
              f"One brace, 2,000 kN push. Alone, the fibre brace carries {buckling['peak_kN']:,.0f} kN before it buckles. The code value is {buckling['code_buckling_kN']:,.0f} kN."),
        Table("Sources", "Codes, documentation and papers", (C("source", "Source", "@"), C("place", "Clause, table and page", "@"), C("used", "Used for", "@"), C("link", "Link", "@")), [dict(zip(("source", "place", "used", "link"), s)) for s in SOURCES]),
    ]


def word(path, rows, beams, tubes, pulls, hinges, buckling, screen, pictures):
    from components.nonlinear_time_history.run_report import _Word

    w, by = _Word(dict(tables={}), pictures), {r["building"]: r for r in rows}
    one, two, now = (by[NAMES[k]] for k in ("T1", "T2", "Present"))
    number = lambda v, f=",.0f": "" if v is None else format(v, f)
    members_over = lambda r: f"{r['over']:.0f} members are over their strength" if r["over"] else "Selected elastic checks are within limits. See separate cage, section and amplification checks."
    w.text("Beams at the outrigger and cap truss floors", "Title")
    w.text("Layout M5, 30 December 2026. Linear checks only: gravity, equivalent static method and response spectrum. The nonlinear run of the new sizes is still to come.")
    w.heading("Result")
    w.bullets([f"Trial 1 keeps the 406.4 × 20 mm braces. All 56 beams above the braces become {one['beams']} mm. {members_over(one)}, and the building is {-one['weight_change_kN']:,.0f} kN lighter.",
               f"Trial 2 uses 457 × 22.2 mm braces. The same beams then need {two['beams']} mm. {members_over(two)}, and the building is {-two['weight_change_kN']:,.0f} kN lighter than now.",
               "Trial 1 is the better choice. A larger brace pulls harder on the beam and makes storey 12 soft beside storey 13. It brings no benefit in these checks.",
               f"The braces are true hinges in both OpenSeesPy models, as in ETABS."])
    w.table("The buildings side by side", ("", *(r["building"] for r in rows)), [(label, *(show(r) for r in rows)) for label, show in (
        ("Brace (mm)", lambda r: r["brace"]), ("Beams above the braces (mm)", lambda r: r["beams"]), ("Change of load (kN)", lambda r: number(r["weight_change_kN"])), ("First period (s)", lambda r: number(r["T1_s"], ".3f")),
        ("Base shear X / Y (kN)", lambda r: f"{r['shear_X_kN']:,.0f} / {r['shear_Y_kN']:,.0f}"), ("Drift ULS, limit 2.5 %", lambda r: number(r["drift_uls"], ".2%")), ("Drift SLS, limit 0.6 %", lambda r: number(r["drift_sls"], ".2%") or "not compared"),
        ("Storey 12 stiffness in X over storey 13, limit 0.70", lambda r: number(r["adjacent"], ".3f")),
        ("Storey 11 in X over the mean of three above, limit 0.80", lambda r: number(r["three"], ".3f")), ("Use, beams above braces", lambda r: number(r["brace_beams"], ".3f")), ("Use, columns", lambda r: number(r["columns"], ".3f")), ("Use, shear walls", lambda r: number(r["walls"], ".3f")),
        ("Use, coupling beams", lambda r: number(r["coupling"], ".3f")), ("Use, braces", lambda r: number(r["braces"], ".3f")), ("Members over", lambda r: number(r["over"])))], widths=(1.6, *[1.2] * len(rows)))
    thin = next(r for r in tubes if r["tube"] == "508 x 18")
    w.text(f"Codex solved the same braces with wider beams (A) and 508 × 18 mm braces with the same wide beams (B). Both pass the member checks and are heavier than now. The 508 × 18 mm tube has a diameter of {thin['D_over_t']:.1f} times its wall. "
           f"ANSI/AISC 341-22 Table D1.1a, p. 9.1-17, allows {thin['width_limit']:.1f} for a brace that has to buckle and yield many times, so this tube is not suitable.")
    w.heading("How the beam size was chosen")
    spans = [b["clear_m"] for b in beams if b["trial"] == NAMES["T1"]]
    shortest = min(spans)
    w.text("The ordinary beams stay 650 × 1,050 mm. The depth above the braces goes up first, then the width. NBC 105:2025 Annex A §4.1.1(c), p. 60, allows a depth of a quarter of the clear span. "
           f"The clear span of {sum(v < shortest + .01 for v in spans)} of these beams is {shortest:.2f} m, so {250 * shortest:,.0f} mm is the most and 1,200 mm would break the rule. The trials use 1,150 mm.")
    w.figure("01_Beam_Width", note="Once a width passes, the program chooses fewer bars, so the use stays just below 1.")
    narrow = next(r for r in screen if (r["tube"], r["width_mm"], r["depth_mm"]) == ("406.4 x 20", 900., 1175.))
    w.text(f"Shear together with torsion decides the width. A beam of 900 × 1,175 mm also passes, with a use of {max(narrow['shear_and_torsion_use'], narrow['brace_pull_use']):.3f}, but it sits exactly at the depth limit.")
    w.heading("How hard the braces pull")
    w.text(f"When one brace buckles, the other still pulls the beam down. ANSI/AISC 341-22 §F2.3(b), p. 9.1-69, takes the full expected tension of one brace and 0.3 of the expected compression strength of the other. That gives {tubes[0]['apex_AISC_kN']:,.0f} kN. "
           f"The largest pull in {len(pulls)} finished nonlinear runs is {pulls[0]['largest_pull_kN']:,.0f} kN ({pulls[0]['layout']}, {pulls[0]['record']} {pulls[0]['direction']}).")
    w.figure("02_Recorded_Pulls")
    w.text(f"If the buckled brace held nothing at all, the pull would be {tubes[0]['apex_no_credit_kN']:,.0f} kN. Then the Trial 1 beams reach {one['no_credit']:.2f}, and only beams as wide as the present ones pass. No recorded run comes near this case.")
    most = max(pulls, key=lambda r: r["brace_shortening_use"])
    w.text(f"In the same runs the 406.4 × 20 mm braces reach at most {most['brace_shortening_use']:.2f} of the shortening limit of ANSI/AISC 342-22 Table C3.4, p. 38. They reach their yield and buckling forces, as intended for a brace. In a nonlinear run the change of length decides, not a force above the design strength.")
    w.heading("Storey stiffness")
    w.text(f"NBC 105:2025 §5.4.1.2, p. 33, calls a storey soft below 0.70 of the storey above, or below 0.80 of the mean of the three above. In X, storey 12 has {one['adjacent']:.3f} in Trial 1 and {two['adjacent']:.3f} in Trial 2. "
           f"Storey 11 has {one['three']:.3f} and {two['three']:.3f} in the second test, so the building counts as irregular in both, as it does now ({now['adjacent']:.3f} and {now['three']:.3f}). "
           "Then the static method alone is not enough (§3.2.1, p. 17). The response spectrum method is allowed for all structures (§3.2.2, p. 17), and it was run. Stiffer braces or wider beams at storey 13 make this worse.")
    w.heading("Brace ends")
    w.text("ETABS has moment releases at both ends of every brace. The linear OpenSeesPy model uses the release options of elasticBeamColumn, and the nonlinear model uses a fibre brace between pins. One brace was tested in all forms:")
    w.table("One brace under a sideways push of 2,000 kN", ("Model", "Brace force (kN)", "End moment (kN·m)"), [(r["model"], f"{r['brace_force_kN']:.2f}", f"{abs(r['end_moment_kNm']):.2f}") for r in hinges], widths=(3, 1, 1))
    w.text(f"The hinge is the careful choice for buckling, because the whole 4.84 m counts as buckling length. The fibre brace buckles at {buckling['peak_kN']:,.0f} kN and the code value is {buckling['code_buckling_kN']:,.0f} kN. "
           "The real end plates must let the brace rotate, ANSI/AISC 341-22 §F2.6c, pp. 9.1-74 to 76.")
    w.heading("Still open")
    w.bullets(["The new sizes need nonlinear runs. New runs are paused by the user.", "Only M5 was solved. The same beams have to be checked in M1, M3, M4 and M6 and at the damper floors.",
               "The full factor 2.75 of NBC 105:2025 Annex B §6.2, p. 94, is written for steel frames. With it, ten columns at storey 12 are over in every building of this study, the present one included. The supervisor has to decide if it applies to this dual system.",
               "The program finds no standard diagonal cage for four coupling beams at storey 3, also in the present building. Their present cages pass.", "A 22.2 mm wall for the 457 mm tube has to be confirmed by a supplier."])
    w.heading("Sources")
    w.table("Codes, documentation and papers", ("Source", "Place", "Used for"), [s[:3] for s in SOURCES], widths=(2.2, 2, 3), words=(0, 1, 2))
    w.doc.save(str(path))


def main(outputs, source, target):
    from components.nonlinear_time_history.record_demands import _workbook

    target.mkdir(parents=True, exist_ok=True)
    found = {n: json.loads((source / f"{n}_AISC.json").read_text("utf8")) for n in ORDER if (source / f"{n}_AISC.json").is_file()}
    summary, response, screen, tubes, pulls, hinges = (table(source / f"{n}.csv") for n in ("Summary", "Response", "Size_Screen", "Tubes", "Recorded_Pulls", "Hinge_Check"))
    buckling, = table(source / "Brace_Buckling.csv")
    rows, beams = result_rows(found, response, summary), [b for n in found for b in beam_rows(found[n])]
    pictures = figures(target, screen, pulls, tubes)
    _workbook(target / "Outrigger_Beams.xlsx", sheets(rows, beams, summary, response, screen, tubes, pulls, hinges, buckling))
    word(target / "Outrigger_Beams.docx", rows, beams, tubes, pulls, hinges, buckling, screen, pictures)
    for name, data in dict(Result=rows, Beams=beams, Members=summary, Response=response, Size_Screen=screen, Brace_Sizes=tubes, Recorded_Pulls=pulls, Brace_Ends=hinges).items():
        members.write(target / f"{name}.csv", data)
    return rows


if __name__ == "__main__":
    for line in main(*(Path(v) for v in sys.argv[1:4])):
        print({k: round(v, 4) if isinstance(v, float) else v for k, v in line.items()})
