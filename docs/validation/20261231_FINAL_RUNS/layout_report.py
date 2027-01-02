"""Comparison of M0 to M6: what the outrigger, the belt, the cap and the dampers change, and which layout is proposed.

    python -B docs/validation/20261231_FINAL_RUNS/layout_report.py <outputs folder>      new runs, tables, pictures, page, Excel and Word

``size_report.py`` calls ``update`` after every finished run, so the comparison is always that of all finished runs. No solver runs here.
[REF docs/source/components/nonlinear_time_history/layout_effects.py.md]
"""
from __future__ import annotations

import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from components.nonlinear_time_history import layout_effects as effects
from components.sections import verified_source_values as papers
from components.ui import layout_comparison as compare
from components.ui import size_results as shown

NAME, PAGE = compare.REPORT, "Layout_Comparison.md"
TITLE = "M0 to M6: effect of outrigger, belt truss, cap truss and dampers"
PICTURES = (("05_Layouts_Against_M0.png", "Mean change of every measure against M0", compare.VIEWS[0]), ("06_Effect_Of_Each_System.png", "Change by each system, mean and range of the intervals", compare.VIEWS[1]),
            ("07_Balance_Of_Goals.png", "Mean change of each goal against M0", compare.VIEWS[2]))
METHOD = ("Two runs are compared only with the same earthquake, direction, seconds and bars. All seven layouts have the same sizes, so the layout is the one thing that differs.",
          "M1 to M6 are compared with M0 in the same complete intervals. Each system uses every matched pair that differs in this system only.",
          "An effect counts as clear when at least three of four intervals agree and the mean is at least 0.5 %. This rule is a choice of this project, it comes from no code.",
          "NBC 105:2025 main code §9.3.3, p. 47, asks for the largest value with fewer than seven records. The table of largest values follows it. The means serve to compare layouts.",
          "The column force is the change from the gravity force. The core moment is that of all walls of one direction about the same point.",
          "The steel weight holds the brace tubes only, without end plates and gussets.")
LIMITS = ("The runs cover the strong seconds of each earthquake, not the whole record. Lasting drift and the number of cycles are not compared.",
          "The choice is preliminary until all eight earthquakes are finished in all seven layouts.",
          "The outrigger stands at storey 13 in every layout. Other storeys need their own nonlinear runs before this position can be called the best.",
          "Costs are not compared. Steel weight and number of dampers stand for them.",
          "Equal weight for every goal is a choice. The table of the goals shows where the order changes.")
LITERATURE_HEADS = "Question", "What the source found", "Source and place", "This building", "Meaning, state of 2 January 2027"
DOCUMENTS = (
    ("Deformation and Energy-Based Comparison of Outrigger Locations in RC and BRB-Core Tall Buildings Under Repetitive Earthquakes", "İ. E. İnam, A. A. Dindar", "2025", "https://doi.org/10.3390/buildings15193563"),
    ("Outrigger and Belt-Truss System Design for High-Rise Buildings: A Comprehensive Review Part II", "W. Alhaddad, Y. Halabi, H. Xu, H. Lei", "2020", "https://doi.org/10.1155/2020/2589735"),
    ("Optimal parameters for tall buildings with a single viscously damped outrigger considering earthquake and wind loads", "F. N. Malik, C. Kolay", "2023", "https://doi.org/10.1002/tal.2003"),
    ("Energy dissipation and performance assessment of double damped outriggers in tall buildings under strong earthquakes", "M. Morales-Beltran, G. Turan, O. Dursun, R. Nijsse", "2018", "https://doi.org/10.1002/tal.1554"),
    ("Influence of seismic force reduction factors for wall and outrigger systems on the seismic performance of high-rise outrigger structures", "S. Dehghani, L. Tobber", "2026", "https://doi.org/10.1016/j.istruc.2025.110897"),
    ("Analysis of a high-rise steel structure with viscous damped outriggers", "Y. Zhou, H. Li", "2013", "https://doi.org/10.1002/tal.1098"),
    ("Seismic performance of reinforced concrete (RC) shear walls with and without damped outriggers and controlled rocking", "L. Tobber, T. Y. Yang, F. A. Najam", "2025", "https://doi.org/10.1016/j.engstruct.2025.119899"),
    ("Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03, PEER Report 2017/06", "PEER Tall Buildings Initiative", "2017", "https://peer.berkeley.edu/publications/2017-06"))


