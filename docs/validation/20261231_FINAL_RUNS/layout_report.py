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
from components.ui import matched62

NAME, PAGE = compare.REPORT, "Layout_Comparison.md"
TITLE = "M0 to M6: effect of outrigger, belt truss, cap truss and dampers"
PICTURES = (("05_Layouts_Against_M0.png", "Mean change of every measure against M0", compare.VIEWS[0]), ("06_Effect_Of_Each_System.png", "Change by each system, mean and range of the intervals", compare.VIEWS[1]),
            ("07_Balance_Of_Goals.png", "Mean change of each goal against M0", compare.VIEWS[2]),
            ("08_FVD_Axes.png", "X and Y damper response at matching levels", None))
METHOD = ("Compare identical motions, axes, time slices and reinforcement. Mass and stiffness vary with the hardware.",
          "M0 comparisons require all layouts. Pooled system effects also use matching pairs, including legacy Gorkha rows without a shared settings digest. The independent envelope tables exclude those rows.",
          "At least two observations, 75% agreement and an absolute mean change of 0.5% define a project trend.",
          "NBC 105:2025 §9.3.3 applies to records. Here maxima and averages describe short intervals. A swap or second interval adds no earthquake.",
          "Column force measures the maximum absolute increment from gravity. Check total concurrent P and biaxial moments separately. End work includes recoverable energy.",
          "The steel weight holds the brace tubes only, without end plates and gussets.")
LIMITS = ("The runs cover the strong seconds of each earthquake, not the whole record. Lasting drift and the number of cycles are not compared.",
          "Ranks depend on the sample and selected goals. Full motions, degradation, P–Δ, stability, transfer and device tests remain open.",
          "M1 to M6 have outriggers at storey 13. M5 and M6 add a cap at 25. No elevation sweep is included.",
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
    ("Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03, PEER Report 2017/06", "PEER Tall Buildings Initiative", "2017", "https://peer.berkeley.edu/publications/2017-06"),
    ("Nonlinear time history and drift, §§9.3 and 5.5.3", "Nepal NBC 105", "2025", "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=69"),
    ("ViscousDamper material and series stiffness", "OpenSeesPy", "Docs", "https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html"),
    ("Damped outrigger hybrid simulation, §§4 and 8", "Ricles et al.", "17WCEE", "https://wcee.nicee.org/wcee/article/17WCEE/2c-0283.pdf"),
    ("Damped outrigger design guide", "Taylor Devices", "Guide", "https://www.taylordevices.com/wp-content/uploads/Taylor-Devices_Damped-Outrigger-Design-Guide.pdf"),
)


# --- numbers ---

def measured(outputs, response, known):
    """One row of Layouts.csv for each finished run. Only runs that are not in ``known`` are read."""
    plain = lambda v: round(v, 6) if isinstance(v, float) else v
    return [known.get(r["run"]) or dict(run=r["run"], **{k: plain(v) for k, v in effects.measures(shown.case_folder(outputs, r["run"])).items()}) for r in response]


def _mean(rows, layout, key):
    """Mean of one value over the complete intervals, or None."""
    full = effects._full(rows)
    found = [r[key] for r in full if r["layout"] == layout and r.get(key) is not None]
    return sum(found) / len(found) if found else None


def passes(data):
    """Report only the observed project comparisons."""
    found = [c for c in data["Checks"] if c["layout"] == "M0" and shown.number(c["use"]) is not None]
    if not found:
        return ""
    top = max(found, key=lambda c: shown.number(c["use"]))
    use, runs = shown.number(top["use"]), len({c["run"] for c in found})
    before = max((v for r in data["Linear"] if r["layout"] == "M0" for k, t in r.items() if k.startswith("use_") and (v := shown.number(t)) is not None), default=None)
    if before is not None and before > 1:
        return f"M0 fails ESM or MRSM with {before:.2f}."
    return (f"M0 passes the ranked project screens for {runs} short windows. The peak is {use:.5f} ({top['member'].lower()})" + (f", with {before:.3f} in the linear checks" if before is not None else "") + ". Full design acceptance remains open."
            if use <= 1 else f"M0 fails a governing check in its {runs} finished runs with {use:.2f} ({top['member'].lower()}).")


