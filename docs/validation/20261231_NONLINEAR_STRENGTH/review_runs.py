"""Members of the finished Trial 3 runs against the strength they really have: confined concrete, real yield strength, and strain where a member may yield.

    python -B docs/validation/20261231_NONLINEAR_STRENGTH/review_runs.py <outputs folder> <confined column result> <report folder>

``<confined column result>`` comes from confined_columns.py on the same runs. The run folders are only read. No building is solved here.
[REF README.md beside this file]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import brace_test

TRIAL1 = {"M5": "T1/Nonlinear/Runs/OutriggerBeamsT1_M5_Gorkha_XY_ULS_1", "M0": "T1/Nonlinear_M0_M6/Runs/OutriggerBeamsT1_M0_Loma-Prieta_XY_ULS_1"}
THICKER = "B21/Nonlinear/Runs/OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"      # the same building and earthquake with braces of 21 mm
LAYOUTS = tuple(f"M{k}" for k in range(7))
BEAM, PIECE = "287", 100395                                # the most stressed beam, and its piece at the column
STEEL_YIELD, STEEL_LEGS = 345 / 2e5, 6
PULL = 5752.                                               # kN, one brace at its real tension and the other after buckling, ANSI/AISC 341-22 §F2.3(b), p. 9.1-69
FINAL = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES"
# member, what is compared, check, or a column of the confined column table. These say whether a member holds in a nonlinear run.
MEASURES = (
    ("Beams", "Strain of the confined concrete", "beam_core"), ("Beams", "Shear and torsion over the real strength of the hoops", "beam_shear_expected"),
    ("Columns", "Strain of the confined concrete", "column_core"), ("Columns", "Bending in both directions with axial force over the confined strength", "both_axes_use"),
    ("Columns", "Axial force over 0.80 P0", "axial_use"), ("Columns", "Shear over the real strength of the hoops", "column_shear_expected"),
    ("Shear walls", "Strain of the confined wall ends", "wall_core"), ("Shear walls", "Vertical concrete strain over 0.005", "wall_aci_concrete"), ("Shear walls", "Vertical bar strain over 0.01", "wall_aci_bars"),
    ("Shear walls", "Shear of one pier, plate alone, with safety factors", "wall_shear_pier"), ("Shear walls", "Residual shear in RC and jamb links over the RC reference", "wall_concrete_share"),
    ("Steel plates", "Vertical strain over the wall limits", "plate_strain"), ("Steel plates", "Shear, with safety factor", "plate_shear"),
    ("Coupling beams", "Rotation over the start of strength loss", "coupling_turn"),
    ("Braces", "Shortening over the limit", "brace_shortening"), ("Braces", "Extension over the limit", "brace_extension"),
    ("Dampers", "Force over the rating, with margins", "damper_force"), ("Dampers", "Stroke over the rating, with margins", "damper_stroke"), ("Storeys", "Drift over 2.5 %", "drift"))
# Forces after yield, and design strengths. They are kept for reference and are no failure.
REFERENCES = (
    ("Beams", "Shear and torsion over the real strength of the hoops with the safety factor 0.75", "beam_shear_expected", 1 / .75),
    ("Columns", "Shear over the real strength of the hoops with the safety factor 0.75", "column_shear_expected", 1 / .75),
    ("Beams", "Shear and torsion over the design strength (with safety factors, below 1)", "beam_shear_torsion"), ("Columns", "Shear over the design strength (with safety factors, below 1)", "column_shear"),
    ("Columns", "Bending with axial force over the confined strength, both moments simply added", "M45_confined_use"),
    ("Columns", "Bending with axial force over the unconfined design strength", "design_use"), ("Columns", "Axial force over 0.40 fck Ag, IS 13920", "column_axial"),
    ("Steel plates", "Axial force, bending and shear over the real yield strength", "plate_use"), ("Coupling beams", "Shear over the yield force of the hinge", "coupling_shear"),
    ("Braces", "Compression over the buckling load", "brace_compression"), ("Braces", "Tension over the yield force", "brace_tension"))
SOURCES = (
    ("ACI 318-25", "§A.7.2.2, p. 624, §A.7.3.3, p. 625", "Bending of beams, columns, walls and the shear of diagonally reinforced coupling beams are judged by deformation. Shear of the others is judged by force", ""),
    ("ACI 318-25", "§RA.10.2, p. 629", "Strain of confined concrete and of bars", ""), ("ACI 318-25", "§A.11.3.2, p. 630", "Real strength for forces, wall strain limits 0.005 and 0.01", ""),
    ("ACI 318-25", "Table A.11.2 and §A.11.3, p. 630", "Safety factor of a critical force, 0.75 for shear", ""),
    ("ACI 318-25", "§18.6.5.2, p. 333, §18.7.6.2.1, p. 340, §22.5.1.2, p. 442, §22.4.2, p. 440", "Hoops alone carry the shear where an end yields, largest shear of a section, axial limit 0.80 P0", ""),
    ("ASCE/SEI 7-22", "§16.4.2.1, Eq. 16.4-1 and exception 2, p. 190", "Mean demand times 1.3 for forces. A force that yielding limits needs no 1.3", ""),
    ("ANSI/AISC 341-22", "Table A3.2, p. 9.1-6; Eq. H6-1, p. 9.1-126; §F2.3, p. 9.1-69", "Real yield 1.1 Fy of the plate, plate shear, brace force after buckling at most 0.3 of its strength", ""),
    ("ANSI/AISC 342-22", "Table C3.4, pp. 38–39", "Shortening and extension limits of braces", ""),
    ("NBC 105:2025", "Main code §9.3.3.2, p. 48; Annex A Table 4.3, p. 74; Annex A §5.5(3), p. 79", "Deformation check of nonlinear runs, development length", ""),
    ("Mander, Priestley and Park 1988", "Eqs. 5, 22–24 and 29", "Strength and strain of concrete inside hoops", "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)"),
    ("Tremblay 2002, J. Constr. Steel Res. 58, 665–701", "Eq. 5 and Table 4, p. 688", "Brace force after buckling in cyclic tests (project paper L324)", "https://doi.org/10.1016/S0143-974X(01)00104-3"),
    ("Uriz and Mahin 2008, PEER 2008/08", "Chapter 4", "Fibre brace with an initial bow (project paper L053)", ""),
    ("Naish, Fry, Klemencic and Wallace 2013", "Table 5", "Rotation at which a diagonally reinforced coupling beam starts to lose strength", ""))
OPEN = (
    "These are short windows in one direction. Your supervisor has to confirm the strain and real strength basis for nonlinear runs.",
    "The brace model cannot break and has no local buckling. It fits the tests at 17 mm of shortening and is too strong from 25 mm on.",
    "The plate and the concrete share their strain in the model without slip. The studs and welds have to make this true.",
    "The bars, the hoops of the beams above the braces and the wall corner beside the doors still need drawings.")


def read(finished):
    """All checks of one run with the brace loops, the plate strains and the most stressed beam."""
    from components.nonlinear_time_history import record_demands as rd, result_book
    from components.nonlinear_time_history.bar_pack import design_rows, linear_results
    from components.nonlinear_time_history.buckling_braces import deformation_limits
    from components.nonlinear_time_history.full_recorders import read_peaks
    from components.nbc105 import member_strengths

    finished = Path(finished)
    folder = finished.parent / json.loads(finished.read_bytes())["run"]
    run = result_book.load_run(folder)
    design = design_rows(json.loads((folder / "Reinforcement_Design.json").read_bytes()), linear_results(folder))
    found = dict(job=finished.parent.name, name=" ".join(folder.name.replace("_ULS_1", "").replace("-", " ").split("_")), rows=rd.member_rows(run, design), concrete=member_strengths.concrete_rows(design), braces=[], loops={}, plates=[])
    saved = run["data"] / "Buckling_Braces.json"
    for brace in json.loads(saved.read_bytes())["braces"] if saved.is_file() else ():
        force, longer = run["braces"][f"B{brace['source']}_N_kN"], 1e3 * run["braces"][f"B{brace['source']}_extension_m"]
        limits, shortest = deformation_limits(brace), int(longer.argmin())
        found["braces"].append(dict(run=found["name"], brace=str(brace["source"]), compression_kN=-float(force.min()), buckling_kN=brace["buckling_kN"], tension_kN=float(force.max()), yield_kN=brace["yield_kN"],
                                    shortening_mm=-float(longer.min()), after_buckling_mm=max(0., -float(longer.min()) - limits["buckling_mm"]), shortening_limit_mm=limits["shortening_mm"],
                                    extension_mm=float(longer.max()), after_yield_mm=max(0., float(longer.max()) - limits["yield_mm"]), extension_limit_mm=limits["extension_mm"],
                                    force_at_shortest_kN=-float(force[shortest]), left_of_peak=float(force[shortest] / force.min()), work_kJ=float(((force[1:] + force[:-1]) / 2 * np.diff(longer)).sum() / 1e3)))
        found["loops"][str(brace["source"])] = (longer.tolist(), force.tolist())
    if found["braces"]:
        top = max(found["braces"], key=lambda r: r["shortening_mm"])["brace"]
        found["loops"] = {top: found["loops"][top]}
    shells = rd.wall_shells(run)
    row, peaks = read_peaks(run["data"], "Wall_Plate_Peak_Strain.out")
    least, most, over = {}, {}, {}
    for k, tag in enumerate(row["tags"]):
        storey = shells[int(tag) - 8000000][1]
        low, high = float(peaks[0, k, 1::8].min()), float(peaks[1, k, 1::8].max())
        least[storey], most[storey] = min(low, least.get(storey, 0.)), max(high, most.get(storey, 0.))
        over[storey] = over.get(storey, 0) + (max(-low, high) > STEEL_YIELD)
    found["plates"] = [dict(run=found["name"], storey=s, compression=-least[s], tension=most[s], yielded_elements=over[s]) for s in sorted(least)]
    names, channels, values = run["members"].group("BEAM")
    tags, design_shear, real = next(g["tags"] for g in run["members"].index["groups"] if g["category"] == "BEAM"), rd.shear_strengths(design), rd.expected_shear_strengths(design)
    history = np.asarray(values[:, list(tags).index(PIECE), :], float)
    shear, moment = np.hypot(history[:, channels.index("VY")], history[:, channels.index("VZ")]), abs(history[:, channels.index("MY_I")])
    cages = {b["zone"]: b for b in design["beams"] if b["beam"] == BEAM}
    found["beam"] = dict(time=np.asarray(run["members"].time, float).tolist(), shear=shear.tolist(), moment=moment.tolist(), design_kN=design_shear[PIECE], real_kN=real[PIECE],
                         strengths=_bending(cages, design), six_legs_kN=rd.expected_shear_strengths(dict(design, columns=[], beams=[_with_legs(cages["START"])]))[PIECE])
    found["wide"] = _more_legs(run, design, design_shear, real, rd)
    found["ties"] = beam_ties(found["name"], run, design, rd)
    return found


def _bending(cages, design):
    """Bending strength in kNm of the beam at the column and at the brace joint: plain and confined, tension at the top and at the bottom."""
    from components.nbc105 import member_strengths as strength

    return {f"{zone} {side}": [strength.bend(strength._section("beams", cages[zone], design["cover_mm"]), design["steel_fy_MPa"], 0., sign, confined)[0] for confined in (False, True)]
            for zone in ("START", "MIDDLE", "END") for side, sign in (("top", 1), ("bottom", -1))}


def _with_legs(row):
    """The same beam zone with six hoop legs. The bar and the spacing stay."""
    hoops = row["hoops"]
    return dict(row, hoops=dict(hoops, legs=STEEL_LEGS, provided_mm2_per_m=hoops["provided_mm2_per_m"] * max(STEEL_LEGS, hoops["legs"]) / hoops["legs"]))


def _more_legs(run, design, design_shear, real, rd):
    """Largest shear use of the 950 mm beams of each floor with the hoops of the run and with six legs, against the design strength and the hoops at yield."""
    wide = [b for b in design["beams"] if b["width_mm"] == 950]
    more = dict(design, columns=[], beams=[_with_legs(b) for b in wide])
    six, six_real, out = rd.shear_strengths(more), rd.expected_shear_strengths(more), {}
    legs = {rd.FRAME_TAG + s: b["hoops"]["legs"] for b in wide for s in b["segments"]}
    tag_of = {(r["storey"], r["member"]): [] for r in run["states"] if r["category"] == "BEAM"}
    for r in run["states"]:
        if r["category"] == "BEAM":
            tag_of[r["storey"], r["member"]].append(int(r["element"]))
    for _, storey, name, force, limit in rd.beam_shear_torsion(run, design):
        tag = tag_of[storey, name].pop(0)                                   # the pieces of a beam come in the same order in both lists
        if tag not in legs:
            continue
        if abs(design_shear[tag] - limit) > 1e-6:
            raise ValueError(f"The pieces of beam {name} are not in the same order.")
        old = out.setdefault(int(storey), dict(run="", storey=int(storey), beam=name, shear_kN=0., legs_now=0, design_kN=0., use_now=0., use_real_now=0., use_six_legs=0., use_real_six_legs=0.))
        if force / limit > old["use_now"]:
            old.update(beam=name, shear_kN=force, legs_now=legs[tag], design_kN=limit, use_now=force / limit, use_real_now=force / real[tag])
        old["use_six_legs"] = max(old["use_six_legs"], force / six[tag])
        old["use_real_six_legs"] = max(old["use_real_six_legs"], force / six_real[tag])
    return [out[s] for s in sorted(out)]


def top(found, check, columns):
    """Largest use of one check in one run, with its place."""
    if check in columns[found["job"]]:
        row = columns[found["job"]]
        # Older Runs.csv has ratios only. Never infer locations from the design-filtered end list.
        return dict(use=float(row[check]), storey=row.get(check + "_storey", ""),
                    member=row.get(check + "_column", ""))
    return max((r for r in found["rows"] if r["check"] == check), key=lambda r: r["use"], default=None)


def tied_sections(section):
    """The beam section as the model confines it, with hoop legs only where a bar is, and also without any tie at the side bars."""
    level = [bar[1] for bar in section[4]]
    held = [sum(abs(y - edge) < 1 for y in level) for edge in (max(level), min(level))]
    legs = min(section[9], *(max(2, n) for n in held))
    return section, (*section[:9], legs, section[10]), (*section[:9], legs, 2)


def beam_ties(name, run, design, rd):
    """Largest core strain of the beams over its limit with the ties of the model and with the drawn ones. The recorded strain stays, only its limit changes."""
    from components.nonlinear_time_history import designed_reinforcement as model
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    fy, factor = float(design["steel_fy_MPa"]), resolve_ecu_coefficient()
    ratio = {int(r["element"]): (int(r["storey"]), float(r["core_ratio"] or 0)) for r in run["states"] if r["category"].upper() == "BEAM"}
    worst, few = {}, 0
    for row in design["beams"]:
        kinds, grade = tied_sections(row["model_section"]), model.DesignedModel._grade(row["model_section"][3])
        cores = [model.frame_core(s, grade["fc_cylinder_mpa"], abs(grade["eps_c0"]), fy, factor, cross_tie_mm=row["hoops"].get("cross_tie_mm")) for s in kinds]
        few += kinds[1][9] < kinds[0][9]
        storey, use = max((ratio[rd.FRAME_TAG + s] for s in row["segments"]), key=lambda v: v[1])
        for ties, core in zip(("As in the model", "Only legs that hold a bar", "Also no tie at the side bars"), cores):
            strain = use * cores[0]["ecu"]
            low, high = worst.get(ties, {}).get("confined_low_MPa", 1e9), worst.get(ties, {}).get("confined_high_MPa", 0.)
            if ties not in worst or strain / core["ecu"] > worst[ties]["use"]:
                worst[ties] = dict(run=name, ties=ties, storey=storey, beam=str(row["beam"]), strain=strain, limit=core["ecu"], use=strain / core["ecu"])
            worst[ties].update(confined_low_MPa=min(low, core["fcc"]), confined_high_MPa=max(high, core["fcc"]))
    return [dict(r, zones_with_more_legs_than_bars=few) for r in worst.values()]


def missing(names):
    """The layouts without a finished run, as one sentence."""
    left = [m for m in LAYOUTS if not any(n.startswith(m) for n in names)]
    return [f"{' and '.join(left)} with Gorkha XY {'is' if len(left) == 1 else 'are'} still running. The same command adds {'it' if len(left) == 1 else 'them'} to this report."] if left else []


def thicker_plates(strain, now=55., others=(60., 70., 80., 90.)):
    """Strain at the wall foot with a thicker plate, as an elastic estimate at the same wall force. The wall stays 600 mm thick and the plate replaces concrete."""
    concrete, steel, bars = 5000 * 45 ** .5, 2e5, 2 * 491 / 150             # MPa, MPa, mm of steel for Ø25 at 150 on both faces
    stiff = lambda t: concrete * (600 - t - bars) + steel * (t + bars)
    return [dict(plate_mm=t, stiffness=stiff(t) / stiff(now), strain=strain * stiff(now) / stiff(t), over_yield=strain * stiff(now) / stiff(t) / STEEL_YIELD) for t in (now, *others)]


def table_of(runs, measures, columns):
    out = []
    for member, title, check, *factor in measures:
        best = {f["name"]: top(f, check, columns) for f in runs}
        best = {n: b and dict(b, use=b["use"] * (factor or [1.])[0]) for n, b in best.items()}
        some = {n: b for n, b in best.items() if b}
        name = max(some, key=lambda n: some[n]["use"])
        out.append(dict(member=member, compared=title, **{n: b and b["use"] for n, b in best.items()}, largest=some[name]["use"], run=name, storey=some[name]["storey"], place=some[name]["member"]))
    return out


def by_storey(runs, columns):
    """The largest use of every check in every storey, with its run. The final sizes read this table."""
    out = {}
    for f in runs:
        for r in f["rows"]:
            key = r["check"], int(r["storey"])
            if key not in out or r["use"] > out[key]["use"]:
                out[key] = dict(check=key[0], storey=key[1], run=f["name"], member=r["member"], demand=r["demand"], limit=r["limit"], use=r["use"])
    return [out[k] for k in sorted(out)]


def concrete(runs):
    """Plain and confined strength of the concrete in the finished runs."""
    out = {}
    for f in runs:
        for r in f["concrete"]:
            low, high = out.setdefault((r["element"], float(r["fck_MPa"]), float(r["cylinder_MPa"])), ([], []))
            low += [float(r["fcc_low_MPa"])] if r["fcc_low_MPa"] else []
            high += [float(r["fcc_high_MPa"])] if r["fcc_high_MPa"] else []
    return [dict(element=e, grade=f"M{g:.0f}", plain_MPa=c, confined_low_MPa=min(low, default=None), confined_high_MPa=max(high, default=None)) for (e, g, c), (low, high) in out.items()]


def bar_table():
    """Wall and diagonal bars before and after 30 December, with the length each bar needs in the concrete."""
    def sets(path):
        data = json.loads(path.read_bytes())
        walls, beams = data["walls"], data["coupling_beams"]
        return walls, beams

    before, after = sets(HERE.parent / "20261230_CONFINED_STRENGTH/Before/WallAndHeader.json"), sets(HERE.parent / "20261230_FINAL_SIZES/Tables/WallAndHeader.json")
    straight, diagonal = 36 * 550 / 500, 1.5 * 36 * 550 / 500                 # bar diameters, NBC 105:2025 Annex A Table 4.3, p. 74, and §5.5(3), p. 79
    ends = lambda w, zone: (w["end_bars"][1], w["end_bars"][0] / (w["end_zone_mm"] / 400 if zone else 1)) if w["end_bars"] else (w["end_ratio"],)
    kinds = lambda walls, zone=False: len({(*w["web_bars"], *w["horizontal_bars"], *ends(w, zone)) for w in walls})
    web = lambda walls: (max(w["web_bars"][0] for w in walls), min(w["web_bars"][1] - w["web_bars"][0] for w in walls))
    end = lambda walls: max(w["end_bars"][1] for w in walls if w["end_bars"])
    big = lambda beams: max(b["diagonal_bars"][1] for b in beams if b["diagonal_bars"][0] > 6)
    row = lambda what, unit, old, new, meaning: dict(item=what, unit=unit, before=old, now=new, meaning=meaning)
    (w0, c0), (w1, c1) = before, after
    return [row("Different bar sets in the walls", "sets", kinds(w0), kinds(w1, True), "Simpler drawings and fewer mistakes on site"),
            row("Clear gap between vertical mesh bars, smallest", "mm", web(w0)[1], web(w1)[1], "More room for concrete, ties and the studs of the plate"),
            row("Length a mesh bar needs, largest bar", "mm", straight * web(w0)[0], straight * web(w1)[0], "The largest mesh bar stays 25 mm, so nothing changes here"),
            row("Length a wall end bar needs", "mm", straight * end(w0), straight * end(w1), "Longer, because 36 mm bars replace 32 mm bars in storeys 1 to 5. Laps there need more room"),
            row("Length the diagonals of storeys 1 to 17 need in the wall", "mm", diagonal * big(c0), diagonal * big(c1), "Shorter by 11 %. The former 36 mm bars needed more than the 2,000 mm pier"),
            row("Highest bending use of the walls, linear", "ratio", .998, .718, "Reserve in bending"),
            row("Highest use of the walls, linear", "ratio", .998, .897, "Reserve with all actions"),
            row("Steel of walls and diagonals", "t", 317., 395., "The price of the change")]


def figures(target, runs, measures, tests, curve, old):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from components.nonlinear_time_history.result_book import COLOURS, GRID, INK, MUTED

    plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
    out, colour = [], {f["name"]: c for f, c in zip(runs, COLOURS)}

    def clean(ax):
        ax.grid(color=GRID, lw=.6), ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    def save(name, title, fig):
        fig.savefig(target / f"{name}.png")
        plt.close(fig)
        out.append((name, title, target / f"{name}.png"))

    fig, ax = plt.subplots(figsize=(6.8, 6.4), dpi=200)
    rows = measures[::-1]
    for name, tint in colour.items():
        ax.plot([r[name] for r in rows if r[name] is not None], [k for k, r in enumerate(rows) if r[name] is not None], "o", ms=6, color=tint, mec="white", mew=1, label=name)
    ax.axvline(1, color=INK, lw=1), ax.text(1.0, len(rows) - .35, "limit", ha="center", fontsize=8)
    ax.set(xlim=(0, 1.08), ylim=(-.6, len(rows) - .4), yticks=range(len(rows)), xlabel="Demand over real strength, or strain over its limit")
    ax.set_yticklabels([f"{r['member']}: {r['compared'][0].lower()}{r['compared'][1:]}" for r in rows], fontsize=7.5)
    clean(ax)
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, .07, 1, 1))
    save("01_Members", "Every member against its real strength. All values stay below 1", fig)

    worst = max((f for f in runs if f["braces"]), key=lambda f: max(r["shortening_mm"] for r in f["braces"]))
    (brace, (longer, force)), = worst["loops"].items()
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.4), dpi=200, sharey=True)
    axes[0].plot(longer, np.array(force) / 1e3, color=COLOURS[0], lw=1.1)
    axes[0].set_title(f"Building, {worst['name']}, brace {brace}", fontsize=9, loc="left")
    axes[1].plot(curve[:, 0], curve[:, 1] / 1e3, color=COLOURS[0], lw=1.1, label="Brace model")
    axes[1].errorbar([-r["shortening_mm"] for r in tests], [-r["tests_kN"] / 1e3 for r in tests], yerr=[r["tests_scatter_kN"] / 1e3 for r in tests], fmt="D", ms=5, color=COLOURS[1], mec="white", capsize=3, lw=1.2, label="Tests, Tremblay 2002")
    axes[1].set_title("One brace alone, pushed and pulled", fontsize=9, loc="left")
    for ax in axes:
        for level, words in ((-7.523, "buckling load"), (8.376, "yield")):
            ax.axhline(level, color=MUTED, lw=.9, ls="--")
        ax.set_xlabel("Change of length (mm)"), clean(ax)
    axes[0].text(axes[0].get_xlim()[0], -7.45, " buckling load", fontsize=7.5, color=MUTED, va="bottom"), axes[0].text(axes[0].get_xlim()[0], 8.3, " yield", fontsize=7.5, color=MUTED, va="top")
    axes[0].set_ylabel("Force (MN), tension positive"), axes[1].legend(loc="center left", bbox_to_anchor=(0, .8), frameon=False, fontsize=7.5)
    fig.tight_layout()
    save("02_Brace_Loops", "A brace that buckled in the building, and the same brace alone against tests", fig)

    fig, ax = plt.subplots(figsize=(6.8, 4.2), dpi=200)
    storeys = sorted({r["storey"] for f in runs for r in f["plates"]})
    for side, sign, tint in (("compression", -1, COLOURS[0]), ("tension", 1, COLOURS[1])):
        ax.barh(storeys, [sign * 100 * max(r[side] for f in runs for r in f["plates"] if r["storey"] == s) for s in storeys], height=.66, color=tint, label=side.capitalize())
    for at, words, style in ((-.5, "limit 0.5 %", "-"), (1., "limit 1 %", "-"), (-100 * STEEL_YIELD, "yield", "--"), (100 * STEEL_YIELD, "yield", "--")):
        ax.axvline(at, color=INK if style == "-" else MUTED, lw=1, ls=style), ax.text(at, 25.8, words, ha="center", va="bottom", fontsize=8, color=INK if style == "-" else MUTED)
    ax.set(xlim=(-.58, 1.08), ylim=(.3, 25.7), yticks=[1, 5, 10, 15, 20, 25], xlabel="Largest vertical strain of the steel plate (%)", ylabel="Storey"), clean(ax)
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, .06, 1, .98))
    save("03_Plate_Strain", "Steel plate of the walls, highest of all runs. It just reaches yield in storey 1", fig)

    now = next((f for f in runs if f["name"].startswith("M5")), None)
    if now:
        fig, axes = plt.subplots(2, 1, figsize=(6.8, 4.4), dpi=200, sharex=True)
        for f, tint, words in ((old["M5"], COLOURS[1], "Trial 1 bars"), (now, COLOURS[0], "Trial 3 bars")):
            t = np.array(f["beam"]["time"])
            at = (t > 4.6) & (t < 6.4)
            axes[0].plot(t[at], np.array(f["beam"]["moment"])[at] / 1e3, color=tint, lw=1.6, label=words), axes[1].plot(t[at], np.array(f["beam"]["shear"])[at] / 1e3, color=tint, lw=1.6)
        for k, words in (("design_kN", "design strength"), ("real_kN", "hoops at yield")):
            axes[1].axhline(now["beam"][k] / 1e3, color=MUTED, lw=.9, ls="--"), axes[1].text(6.4, now["beam"][k] / 1e3, words, ha="right", va="bottom", fontsize=8, color=MUTED)
        axes[0].set_ylabel("Moment at the column (MNm)"), axes[1].set(ylabel="Shear (MN)", xlabel="Time in the window (s)", ylim=(0, now["beam"]["real_kN"] / 1e3 * 1.12))
        for ax in axes:
            clean(ax)
        axes[0].legend(frameon=False, fontsize=8, loc="upper right")
        fig.tight_layout()
        save("04_Beam_287", "Beam 287 on storey 13 in M5 with the same earthquake. The stronger bars yield later, so the shear grows", fig)
    return out


def sheets(data, names):
    from components.nonlinear_time_history.report_tables import Column as C, Table

    u, n, t = "0.000", "#,##0", "@"
    each = tuple(C(k, k, u) for k in names)
    make = lambda name, title, rows, *columns, note="": Table(name, title, columns, rows, note)
    where = (C("largest", "Largest", u), C("run", "Run", t), C("storey", "Storey", t), C("place", "Member name", t))
    return [make("Members", "Selected nonlinear responses in completed Trial 3 windows", data["Members"], C("member", "Member", t), C("compared", "Compared", t), *each, *where, note="These are selected checks. Residual shear includes jamb links. Brace shortening excludes the displacement at buckling onset."),
            make("References", "Design strengths and forces after yield, for reference", data["References"], C("member", "Member", t), C("compared", "Compared", t), *each, *where, note="A value above 1 is no failure here. A steel member that yields or buckles stays near its strength, and its deformation decides."),
            make("Same earthquake", "The same layout and earthquake with the bars of Trial 1 and Trial 3", data["Same_Earthquake"], C("member", "Member", t), C("compared", "Compared", t), C("M5_before", "M5 Gorkha, Trial 1", u), C("M5_now", "M5 Gorkha, Trial 3", u),
                 C("M0_before", "M0 Loma Prieta, Trial 1", u), C("M0_now", "M0 Loma Prieta, Trial 3", u), note="Beam sizes of storeys 14 to 24 and some wide beams changed at the same time, so the change does not belong to the bars alone."),
            make("Wall bars", "What the new wall and diagonal bars changed", data["Wall_Bars"], C("item", "Item", t), C("unit", "Unit", t), C("before", "Before", "#,##0.###"), C("now", "Now", "#,##0.###"), C("meaning", "Meaning", t)),
            make("Beam 287", "Why the shear of beam 287 was estimated too low", data["Beam_287"], C("bars", "Bars", t), C("top_kNm", "Confined bending strength at the column, top (kNm)", n), C("bottom_kNm", "Bottom (kNm)", n), C("moment_kNm", "Largest recorded moment (kNm)", n),
                 C("shear_kN", "Largest recorded shear (kN)", n), C("design_kN", "Design shear strength (kN)", n), C("real_kN", "Hoops at yield (kN)", n), C("six_legs_kN", "Six legs at yield (kN)", n),
                 C("full_yield_kN", "Shear if the beam yields fully beside a buckled brace (kN)", n)),
            make("Six legs", "Beams of 950 mm width with the hoops of the runs and with six legs", data["Six_Legs"], C("run", "Run", t), C("storey", "Storey", "0"), C("beam", "Beam", t), C("shear_kN", "Shear with torsion (kN)", n), C("legs_now", "Legs in the run", "0"), C("design_kN", "Design strength in the run (kN)", n),
                 C("use_now", "Use in the run", u), C("use_real_now", "Over the hoops at yield", u), C("use_six_legs", "Use with six legs", u), C("use_real_six_legs", "Over six legs at yield", u), note="The user chose six legs for the storey 13 beams above the braces on 31 December 2026. The finished runs still have four. The size stays 950 × 1,150 mm."),
            make("Beam ties", "Beam core strain with the ties of the model and with the drawn ones", data["Beam_Ties"], C("run", "Run", t), C("ties", "Ties that count", t), C("storey", "Storey", "0"), C("beam", "Beam", t), C("strain", "Strain", "0.00000"), C("limit", "Limit", "0.00000"), C("use", "Use", u),
                 C("confined_low_MPa", "Confined, lowest (MPa)", "0.0"), C("confined_high_MPa", "Confined, highest (MPa)", "0.0"), C("zones_with_more_legs_than_bars", "Beam zones with more hoop legs than bars", n), note="The recorded strain stays and its limit changes, Mander et al. 1988."),
            make("Braces", "Every steel brace of the finished runs", data["Braces"], C("run", "Run", t), C("brace", "Brace", t), C("compression_kN", "Compression (kN)", n), C("buckling_kN", "Buckling load (kN)", n), C("tension_kN", "Tension (kN)", n), C("yield_kN", "Yield (kN)", n),
                 C("shortening_mm", "Shortening (mm)", "0.0"), C("after_buckling_mm", "Of it after buckling (mm)", "0.0"), C("shortening_limit_mm", "Limit after buckling (mm)", "0.0"), C("extension_mm", "Extension (mm)", "0.0"), C("after_yield_mm", "Of it after yield (mm)", "0.0"), C("extension_limit_mm", "Limit after yield (mm)", "0.0"), C("force_at_shortest_kN", "Force when shortest (kN)", n), C("left_of_peak", "Share of the peak", "0.00"), C("work_kJ", "Energy (kJ)", "0.0")),
            make("Brace test", "Force left after buckling: brace model and tests", data["Brace_Test"], C("ductility", "Shortening over yield", "0"), C("shortening_mm", "Shortening (mm)", "0.0"), C("model_first_kN", "Model, first cycle (kN)", n), C("model_second_kN", "Model, second cycle (kN)", n), C("tests_kN", "Tests (kN)", n),
                 C("tests_scatter_kN", "Scatter of the tests (kN)", n), C("model_over_tests", "Model over tests", "0.00"), note="Tremblay 2002, Eq. 5 and Table 4, p. 688, for a normalised slenderness of 0.47."),
            make("Braces 21 mm", "M5 with Gorkha XY and braces of 20 and 21 mm", data["Braces_21mm"], C("member", "Member", t), C("compared", "Compared", t), C("mm20", "406.4 × 20 mm", u), C("mm21", "406.4 × 21 mm", u), note="Both runs have the beam sizes of Trial 1. A few bars differ too, so small changes do not belong to the brace alone."),
            make("Thicker plate", "Strain at the wall foot with a thicker plate, estimate", data["Thicker_Plate"], C("plate_mm", "Plate in storeys 1 to 5 (mm)", "0"), C("stiffness", "Wall stiffness against now", u), C("strain", "Strain", "0.00000"), C("over_yield", "Strain over yield", "0.00"), note="Elastic estimate at the same wall force. A stiffer wall attracts more force, so the real gain is smaller. No run was made."),
            make("Plate strain", "Vertical strain of the steel plate in every storey", data["Plate_Strain"], C("run", "Run", t), C("storey", "Storey", "0"), C("compression", "Compression", "0.00000"), C("tension", "Tension", "0.00000"), C("yielded_elements", "Elements past yield", "0"), note="Yield strain 0.001725. Limits 0.005 in compression and 0.01 in tension."),
            make("Concrete", "Plain and confined concrete in the finished runs", data["Concrete_Strength"], C("element", "Member", t), C("grade", "Grade", t), C("plain_MPa", "Plain, 0.8 fck (MPa)", "0.0"), C("confined_low_MPa", "Confined, lowest (MPa)", "0.0"), C("confined_high_MPa", "Confined, highest (MPa)", "0.0"),
                 note="Mander et al. 1988. Confinement counts only inside the hoops. The cover stays plain."),
            make("By storey", "Largest use of every check in every storey", data["Use_By_Storey"], C("check", "Check", t), C("storey", "Storey", "0"), C("run", "Run", t), C("member", "Member name", t), C("demand", "Demand", "0.0000"), C("limit", "Limit", "0.0000"), C("use", "Use", u)),
            make("Sources", "Codes and papers", [dict(zip(("source", "place", "used", "link"), s)) for s in SOURCES], C("source", "Source", t), C("place", "Clause, table and page", t), C("used", "Used for", t), C("link", "Link", t))]


def word(path, data, names, pictures):
    from components.nonlinear_time_history.run_report import _Word

    w = _Word(dict(tables={}), pictures)
    show = lambda v: "none" if v is None else f"{v:.2f}"
    strong = {r["element"]: r for r in data["Concrete_Strength"]}
    most = max(data["Members"], key=lambda r: r["largest"])
    beam = {r["bars"]: r for r in data["Beam_287"]}
    old, new = beam["Trial 1"], beam["Trial 3"]
    braces, plates, six = data["Braces"], data["Plate_Strain"], max(data["Six_Legs"], key=lambda r: r["use_now"])
    near = lambda name, key, limit: sum(r[key] >= .95 * r[limit] for r in braces if r["run"] == name)
    w.text("Trial 3 nonlinear response by member family", "Title")
    w.text(f"Trial 3 used four hoop legs on the 28 revised beams on storey 13. {len(names)} of 7 runs are finished: {', '.join(names)}.")
    w.heading("Result")
    w.bullets([f"The highest selected comparison is {most['largest']:.2f} of the limit ({most['member'].lower()}, {most['compared'][0].lower()}{most['compared'][1:]}, {most['run']}).",
               "Confined strengths apply to restrained cores. Design checks, joint demands and unavailable histories remain separate. The sampled shear after subtracting the steel plate includes jamb links.",
               "The grade M45 gives 36 MPa for plain concrete. Inside the hoops the model has {:.0f} to {:.0f} MPa in the beams, {:.0f} to {:.0f} MPa in the columns and {:.0f} to {:.0f} MPa in the wall ends.".format(*(strong[k][v] for k in ("Beams", "Columns", "Wall ends") for v in ("confined_low_MPa", "confined_high_MPa"))),
               "Hoops make concrete stronger in compression and bending. The codes give no higher shear strength for it, so shear is compared with the hoops at their real yield strength.",
               f"ACI 318-25 also asks for a safety factor of 0.75 on this shear. With it the highest beam reaches {data['References'][0]['largest']:.2f} with the four hoop legs of the runs, and {max(r['use_real_six_legs'] for r in data['Six_Legs']) / .75:.2f} with the six legs chosen since. Check the design comparison separately, including force transfer and the governing shear mechanism."])
    w.table("Largest value of each run, 1 is the limit", ("Member", "Compared", *names), [(r["member"], r["compared"], *(show(r[n]) for n in names)) for r in data["Members"]], widths=(1.1, 2.9, *[.75] * len(names)), words=(0, 1))
    w.figure("01_Members")
    w.heading("Beams of storey 13")
    w.bullets([f"The estimate of 0.85 was too low, because it covered only the beams that got a new size. Beam {BEAM} kept its size but got stronger bars.",
               f"Its bending strength at the column rose from {old['top_kNm']:,.0f} to {new['top_kNm']:,.0f} kNm. It yields later and so takes more shear: {old['shear_kN']:,.0f} kN before, {new['shear_kN']:,.0f} kN now.",
               f"Those two values are for M5. The largest of all runs is {six['shear_kN']:,.0f} kN in {six['run']}. With torsion it is {six['use_now']:.2f} of the design strength and {six['use_real_now']:.2f} of the hoops at yield.",
               f"These beams now have six hoop legs instead of four, chosen by the user on 31 December 2026. The same force then uses {six['use_six_legs']:.2f} instead of {six['use_now']:.2f} of the design strength, without a new size. At yield the hoops carry {new['six_legs_kN']:,.0f} instead of {new['real_kN']:,.0f} kN.",
               f"The extreme case is higher: if the beam yielded fully at both ends beside a buckled brace, the shear would be about {new['full_yield_kN']:,.0f} kN. No run came near it."])
    tie = {k: max((r for r in data["Beam_Ties"] if r["ties"] == k), key=lambda r: r["use"]) for k in dict.fromkeys(r["ties"] for r in data["Beam_Ties"])}
    a, _, c = tie.values()
    w.figure("04_Beam_287")
    w.heading("Do the drawn ties hold the beam cores?")
    w.bullets([f"The model counts a tie at every hoop leg and at every side bar. {a['zones_with_more_legs_than_bars']:,} beam zones have more hoop legs than bars above or below. With only the ties that hold a bar, and none at the side bars, the largest core strain goes from {a['use']:.2f} to {c['use']:.2f} of its limit.",
               f"The confined strength of the beams then goes from at most {a['confined_high_MPa']:.0f} to at most {c['confined_high_MPa']:.0f} MPa. Every leg still needs a bar in its corner on the drawing."])
    w.heading("Braces")
    w.bullets([*(f"{n}: {near(n, 'compression_kN', 'buckling_kN')} of {sum(r['run'] == n for r in braces)} braces reached at least 95 % of the buckling load and {near(n, 'tension_kN', 'yield_kN')} at least 95 % of tension yield. The largest shortening is {max(r['shortening_mm'] for r in braces if r['run'] == n):.1f} mm, of which {max(r['after_buckling_mm'] for r in braces if r['run'] == n):.1f} mm came after buckling."
                 for n in names if any(r["run"] == n for r in braces)),
               f"The limit is {braces[0]['shortening_limit_mm']:.1f} mm after buckling (ANSI/AISC 342-22 Table C3.4, p. 38, life safety). The brace with the largest shortening keeps {max(braces, key=lambda r: r['shortening_mm'])['left_of_peak']:.0%} of its peak.",
               "At a shortening of {:.0f} mm the brace model keeps {:.2f} times the force of the tests, at {:.0f} mm {:.2f} times and at {:.0f} mm {:.2f} times. The largest shortening of the runs is {:.0f} mm.".format(*(v for r in data["Brace_Test"] for v in (r["shortening_mm"], r["model_over_tests"])), max(r["shortening_mm"] for r in braces)),
               "The automatic reports of M5 and M6 said that no brace came near its strength. The program looked for a word that round tubes do not use. It now counts the forces."])
    w.figure("02_Brace_Loops")
    w.heading("Steel plates")
    peak = max(plates, key=lambda r: max(r["compression"], r["tension"]))
    w.bullets([f"The plate reaches a strain of {100 * max(peak['compression'], peak['tension']):.2f} % in storey {peak['storey']} ({peak['run']}). It yields at 0.17 %. The wall limits are 0.5 % in compression and 1 % in tension.",
               f"The earlier check used 0.9 Fy. At 1.1 Fy the reference ratio is {next(r['largest'] for r in data['References'] if r['member'] == 'Steel plates'):.2f}. A change of reference strength does not change recorded response.",
               "The model holds the plate at 345 MPa after yield and counts no hardening. The effect of hardening on force redistribution remains unverified."])
    w.figure("03_Plate_Strain")
    w.heading("Would a thicker brace or plate help?")
    row = lambda check: next(r for r in data["Braces_21mm"] if r["compared"].startswith(check))
    short, shear, thick = row("Shortening over the limit"), row("Shear and torsion over the design strength"), {r["plate_mm"]: r for r in data["Thicker_Plate"]}
    w.bullets([f"The M5 comparison with the same earthquake and 21 mm braces shows that the shortening falls from {short['mm20']:.2f} to {short['mm21']:.2f} of its limit, walls, columns and drift stay almost the same, and the design shear of the beams grows from {shear['mm20']:.2f} to {shear['mm21']:.2f}.",
               "A brace of 21 mm weighs 4.7 % more, pulls harder on the beam above it and needs hoops at 75 mm in 74 zones of storey 25.",
               f"A plate of 80 mm instead of 55 mm would lower the strain at the wall foot from {100 * thick[55.]['strain']:.2f} to about {100 * thick[80.]['strain']:.2f} %. It would still yield there, and today's strain is {thick[55.]['strain'] / .005:.2f} of the limit. This is an estimate without a run."])
    w.table("M5 with Gorkha XY, braces of 20 and 21 mm", ("Member", "Compared", "20 mm", "21 mm"), [(r["member"], r["compared"], show(r["mm20"]), show(r["mm21"])) for r in data["Braces_21mm"]], widths=(1.2, 3.6, .8, .8), words=(0, 1))
    w.heading("New wall and diagonal bars")
    w.table("Before and now", ("Item", "Unit", "Before", "Now", "Meaning"), [(r["item"], r["unit"], *(f"{r[k]:,.3f}" if r["unit"] == "ratio" else f"{r[k]:,.0f}" for k in ("before", "now")), r["meaning"]) for r in data["Wall_Bars"]], widths=(2.3, .5, .7, .7, 2.8), words=(0, 1, 4))
    w.table("The same earthquake with the former and the new bars", ("Member", "Compared", "M5 before", "M5 now", "M0 before", "M0 now"), [(r["member"], r["compared"], *(show(r[k]) for k in ("M5_before", "M5_now", "M0_before", "M0_now"))) for r in data["Same_Earthquake"]], widths=(1.1, 3, .7, .7, .7, .7), words=(0, 1))
    w.heading("Values for reference")
    w.table("Design strengths and forces after yield", ("Member", "Compared", *names), [(r["member"], r["compared"], *(show(r[n]) for n in names)) for r in data["References"]], widths=(1.1, 2.9, *[.75] * len(names)), words=(0, 1))
    w.text("A value above 1 in this table is no failure. A brace or a coupling beam that yields stays near its strength, and its deformation decides.")
    w.heading("Still open")
    w.bullets([*missing(names), *OPEN])
    w.heading("Sources")
    w.table("Codes and papers", ("Source", "Place", "Used for"), [s[:3] for s in SOURCES], widths=(2.2, 2.2, 3), words=(0, 1, 2))
    w.doc.save(str(path))


def main(outputs, columns_checked, target):
    from components.nonlinear_time_history.record_demands import _workbook

    base = outputs / "OutriggerBeams"
    jobs = sorted(base.glob("T3/Critical/Runs/*/Finished.json")) + [base / p / "Finished.json" for p in (*TRIAL1.values(), THICKER)]
    with ProcessPoolExecutor(min(6, len(jobs))) as pool:
        found = list(pool.map(read, map(str, jobs)))
    thicker = found.pop()
    runs, old = found[:-len(TRIAL1)], dict(zip(TRIAL1, found[-len(TRIAL1):]))
    names = [f["name"] for f in runs]
    with (columns_checked / "Runs.csv").open(encoding="utf-8", newline="") as f:
        columns = {r["run"]: r for r in csv.DictReader(f)}
    if missing := {f["job"] for f in runs} - set(columns):
        raise ValueError(f"The confined column check misses {sorted(missing)}")
    columns.update({f["job"]: {} for f in (*old.values(), thicker)})
    tests, curve = brace_test.compare()
    measures, now = table_of(runs, MEASURES, columns), {f["name"][:2]: f for f in runs}
    largest = lambda f, check: (top(f, check, columns) or {}).get("use")
    same = [dict(member=m, compared=title, **{f"{k}_{when}": largest(f, check) for k in TRIAL1 for when, f in (("before", old[k]), ("now", now[k]))}) for m, title, check, *factor in MEASURES + REFERENCES if not factor and any(largest(old[k], check) for k in TRIAL1)]
    brace = [dict(member=m, compared=title, mm20=largest(old["M5"], check), mm21=largest(thicker, check)) for m, title, check, *factor in MEASURES + REFERENCES if not factor and largest(old["M5"], check)]
    foot = max(max(r["compression"], r["tension"]) for f in runs for r in f["plates"])
    with (FINAL / "Wide_Beams.csv").open(encoding="utf-8", newline="") as f:
        clear = next(float(r["clear_span_m"]) for r in csv.DictReader(f) if r["beam"] == BEAM)
    beams = []
    for bars, f in (("Trial 1", old["M5"]), ("Trial 3", now["M5"])):
        b, s = f["beam"], f["beam"]["strengths"]
        beams.append(dict(bars=bars, top_kNm=s["START top"][1], bottom_kNm=s["START bottom"][1], moment_kNm=max(b["moment"]), shear_kN=max(b["shear"]), design_kN=b["design_kN"], real_kN=b["real_kN"],
                          full_yield_kN=PULL / 2 + max(s["START top"][1] + s["END bottom"][1], s["START bottom"][1] + s["END top"][1]) / clear, six_legs_kN=b["six_legs_kN"]))
    data = dict(Members=measures, References=table_of(runs, REFERENCES, columns), Same_Earthquake=same, Wall_Bars=bar_table(), Beam_287=beams, Six_Legs=[dict(r, run=f["name"]) for f in runs for r in f["wide"]],
                Beam_Ties=[r for f in runs for r in f["ties"]], Braces=[r for f in runs for r in f["braces"]], Brace_Test=tests, Braces_21mm=brace, Thicker_Plate=thicker_plates(foot), Plate_Strain=[r for f in runs for r in f["plates"]],
                Concrete_Strength=concrete(runs), Use_By_Storey=by_storey(runs, columns))
    target.mkdir(parents=True, exist_ok=True)
    pictures = figures(target, runs, measures, tests, curve, old)
    _workbook(target / "Nonlinear_Strength_M0-M6.xlsx", sheets(data, names))
    word(target / "Nonlinear_Strength_M0-M6.docx", data, names, pictures)
    for name, rows in data.items():
        with (target / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            table = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            table.writeheader(), table.writerows({k: round(v, 6) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    return data


if __name__ == "__main__":
    result = main(*(Path(v).resolve() for v in sys.argv[1:4]))
    for key in ("Members", "References", "Beam_287", "Six_Legs", "Wall_Bars"):
        print(f"-- {key}")
        for line in result[key]:
            print(" | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in line.values()))