# --- numbers ---

def measured(outputs, response, known):
    """One row of Layouts.csv for each finished run. Only runs that are not in ``known`` are read."""
    plain = lambda v: round(v, 6) if isinstance(v, float) else v
    return [known.get(r["run"]) or dict(run=r["run"], **{k: plain(v) for k, v in effects.measures(shown.case_folder(outputs, r["run"])).items()}) for r in response]


def _mean(rows, layout, key):
    """Mean of one value over the complete intervals, or None."""
    full = set(effects.complete(rows))
    found = [r[key] for r in rows if r["layout"] == layout and (r["event"], r["direction"], str(r["part"])) in full and r.get(key) is not None]
    return sum(found) / len(found) if found else None


def passes(data):
    """What M0 alone already reaches, because an outrigger is an improvement only and no repair when M0 passes."""
    found = [c for c in data["Checks"] if c["layout"] == "M0" and shown.number(c["use"]) is not None]
    if not found:
        return ""
    top = max(found, key=lambda c: shown.number(c["use"]))
    use, runs = shown.number(top["use"]), len({c["run"] for c in found})
    before = max((v for r in data["Linear"] if r["layout"] == "M0" for k, t in r.items() if k.startswith("use_") and (v := shown.number(t)) is not None), default=None)
    if before is not None and before > 1:
        return f"M0 fails ESM or MRSM with {before:.2f}."
    return (f"M0 passes the governing checks in its {runs} finished runs. Its highest D/C ratio is {use:.2f} ({top['member'].lower()})" + (f", and {before:.2f} in gravity, ESM and MRSM" if before else "") + ". In this building the outriggers improve the response. They are not needed to pass."
            if use <= 1 else f"M0 fails a governing check in its {runs} finished runs with {use:.2f} ({top['member'].lower()}).")


def reasons(data, rows):
    """Why the changes are small, in numbers of this building."""
    if not effects.complete(rows):
        return []
    at, out = compare._changes(rows), []
    core = [_mean(rows, "M0", f"core_share_{a}_percent") for a in "XY"]
    out.append(f"The frame works like an outrigger already. In M0 the walls carry {core[0]:.0f} % of the overturning moment at the base in X and {core[1]:.0f} % in Y. Columns of 1,300 mm and beams of 1,050 mm carry the rest at every storey.")
    out.append(f"The steel outrigger relieves the core where it stands, {compare._percent(at['M1', 'core_below_X_kNm'])} in X and {compare._percent(at['M1', 'core_below_Y_kNm'])} in Y at storey {effects.BELOW}. At the base only {compare._percent(at['M1', 'core_base_X_kNm'])} and {compare._percent(at['M1', 'core_base_Y_kNm'])} are left.")
    out.append(f"A stiffer building draws more force. The overturning moment in Y rises by {compare._percent(at['M1', 'overturning_Y_kNm'])} in M1 and {compare._percent(at['M5', 'overturning_Y_kNm'])} in M5.")
    full = {r["run"] for r in rows if (r["event"], r["direction"], str(r["part"])) in set(effects.complete(rows))}
    strokes = [float(d["stroke_mm"]) for d in data.get("Dampers", ()) if d["run"] in full]
    if strokes:
        out.append(f"The dampers move little, {min(strokes):.0f} to {max(strokes):.0f} mm at most in each group. So they take only {_mean(rows, 'M2', 'damper_share_percent'):.1f} % of the input energy in M2 and {_mean(rows, 'M6', 'damper_share_percent'):.1f} % in M6.")
    return out