def reasons(data, rows):
    """Why the changes are small, in numbers of this building."""
    if not effects.complete(rows):
        return []
    at, out = compare._changes(rows), []
    core = [_mean(rows, "M0", f"core_share_{a}_percent") for a in "XY"]
    out.append(f"M0 retains the plated core and frame. At the respective peak total overturning moments, mean wall shares are {core[0]:.0f}% in X and {core[1]:.0f}% in Y.")
    out.append(f"M1 changes wall moments at storey {effects.BELOW} by {compare._percent(at['M1', 'core_below_X_kNm'])} in X and {compare._percent(at['M1', 'core_below_Y_kNm'])} in Y. At the base the changes are {compare._percent(at['M1', 'core_base_X_kNm'])} and {compare._percent(at['M1', 'core_base_Y_kNm'])}.")
    out.append(f"Whole-building Y overturning changes by {compare._percent(at['M1', 'overturning_Y_kNm'])} in M1 and {compare._percent(at['M5', 'overturning_Y_kNm'])} in M5. This includes the frame.")
    full = {r["run"] for r in effects._full(rows)}
    strokes = [float(d["stroke_mm"]) for d in data.get("Dampers", ()) if d["run"] in full]
    if strokes:
        out.append(f"Group peak assembly travel spans {min(strokes):.1f} to {max(strokes):.1f} mm. Mean terminal work relative to seismic input is {_mean(rows, 'M2', 'damper_share_percent'):.1f}% for M2 and {_mean(rows, 'M6', 'damper_share_percent'):.1f}% for M6. Subtract the series spring energy change to estimate dashpot heat.")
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
         f"M1 drift changes by {pair('M1', 'drift', 'percent')}. M5 changes by {pair('M5', 'drift', 'percent')}", "Check both axes and the range by motion. Layout, elevation and record sets differ."),
        ("Where?", f"Two steel trusses on an RC core, height {v('alhaddad2020.t5.r5.H'):.0f} m: least top displacement with trusses at {v('alhaddad2020.t5.r5.x1_over_H'):.2f} H and {v('alhaddad2020.t5.r5.x2_over_H'):.2f} H", "Alhaddad et al. 2020, Table 5, p. 22, row 5 (review of earlier studies)",
         "M5 and M6 have levels near mid-height and the roof", "A similar location alone cannot establish optimality"),
        ("Where does one damped outrigger belong?", f"{v('malik2023.eta_opt.min'):.1f} to {v('malik2023.eta_opt.max'):.1f} H, and {v('morales2018.single.lambda_min'):.1f} to {v('morales2018.single.lambda_max'):.1f} H", "Malik and Kolay 2023, Section 6, p. 21. Morales-Beltran et al. 2018, Section 3.1, p. 5",
         f"M2 roof change is {pair('M2', 'top', 'mm')}", "A separate height study would be needed here"),
        ("How much energy do dampers take?", f"{percent('morales2018.energy.single.EDampers_EI_severe')} of the input with one damped level, {percent('morales2018.energy.double.EDampers_EI_severe')} with two", "Morales-Beltran et al. 2018, Table 7, p. 17 (60 storeys, linear dampers, whole records)",
         f"M2 {share('M2', 'damper_share_percent')}, M6 {share('M6', 'damper_share_percent')}", "Severe peak ratios and short-window end work have different definitions. Device sizing needs further evidence."),
        ("Do dampers spare the members?", f"Energy lost in the members {percent('morales2018.energy.conventional.EH_EI_severe')} of the input with steel outriggers, {percent('morales2018.energy.single.EH_EI_severe')} with one damped level, {percent('morales2018.energy.double.EH_EI_severe')} with two",
         "Morales-Beltran et al. 2018, Table 7, p. 17", f"Member work shares include elastic storage. M1 {share('M1', 'members_share_percent')}, M2 {share('M2', 'members_share_percent')}, M6 {share('M6', 'members_share_percent')}", "The paper reports severe hysteretic ratios. End work alone cannot measure damage."),
        ("What does a stiffer outrigger cost?", "Stiffer outriggers reduce movement and can raise the moment of the wall", "Dehghani and Tobber 2026, §§2–3 and 5, PDF pp. 3–6 and 15–19",
         f"M5 wall moment at base changes by {pair('M5', 'core_base', 'kNm')}", "Compare wall moments by direction"),
        ("What do the columns get?", "An outrigger can push much more axial force into a column than the usual design assumes. Check columns and walls at the largest demand", "PEER 2017/06, §D.11, pp. D-8 to D-9",
         f"Earthquake increment in M1 {compare._percent(at['M1', 'column_force_kN'])}, M5 {compare._percent(at['M5', 'column_force_kN'])}, M6 {compare._percent(at['M6', 'column_force_kN'])}", "Check supporting columns and transfer forces separately"),
        ("When do dampers work best?", f"Base shear {-100 * v('zhou2013.table7.pga0p035.effect'):.1f} % at {v('zhou2013.pga.minor'):.3f} g and {-100 * v('zhou2013.table7.pga0p4.effect'):.1f} % at {v('zhou2013.pga.mega'):.1f} g", "Zhou and Li 2013, Table 7, p. 15 (8-storey steel model)",
         f"M2 base shear change is {pair('M2', 'base_shear', 'kN')}", "Different frame, amplitudes and support stiffness"),
        ("Do dampers lower the shear of the walls?", "Damped outriggers reduced drift and shear stress at the foot of the wall", "Tobber et al. 2025, §§2–4.3, PDF pp. 3–10 (40 storeys, friction dampers)",
         f"Wall shear in M2 changes by {pair('M2', 'wall_shear', 'kN')}. Y relative to M0 changes by {compare._percent(at['M6', 'wall_shear_Y_kN'])} in M6 and {compare._percent(at['M5', 'wall_shear_Y_kN'])} in M5.", "Friction and viscous devices have different force laws"),
    ]


