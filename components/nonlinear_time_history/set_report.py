"""One earthquake with every layout and both directions side by side: page, Excel workbook and Word report.

The set is made from the published pages of its runs (``run_page``), so it needs no run folder and starts no analysis. The linear checks for gravity,
the equivalent static method (ESM) and the modal response spectrum method (MRSM) stand beside the nonlinear time history (NLTHA) for every member type.
A set that is not complete names the runs that are missing.
[REF docs/source/components/nonlinear_time_history/set_report.py.md]
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from components.nonlinear_time_history import record_demands, result_book, run_page, run_report
from components.nonlinear_time_history.report_tables import Column, Table
from components.sections import concrete_grade
from components.validation import check_sources

METHODS = dict(Linear="Gravity, ESM and MRSM, highest", Gravity="Gravity", ESM_SLS="ESM, SLS", ESM_ULS="ESM, ULS", MRSM_SLS="MRSM, SLS", MRSM_ULS="MRSM, ULS")
KINDS = ("Storeys", "Beams", "Columns", "Joints", "Walls", "Steel plates", "Coupling beams", "Braces", "Dampers")
SAME_KIND = {"Shear walls": "Walls", "Steel braces": "Braces"}                 # names of the results table and of the run reports
PROFILES = (("Drift", "drift", 100, "Largest storey drift (%)", "0.00"), ("Movement", "disp", 1, "Largest floor displacement (mm)", "#,##0"),
            ("Storey shear", "shear", 1e-3, "Largest storey shear (MN)", "0.0"))
WORKBOOK, REPORT = "{event}_M0-M6.xlsx", "{event}_M0-M6.docx"


def _rows(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _number(text):
    return float(text) if text not in (None, "") else None


def _with_results(run, rows):
    """The checks of one run as the results table judges them. The page keeps its demand, limit and basis, and the checks that only inform.
    Joints, columns bent in both directions and the axial force are judged after the run, so its page does not have them."""
    if run["values"] is None or not rows:
        return run["checks"]
    page, judged = {c["check"]: c for c in run["checks"]}, {}
    for r in rows:
        source = check_sources.SOURCES.get(r["check"])
        known = page.get(r["check"]) or dict(check=r["check"], member_kind=SAME_KIND.get(r["member"], r["member"]), title=r["compared"], demand=r["use"], limit=1, unit="ratio",
                                             basis=f"{source.short}. {source.limit}" if source else "")
        judged[r["check"]] = dict(known, use=r["use"], storey=r["storey"], member=r["place"], counts="decides")
    return [*judged.values(), *(c for name, c in page.items() if name not in judged)]


def _highest_linear(rows):
    """Highest use by gravity, ESM and MRSM together, one row for every member type and layout of the results table."""
    for r in rows:
        for name, use in r.items():
            if name.startswith("use_") and use not in ("", None):
                kind = name.removeprefix("use_")
                yield dict(member=SAME_KIND.get(kind, kind), check="Highest of all checks", basis="See the member checks of every layout", layout=r["layout"], method="Linear", use=float(use))


def load(pages, plan, event, linear=(), *, results=None):
    """Collect the published pages of one earthquake.

    ``plan`` lists every run that belongs to the set (layout, event, orientation, part, start_s, end_s). ``linear`` holds the uses of the linear checks as
    rows with member, check, basis, layout, method and use. ``results`` holds the tables ``Checks`` and ``Linear`` of all runs (``size_results.read``).
    Then page, results and form judge by the same checks. [REF docs/source/components/nonlinear_time_history/set_report.py.md]
    """
    done, judged, results = {}, {}, results or {}
    for r in results.get("Checks", ()):
        judged.setdefault((r["layout"], r["event"], r["direction"], int(r["part"] or 1)), []).append(r)
    linear = [*linear, *_highest_linear(results.get("Linear", ()))]
    for path in sorted(Path(pages).glob("*/Values.json")):
        values = json.loads(path.read_text(encoding="utf-8"))
        if values["event"] == event and not values["full_record"]:
            done[values["layout"], values["direction"], int(values["part"] or 0)] = (path.parent, values)
    runs = []
    for row in plan:
        if row["event"] != event:
            continue
        folder, values = done.get((row["layout"], row["orientation"], int(row["part"])), (None, None))
        read = (lambda name, f=folder: _rows(f / name)) if folder else lambda name: []
        runs.append(dict(layout=row["layout"], direction=row["orientation"], part=int(row["part"]), start_s=float(row["start_s"]), end_s=float(row["end_s"]), folder=folder, values=values,
                         checks=read("Checks.csv"), storeys=read("Storeys.csv"), peaks=read("Member_Peaks.csv"), concrete=read("Concrete_Strengths.csv"),
                         sections=read("Section_Strengths.csv")))
        runs[-1]["checks"] = _with_results(runs[-1], judged.get((row["layout"], event, row["orientation"], int(row["part"]))))
    if not runs:
        raise ValueError(f"The list of runs has no earthquake {event}.")
    directions = list(dict.fromkeys(r["direction"] for r in runs))
    return dict(event=event, runs=runs, linear=linear, layouts=sorted({r["layout"] for r in runs}), directions=directions, finished=sum(r["values"] is not None for r in runs),
                total=len(runs), complete=[d for d in directions if all(r["values"] for r in runs if r["direction"] == d)])


def _label(run, found):
    """M1 XY, with the part when the earthquake is studied in two parts."""
    parts = {r["part"] for r in found["runs"] if r["direction"] == run["direction"]}
    return f"{run['layout']} {run['direction']}" + (f" part {run['part']}" if len(parts) > 1 else "")


def _named(found, key):
    """Member type and title of a check, also of one that is judged after the run."""
    if key in record_demands.CHECKS:
        return record_demands.CHECKS[key].member, record_demands.CHECKS[key].title
    row = next((c for r in _ready(found) for c in r["checks"] if c["check"] == key), None)
    return (row["member_kind"], row["title"]) if row else ("Members", key.replace("_", " "))


def _highest_name(found, v):
    member, title = _named(found, v["highest_check"])
    return v.get("highest_name") or f"{member}: {title[0].lower()}{title[1:]}"


def _ready(found):
    return [r for r in found["runs"] if r["values"]]


def _runs_table(found):
    rows = []
    for r in found["runs"]:
        v = r["values"] or {}
        links = {link["kind"]: link["url"] for link in v.get("reports") or ()}
        rows.append(dict(layout=r["layout"], direction=r["direction"], part=r["part"], state="Finished" if v else "Waiting", start_s=r["start_s"], end_s=r["end_s"], record_s=v.get("record_s"),
                         **{k: v.get(k) for k in ("top_X_mm", "top_X_at_s", "top_Y_mm", "top_Y_at_s", "drift_X_percent", "drift_Y_percent", "base_shear_X_kN", "base_shear_Y_kN", "highest_use")},
                         check=_highest_name(found, v) if v else None,
                         result=None if not v else "ABOVE LIMIT" if v["above"] else "Met", excel=links.get("Excel workbook"), word=links.get("Word report"), data=(v.get("archive") or {}).get("url")))
    return Table("Runs", f"{found['event']}: runs of the set", (
        Column("layout", "Layout", "@"), Column("direction", "Direction", "@"), Column("part", "Part", "0"), Column("state", "State", "@"),
        Column("start_s", "Begins at (s of the earthquake)", "0.000"), Column("end_s", "Ends at (s of the earthquake)", "0.000"), Column("record_s", "Whole earthquake (s)", "0.0"),
        Column("top_X_mm", "Top storey X (mm)"), Column("top_X_at_s", "at (s)", "0.00"), Column("top_Y_mm", "Top storey Y (mm)"), Column("top_Y_at_s", "at (s)", "0.00"),
        Column("drift_X_percent", "Drift X (%)", "0.00"), Column("drift_Y_percent", "Drift Y (%)", "0.00"), Column("base_shear_X_kN", "Base shear X (kN)", "#,##0"),
        Column("base_shear_Y_kN", "Base shear Y (kN)", "#,##0"), Column("highest_use", "Highest use", "0.00"), Column("check", "Check with the highest use", "@"),
        Column("result", "Result", "@", 'IF({highest_use}<=1,"Met","ABOVE LIMIT")'), Column("excel", "Excel workbook", "@"), Column("word", "Word report", "@"),
        Column("data", "All recorder data", "@")), rows,
        "Direction XY puts the first component of the pair along X. Direction YX interchanges the two, NBC 105:2025 main code §9.3.2.3(c), p. 47. Drift limit 2.5 %, §5.5.3, p. 37.")


def _decides(row):
    return row["counts"] == "decides"


def _methods_table(found):
    linear, nltha = {}, {}
    for r in found["linear"]:
        key = r["member"], r["layout"], r["method"]
        linear[key] = max(linear.get(key, 0.), float(r["use"]))
    for run in _ready(found):
        for c in filter(_decides, run["checks"]):
            for key in ((c["member_kind"], run["layout"], run["direction"]),):
                nltha[key] = max(nltha.get(key, 0.), float(c["use"]))
    rows, used = [], [m for m in METHODS if any(key[2] == m for key in linear)]
    for member in KINDS:
        for layout in found["layouts"]:
            row = dict(member=member, layout=layout, **{m: linear.get((member, layout, m)) for m in used})
            each = {d: nltha.get((member, layout, d)) for d in found["directions"]}
            row.update({f"NLTHA_{d}": v for d, v in each.items()}, NLTHA=max((v for v in each.values() if v is not None), default=None))
            values = [v for v in row.values() if isinstance(v, float)]
            if values:
                rows.append(dict(row, largest=max(values), result="Met" if max(values) <= 1 else "ABOVE LIMIT"))
    first, last = (f"NLTHA_{found['directions'][k]}" for k in (0, -1))
    return Table("All methods", "Highest use of every member type by gravity, ESM, MRSM and NLTHA. 1.00 is the limit", (
        Column("member", "Members", "@"), Column("layout", "Layout", "@"), *(Column(m, METHODS[m], "0.00") for m in used),
        *(Column(f"NLTHA_{d}", f"NLTHA {found['event']} {d}", "0.00") for d in found["directions"]), Column("largest", "Largest use", "0.00", f"MAX({{{(used + [first])[0]}}}:{{{last}}})"),
        Column("result", "Result", "@", 'IF({largest}<=1,"Met","ABOVE LIMIT")')), rows,
        "Use is demand divided by strength or limit. The linear checks compare factored forces with design strength. The nonlinear checks compare strains, rotations and forces with their own "
        "limits. " + ("The linear checks of every layout are in the workbook of the final sizes." if "Linear" in used else "The sheets Linear checks and Nonlinear checks name each one.") + " An empty cell has no such check or no finished run. Dampers carry no force in the linear strength checks.")


def _linear_table(found):
    rows = {}
    each = [m for m in METHODS if m != "Linear"]                                # the highest of all three methods stands in the table of all methods
    for r in (r for r in found["linear"] if r["method"] in each):
        row = rows.setdefault((r["member"], r["check"], r["layout"]), dict(member=r["member"], check=r["check"], layout=r["layout"], basis=r["basis"]))
        row[r["method"]] = max(row.get(r["method"], 0.), float(r["use"]))
    rows = [dict(r, largest=max(r[m] for m in each if m in r)) for r in sorted(rows.values(), key=lambda r: (KINDS.index(r["member"]), r["check"], r["layout"]))]
    return Table("Linear checks", "Highest use of every linear check. 1.00 is the limit", (
        Column("member", "Members", "@"), Column("check", "Check", "@"), Column("layout", "Layout", "@"), *(Column(m, METHODS[m], "0.00") for m in each),
        Column("largest", "Largest use", "0.00", "MAX({Gravity}:{MRSM_ULS})"), Column("basis", "Basis", "@")), rows,
        "Each layout has its own Rayleigh period and its own forces. All layouts share one set of sizes and bars.")


def _checks_table(found):
    rows = []
    names = list(dict.fromkeys([*record_demands.CHECKS, *(c["check"] for run in _ready(found) for c in run["checks"])]))
    kind = lambda name: KINDS.index(_named(found, name)[0]) if _named(found, name)[0] in KINDS else len(KINDS)
    for name in sorted(names, key=kind):
        some = [(run, c) for run in _ready(found) for c in run["checks"] if c["check"] == name]
        if some:
            run, worst = max(some, key=lambda x: float(x[1]["use"]))
            by = {m: max((float(c["use"]) for r, c in some if r["layout"] == m), default=None) for m in found["layouts"]}
            member, title = _named(found, name)
            rows.append(dict(member=member, title=title, **by, largest=float(worst["use"]), where=f"{_label(run, found)}, storey {worst['storey']}, {worst['member']}",
                             demand=float(worst["demand"]), limit=float(worst["limit"]), unit=worst["unit"], counts="Decides" if any(c["counts"] == "decides" for _, c in some) else "Informs only", basis=worst["basis"]))
    return Table("Nonlinear checks", f"Highest use of every nonlinear check in {found['event']}. 1.00 is the limit", (
        Column("member", "Members", "@"), Column("title", "Check", "@"), *(Column(m, m, "0.00") for m in found["layouts"]),
        Column("largest", "Largest use", "0.00", f"MAX({{{found['layouts'][0]}}}:{{{found['layouts'][-1]}}})"), Column("where", "Where", "@"), Column("demand", "Demand there", "#,##0.000"),
        Column("limit", "Limit there", "#,##0.000"), Column("unit", "Unit", "@"), Column("counts", "Counts", "@"), Column("basis", "Basis", "@")), rows,
        "A check that informs only has another check that decides, as its basis says.")


def _peaks_table(found):
    best = {}
    for run in _ready(found):
        for p in run["peaks"]:
            row = best.setdefault((p["members"], p["action"], p["unit"]), {})
            if float(p["peak"]) > row.get(run["layout"], (-1.,))[0]:
                row[run["layout"]] = float(p["peak"]), f"{_label(run, found)}, storey {p['storey']}, {p['member']}"
    rows = []
    for (members, action, unit), row in best.items():
        largest = max(row.values())
        rows.append(dict(members=members, action=f"{action} ({unit})", **{m: row[m][0] for m in found["layouts"] if m in row}, largest=largest[0], where=largest[1]))
    return Table("Member peaks", f"Largest force, moment, torsion, rotation and strain of every member type in {found['event']}", (
        Column("members", "Members", "@"), Column("action", "Action", "@"), *(Column(m, m, "#,##0.0") for m in found["layouts"]),
        Column("largest", "Largest", "#,##0.0", f"MAX({{{found['layouts'][0]}}}:{{{found['layouts'][-1]}}})"), Column("where", "Where", "@")), rows,
        "Largest absolute value over both directions. A damper works along its axis only, so it has force, stroke and velocity but no shear or torsion.")


def _profile_values(run, kind, axis):
    key = dict(drift=f"drift_{axis}", disp=f"disp_{axis}", shear=f"total_V{axis}_kN")[kind]
    return [_number(r.get(key)) for r in run["storeys"]]


def _profile_tables(found):
    out = []
    for name, kind, scale, title, style in PROFILES:
        columns, rows = [Column("storey", "Storey", "0")], {}
        for layout in found["layouts"]:
            for direction in found["directions"]:
                some = [r for r in _ready(found) if (r["layout"], r["direction"]) == (layout, direction) and r["storeys"]]
                for axis in "XY" if some else "":
                    parts = [_profile_values(r, kind, axis) for r in some]
                    if None in parts[0]:
                        continue
                    key = f"{layout}_{direction}_{axis}"
                    columns.append(Column(key, f"{layout} {direction}, building {axis}", style))
                    for k, v in enumerate(np.max(parts, axis=0) * scale, 1):
                        rows.setdefault(k, dict(storey=k))[key] = float(v)
        if rows:
            out.append(Table(name, f"{title} by storey, layout and direction of the earthquake", tuple(columns), [rows[k] for k in sorted(rows)]))
    return out


def _first(found, key):
    """Equal rows of all layouts once, with the layouts that have them."""
    same = {}
    for run in _ready(found):
        for r in run[key]:
            same.setdefault(tuple(r.items()), (r, []))[1].append(run["layout"])
    return [dict({k: _number(v) if k not in ("element", "size", "hoops", "member", "reason", "direction", "ended_by") else v for k, v in r.items()}, layouts=", ".join(sorted(set(m))))
            for r, m in same.values()]


def _strength_tables(found):
    concrete = Table("Concrete strengths", "Unconfined and confined concrete of every member size", (
        Column("layouts", "Layouts", "@"), Column("element", "Members", "@"), Column("size", "Size (mm)", "@"), Column("hoops", "Hoops (mm)", "@"), Column("fck_MPa", "Cube strength (MPa)"),
        Column("design_MPa", "Design stress (MPa)"), Column("cylinder_MPa", "Unconfined cylinder strength (MPa)"), Column("fcc_low_MPa", "Confined strength, lowest (MPa)"),
        Column("fcc_high_MPa", "Confined strength, highest (MPa)"), Column("lost_pct", "Unconfined concrete lost at (%)", "0.00"), Column("ecu_low_pct", "Hoops break at, lowest (%)", "0.00")),
        _first(found, "concrete"), concrete_grade.BASIS_NOTE + " Confined concrete after Mander et al. 1988, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). The value for the coupling beam diagonals informs only.")
    sections = Table("Section strengths", "Strength of the governing sections with unconfined and with confined concrete", (
        Column("layouts", "Layouts", "@"), Column("element", "Members", "@"), Column("size", "Size (mm)", "@"), Column("member", "Member", "@"), Column("direction", "Bending", "@"),
        Column("plain_axial_kN", "Axial strength, unconfined (kN)", "#,##0"), Column("confined_axial_kN", "Axial strength, confined core alone (kN)", "#,##0"),
        Column("axial_kN", "Axial force for the moment (kN)", "#,##0"), Column("design_kNm", "Factored design moment strength (kN·m)", "#,##0"),
        Column("plain_kNm", "Moment strength, unconfined (kN·m)", "#,##0"), Column("confined_kNm", "Moment strength, confined (kN·m)", "#,##0"),
        Column("plain_ductility", "Curvature ductility, unconfined"), Column("confined_ductility", "Curvature ductility, confined")),
        _first(found, "sections"), "Bent in OpenSees at constant axial force, without safety factors.")
    return [t for t in (concrete, sections) if t.rows]


def tables(found):
    """All tables of the set. [REF docs/source/components/nonlinear_time_history/set_report.py.md]"""
    made = [_runs_table(found), _methods_table(found), _checks_table(found), _linear_table(found), _peaks_table(found), *_profile_tables(found), *_strength_tables(found)]
    return [t for t in made if t.rows]


# --- figures ----------------------------------------------------------------------------------------------------------------

def _profiles(found, direction, kind, scale, label, limit=None):
    values = {}
    for layout in found["layouts"]:
        some = [r for r in _ready(found) if (r["layout"], r["direction"]) == (layout, direction) and r["storeys"]]
        if some:
            values[layout] = {a: scale * np.max([_profile_values(r, kind, a) for r in some], axis=0) for a in result_book.AXES}
    return result_book._profile(values, label, limit=limit) if values else None


def _response(found):
    """Top storey displacement and base shear of every layout, one bar for each direction of the earthquake."""
    fig, axes = result_book._figure(2, 2, (9.2, 5.6))
    width = .8 / len(found["directions"])
    for ax, (key, scale, label) in zip(axes, (("top_X_mm", 1, "Top storey displacement X (mm)"), ("top_Y_mm", 1, "Top storey displacement Y (mm)"),
                                              ("base_shear_X_kN", 1e-3, "Base shear X (MN)"), ("base_shear_Y_kN", 1e-3, "Base shear Y (MN)"))):
        for k, direction in enumerate(found["directions"]):
            high = [max((scale * r["values"][key] for r in _ready(found) if (r["layout"], r["direction"]) == (m, direction)), default=0.) for m in found["layouts"]]
            at = np.arange(len(high)) + (k - (len(found["directions"]) - 1) / 2) * width
            ax.bar(at, high, width * .92, color=result_book.COLOURS[k], label=f"Earthquake {direction}")
            for x, v in zip(at, high):
                if v:
                    ax.text(x, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=6.5, color=result_book.INK)
        ax.set_xticks(range(len(found["layouts"])), found["layouts"])
        ax.set_ylabel(label)
        ax.grid(axis="x", visible=False)
        ax.margins(y=.14)
    result_book._legend(axes[0], loc="lower right", ncols=2)
    return fig


def _use(found, table):
    """Highest use of every deciding check by layout. A darker field is nearer to the limit."""
    from matplotlib.colors import LinearSegmentedColormap

    rows = [r for r in table.rows if r["counts"] == "Decides"]
    data = np.array([[np.nan if r[m] is None else r[m] for m in found["layouts"]] for r in rows], float)
    fig, (ax,) = result_book._figure(1, 1, (9.2, 1.1 + .3 * len(rows)))
    ax.imshow(np.clip(data, 0, 1), aspect="auto", vmin=0, vmax=1, cmap=LinearSegmentedColormap.from_list("use", ("#f3f7fd", result_book.COLOURS[0])))
    for (y, x), v in np.ndenumerate(data):
        if np.isfinite(v):
            ax.text(x, y, f"{v:.2f}", ha="center", va="center", fontsize=8, color=result_book.INK, fontweight="bold" if v > 1 else None)
    ax.set_yticks(range(len(rows)), [f"{r['member']}: {r['title'][0].lower()}{r['title'][1:]}" for r in rows])
    ax.set_xticks(range(len(found["layouts"])), found["layouts"])
    ax.grid(visible=False)
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.tick_params(length=0)
    return fig


def _figures(found, made):
    drift = 100 * result_book.DRIFT_LIMITS["ULS"]
    drawn = [("Response", "Top storey displacement and base shear of every layout", _response(found))]
    for d in found["directions"]:
        drawn += [(f"Drift_{d}", f"Largest storey drift, earthquake {d}", _profiles(found, d, "drift", 100, "Largest storey drift (%)", drift)),
                  (f"Movement_{d}", f"Largest floor displacement, earthquake {d}", _profiles(found, d, "disp", 1, "Largest displacement (mm)")),
                  (f"Shear_{d}", f"Largest storey shear, earthquake {d}", _profiles(found, d, "shear", 1e-3, "Largest storey shear (MN)"))]
    if "Nonlinear checks" in made:
        drawn.append(("Use", "Highest use of every deciding nonlinear check. 1.00 is the limit", _use(found, made["Nonlinear checks"])))
    return [d for d in drawn if d[2] is not None]


# --- page -------------------------------------------------------------------------------------------------------------------

def _state(found):
    waiting = [_label(r, found) for r in found["runs"] if not r["values"]]
    text = f"{found['finished']} of {found['total']} runs of this set are finished."
    return text + (f" Still to come: {', '.join(waiting)}." if waiting else " The set is complete.")


def _verdict(found):
    above = sorted({(_label(r, found), c) for r in _ready(found) for c in r["values"]["above"]})
    if not above:
        return "Every deciding check of the finished nonlinear runs is met."
    return "Above the limit: " + "; ".join(", ".join((run, *map(str.lower, _named(found, c)))) for run, c in above) + "."


def _span(found):
    """The calculated seconds inside the whole earthquake, one line for each direction and part."""
    lines = []
    for key in dict.fromkeys((r["direction"], r["part"]) for r in found["runs"]):
        some = [r for r in found["runs"] if (r["direction"], r["part"]) == key]
        whole = next((r["values"].get("record_s") for r in some if r["values"]), None)
        lines.append(f"{key[0]}" + (f" part {key[1]}" if len({r['part'] for r in found['runs'] if r['direction'] == key[0]}) > 1 else "")
                     + f": {some[0]['start_s']:g} to {some[0]['end_s']:g} s" + (f" of {whole:g} s" if whole else ""))
    return lines


def _markdown(table, columns, link=None):
    lines = ["| " + " | ".join(c.header for c in columns) + " |", "| --- " * len(columns) + "|"]
    for r in table.rows:
        cells = []
        for c in columns:
            v = r.get(c.key)
            text = "" if v is None else v if isinstance(v, str) else f"{v:,.2f}" if "0.00" in c.style else f"{v:,.0f}"
            cells.append(f"[{text}]({link(r)})" if link and c.key == "layout" and link(r) else text)
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def write_page(found, target, *, runs, note=""):
    """Write the page of the set into ``target``. ``runs`` is the path from there to the pages of the runs, ``note`` one more sentence about the models.

    [REF docs/source/components/nonlinear_time_history/set_report.py.md]
    """
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    made = {t.name: t for t in tables(found)}
    figures = _figures(found, made)
    for name, title, figure in figures:
        run_page.small(record_demands._captioned(figure, f"{title}\n{found['event']}"), target / f"{name}.png")
    for name, file in (("All methods", "Methods"), ("Nonlinear checks", "Checks"), ("Member peaks", "Member_Peaks"), ("Linear checks", "Linear_Checks"), ("Drift", "Drift"),
                       ("Movement", "Movement"), ("Storey shear", "Storey_Shear"), ("Runs", "Runs")):
        if name in made:
            keys = [c.key for c in made[name].columns]
            run_page._csv(target / f"{file}.csv", [{k: r.get(k) for k in keys} for r in made[name].rows])
    folder = {(r["layout"], r["direction"], r["part"]): r["folder"].name for r in _ready(found)}
    page = lambda r: f"{runs}/{folder[r['layout'], r['direction'], r['part']]}/README.md" if (r["layout"], r["direction"], r["part"]) in folder else None
    pick = lambda name, *skip: [c for c in made[name].columns if c.key not in skip]
    marks = [(r, r["folder"].name) for r in _ready(found) if (r["folder"] / run_page.EARTHQUAKE).is_file()]
    lines = [f"# {found['event']}: M0 to M6 side by side", "", f"**{_state(found)}** {_verdict(found)}", "",
             "These are short sizing trials and no full records of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.", "", *((note, "") if note else ()),
             "## Calculated part of the earthquake", "", *(f"- {line}" for line in _span(found)), ""]
    for direction in found["directions"]:
        name = next((n for r, n in marks if r["direction"] == direction), None)
        if name:
            lines += [f"![Whole earthquake with the calculated seconds, {direction}]({runs}/{name}/{run_page.EARTHQUAKE})", ""]
    lines += ["## Runs", "", "The layout opens the page of the run with its curves, Excel workbook and Word report.", "",
              *_markdown(made["Runs"], pick("Runs", "part", "excel", "word", "data", "top_X_at_s", "top_Y_at_s", "start_s", "end_s", "record_s"), page), ""]
    if "All methods" in made:
        lines += ["## All methods", "", made["All methods"].note, "", *_markdown(made["All methods"], pick("All methods")), ""]
    if "Nonlinear checks" in made:
        lines += ["## Nonlinear checks", "", *_markdown(made["Nonlinear checks"], pick("Nonlinear checks", "demand", "limit", "unit")), ""]
    if "Member peaks" in made:
        lines += ["## Largest forces", "", made["Member peaks"].note, "", *_markdown(made["Member peaks"], pick("Member peaks")), ""]
    lines += ["## Figures", ""]
    for name, title, _ in figures:
        lines += [f"![{title}]({name}.png)", "", f"*{title}.*", ""]
    lines += ["## Data", "", "[Methods](Methods.csv) · [Nonlinear checks](Checks.csv) · [Linear checks](Linear_Checks.csv) · [Member peaks](Member_Peaks.csv) · [Drift](Drift.csv) · "
              "[Movement](Movement.csv) · [Storey shear](Storey_Shear.csv) · [Runs](Runs.csv)", ""]
    (target / "README.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return target


# --- Excel and Word ---------------------------------------------------------------------------------------------------------

class _Book(run_report._Book):
    """The tables, native charts of the profiles, and the figures."""

    def __init__(self, path, found, made, figures, notes):
        import xlsxwriter

        self.book = xlsxwriter.Workbook(str(path), dict(nan_inf_to_errors=False))
        self.book.set_calc_mode("auto")
        self.tables, self.figures, self.formats = made, figures, {}
        front = self.book.add_worksheet("Overview")
        for table in made.values():
            self._table(table)
        self._charts(found)
        self._figures()
        self._overview(front, found, notes)
        self.book.close()

    def _overview(self, sheet, found, notes):
        self._title(sheet, f"{found['event']}: layouts {found['layouts'][0]} to {found['layouts'][-1]} side by side", result_book.SCOPE)
        line, plain = 3, self.style()
        for head, texts in (("State", [_state(found), _verdict(found)]), ("Calculated part of the earthquake", _span(found)), ("What to know", notes)):
            sheet.write(line, 0, head, self.style(bold=True, font_color=run_report.HEAD))
            for text in texts:
                line += 1
                sheet.write(line, 0, text, plain)
            line += 2
        if "All methods" in self.tables:
            self._header(sheet, line, ("Members", "Largest use over all layouts and methods", "Result"))
            rows = self.tables["All methods"].rows
            for member in dict.fromkeys(r["member"] for r in rows):
                line += 1
                largest = max(r["largest"] for r in rows if r["member"] == member)
                where = self.cells("All methods", "member"), self.cells("All methods", "largest")
                sheet.write(line, 0, member, plain)
                sheet.write_formula(line, 1, f"=SUMPRODUCT(MAX(({where[0]}=A{line + 1})*{where[1]}))", self.style(num_format="0.00"), largest)
                sheet.write_formula(line, 2, f'=IF(B{line + 1}<=1,"Met","ABOVE LIMIT")', plain, "Met" if largest <= 1 else "ABOVE LIMIT")
        sheet.set_column(0, 0, 34)
        sheet.set_column(1, 2, 22)

    def _charts(self, found):
        sheet, place = self.book.add_worksheet("Charts"), 0
        self._title(sheet, "Storey profiles", "The charts read the sheets Drift, Movement and Storey shear.")
        for name, _, _, title, _ in PROFILES:
            for direction in found["directions"]:
                for axis in "XY" if name in self.tables else "":
                    keys = [(m, f"{m}_{direction}_{axis}") for m in found["layouts"]]
                    series = [(m, self.cells(name, k), self.cells(name, "storey")) for m, k in keys if any(c.key == k for c in self.tables[name].columns)]
                    if series:
                        chart = self._chart(f"{name}, earthquake {direction}, building {axis}", title, "Storey", series, x_axis=dict(num_format="General"))
                        sheet.insert_chart(3 + 18 * (place // 2), 9 * (place % 2), chart)
                        place += 1


def _word(path, found, made, figures, notes):
    doc = run_report._Word(dict(tables=made), figures)
    doc.doc.add_paragraph(f"{found['event']}: layouts {found['layouts'][0]} to {found['layouts'][-1]}", "Title")
    doc.text("Short nonlinear time history trials of the damped outrigger study, in both directions of the earthquake, beside the gravity, ESM and MRSM checks.")
    doc.heading("Result")
    doc.text(f"{_state(found)} {_verdict(found)}")
    doc.heading("Calculated part of the earthquake")
    doc.bullets(_span(found))
    doc.figure(*(n for n, *_ in figures if n.startswith("Earthquake")))
    show = lambda r, c: "" if r.get(c.key) is None else r[c.key] if isinstance(r[c.key], str) else f"{r[c.key]:,.2f}" if "0.00" in c.style else f"{r[c.key]:,.1f}" if c.style.endswith("0.0") else f"{r[c.key]:,.0f}"

    def table(name, keys, widths, rows=None):
        if name in made:
            columns = [c for k in keys for c in made[name].columns if c.key == k]
            doc.table(made[name].title, [c.header for c in columns], [[show(r, c) for c in columns] for r in (rows or made[name].rows)], widths,
                      [k for k, c in enumerate(columns) if c.style == "@"])

    doc.heading("Response of the building")
    table("Runs", ("layout", "direction", "state", "top_X_mm", "top_Y_mm", "drift_X_percent", "drift_Y_percent", "base_shear_X_kN", "base_shear_Y_kN", "highest_use", "result"),
          (.8, 1, 1.1, 1.1, 1.1, .9, .9, 1.1, 1.1, .9, 1))
    doc.figure(*(n for n, *_ in figures if n.split("_")[0] in ("Response", "Drift", "Movement", "Shear")))
    doc.heading("Gravity, ESM, MRSM and NLTHA side by side")
    if "All methods" in made:
        doc.text(made["All methods"].note)
        table("All methods", [c.key for c in made["All methods"].columns], (1.6, .8, *[.9] * (len(made["All methods"].columns) - 3), 1.1))
    doc.heading("Nonlinear checks of every member")
    doc.figure("Use")
    table("Nonlinear checks", ("member", "title", "largest", "where", "counts", "basis"), (1.1, 2, .8, 2, .9, 4))
    doc.heading("Largest forces, moments and deformations")
    if "Member peaks" in made:
        doc.text(made["Member peaks"].note)
        table("Member peaks", ("members", "action", *found["layouts"], "where"), (1.2, 2, *[.9] * len(found["layouts"]), 2))
    if "Concrete strengths" in made:
        doc.heading("Unconfined and confined strength")
        doc.text(made["Concrete strengths"].note)
        table("Concrete strengths", ("element", "size", "design_MPa", "cylinder_MPa", "fcc_low_MPa", "fcc_high_MPa", "lost_pct", "ecu_low_pct"), (1.7, 1.3, 1, 1, 1, 1, 1, 1))
        table("Section strengths", ("element", "size", "direction", "plain_axial_kN", "confined_axial_kN", "axial_kN", "design_kNm", "plain_kNm", "confined_kNm"), (1, 1.2, 1.1, 1.1, 1.1, 1, 1.1, 1.1, 1.1))
    doc.heading("What to know")
    doc.bullets([*notes, "The basis of every nonlinear check, with clause, page and authors, is in the table of nonlinear checks. The Excel workbook and the Word report of each run give its curves, "
                 "all member values and the full list of sources."])
    doc.doc.core_properties.title = f"{found['event']}, layouts {found['layouts'][0]} to {found['layouts'][-1]}"
    doc.doc.core_properties.author = ""
    doc.doc.save(str(path))


def write_office(found, target, page, *, notes=()):
    """Write the Excel workbook and the Word report of the set with the figures of its page. Return both paths.

    [REF docs/source/components/nonlinear_time_history/set_report.py.md]
    """
    target, page = Path(target), Path(page)
    target.mkdir(parents=True, exist_ok=True)
    made = {t.name: t for t in tables(found)}
    figures = []
    for direction in found["directions"]:
        path = next((r["folder"] / run_page.EARTHQUAKE for r in _ready(found) if r["direction"] == direction and (r["folder"] / run_page.EARTHQUAKE).is_file()), None)
        if path:
            figures.append((f"Earthquake_{direction}", f"Whole earthquake with the calculated seconds marked, {direction}", path))
    figures += [(name, title, page / f"{name}.png") for name, title, _ in _figures(found, made)]
    name = found["event"].replace(" ", "_").replace("-", "_")
    book, word = target / WORKBOOK.format(event=name), target / REPORT.format(event=name)
    _Book(book, found, made, figures, list(notes))
    _word(word, found, made, figures, list(notes))
    return book, word