def literature(data, rows):
    """Question, finding, place, this building and meaning. Numbers of papers come from the verified values."""
    v, at = papers.value, compare._changes(rows)
    if not at:
        return []
    red = lambda k: -v(f"inam2025.t6.red_pct.24_SW.{k}.avg")
    percent = lambda key: f"{100 * v(key):.0f} %"
    share = lambda k, key: f"{_mean(rows, k, key):.1f} %"
    pair = lambda k, key, unit: f"{compare._percent(at[k, f'{key}_X_{unit}'])} in X, {compare._percent(at[k, f'{key}_Y_{unit}'])} in Y"
    return [
        ("How many levels?", f"24 storeys with an RC core: storey drift {red('0_66H'):+.0f} % with one outrigger at 0.66 H, {red('1H'):+.0f} % with one at the roof, {red('0_66H_1H'):+.0f} % with both, mean of five earthquake sequences", "İnam and Dindar 2025, Table 6, pp. 20–21",
         f"Drift: M1 {pair('M1', 'drift', 'percent')}. M5 {pair('M5', 'drift', 'percent')}", "Same pattern: one level hardly helps the drift at this height, two levels help more"),
        ("Where?", f"Two steel trusses on an RC core, height {v('alhaddad2020.t5.r5.H'):.0f} m: least top displacement with trusses at {v('alhaddad2020.t5.r5.x1_over_H'):.2f} H and {v('alhaddad2020.t5.r5.x2_over_H'):.2f} H", "Alhaddad et al. 2020, Table 5, p. 22, row 5 (review of earlier studies)",
         "Storey 13 and storey 25 of 25: 0.50 H and the roof", "M5 and M6 already stand where this study has its best pair"),
        ("Where does one damped outrigger belong?", f"{v('malik2023.eta_opt.min'):.1f} to {v('malik2023.eta_opt.max'):.1f} H, and {v('morales2018.single.lambda_min'):.1f} to {v('morales2018.single.lambda_max'):.1f} H", "Malik and Kolay 2023, Section 6, p. 21. Morales-Beltran et al. 2018, Section 3.1, p. 5",
         f"M2 at 0.50 H: top displacement {pair('M2', 'top', 'mm')}", "M2 stands lower than both studies advise. Storeys 16 to 20 are worth a trial"),
        ("How much energy do dampers take?", f"{percent('morales2018.energy.single.EDampers_EI_severe')} of the input with one damped level, {percent('morales2018.energy.double.EDampers_EI_severe')} with two", "Morales-Beltran et al. 2018, Table 7, p. 17 (60 storeys, linear dampers, whole records)",
         f"M2 {share('M2', 'damper_share_percent')}, M6 {share('M6', 'damper_share_percent')}", "The dampers are small for this building, and its stiff frame moves them little"),
        ("Do dampers spare the members?", f"Energy lost in the members {percent('morales2018.energy.conventional.EH_EI_severe')} of the input with steel outriggers, {percent('morales2018.energy.single.EH_EI_severe')} with one damped level, {percent('morales2018.energy.double.EH_EI_severe')} with two",
         "Morales-Beltran et al. 2018, Table 7, p. 17", f"Members take {share('M0', 'members_share_percent')} in M0, {share('M2', 'members_share_percent')} in M2 and {share('M6', 'members_share_percent')} in M6, with elastic energy included", "Same direction, smaller effect"),
        ("What does a stiffer outrigger cost?", "Stiffer outriggers reduce movement and can raise the moment of the wall", "Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19",
         f"M5: overturning moment {pair('M5', 'overturning', 'kNm')}", "Seen here in Y"),
        ("What do the columns get?", "An outrigger can push much more axial force into a column than the usual design assumes. Check columns and walls at the largest demand", "PEER 2017/06, §D.11, pp. D-8 to D-9",
         f"Column force M1 {compare._percent(at['M1', 'column_force_kN'])}, M5 {compare._percent(at['M5', 'column_force_kN'])}, M6 {compare._percent(at['M6', 'column_force_kN'])}", "The columns pay for the relief of the core. Their checks hold in all finished runs"),
        ("When do dampers work best?", f"Base shear {-100 * v('zhou2013.table7.pga0p035.effect'):.1f} % at {v('zhou2013.pga.minor'):.3f} g and {-100 * v('zhou2013.table7.pga0p4.effect'):.1f} % at {v('zhou2013.pga.mega'):.1f} g", "Zhou and Li 2013, Table 7, p. 15 (8-storey steel model)",
         f"M2: base shear {pair('M2', 'base_shear', 'kN')}", "Dampers need movement. This building is much stiffer than the steel model"),
        ("Do dampers lower the shear of the walls?", "Damped outriggers reduced drift and shear stress at the foot of the wall", "Tobber et al. 2025, §§2–4.3, PDF pp. 3–10 (40 storeys, friction dampers)",
         f"M2: wall shear {pair('M2', 'wall_shear', 'kN')}. M6 in place of M5 in Y: {compare._percent(at['M6', 'wall_shear_Y_kN'])} instead of {compare._percent(at['M5', 'wall_shear_Y_kN'])}", "Against M0 no change. Against steel outriggers the walls get less shear in Y"),
    ]