LARGEST_HEADS = "Measure", *effects.LAYOUTS
PRICE_HEADS = "Layout", "What it is", "Braces", "Steel (t)", "Dampers", "Top displacement, mean of X and Y (%)", "Lower top displacement per 10 t (%)"
LINEAR_HEADS = "Layout", "Period (s)", "ESM top X (%)", "ESM top Y (%)", "MRSM top X (%)", "MRSM top Y (%)", "MRSM drift X (%)", "MRSM drift Y (%)"


def largest(rows):
    """Largest observed window values. Suitability for code aggregation is separate."""
    mine = effects._full(rows)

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
    review = _validation(data, target)
    for name, _, view in PICTURES:
        fig = compare.figure(rows, view) if view else matched62.damper_figure(review[0])
        fig.savefig(target / name, dpi=125 if not view else 110)
    page(target, data, rows, review=review)
    return office(target, reports, data, rows, review=review)


def update(outputs, target, response, reports):
    """Read the new runs and renew everything in ``target``."""
    known = {r["run"]: r for folder in (shown.FOLDER, target) for r in shown.read(folder)["Layouts"]}
    _write(Path(target) / "Layouts.csv", measured(outputs, response, known))
    return write(Path(target), reports)


def _validation(data, source=None):
    """Attach an independent comparison only for exactly the edition being reported.

    A publisher may have written aggregate summaries before the corresponding floor pages.
    Keep its primary result available and make an incomplete supplement explicit.
    """
    try:
        # The publishing clone holds QuickResults only. Read its new case pages
        # with its own aggregates, keeping the pinned reference data in the installation.
        at = Path(source) if source is not None else shown.FOLDER
        if at.name != "Sizes" or at.parent.name != "QuickResults":
            at = shown.FOLDER
        for name in ("Response","Checks","Sections","Layouts","Dampers"):
            if data.get(name) != matched62._read(at / f"{name}.csv"):
                return {}, "Aggregate tables differ from the published edition. The independent comparison is pending."
        results = matched62.compare(quick=at.parent)
        if any(x["Scope"] == "Pending" for x in results["Eligibility"]):
            return {}, "The independent comparison is waiting for all published floor summaries."
    except (OSError, KeyError, TypeError, ValueError, StopIteration) as exc:
        return {}, f"Independent review unavailable. Check the publication files ({type(exc).__name__})."
    scope = results["Common changes"][0]
    count = sum(r["Ranked"] for r in results["Evidence"])
    later = sum(r["Later"] for r in results["Evidence"])
    joined = sum(r["Checks"] for r in results["Section replay"] if r["Evidence"]=="Reconciled")
    return results, (f'{scope["Windows"]} common windows from {scope["Events"]} earthquakes. '
                     f'{count:,} project checks include {later} later than the 55-window replay. '
                     f"The replay below checks {joined} of these later actions and a separate 24-action proof. Full-record review remains open.")