LARGEST_HEADS = "Measure", *effects.LAYOUTS
PRICE_HEADS = "Layout", "What it is", "Braces", "Steel (t)", "Dampers", "Top displacement, mean of X and Y (%)", "Lower top displacement per 10 t (%)"
LINEAR_HEADS = "Layout", "Period (s)", "ESM top X (%)", "ESM top Y (%)", "MRSM top X (%)", "MRSM top Y (%)", "MRSM drift X (%)", "MRSM drift Y (%)"


def largest(rows):
    """Largest value of every measure over the complete intervals, as numbers. NBC 105:2025 main code §9.3.3, p. 47, for fewer than seven records."""
    full = set(effects.complete(rows))
    mine = [r for r in rows if (r["event"], r["direction"], str(r["part"])) in full]
    top = lambda k, key: max((r[key] for r in mine if r["layout"] == k and r[key] is not None), default=None)
    unit = lambda m: {"percent": "%", "kNm": "MNm", "kN": "MN", "ratio": "", "kJ": "MJ"}.get(m.unit, m.unit)
    size = lambda m: 1e3 if m.unit in ("kNm", "kN", "kJ") else 1.
    return [(f"{m.name} ({unit(m)})" if unit(m) else m.name, *(None if (v := top(k, m.key)) is None else v / size(m) for k in effects.LAYOUTS)) for m in effects.MEASURES] if mine else []


def price(rows):
    """Steel, dampers and what one gets for them, as numbers."""
    at, out = compare._changes(rows), []
    for k in effects.LAYOUTS:
        made = effects.added(k)
        mean = (at[k, "top_X_mm"] + at[k, "top_Y_mm"]) / 2 if (k, "top_X_mm") in at else 0.
        out.append((k, effects.NAMES[k], made["braces"], made["steel_t"], made["dampers"], mean, -mean / made["steel_t"] * 10 if made["steel_t"] else None))
    return out


def linear(data):
    """Period and movement of ESM and MRSM against M0. These methods hold no damper force."""
    rows = {r["layout"]: r for r in data["Linear"] if r["state"] == "ULS"}
    change = lambda k, key: 100 * (float(rows[k][key]) / float(rows["M0"][key]) - 1)
    keys = "ESM_top_X_mm", "ESM_top_Y_mm", "MRSM_top_X_mm", "MRSM_top_Y_mm", "MRSM_drift_X_percent", "MRSM_drift_Y_percent"
    return [(k, float(rows[k]["period_s"]), *(change(k, key) for key in keys)) for k in effects.LAYOUTS if k in rows] if "M0" in rows else []


# --- files ---

def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _figure(value):
    """A number with as many digits as it needs."""
    return "—" if value is None else value if isinstance(value, str) else f"{value:,d}" if isinstance(value, int) else f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.1f}" if abs(value) >= 10 else f"{value:,.2f}"


def _signed(row, first):
    """A row of text with the changes after column ``first`` signed."""
    return tuple(_figure(v) if k < first or v is None else compare._show(v) for k, v in enumerate(row))