NOTES = (
    "Read each row from reference to target. Negative changes mean lower peaks. Use the larger X or Y peak per window, then average the paired percentage changes. Floor twist is the largest absolute rotation.",
    "M0 retains the plated core and frame. M1, M3 and M5 use braces. M2, M4 and M6 substitute 20, 20 and 40 devices at matching positions. M4 retains 36 braces and M6 retains 72.",
    "Equal earthquake weights average the windows within each event first. The scores below average percentage changes across goal groups. A dash keeps all goals. The gap is in percentage points. Preferences depend on the selected goals.",
    "Morales-Beltrán et al., Tables 8–10, report lower normalized drift (1.62 to 1.46) and higher normalized base shear (0.69 to 0.70) under severe shaking with double damped outriggers. Their 60-storey model supplies a qualitative comparison.",
    "The 17WCEE hybrid experiment also changed the support stiffness. Separate device qualification, support deformation and connection verification are required for this building.",
    "The three plain cover crossings are M1 beams 287, 641 and 321. The largest is beam 321 at storey 13. The confined core has a different material limit. Check cover loss and bar restraint.",
    "Four column cage surfaces were regenerated for the five-case replay. Check the earlier runs separately. Confirm brace fracture, connections, diagonal development and Taylor tests. Verify residual response and P–Δ on full records.",
    "Project D/C is action specific. Check cover separately from confined core. Plate-only design shear still requires restraint, boundaries and transfer. Check combined stresses and diagonal anchorage before acceptance.",
)


def _axis_notes(tables):
    proof = tables["FVD coverage"][0]
    return [
        f'Of {proof["Audited device cases"]} device observations in the audit, {proof["Responding"]} show positive force, travel, speed, work and estimated heat. '
        f'{proof["Sign approved"]} have formal energy sign approval. Qualification remains open.',
        "Each level has eight X and twelve Y devices. Both use C = 5,200 kN(s/m)^0.4, exponent 0.4 and K = 362,478 kN/m. Compare heat per device before judging the arrangement.",
        "The Maxwell model uses piston speed. Using the speed of the entire assembly gives a rigid support estimate. The spring stores energy. The 3,000 kN rating is a capacity screen, not an activation force.",
        "The M6 roof merits a separate displacement and support review. Use identical durations, bars, reversed components and a fixed layout before changing the coefficient. The observed differences alone do not establish a tuning error."
    ]


def _plan_note(tables):
    counts = {r["Paired plan both"] for r in tables["Layout checks"]}
    note = (f"Only {min(counts)} of eight events have all parts planned with Paired bars in both orientations for each layout."
            if len(counts)==1 else "Paired coverage varies by layout. Check the event and schedule tables.")
    if any("85°" in r["Source review"] for r in tables["Eight earthquakes"]):
        note += " Landers LCN260 and LCN345 labels differ by 85°. Check instrument axes and preprocessing before treating these components as orthogonal."
    return note


def _proof(tables):
    def value(x):
        return "—" if x is None else f"{x:.5f}"
    lines=[(r["Layout"],r["Comparison"],value(r["Line D/C"]),value(r["Paired estimate"]),value(r["Paired D/C"]))
           for r in tables["Paired proof"]]
    yield "Northridge XY part 1 by reinforcement",("Layout","Comparison","Line","Estimate","Paired"),lines,(.8,2.3,1.,1.,1.),(0,1)
    lines=[(r["Layout"],r["Checks"],*[value(r[k+" D/C"]) for k in ("Peak","Wall 345","Net RC","Plate N-M-V","Pull","Both signs")])
           for r in tables["Section replay"]]
    yield "Recalculated D/C for the saved intervals",("Layout","Checks","Project","Wall","Net RC","Plate","Pull","Both signs"),lines,(.66,.6,.85,.85,.85,.85,.85,.9),(0,)


def _proof_notes(tables):
    gap=tables["Paired gaps"]
    missing=[sum(r[a+" gap"] for r in gap) for a in ("XY","YX")]
    return [
        "M5 repeats 6 s with Paired reinforcement. Its estimate of 0.939 used Line forces. The separate 0.943 estimate belongs to M5 YX. Blank values have no matched evidence.",
        "M0–M3 are Hector Mine XY part 2 with Line bars. The four cage surfaces use 14 axial loads and four bending directions. "+
        ("M3 has closed and awaits the production table." if any(r["Evidence"]=="Replay only" for r in tables["Section replay"]) else "All four match the published ratios."),
        "Net RC exceeded its reference on 35 of 225 piers in the M5 repeat. The project full plate shear ratio was 0.78586. The signed force balance closed at all 1,125 pier peaks. Check actual plate anchorage, restraint and coupling transfer.",
        f"With the M5 repeat credited once, {sum(missing)} short parts ({missing[0]} XY and {missing[1]} YX) still lack Paired coverage after all planned jobs. The 118 action peaks and missing parts are in the workbook."
    ]


def _additional(tables):
    cases = [(r["Layout"],r["Published"],r["Pending"],r["Paired results"],r["Checks"],f'{r["Peak D/C"]:.5f}' if r["Peak D/C"] is not None else "—")
             for r in tables["Layout checks"]]
    yield "Coverage and project screens",("Model","Closed","Pending","Paired","Checks","Peak D/C"),cases,(1,1,1,1,1,1),(0,)
    full = tables["Eight earthquakes"]
    events = list(dict.fromkeys(r["Event"] for r in full))
    counts = [(e,*(f'{r["XY done"]}/{r["XY planned"]} · {r["YX done"]}/{r["YX planned"]}' for r in full if r["Event"]==e)) for e in events]
    yield "Closed / planned parts in XY and YX",("Motion",*matched62.MODELS),counts,(1.25,*[.82]*7),range(8)
    lines = [(r["Item"],r["Count"],r["Check"],r["Open"]) for r in tables["Paired review"]]
    yield "Paired schedule and constructability",("Item","Count","Review","Open"),lines,(1,.65,2.3,3.05),(0,2,3)


def _summary(tables):
    """Short tables with common units for the Word and Markdown reports."""
    if not tables:
        return
    lines = []
    for base, target in matched62.PAIRS:
        found = [r for r in tables["Common changes"] if r["Base"]==base and r["Target"]==target]
        if len(found)==len(matched62.METRICS):
            lines.append((f"{base} to {target}", *(f"{r['Mean %']:+.2f}" for r in found),
                          f"{found[0]['Lower']} / {found[0]['Windows']}"))
    yield ("Mean change in peak demand (%)", ("Pair","Drift","Roof","Accel.","Shear","Twist","Drift lower"),
           lines,(1.5,.85,.85,.85,.85,.85,1.25),(0,))
    lines = [(r["Bars"],r["Windows"],r["Weight"],r["Omit"],r["Lowest"],r["Next"],f"{r['Gap (pp)']:.4f}")
             for r in tables["Weight sensitivity"] if r["Omit"]=="—" or r["Bars"]=="All matched"]
    yield ("Sensitivity of the lowest score",("Bars","Cases","Weight","Omitted","First","Next","Gap"),
           lines,(1.45,.7,.9,1.35,.7,.7,.9),(0,2,3))
    lines = [(r["Action"], f"{r['Peak']:.5f}", r["Over 1"], r["Runs"], r["Layout"], r["Interval"], r["Bars"])
             for r in tables["Governing"]]
    yield ("Project screens followed by four independent references",("Action","Peak","Over 1","Runs","Model","Peak window","Bars"),
           lines,(1.35,.85,.65,.6,.65,1.9,1.),(0,5,6))


    lines = [(r["Action"], f"{r['Prior peak']:.5f}", f"{r['M6 YX 1']:.5f}", f"{r['Peak']:.5f}",
              "—" if r["Over 1"] is None else str(r["Over 1"]), str(r["Cases"])) for r in tables["Audit 56"]]
    yield ("Frozen audit of 55 windows plus M6 Hector Mine YX part 1",
           ("Action","First 55","M6 YX 1","Peak","Over 1","Cases"),lines,(1.75,1.,1.,1.,.85,.85),(0,))