def write(target, reports):
    """Tables, pictures, page, Excel and Word from the tables in ``target``."""
    data = shown.read(target)
    rows = shown.layout_rows(data)
    found = effects.systems(rows) + effects.layouts(rows)
    if found:
        _write(target / "Effects.csv", [{k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in found])
    for name, _, view in PICTURES:
        compare.figure(rows, view).savefig(target / name, dpi=110)
    page(target, data, rows)
    return office(target, reports, data, rows)


def update(outputs, target, response, reports):
    """Read the new runs and renew everything in ``target``."""
    known = {r["run"]: r for folder in (shown.FOLDER, target) for r in shown.read(folder)["Layouts"]}
    _write(Path(target) / "Layouts.csv", measured(outputs, response, known))
    return write(Path(target), reports)


def page(target, data, rows):
    """The page for GitHub."""
    line = lambda row: "| " + " | ".join(str(v) for v in row) + " |"
    grid = lambda heads, lines: [line(heads), line(["---"] * len(heads)), *map(line, lines), ""]
    view = lambda k: compare.table(rows, compare.VIEWS[k])
    text = [f"# {TITLE}", "", f"Preliminary, {len(data['Response'])} of {shown.RUNS} short runs are finished. The page renews itself after every run.", ""]
    text += ["## Answer", "", *(f"- {s}" for s in (*compare.proposal(rows), passes(data)) if s), "", "## What the runs show", "", *(f"- {s}" for s in compare.sentences(rows)), ""]
    text += ["## Why the changes are small", "", *(f"- {s}" for s in reasons(data, rows)), ""]
    text += [part for name, title, _ in PICTURES for part in (f"![{title}]({name})", "")]
    text += [f"## {compare.VIEWS[0]}", "", "Mean change in percent. A minus sign means less than M0.", "", *grid(*view(0)), f"## {compare.VIEWS[2]}", "", *grid(*view(2)), f"## {compare.VIEWS[1]}", "", *grid(*view(1))]
    text += ["## Largest value in the complete intervals", "", *grid(LARGEST_HEADS, [tuple(map(_figure, r)) for r in largest(rows)])]
    text += ["## Steel and dampers", "", *grid(PRICE_HEADS, [(*map(_figure, r[:5]), compare._show(r[5]), _figure(r[6])) for r in price(rows)])]
    text += ["## ESM and MRSM against M0", "", "These methods hold no damper force, so M2 equals M0 there.", "", *grid(LINEAR_HEADS, [_signed(r, 2) for r in linear(data)])]
    text += ["## Codes and papers beside this building", "", *grid(LITERATURE_HEADS, literature(data, rows))]
    text += ["## Method", "", *(f"- {s}" for s in METHOD), "", "## Limits", "", *(f"- {s}" for s in LIMITS), "", "## Documents", "", *(f"- {a} ({y}). {t}. <{u}>" for t, a, y, u in DOCUMENTS), "",
             "Tables: [Layouts](Layouts.csv) (measures of each run), [Effects](Effects.csv), [Response](Response.csv), [Checks](Checks.csv). Back to the [results of the final sizes](README.md).", ""]
    (target / PAGE).write_text("\n".join(text), encoding="utf-8", newline="\n")


def _pairs(rows):
    """Every matched pair and measure with both values, for the formulas of the workbook."""
    full = effects._full(rows)
    sets = [(name, [p for new, old in both for p in effects.pairs(rows, new, old)]) for name, both in effects.SYSTEMS.items()]
    sets += [(k, effects.pairs(full, k, "M0")) for k in effects.LAYOUTS[1:]]
    return [dict(system=name, name=m.name, event=a["event"], direction=a["direction"], part=str(a["part"]), new=a["layout"], old=b["layout"], value=a[m.key], reference=b[m.key], change=100 * (a[m.key] / b[m.key] - 1))
            for name, matched in sets for m in effects.MEASURES for a, b in matched if a[m.key] is not None and b[m.key]]


def _tables(data, rows):
    """The sheets of the workbook. Means, ranges and counts are formulas over the sheet Pairs."""
    from components.nonlinear_time_history import run_report
    from components.nonlinear_time_history.report_tables import Column as C, Table

    t, signed, found = "@", "+0.0;-0.0;0.0", _pairs(rows)
    last = run_report.FIRST - 1 + len(found)
    column = lambda c: f"'Pairs'!${c}${run_report.FIRST}:${c}${last}"
    mine = lambda system: f"{column('A')},{system},{column('B')},{{name}}"
    over = lambda kind, system: f"MAX({kind}({column('J')},{mine(system)}))"                       # MAX of one value is that value, and the writer keeps such a formula with text arguments
    systems = [dict(r, lower=r["lower"]) for r in effects.systems(rows)]
    heads = (C("system", "System", t), C("name", "Measure", t), C("mean_percent", "Mean change (%)", signed, over("AVERAGEIFS", "{system}")), C("lowest_percent", "Lowest (%)", signed, over("_xlfn.MINIFS", "{system}")),
             C("highest_percent", "Highest (%)", signed, over("_xlfn.MAXIFS", "{system}")), C("lower", "Lower in", "0", f"MAX(COUNTIFS({mine('{system}')},{column('J')},\"<0\"))"),
             C("intervals", "Intervals", "0", f"MAX(COUNTIFS({mine('{system}')}))"), C("reading", "Reading", t))
    means, lowest = {(r["system"], r["name"]): r["mean_percent"] for r in effects.layouts(rows)}, {r[0]: (r[1], r[-1]) for r in compare.table(rows, compare.VIEWS[0])[1]}
    against = [dict(name=n, group=g, lowest=b, **{k: means[k, n] for k in effects.LAYOUTS[1:]}) for n, (g, b) in lowest.items()]
    heads_2 = (C("name", "Measure", t), C("group", "Goal", t), *(C(k, k, signed, over("AVERAGEIFS", f'"{k}"')) for k in effects.LAYOUTS[1:]), C("lowest", "Lowest", t))
    balance = effects.balance(rows)
    area = f"'Against M0'!$B${run_report.FIRST}:$B${run_report.FIRST - 1 + len(against)}"
    spot = lambda c: f"'Against M0'!${c}${run_report.FIRST}:${c}${run_report.FIRST - 1 + len(against)}"
    goals = [dict(goal=g, **{k: balance[k][g] for k in balance}, best=effects.winner(balance, g)) for g in effects.GROUPS if balance]
    heads_3 = (C("goal", "Goal", t), *(C(k, k, signed, f"MAX(AVERAGEIFS({spot(c)},{area},{{goal}}))") for k, c in zip(effects.LAYOUTS[1:], "CDEFGH")), C("best", "Best", t))
    flat = lambda heads, lines, styles: (tuple(C(str(k), h, s) for k, (h, s) in enumerate(zip(heads, styles))), [{str(k): v for k, v in enumerate(r)} for r in lines])
    runs = [dict(r, part=str(r["part"]), start_s=float(r["start_s"]), length_s=float(r["length_s"]), bars=shown.bar_name(r["bars"])) for r in rows]
    made = [Table("Systems", "Effect of outrigger, belt, cap and dampers", heads, systems, "Formulas over the sheet Pairs. A minus sign means less than the reference."),
            Table("Against M0", "Mean change of M1 to M6 against M0", heads_2, against, "The same complete intervals for all layouts."),
            Table("Goals", "Mean change of each goal", heads_3, goals, "Each goal is the mean of its measures on the sheet Against M0. The means of all goals stand on the sheet Overview."),
            Table("Largest values", "Largest value in the complete intervals", *flat(LARGEST_HEADS, largest(rows), (t, *["#,##0.00"] * 7)), "NBC 105:2025 main code §9.3.3, p. 47, for fewer than seven records."),
            Table("Steel and dampers", "What each layout needs", *flat(PRICE_HEADS, price(rows), (t, t, "0", "0.0", "0", signed, "0.00")), METHOD[-1]),
            Table("ESM and MRSM", "Linear methods against M0, ULS", *flat(LINEAR_HEADS, linear(data), (t, "0.000", *[signed] * 6)), "These methods hold no damper force."),
            Table("Literature", "Codes and papers beside this building", *flat(LITERATURE_HEADS, literature(data, rows), [t] * 5), "Numbers of papers come from the verified values of the project."),
            Table("Documents", "Sources", *flat(("Title", "Authors", "Year", "Link"), DOCUMENTS, [t] * 4)),
            Table("Pairs", "Every matched pair", (C("system", "System or layout", t), C("name", "Measure", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("new", "Layout", t), C("old", "Reference", t),
                  C("value", "Value", "#,##0.000"), C("reference", "Value of the reference", "#,##0.000"), C("change", "Change (%)", signed, "({value}/{reference}-1)*100")), found, METHOD[0]),
            Table("Runs", "All measures of every finished run", (C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("bars", "Bars", t), C("start_s", "Start (s)", "0.000"), C("length_s", "Length (s)", "0.0"),
                  *(C(m.key, f"{m.name} ({m.unit})", "#,##0.000") for m in effects.MEASURES), *(C(k, k.replace("_", " "), "#,##0.0") for k in effects.SHARES)), runs)]
    return {x.name: x for x in made if x.rows}


def office(source, target, data, rows):
    """Excel and Word. Gives both paths."""
    from components.nonlinear_time_history.run_report import _Book, _Word

    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    paths, tables = (target / f"{NAME}.xlsx", target / f"{NAME}.docx"), _tables(data, rows)
    drawn = [(name.split(".")[0], title, source / name) for name, title, _ in PICTURES]
    state = f"Preliminary, {len(data['Response'])} of {shown.RUNS} short runs are finished."
    answer = [s for s in (*compare.proposal(rows), passes(data)) if s]

    class Book(_Book):
        def __init__(self, path):
            import xlsxwriter

            self.book = xlsxwriter.Workbook(str(path), dict(nan_inf_to_errors=False))
            self.book.set_calc_mode("auto")
            self.tables, self.figures, self.formats = tables, drawn, {}
            front = self.book.add_worksheet("Overview")
            for table in tables.values():
                self._table(table)
            self._figures()
            self._front(front)
            self.book.close()

        def _front(self, sheet):
            self._title(sheet, TITLE, state)
            wrap, bold, line = self.style(text_wrap=True, valign="top"), self.style(bold=True), 3
            for head, texts in (("Answer", answer), ("What the runs show", compare.sentences(rows)), ("Why the changes are small", reasons(data, rows)), ("Method", METHOD), ("Limits", LIMITS)):
                sheet.write(line, 0, head, bold)
                for text in texts:
                    line += 1
                    sheet.merge_range(line, 0, line, 7, text, wrap)
                    sheet.set_row(line, 14 * (1 + len(text) // 128))
                line += 2
            if "Goals" in tables:
                self._header(sheet, line, ("Mean of the goals (%)", *effects.LAYOUTS[1:], "Best"))
                count, found = len(tables["Goals"].rows), effects.balance(rows)
                force = next((k for k, r in enumerate(tables["Goals"].rows) if r["goal"] == "Column force"), None)
                for kind, text in compare.BEST.items():
                    line += 1
                    sheet.write(line, 0, text, self.style())
                    for k, (name, c) in enumerate(zip(effects.LAYOUTS[1:], "BCDEFG"), 1):
                        area = f"'Goals'!{c}5:{c}{4 + count}"
                        sheet.write_formula(line, k, f"=AVERAGE({area})" if kind == "all" or force is None else f"=(SUM({area})-'Goals'!{c}{5 + force})/({count}-1)", self.style(num_format="+0.0;-0.0;0.0"), found[name][kind])
                    sheet.write(line, 7, effects.winner(found, kind), self.style(align="center"))
            sheet.set_column(0, 0, 30)
            sheet.set_column(1, 7, 13)
            sheet.set_portrait(), sheet.fit_to_pages(1, 0)

    Book(paths[0])
    w = _Word(dict(tables={}), drawn)
    w.doc.add_heading(TITLE, 0)
    w.text(state)
    w.heading("Answer")
    w.bullets(answer) if not answer else [w.text(s) for s in answer]
    w.heading("What the runs show")
    w.bullets(compare.sentences(rows))
    w.heading("Why the changes are small")
    w.bullets(reasons(data, rows))
    w.heading("M1 to M6 against M0")
    w.figure(drawn[0][0])
    w.heading("Effect of each system")
    w.figure(drawn[1][0])
    heads, lines = compare.table(rows, compare.VIEWS[1])
    for name in effects.SYSTEMS:
        w.table(f"{name}. Change in percent", heads[1:], [r[1:] for r in lines if r[0] == name], (2.9, .9, .9, .9, .8, 1.9), (0, 5))
    w.heading("Balance of the goals")
    w.figure(drawn[2][0])
    w.table("Largest value in the complete intervals, NBC 105:2025 main code §9.3.3, p. 47", LARGEST_HEADS, [tuple(map(_figure, r)) for r in largest(rows)], (3.2, *[1.] * 7))
    w.table("What each layout needs", PRICE_HEADS, [(*map(_figure, r[:5]), compare._show(r[5]), _figure(r[6])) for r in price(rows)], (.7, 2.9, .8, .8, .9, 1.5, 1.5), (0, 1))
    w.text(METHOD[-1])
    w.table("ESM and MRSM against M0, ULS. These methods hold no damper force", LINEAR_HEADS, [_signed(r, 2) for r in linear(data)], (.8, *[1.] * 7))
    w.heading("Codes and papers beside this building")
    w.table("Findings of the sources and of this building", LITERATURE_HEADS, literature(data, rows), (1.2, 2.3, 1.7, 1.9, 1.6), range(5))
    w.heading("Method")
    w.bullets(METHOD)
    w.heading("Limits")
    w.bullets(LIMITS)
    w.heading("Documents")
    w.table("Title, authors, year and link", ("Title", "Authors", "Year", "Link"), DOCUMENTS, (3, 1.8, .5, 2), range(4))
    w.doc.save(str(paths[1]))
    return paths


if __name__ == "__main__":
    update(Path(sys.argv[1]).resolve(), shown.FOLDER, shown.read(shown.FOLDER)["Response"], shown.REPORT)
    print(shown.REPORT / NAME)