def _append_sheets(tables, extra):
    from components.nonlinear_time_history.report_tables import Column, Table
    for name, items in extra.items():
        if not items:
            continue
        columns = []
        for i, head in enumerate(items[0]):
            v = next((r[head] for r in items if r[head] is not None), "")
            style = "@" if isinstance(v,str) else "0" if isinstance(v,int) else "#,##0.00000"
            formula = "100*({v8}*POWER({v7},-1)-1)" if name=="Paired changes" and head=="Change %" else None
            columns.append(Column(f"v{i}",head,style,formula))
        values = [{f"v{i}":r[k] for i,k in enumerate(items[0])} for r in items]
        note = {"Audit 56":"Frozen 55-window replay plus M6 Hector Mine YX part 1. Over 1 counts reference crossings, excluding the energy percentage.",
                "Common changes":NOTES[0], "Weight sensitivity":NOTES[2], "Layouts":NOTES[1],
                "Governing":NOTES[7], "Evidence":"Separate means missing from individual pages. Later means after the Board 61 audit.",
                "Paired changes":"Negative means a reduction. Pair only rows are excluded from common means.",
                "Transfer references":"Separate interaction and anchorage references. Verify before relying on the project screens."}
        note.update({"FVD axes":"8 X and 12 Y units per floor. Mean work per unit. Y/X ratios are medians of matched pairs.",
                     "FVD level pairs":"Terminal peaks may differ in time and device. Heat uses the 56-window audit.",
                     "FVD heat":"Mean estimated Maxwell dissipation per unit. Change compares mean Y with mean X. Signs remain unqualified.",
                     "FVD units":"End work includes spring storage. Rigid limit uses terminal speed. Piston speed is inferred from peak force.",
                     "FVD coverage":"The 660 device cases include original and Line bars. Individual rows come from the later detailed export.",
                     "Placement":"Number of additional bar spaces required for a single layer. A constructability check.",
                     "Schedules":"Do not assign planned reinforcement to a result before closure.",
                     "Eight earthquakes":"All parts includes short intervals only. Missing responses remain blank."})
        note.update(matched62.PROOF_NOTES)
        tables[name] = Table(name,name,tuple(columns),values,note.get(name,"Short intervals only. See Eligibility for matched schedules."))


def page(target, data, rows, *, review=None):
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
    text += ["## ESM and MRSM against M0", "", "Linear runs omit damper force and retain host weight. Small differences between M2 and M0 remain possible.", "", *grid(LINEAR_HEADS, [_signed(r, 2) for r in linear(data)])]
    extra, status = review if review is not None else _validation(data, target)
    text += ["## Independent checks", "", status, ""]
    if extra:
        text += [*NOTES,"",_plan_note(extra),""]
        text += ["### Damper directions","",*_axis_notes(extra),""]
        text += ["### Paired proof and action replay","",*("- "+n for n in _proof_notes(extra)),""]
        for title, heads, lines, *_ in [*_proof(extra),*_additional(extra),*_summary(extra)]:
            text += ["### "+title,"",*grid(heads,lines)]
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
    runs = [dict(r, part=str(r["part"]), start_s=float(r["start_s"]), length_s=float(r["length_s"]), bars=matched62.NAMES[matched62.SCHEDULE[r["bars"]]]) for r in rows]
    made = [Table("Systems", "Effect of outrigger, belt, cap and dampers", heads, systems, "Formulas over the sheet Pairs. A minus sign means less than the reference."),
            Table("Against M0", "Mean change of M1 to M6 against M0", heads_2, against, "The same complete intervals for all layouts."),
            Table("Goals", "Mean change of each goal", heads_3, goals, "Each goal is the mean of its measures on the sheet Against M0. The means of all goals stand on the sheet Overview."),
            Table("Largest values", "Largest value in the complete intervals", *flat(LARGEST_HEADS, largest(rows), (t, *["#,##0.00"] * 7)), "Window maxima only. Full-record checks remain open."),
            Table("Steel and dampers", "What each layout needs", *flat(PRICE_HEADS, price(rows), (t, t, "0", "0.0", "0", signed, "0.00")), METHOD[-1]),
            Table("ESM and MRSM", "Linear methods against M0, ULS", *flat(LINEAR_HEADS, linear(data), (t, "0.000", *[signed] * 6)), "These methods hold no damper force."),
            Table("Literature", "Codes and papers beside this building", *flat(LITERATURE_HEADS, literature(data, rows), [t] * 5), "Numbers of papers come from the verified values of the project."),
            Table("Documents", "Sources", *flat(("Title", "Authors", "Year", "Link"), DOCUMENTS, [t] * 4)),
            Table("Pairs", "Every matched pair", (C("system", "System or layout", t), C("name", "Measure", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("new", "Layout", t), C("old", "Reference", t),
                  C("value", "Value", "#,##0.000"), C("reference", "Value of the reference", "#,##0.000"), C("change", "Change (%)", signed, "({value}*POWER({reference},-1)-1)*100")), found, METHOD[0]),
            Table("Runs", "All measures of every finished run", (C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("bars", "Bars", t), C("start_s", "Start (s)", "0.000"), C("length_s", "Length (s)", "0.0"),
                  *(C(m.key, f"{m.name} ({m.unit})", "#,##0.000") for m in effects.MEASURES), *(C(k, k.replace("_", " "), "#,##0.0") for k in effects.SHARES)), runs)]
    return {x.name: x for x in made if x.rows}


def office(source, target, data, rows, *, review=None):
    """Excel and Word. Gives both paths."""
    from components.nonlinear_time_history.run_report import _Book, _Word

    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    paths, tables = (target / f"{NAME}.xlsx", target / f"{NAME}.docx"), _tables(data, rows)
    extra, status = review if review is not None else _validation(data, source)
    _append_sheets(tables,extra)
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
            for head, texts in (("Answer", answer + [status]), ("What the runs show", compare.sentences(rows)), ("Why the changes are small", reasons(data, rows)), ("Method", METHOD), ("Limits", LIMITS)):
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
    w.table("Largest value in the complete intervals (short windows only)", LARGEST_HEADS, [tuple(map(_figure, r)) for r in largest(rows)], (3.2, *[1.] * 7))
    w.table("What each layout needs", PRICE_HEADS, [(*map(_figure, r[:5]), compare._show(r[5]), _figure(r[6])) for r in price(rows)], (.7, 2.9, .8, .8, .9, 1.5, 1.5), (0, 1))
    w.text(METHOD[-1])
    w.table("ESM and MRSM against M0, ULS. These methods hold no damper force", LINEAR_HEADS, [_signed(r, 2) for r in linear(data)], (.8, *[1.] * 7))
    w.doc.add_page_break()
    w.heading("Comparison checks and limits")
    w.text(status)
    if extra:
        sections = list(_summary(extra))
        for i,(caption,heads,lines,widths,words) in enumerate(sections):
            if i >= 2:
                w.doc.add_page_break()
            w.text(NOTES[(0,2,7)[i]] if i<3 else "Over 1 counts windows exceeding a reference. Buckling and yielding can be intentional. The energy residual is a percentage. Each peak has its own time and location.")
            w.table(caption,heads,lines,widths,words)
        w.bullets([NOTES[i] for i in (1,3,4,5,6)])
        w.doc.add_page_break()
        w.heading("Paired proof and action replay")
        w.text("The whole wall D/C fell below one in M5. Plate interaction and coupling transfer still exceed the independent references.")
        for caption,heads,lines,widths,words in _proof(extra):
            w.table(caption,heads,lines,widths,words)
        w.bullets(_proof_notes(extra))
        w.doc.add_page_break()
        w.heading("Earthquake coverage and installed bars")
        w.text("M0 is the reference. Read each cell as XY followed by YX. All parts are short intervals. The Paired count includes only finished runs with those bars. "+_plan_note(extra))
        for caption,heads,lines,widths,words in _additional(extra):
            w.table(caption,heads,lines,widths,words)
        w.doc.add_page_break()
        w.heading("Damper directions")
        w.figure(drawn[3][0])
        w.bullets(_axis_notes(extra))
    w.doc.add_page_break()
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
