"""One list of final sizes for M0 to M6 with the evidence for every member: Excel, Word, figures and tables.

    python -B docs/validation/20261230_FINAL_SIZES/final_sizes.py <outputs folder> <result folder> <estimate table> <brace force table> <recorded brace forces> <report folder>

``<result folder>`` holds M0 to M6 with the linear checks of Trial 3 and the folder Tables with the bars that were checked. The nonlinear values come from the published
pages of the finished Trial 1 runs. No solver runs here. [REF README.md beside this file]
"""
from __future__ import annotations

import collections
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent / "20261230_OUTRIGGER_BEAMS"
sys.path[:0] = [str(HERE), str(FIRST), str(HERE.parent / "20261230_CONFINED_STRENGTH"), str(HERE.parents[2])]
import build_sizes
import build_trials
import common_bars
import check_trials as members
import common_wall_bars
import report_layouts as layouts_report
from report_trials import SOURCES, table

LAYOUTS = layouts_report.LAYOUTS
EARLIER = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6"
RUNS = {"M0 Loma Prieta XY": "QuickResults/Runs/001_M0_Loma_Prieta_XY", "M1 Loma Prieta XY": "QuickResults/Runs/002_M1_Loma_Prieta_XY", "M2 Loma Prieta XY": "QuickResults/Runs/003_M2_Loma_Prieta_XY",
        "M3 Loma Prieta XY": "QuickResults/Runs/004_M3_Loma_Prieta_XY", "M5 Gorkha XY": "FirstRun/M5_Gorkha_XY"}
FLOORS = {12: "Outrigger floor, foot of the braces", 13: "Outrigger and belt floor, top of the braces", 24: "Foot of the cap truss", 25: "Roof, top of the cap truss"}
REQUIRED = "beam_shear beam_shear_torsion beam_core".split()
SOURCES_USED = {0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11}
MORE_SOURCES = (
    ("ANSI/AISC 341-22", "§F2.3(a) and (b), p. 9.1-69", "The two brace force cases for the beams above the braces, here also for the force along the beam", ""),
    ("Roeder, Lehman, Berman, Tan, Asada and Sen 2019, research report to AISC, Phase III", "pp. 10–12, 44–45, 48–49", "Chevron frames with yielding beams: the force along the beam does not fall when the beam yields. For stocky braces (KL/r up to 50) the beam sizes stay those of today's rule",
     "https://www.aisc.org/globalassets/aisc/research-library/190005_chevron-cbfs-roeder/aisc-frr-2019-08.pdf"),
    ("IS 456:2000", "§26.5.1.3 and §26.5.1.7(b)", "Side face bars: 0.1 % of the web area on two faces, not farther apart than 300 mm, in beams deeper than 750 mm", ""),
    ("NBC 105:2025", "Annex A §5.5, pp. 78–80", "Diagonal bars of the coupling beams, 1.5 times the development length into the wall", ""),
    ("NBC 105:2025", "Annex A §5.1, p. 76, and §5.3(4), p. 78", "Wall mesh in two curtains, and at most 6 % steel in a wall end", ""),
    ("NBC 105:2025", "Annex A Table 4.3, p. 74, and §5.5(3), p. 79", "Development length of 36 bar diameters for Fe500 and 1.5 times that for diagonals. Raised to 59.4 bar diameters for Fe550", ""),
    ("ACI 318-25", "§A.7.2.2(b) and (c), p. 624, and §RA.10.2, p. 629", "In nonlinear runs the shear of diagonally reinforced coupling beams and the moment of well tied columns are judged by deformation. Strain limits of confined concrete", ""),
    ("ACI 318-25", "§22.4.2, p. 440", "Largest axial force of a tied column, 0.80 P0", ""),
    ("Mander, Priestley and Park 1988", "Eqs. 5, 22–24 and 29", "Strength and strain of concrete inside hoops", "https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)"),
    ("ACI 318-25", "§9.7.2.3, p. 153, and Table 24.3.2, p. 503", "Side reference for the spacing of side face bars", ""))


USED = [s for i, s in enumerate(SOURCES) if i in SOURCES_USED] + list(MORE_SOURCES)


def storey_of(z):
    return round(z / 4) if z < 50 else 13 if z < 53 else 25 if z > 97 else 13 + round((z - 51.8) / 4)


def nonlinear():
    """The checks of the finished runs and the largest use of every check in each storey."""
    checks, storeys = [], collections.defaultdict(dict)
    for name, place in RUNS.items():
        with (FIRST / place / "Checks.csv").open(encoding="utf-8-sig", newline="") as f:
            checks += [dict(run=name, **{k: r[k] for k in ("check", "member_kind", "title", "unit", "storey", "member", "counts", "basis")}, **{k: float(r[k]) for k in ("demand", "limit", "use")}) for r in csv.DictReader(f)]
        with (FIRST / place / "Use_By_Storey.csv").open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                for k, v in r.items():
                    if k != "storey" and v and float(v) > storeys[int(float(r["storey"]))].get(k, (0., ""))[0]:
                        storeys[int(float(r["storey"]))][k] = float(v), name
    return checks, storeys


def hardest(checks, *names, decides=True):
    rows = [r for r in checks if (r["check"] in names if names else True) and (r["counts"] == "decides") == decides]
    return max(rows, key=lambda r: r["use"]) if rows else None


def beam_floors(found, storeys, estimate):
    """Sizes, linear use in each layout and nonlinear use of the beams of every floor."""
    out, guess = [], collections.defaultdict(float)
    for r in estimate:
        guess[int(float(r["storey"]))] = max(guess[int(float(r["storey"]))], float(r["estimated_use"]))
    for storey in range(1, 26):
        sizes, uses, where = {}, {}, None
        for layout, result in found.items():
            sizes.update({b["beam"]: f"{b['width_mm']:.0f} × {b['depth_mm']:,.0f}" for b in result["beams"] if storey_of(b["z_m"]) == storey})
            rows = [r for r in result["beams_present_bars"] if storey_of(r["z_m"]) == storey]
            top = max(rows, key=lambda r: r["use"])
            uses[layout] = top["use"]
            where = max((where, (top["use"], layout, top)), key=lambda v: v[0] if v else -1)
        now = max((storeys[storey].get(k, (0., "")) for k in REQUIRED))
        out.append(dict(storey=storey, floor=FLOORS.get(storey, ""), sizes=", ".join(f"{n} of {s}" for s, n in sorted(collections.Counter(sizes.values()).items())), **uses, largest=where[0], beam=where[2]["beam"], zone=where[2]["zone"],
                        governs="Bending" if where[2]["bending_use"] >= where[2]["hoop_use"] else "Hoops", nonlinear_trial1=now[0], nonlinear_run=now[1], estimate=guess.get(storey)))
    return out


def truss_beams(found, tables):
    """Every beam above the braces and beside them at storeys 12, 13 and 25: clear span, bars, use and the pull of the braces."""
    cages = layouts_report.setup.rows(tables / "Sections.csv")
    held = {(r["member"], r["zone"]): next(c for c in cages if c["id"] == r["matched_id"]) for r in layouts_report.setup.rows(tables / "Map.csv") if r["kind"] == "BEAM"}
    apex, out = {}, []
    for layout, result in found.items():
        for name in result["clear_spans_m"]:
            apex.setdefault(name, []).append(layout)
    first = {b["beam"]: b for r in found.values() for b in r["beams"]}
    for name, beam in first.items():
        storey = storey_of(beam["z_m"])
        if storey not in (12, 13, 25) or beam["width_mm"] <= 650:
            continue
        zones = {z: held[name, z] for z in ("START", "MIDDLE", "END") if (name, z) in held}
        words = {z: bars(c) for z, c in zones.items()}
        rows = [(layout, r) for layout, result in found.items() for r in result["beams_present_bars"] if r["beam"] == name]
        pull = [b for r in found.values() for b in r["beams"] if b["beam"] == name and b.get("V_brace_pull_kN")]
        spans = [r["clear_spans_m"][name] for r in found.values() if name in r["clear_spans_m"]]
        top = max(rows, key=lambda v: v[1]["use"])
        out.append(dict(storey=storey, beam=name, size=f"{beam['width_mm']:.0f} × {beam['depth_mm']:,.0f}", span_m=beam["span_m"], clear_span_m=min(spans) if spans else None, braces_in=", ".join(sorted(set(apex.get(name, [])))) or "none",
                        **{f"{z.lower()}_{k}": words[z][k] if z in words else "as the ends" for z in ("START", "MIDDLE", "END") for k in ("top", "bottom", "hoops")}, side=words["START"]["side"],
                        brace_pull_shear_kN=max((b["V_brace_pull_kN"] for b in pull), default=None), bending_use=max(r["bending_use"] for _, r in rows), hoop_use=max(r["hoop_use"] for _, r in rows), use=top[1]["use"], layout=top[0]))
    return sorted(out, key=lambda r: (r["storey"], -r["use"]))


def bars(cage):
    faces = collections.defaultdict(collections.Counter)
    held = json.loads(cage["fibres_y_z_mm_area_mm2"])
    side = common_bars._levels(held)[0]
    for _, up, area in held:
        faces["side" if round(up, 6) in side else "top" if up > 0 else "bottom"][round((4 * area / 3.141592653589793) ** .5)] += 1
    return dict({f: " + ".join(f"{n} Ø{size}" for size, n in sorted(faces[f].items())) for f in ("top", "bottom", "side")}, hoops=f"Ø{float(cage['link_mm']):.0f} at {float(cage['pitch_mm']):.0f}, {float(cage['legs_y']):.0f} legs")


def side_rows(tables):
    """Side face bars of all beams, by size and detail, against the rule."""
    held, groups = {r["id"]: r for r in table(tables / "Sections.csv")}, {}
    for place in (p for p in table(tables / "Map.csv") if p["kind"] == "BEAM"):
        cage = held[place["matched_id"]]
        width, depth = float(cage["width_mm"]), float(cage["depth_mm"])
        rule = common_bars.side_face(width, depth, json.loads(cage["fibres_y_z_mm_area_mm2"]))
        group = groups.setdefault((width, depth, bars(cage)["side"]), dict(beams=set(), **rule))
        group["beams"].add(place["member"])
        group.update({k: max(group[k], rule[k]) for k in ("spacing_mm", "use")})
    return [dict(size=f"{w:.0f} × {d:,.0f}", beams=len(g["beams"]), side=side, per_face=g["per_face"], area_mm2=g["area_mm2"], needed_mm2=g["needed_mm2"], share=g["area_mm2"] / w / d, spacing_mm=g["spacing_mm"], spacing_limit_mm=min(300., w), use=g["use"])
            for (w, d, side), g in sorted(groups.items())]


def column_floors(found, storeys, cages):
    out = []
    for storey in range(1, 26):
        here = [c for c in cages if c["storey"] == storey]
        kinds = collections.Counter(f"{c['n36']} Ø36" + (f" + {c['n40']} Ø40" if c["n40"] else "") for c in here)
        uses = {m: max(r["use"] for r in result["columns_present_bars"] if r["storey"] == storey) for m, result in found.items()}
        joint = max(members.joint_result(r)["use"] for result in found.values() for r in result["joints_present_bars"] if r["storey"] == storey)
        out.append(dict(storey=storey, size="1,300 × 1,300", columns=len(here), bars=", ".join(f"{n} with {k}" for k, n in sorted(kinds.items())), **uses, largest=max(uses.values()), joint=joint,
                        shear=storeys[storey]["column_shear"][0], strain=storeys[storey]["column_core"][0], axial=storeys[storey]["column_axial"][0]))
    return out


def wall_floors(found, storeys, tables):
    held = {w["pier"]: w for w in json.loads((tables / "WallAndHeader.json").read_bytes())["walls"]}
    text = lambda b: f"Ø{b[0]:.0f} at {b[1]:.0f}"
    ends = lambda w: f"{w['end_bars'][0] * 400 / w['end_zone_mm']:.0f} Ø{w['end_bars'][1]:.0f} per 400 mm"
    diagonals = {common_wall_bars.beam_storey(b["beam"]): "{} Ø{}, {:.1f}°".format(*b["diagonal_bars"], b["diagonal_angle_deg"]) for b in json.loads((tables / "WallAndHeader.json").read_bytes())["coupling_beams"]}
    plates, out = {r["pier"]: r["plate_mm"] for r in found["M0"]["walls_present_bars"]}, []
    for storey in range(1, 26):
        here = [r for r in found["M0"]["walls_present_bars"] if storey_of(r["z_m"] + (4 if r["z_m"] < 47 or 51 < r["z_m"] < 95 else 3.8)) == storey]
        names = {r["pier"] for r in here}
        uses = {m: max(r["use"] for r in result["walls_present_bars"] if r["pier"] in names) for m, result in found.items()}
        n = storeys[storey]
        decide = max((n[k] for k in ("wall_shear_storey", "wall_shear_pier", "wall_aci_concrete", "wall_aci_bars", "wall_core") if k in n))
        out.append(dict(storey=storey, wall_mm=600, plate_mm=", ".join(f"{p:g}" for p in sorted({plates[k] for k in names})), piers=len(names), web=", ".join(sorted({text(held[k]["web_bars"]) for k in names})),
                        horizontal=", ".join(sorted({text(held[k]["horizontal_bars"]) for k in names})), ends=", ".join(sorted({ends(held[k]) for k in names})), diagonals=diagonals[storey],
                        **uses, largest=max(uses.values()), nonlinear=decide[0], nonlinear_run=decide[1], plate_shear=n.get("plate_shear", (0,))[0], plate_reference=n.get("plate_use", (0,))[0]))
    return out


def load(outputs, source, trial="T3"):
    root, found, response, built = outputs / "OutriggerBeams" / trial, {}, [], {}
    for layout in LAYOUTS:
        result = json.loads((source / layout / f"{trial}_{layout}_AISC.json").read_text("utf8"))
        receipt = json.loads((root / ("Built.json" if layout == "M5" else f"Built_{layout}.json")).read_bytes())
        if result["model_sha256"] != receipt["model_sha256"]:
            raise ValueError(f"{layout}: the result belongs to another model.")
        if result["new_size"]:
            raise ValueError(f"{layout}: {len(result['new_size'])} beams have no bars of their size.")
        built[layout], found[layout] = dict(steel_legs=build_trials.LEGS[layout], dampers=receipt["dampers"], total_kN=receipt["total_kN"]), result
        response += table(source / layout / "Response.csv")
    return root, found, response, built


def run_name(job):
    """``OutriggerBeamsT1_M0_Loma-Prieta_XY_ULS_1`` as ``M0 Loma Prieta XY``."""
    return " ".join(job.split("_")[1:4]).replace("-", " ")


def concrete_rows():
    """Plain and confined strength of the concrete in the five finished runs."""
    out = {}
    for place in RUNS.values():
        with (FIRST / place / "Concrete_strengths.csv").open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                low, high = out.setdefault((r["element"], float(r["fck_MPa"]), float(r["cylinder_MPa"])), ([], []))
                low += [float(r["fcc_low_MPa"])] if r["fcc_low_MPa"] else []
                high += [float(r["fcc_high_MPa"])] if r["fcc_high_MPa"] else []
    return [dict(element=e, grade=f"M{g:.0f}", plain_MPa=c, confined_low_MPa=min(low, default=None), confined_high_MPa=max(high, default=None)) for (e, g, c), (low, high) in out.items()]


def steel_rows(tables):
    old, new = (common_wall_bars.steel_t(json.loads(p.read_bytes())) for p in (common_wall_bars.EARLIER, tables / "WallAndHeader.json"))
    names = dict(web="Vertical bars of the webs", ends="Bars of the wall ends", horizontal="Horizontal bars", diagonals="Diagonals of the coupling beams")
    return [dict(bars=names[k], before_t=old[k], now_t=new[k]) for k in names] + [dict(bars="Total", before_t=sum(old.values()), now_t=sum(new.values()))]


def size_rows(rows, beams, trusses, columns, walls, checks, estimate, strength):
    """The final list: one row for every member and size, with the hardest use in the linear and in the nonlinear checks."""
    best = lambda key: max((r[key], r["layout"]) for r in rows if r[key] is not None)
    linear = lambda key: "{:.3f} ({})".format(*best(key))
    floors = lambda *wanted: max((r["largest"], next(m for m in LAYOUTS if r[m] == r["largest"])) for r in beams if r["storey"] in wanted)
    seen = lambda *wanted: max((r["nonlinear_trial1"], r["nonlinear_run"]) for r in beams if r["storey"] in wanted)
    text = lambda v: "{:.3f} ({})".format(*v)
    guess = lambda *wanted: max(float(r["estimated_use"]) for r in estimate if int(float(r["storey"])) in wanted)
    history = lambda *names: text([hardest(checks, *names)[k] for k in ("use", "run")])
    count = collections.Counter(t["storey"] for t in trusses)
    out = [("Beam, main size", "1 to 11 and the rest of 12 and 25", "650 × 1,050", f"{11 * 30 + 30 - count[12] + 30 - count[25]}", "M45, Fe550", text(floors(*range(1, 12))), text(seen(*range(1, 12))), "Checked"),
           ("Beam, upper storeys", "14 to 24", "650 × 950", "330", "M45, Fe550", text(floors(*range(14, 25))), f"{guess(*range(14, 25)):.3f} estimated", "New size. Needs its own nonlinear run"),
           ("Beam, outrigger and belt floors", "12 and 13", "950 × 1,150", str(count[12] + count[13]), "M45, Fe550", text(floors(12, 13)), text(seen(12, 13)), "The beams above the braces had this size in the runs. The foot beams of storey 12 had 650 to 1,100 mm width"),
           ("Beam, cap truss floor", "25", "950 × 1,150", str(count[25]), "M45, Fe550", text(floors(25)), text(seen(25)), "Checked"),
           ("Column", "1 to 25", "1,300 × 1,300", "450", "M45, Fe550, 20 Ø36 to 12 Ø36 + 44 Ø40", linear("columns"), text(max((float(r["M45_confined_use"]), run_name(r["run"])) for r in strength if "BeamsT1_" in r["run"])), "Confined strength of the nonlinear model. The largest of all nine finished windows is {:.3f}".format(max(float(r["M45_confined_use"]) for r in strength))),
           ("Shear wall", "1 to 25", "600", "225 piers", "M45, Fe550, mesh in two curtains", linear("walls"), history("wall_shear_storey", "wall_shear_pier", "wall_aci_concrete", "wall_aci_bars", "wall_core"), "Checked"),
           ("Steel plate in the walls", "1 to 5", "55", "45 piers", "345 MPa", f"{max(p for w in walls if w['storey'] <= 5 for p in [w['plate_elastic']]):.3f}", history("plate_shear"), "Shear decides. The foot reaches yield, see the note"),
           ("Steel plate in the walls", "6 to 25", "36", "180 piers", "345 MPa", f"{max(w['plate_elastic'] for w in walls if w['storey'] > 5):.3f}", f"{max(w['plate_shear'] for w in walls if w['storey'] > 5):.3f}", "Checked"),
           ("Coupling beam", "1 to 25", "600 × 1,500", "100", "M45, Fe550, diagonals of Ø32 and Ø36, span 2.0 m", linear("coupling"), history("coupling_turn"), "Checked by its rotation in the runs"),
           ("Steel brace, inverted V", "13 and 25", "406.4 × 20 round tube", "M1 20, M3 56, M4 36, M5 112, M6 72", "345 MPa, hinged ends, no ribs", linear("braces"), history("brace_shortening", "brace_extension", "brace_fracture"), "Checked by its shortening in the runs"),
           ("Viscous damper", "13 and 25", "Cd 5,200 kN·(s/m)^0.4, α 0.4, K 362,478 kN/m", "M2 20, M4 20, M6 40", "Rated force 3,000 kN, stroke ±125 mm", "no force in ESM and MRSM", history("damper_force", "damper_stroke"), "One building run and Codex's 432 damper runs, largest 2,643.65 of 3,000 kN"),
           ("Slab", "1 to 25", "140", "", "M45", "", "", "Supported by beams on all sides")]
    return [dict(zip(("member", "storeys", "size_mm", "number", "material", "linear", "nonlinear", "state"), r)) for r in out]


def change_rows(rows, response, built):
    """Trial 3 beside Trial 1: what the smaller upper beams change in the linear checks."""
    old, out = {r["layout"]: r for r in table(EARLIER / "Result.csv")}, []
    for r in rows:
        o = old[r["layout"]]
        out.append(dict(layout=r["layout"], load_kN=r["load_kN"], load_change=r["load_kN"] / float(o["load_kN"]) - 1, T1_s=r["T1_s"], T1_change=r["T1_s"] / float(o["T1_s"]) - 1, esm_X_change=r["esm_X"] / float(o["esm_X"]) - 1,
                        esm_Y_change=r["esm_Y"] / float(o["esm_Y"]) - 1, drift_uls=r["drift_uls"], drift_before=float(o["drift_uls"]), drift_sls=r["drift_sls"], adjacent=r["adjacent"], three=r["three"]))
    return out


OPTIONS = (("Smaller beams above the braces, by the 2019 AISC research report", "No change", "The report allows smaller steel beams for slender braces. Our brace has KL/r 35, and there its rule gives the same force as today's rule, 5,752 kN"),
           ("Upper beams 650 × 900 or shallower", "Not taken", "They pass at held forces, but need about 15 % more long bars than 650 × 1,050 and leave less room for the shear of the nonlinear runs"),
           ("Beams of storey 12 as 650 × 1,050", "Not possible", "In M0 the shear is 1.37 times the limit of the section"),
           ("Braces 406.4 × 21 mm (B21)", "Not taken", "Needs 75 mm links in 74 zones of storey 25, and the brace still passes one of its reference values in Gorkha XY"),
           ("Braces 457 × 22.2 mm with 1,100 mm wide beams (Trial 2)", "Not taken", "Heavier, and no member needs it"),
           ("Plates 80/70/65/55/55/40/40 mm in storeys 1 to 7 (Review 52)", "For the supervisor", "Brings the plate reference below 1 at held forces. The present plate only just yields in storeys 1, 2 and 6 and its strains are a fifth of the limit"),
           ("Columns 193 and 199 at the roof with 28 Ø36 (Review 52)", "Not needed", "They were 3 % over only against the strength of unconfined concrete with safety factors. With the confined concrete of the nonlinear model they use 0.71"),
           ("Columns 1,400 mm square with 56 Ø40 in storeys 1 to 13 (Reviews 53 to 56)", "Not needed", "The highest use of the 1,300 mm columns in all nine finished windows is 0.75 with confined and 0.86 with plain concrete. Their axial force stays below 0.80 of the ACI limit"),
           ("M65 and M70 (Reviews 54 and 55)", "Not allowed", "M50 is the highest grade of this project"),
           ("M50 instead of M45", "Not taken", "Allowed, but it does not help. The stiffer building attracts 2.7 % more base shear, and the beams above the braces gain 0.1 % in bending"),
           ("Wall plates up to 160 mm (Review 56)", "Not taken", "The plates of 55 and 36 mm carry the whole wall shear alone with a use of 0.75. The shear of the concrete alone is over with any bars, because its limit depends on the concrete stress"),
           ("Steel links or composite coupling beams (Reviews 55 and 56)", "Not taken", "The diagonals now end inside the wall. In the finished runs the coupling beams yield as intended and turn 0.21 of their limit"),
           ("Steel box beams 950 × 1,150 mm above the braces, 90 and 60 mm plates (Review 54)", "For the supervisor", "Only needed if a buckled brace holds no force at all. The box weighs 2,256 kg/m. AISC 341-22 §F2.3 lets the brace hold 0.3 of its strength, and the concrete beams pass with it"))
CHANGED = ("Beams above the braces: 6 Ø28 on each side face instead of 3 Ø16.",
           "Beams of storeys 14 to 24: 3 Ø16 on each side face, new top and bottom bars, and closer hoops where the forces of the finished runs ask for them.",
           "Shear walls: one mesh in two curtains for all piers. Storeys 1 to 5 have Ø25 at 150 mm vertical, Ø20 at 100 mm horizontal and 6 Ø36 for each 400 mm of wall end. Storeys 6 to 25 have Ø20 at 150 mm, Ø20 at 125 mm and 6 Ø25. Before, there were 20 different sets.",
           "Coupling beams, each diagonal: 14 Ø32 in storeys 1 to 10, 10 Ø32 in storeys 11 to 17, 6 Ø36 as before in storeys 18 to 24, and 12 Ø32 in storey 25. The former Ø36 bars of the other storeys were 14 to 177 mm too long for the 2 m piers when Fe550 is counted. The strength stays within 3 %.")
OPEN = ("Trial 3 has no nonlinear run yet, because new runs are on hold. The five finished runs belong to Trial 1. The values for the smaller beams are estimates from those runs.",
        "The prepared list of 133 short runs belongs to Trial 1. If Trial 3 is chosen, it is made again for Trial 3 before anything starts.",
        "M3 and M5 have a stiffness ratio of 0.79 at storey 12, below the 0.80 of NBC 105:2025 main code §5.4.1.2, p. 33. Trial 1 has the same. The code then asks for the response spectrum method, which was used for all layouts.",
        "M4 and M6 have no finished run with the present sizes. Their dampers were checked by Codex on a reduced model with all eight earthquake pairs.",
        "The steel plate reaches yield in three storeys of the finished runs. The force formula gives 1.42 at storey 1, 1.03 at storey 2 and 1.01 at storey 6, just above the step from 55 to 36 mm. The strains decide there, and they are far inside the limits.",
        "The braces also push the beams above them along their length. The rigid floors of the model hide this force. The side bars let the beam carry it alone when both halves share it. The joints at the wall and the column still need drawings for it.",
        "The finished runs had fewer wall bars, and their strain stayed at 0.0020 where Fe550 yields at 0.00275. Stronger walls can take more shear: a test of 25 December on M1 with more wall bars gave up to 11 % more in one storey. With 11 % more, the most used pier would go from 0.75 to 0.84. A new run has to confirm it.",
        "The columns are judged with the confined strength of the nonlinear model, as ACI 318-25 Appendix A does. NBC 105:2025 gives no strength rule for these runs, so the supervisor should confirm it.",
        "The axial force of some columns passes 0.40 fck Ag, up to 1.6 times. IS 13920:2016 §7.1 sets this for design forces. It is a side reference and does not decide.",
        "The diagonals pass between the wall bars and the plate with 16 mm to spare or more. The ties of the wall ends have to be threaded around them, so this corner needs a drawing.",
        "If a buckled brace held no force at all, some beams above the braces would be over. AISC 341-22 lets it hold 0.3 of its strength, and that rule is used.",
        "Side face bars meet IS 456. ACI 318-25 would ask for about 190 mm spacing if Fe550 bars worked at two thirds of yield in daily use. This is a side reference for crack width.",
        "Connections, studs of the plates, bar splices and the anchorage at the base need drawings.")


def figures(target, beams):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from components.nonlinear_time_history.result_book import COLOURS, GRID, INK, MUTED

    plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
    fig, ax = plt.subplots(figsize=(6.8, 5.4), dpi=200)
    y = [r["storey"] for r in beams]
    ax.barh(y, [r["largest"] for r in beams], height=.62, color=COLOURS[0], label="Gravity, ESM and MRSM, highest of M0 to M6")
    ax.plot([r["nonlinear_trial1"] for r in beams], y, "o", ms=6, color=COLOURS[1], mec="white", mew=1, label="Finished nonlinear runs, Trial 1 beams")
    guess = [(float(r["estimate"]), r["storey"]) for r in beams if r["estimate"]]
    if guess:
        ax.plot(*zip(*guess), "D", ms=5.5, color=COLOURS[2], mec="white", mew=1, label="Same runs, estimate for the new sizes")
    ax.axvline(1, color=INK, lw=1)
    ax.text(1.005, 25.9, "limit", fontsize=8, color=INK, va="bottom")
    for low, high, words in ((1, 11, "650 × 1,050"), (12, 13, "950 × 1,150"), (14, 24, "650 × 950"), (25, 25, "950 × 1,150")):
        ax.annotate("", xy=(1.07, low - .4), xytext=(1.07, high + .4), arrowprops=dict(arrowstyle="-", color=MUTED, lw=1.2), annotation_clip=False)
        ax.text(1.085, (low + high) / 2, words, va="center", fontsize=8.5, color=INK)
    ax.set(xlim=(0, 1.3), ylim=(.3, 25.8), yticks=[1, 5, 10, 12, 13, 14, 20, 24, 25], xlabel="Demand over strength", ylabel="Storey", xticks=[0, .2, .4, .6, .8, 1])
    ax.grid(axis="x", color=GRID, lw=.6), ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.legend(*ax.get_legend_handles_labels(), loc="lower center", ncol=1, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, .1, 1, 1))
    fig.savefig(target / "01_Beams_By_Storey.png")
    plt.close(fig)
    return [("01_Beams_By_Storey", "Beams of every storey. All values stay below 1", target / "01_Beams_By_Storey.png")]


def sheets(data, found):
    from components.nonlinear_time_history.report_tables import Column as C, Table

    u, n, p, t = "0.000", "#,##0", "0.00%", "@"
    each = tuple(C(m, m, u) for m in LAYOUTS)
    note = "Use is demand over strength with the bars that are really in the model. 1.000 is the limit. Linear means gravity, ESM and MRSM with the NBC 105:2025 load combinations."
    make = lambda name, title, rows, *columns, note=note: Table(name, title, columns, rows, note)
    return [make("Final sizes", "Final sizes, the same in M0 to M6", data["Final_Sizes"], C("member", "Member", t), C("storeys", "Storeys", t), C("size_mm", "Size (mm)", t), C("number", "Number", t), C("material", "Material and bars", t),
                 C("linear", "Largest linear use (layout)", t), C("nonlinear", "Largest nonlinear use (run)", t), C("state", "Evidence", t), note=note + " Nonlinear values come from five finished short runs of Trial 1."),
            make("Beams by storey", "Beams of every storey", data["Beams_By_Storey"], C("storey", "Storey", "0"), C("floor", "Floor", t), C("sizes", "Beams (mm)", t), *each, C("largest", "Largest", u), C("beam", "Beam", t), C("zone", "Zone", t),
                 C("governs", "Governs", t), C("nonlinear_trial1", "Nonlinear, Trial 1 beams", u), C("nonlinear_run", "Run", t), C("estimate", "Nonlinear, estimate for the new sizes", u)),
            make("Wide beams", "Beams of the outrigger, belt and cap truss floors", data["Wide_Beams"], C("storey", "Storey", "0"), C("beam", "Beam", t), C("size", "Size (mm)", t), C("span_m", "Span (m)", "0.00"), C("clear_span_m", "Clear span (m)", "0.00"),
                 C("braces_in", "Braces below in", t), *(C(f"{z}_{k}", f"{z.capitalize()} {k}", t) for z in ("start", "middle", "end") for k in ("top", "bottom", "hoops")), C("side", "Side bars, both faces", t), C("brace_pull_shear_kN", "Shear from the brace pull (kN)", n),
                 C("bending_use", "Bending", u), C("hoop_use", "Hoops", u), C("use", "Largest", u), C("layout", "Layout", t)),
            make("Side face bars", "Side face bars of all 750 beams", data["Side_Face_Bars"], C("size", "Beam (mm)", t), C("beams", "Beams", "0"), C("side", "Bars on both faces", t), C("per_face", "Bars per face", "0"), C("area_mm2", "Area (mm²)", n), C("needed_mm2", "Needed, 0.1 % (mm²)", n),
                 C("share", "Area over web area", p), C("spacing_mm", "Largest spacing (mm)", "0"), C("spacing_limit_mm", "Limit (mm)", "0"), C("use", "Use", u), note="IS 456:2000 §26.5.1.3 and §26.5.1.7(b): beams deeper than 750 mm."),
            make("Force along beams", "Beams above the braces with the brace force along their length", data["Force_Along_Beams"], C("beam", "Beam", t), C("level_m", "Height (m)", "0.0"), C("clear_span_m", "Clear span (m)", "0.00"), C("full_along_kN", "Both braces full: force along each half (kN)", n),
                 C("full_use_beam_alone", "Use of the beam alone", u), C("buckled_pull_kN", "One brace buckled: pull down (kN)", n), C("buckled_along_kN", "Force along each half (kN)", n), C("buckled_use_without_along", "Use without the force along the beam", u), C("buckled_use_beam_alone", "Use of the beam alone, with it", u),
                 note="Hinges at both faces and at the brace joint. The horizontal force of the brace pair is shared equally by the two halves. ANSI/AISC 341-22 §F2.3, p. 9.1-69."),
            make("Recorded brace forces", "Force along the beams in the finished runs", data["Recorded_Brace_Forces"], C("run", "Run", t), C("along_kN", "Along each half (kN)", n), C("level_m", "Height (m)", "0.0"), C("force_one_kN", "One brace (kN)", n), C("force_other_kN", "Other brace (kN)", n),
                 C("largest_tension_kN", "Largest tension (kN)", n), C("largest_compression_kN", "Largest compression (kN)", n), note="Tension is positive. The rigid floor of the model takes this force, so the beams of the runs do not show it."),
            make("Columns by storey", "Columns of every storey", data["Columns_By_Storey"], C("storey", "Storey", "0"), C("size", "Size (mm)", t), C("columns", "Number", "0"), C("bars", "Bars", t), *each, C("largest", "Largest", u), C("joint", "Joints", u),
                 C("shear", "Nonlinear shear", u), C("strain", "Nonlinear core strain", u), C("axial", "Side value: axial force, IS 13920", u)),
            make("Concrete strength", "Plain and confined concrete in the nonlinear model", data["Concrete_Strength"], C("element", "Member", t), C("grade", "Grade", t), C("plain_MPa", "Plain, 0.8 fck (MPa)", "0.0"), C("confined_low_MPa", "Confined, lowest (MPa)", "0.0"),
                 C("confined_high_MPa", "Confined, highest (MPa)", "0.0"), note="Mander et al. 1988. Confinement counts only inside the hoops. The cover stays plain. The lowest beam value is in the 650 × 1,050 beams, whose hoops are up to 300 mm apart."),
            make("Column strength", "Columns of the nine finished windows, by three measures", data["Column_Strength"], C("run", "Run", t), C("ends", "Column ends", "0"), C("design_use", "Design strength, plain concrete with safety factors", u), C("over_design_use", "Over", "0"),
                 C("M45_plain_use", "Plain concrete, no factors", u), C("M45_confined_use", "Confined concrete", u), C("over_M45_confined_use", "Over (confined)", "0"), C("axial_use", "Axial force over 0.80 P0", u),
                 note="The nonlinear model has confined concrete, so its forces are compared with the confined strength. ACI 318-25 §A.7.2.2(c), p. 624, judges the moment of well tied columns by deformation, and that check stays. Both moments are added in a straight line, which is on the safe side. Runs named L5R40 and B21 have the same columns but other beams or braces."),
            make("Column ends", "Column ends above 80 % of the design strength", data["Column_Ends"], C("run", "Run", t), C("column", "Column", t), C("storey", "Storey", "0"), C("end", "End", t), C("cage", "Bars", t), C("record_s", "Record time (s)", "0.000"), C("axial_kN", "Axial force (kN)", n),
                 C("My_kNm", "My (kNm)", n), C("Mz_kNm", "Mz (kNm)", n), C("design_use", "Design strength", u), C("M45_plain_use", "Plain concrete", u), C("M45_confined_use", "Confined concrete", u), note="The forces belong to the instant with the largest design use."),
            make("M45 and M50", "What the highest grade M50 would change", data["Grades"], C("item", "Item", t), C("M45", "M45", "General"), C("M50", "M50", "General"), C("change", "Change", "0.0%"), note="No building was solved with M50. The base shear follows the period, which falls with the square root of the stiffness."),
            make("Wall steel", "Steel of the walls and coupling beams (t)", data["Wall_Steel"], C("bars", "Bars", t), C("before_t", "Before (t)", "0.0"), C("now_t", "Now (t)", "0.0"), note="Laps and hoops are not included."),
            make("Walls by storey", "Shear walls and steel plates of every storey", data["Walls_By_Storey"], C("storey", "Storey", "0"), C("wall_mm", "Wall (mm)", "0"), C("plate_mm", "Plate (mm)", t), C("piers", "Piers", "0"), C("web", "Web bars, each face", t),
                 C("horizontal", "Horizontal bars, each face", t), C("ends", "Wall ends, both faces together", t), C("diagonals", "Each diagonal of the coupling beams", t), *each, C("largest", "Largest", u), C("plate_elastic", "Plate, linear", u), C("nonlinear", "Nonlinear", u), C("nonlinear_run", "Run", t), C("plate_shear", "Plate shear, nonlinear", u),
                 C("plate_reference", "Side value: plate N + M + V", u)),
            make("Layouts", "Linear results of the seven layouts", data["Layouts"], C("layout", "Layout", t), C("system", "Outrigger system", t), C("steel_legs", "Braces", "0"), C("dampers", "Dampers", "0"), C("load_kN", "Load 1.0D + 1.0L (kN)", n), C("T1_s", "First period (s)", u),
                 C("rayleigh_X", "Rayleigh period X (s)", u), C("rayleigh_Y", "Rayleigh period Y (s)", u), C("esm_X", "ESM base shear X (kN)", n), C("esm_Y", "ESM base shear Y (kN)", n), C("mrsm_X", "MRSM base shear X (kN)", n), C("mrsm_Y", "MRSM base shear Y (kN)", n),
                 C("drift_uls", "Drift ULS (limit 2.5 %)", p), C("drift_sls", "Drift SLS (limit 0.6 %)", p), *(C(k, label, u) for k, label, *_ in layouts_report.KINDS), C("over", "Members over", "0"), C("verdict", "Result", t)),
            make("Change", "Trial 3 against Trial 1", data["Change"], C("layout", "Layout", t), C("load_kN", "Load (kN)", n), C("load_change", "Change of load", p), C("T1_s", "First period (s)", u), C("T1_change", "Change of period", p), C("esm_X_change", "Change of base shear X", p),
                 C("esm_Y_change", "Change of base shear Y", p), C("drift_uls", "Drift ULS", p), C("drift_before", "Drift ULS, Trial 1", p), C("drift_sls", "Drift SLS", p), C("adjacent", "Lowest stiffness ratio (0.70)", u), C("three", "Lowest stiffness over three above (0.80)", u), note=""),
            make("Nonlinear runs", "Checks of the five finished runs", data["Nonlinear_Runs"], C("run", "Run", t), C("member_kind", "Member", t), C("title", "Check", t), C("demand", "Demand", "0.0000"), C("limit", "Limit", "0.0000"), C("unit", "Unit", t), C("use", "Use", u),
                 C("storey", "Storey", t), C("member", "Member name", t), C("counts", "Counts", t), C("basis", "Basis", t), note="Side values are shown for information. They do not decide."),
            make("Options", "Other sizes that were looked at", data["Options"], C("option", "Option", t), C("decision", "Decision", t), C("reason", "Reason", t), note=""),
            make("Beam zones", "Use of every beam zone", layouts_report.by_member(found, "beams_present_bars", "beam", "zone", "z_m"), C("beam", "Beam", t), C("zone", "Zone", t), C("z_m", "Height (m)", "0.0"), *each, C("largest", "Largest", u)),
            make("Sources", "Codes, documentation and papers", [dict(zip(("source", "place", "used", "link"), s)) for s in USED], C("source", "Source", t), C("place", "Clause, table and page", t), C("used", "Used for", t), C("link", "Link", t), note="")]


def word(path, data, pictures):
    from components.nonlinear_time_history.run_report import _Word

    w, rows, sizes = _Word(dict(tables={}), pictures), data["Layouts"], data["Final_Sizes"]
    over = sum(r["over"] for r in rows)
    guess = max(float(r["estimate"]) for r in data["Beams_By_Storey"] if r["estimate"])
    w.text("Final member sizes for M0 to M6", "Title")
    w.text("Trial 3, 30 December 2026. One list for all layouts, with the evidence behind every size.")
    w.heading("Result")
    w.bullets([("Every member passes gravity, the equivalent static method and the response spectrum method in all seven layouts." if not over else f"{over} members are still over in the linear checks."),
               "The beams of storeys 14 to 24 are now 650 × 950 mm instead of 650 × 1,050 mm. All wide beams have one size, 950 × 1,150 mm.",
               f"The five finished nonlinear runs belong to Trial 1, and all their deciding checks are inside the limits. With their forces the new beams reach {guess:.2f} of their strength. This is an estimate, not a run."])
    w.table("Final sizes in mm", ("Member", "Storeys", "Size", "Number", "Largest linear use", "Largest nonlinear use"), [tuple(r[k] for k in ("member", "storeys", "size_mm", "number", "linear", "nonlinear")) for r in sizes], widths=(1.4, .9, 1.3, 1.1, 1.1, 1.3), words=(0, 1, 2, 3, 4, 5))
    w.text("A use of 1.000 is the limit. The name in brackets is the layout or the run with the largest use.")
    w.heading("Beams")
    w.figure("01_Beams_By_Storey")
    wide = data["Wide_Beams"]
    pull = max(r["brace_pull_shear_kN"] for r in wide if r["brace_pull_shear_kN"])
    clear = min(r["clear_span_m"] for r in wide if r["clear_span_m"])
    w.bullets([f"Outrigger, belt and cap floors: when one brace of a pair buckles, the other pulls the beam down. This gives up to {pull:,.0f} kN of shear, ANSI/AISC 341-22 §F2.3(b), p. 9.1-69. It sets the width of 950 mm and the hoops.",
               f"The shortest clear span above a brace is {clear:.2f} m. NBC 105:2025 Annex A §4.1.1(c), p. 60, allows a depth of a quarter of it, {250 * clear:,.0f} mm. The depth of 1,150 mm fits.",
               "Storey 12 is the foot of the outrigger braces. In M0 the frame alone bends these beams most, so all layouts have the wide beam there."])
    along, seen, side = data["Force_Along_Beams"], data["Recorded_Brace_Forces"], data["Side_Face_Bars"]
    w.bullets([f"The braces also push the beam along its length, up to {along[0]['full_along_kN']:,.0f} kN in each half when both braces reach their strength. The finished runs reached {max(float(r['along_kN']) for r in seen):,.0f} kN. "
               f"With 6 Ø28 on each side face the beam alone carries it together with the pull, use {max(r['buckled_use_beam_alone'] for r in along):.2f}."])
    w.table("Side face bars, IS 456:2000 §26.5.1.3", ("Beam", "Number", "Bars per face", "Area / needed (mm²)", "Spacing / limit (mm)"), [(r["size"], str(r["beams"]), r["side"].replace(f"{2 * r['per_face']} ", f"{r['per_face']} ", 1), f"{r['area_mm2']:,.0f} / {r['needed_mm2']:,.0f}", f"{r['spacing_mm']:.0f} / {r['spacing_limit_mm']:.0f}") for r in side], widths=(1.2, .9, 1.2, 1.7, 1.7))
    w.table("Wide beams by floor", ("Storey", "Beams", "Largest bending", "Largest hoops"), [(str(s), str(sum(r["storey"] == s for r in wide)), f"{max(r['bending_use'] for r in wide if r['storey'] == s):.3f}", f"{max(r['hoop_use'] for r in wide if r['storey'] == s):.3f}") for s in (12, 13, 25)], widths=(1, 1, 1.6, 1.6))
    strong, ends, concrete = data["Column_Strength"], data["Column_Ends"], {r["element"]: r for r in data["Concrete_Strength"]}
    peak = lambda k: max(float(r[k]) for r in strong)
    w.heading("Concrete strength in the nonlinear runs")
    w.bullets([f"The grade is the unconfined strength. Inside the hoops the concrete is stronger, and the nonlinear model uses that: {concrete['Columns']['confined_low_MPa']:.0f} to {concrete['Columns']['confined_high_MPa']:.0f} MPa in the columns instead of 36 MPa (0.8 of the cube strength 45).",
               f"Earlier texts compared some column forces of the runs with the design strength of unconfined concrete and found up to {peak('design_use'):.2f}. With the confined strength the highest use of all 450 columns in nine finished windows is {peak('M45_confined_use'):.2f}, and no column is over.",
               "M50 is the highest grade allowed. M45 is enough: M50 would raise the base shear by 2.7 % and the bending strength of the beams above the braces by 0.1 %.",
               "Hoops do not raise the wall shear that a code allows for concrete. There the steel plate carries the shear."])
    w.table("Columns in the finished windows", ("Run", "Design strength", "Plain concrete", "Confined", "Over", "Axial force"), [(r["run"].replace("OutriggerBeams", "").replace("_ULS_1", "").replace("_", " ").replace("-", " "), *(f"{float(r[k]):.2f}" for k in ("design_use", "M45_plain_use", "M45_confined_use")), f"{r['over_M45_confined_use']:.0f}", f"{float(r['axial_use']):.2f}") for r in strong], widths=(2.4, 1, 1, .9, .6, 1), words=(0,))
    w.text("T1 is Trial 1. L5R40 and B21 are earlier buildings with the same columns. A value above 1.00 is over. The axial force is compared with 0.80 P0 of ACI 318-25 §22.4.2, p. 440.")
    w.heading("Walls and coupling beams")
    w.table("Wall mesh in two curtains, the same in all piers and layouts", ("Storeys", "Vertical, each face", "Horizontal, each face", "Wall ends, each 400 mm", "Plate"), [
        (label, *("Ø{:.0f} at {:.0f}".format(*b[k]) for k in ("web", "horizontal")), "{} Ø{:.0f}, half on each face".format(*b["ends"]), plate) for label, b, plate in zip(("1 to 5", "6 to 25"), common_wall_bars.BANDS, ("55 mm", "36 mm"))], widths=(.8, 1.4, 1.5, 2, .8), words=(0, 1, 2, 3, 4))
    steel = data["Wall_Steel"][-1]
    fits = [common_wall_bars.fit(b)["end_from_opening_mm"] for b in json.loads((HERE / "Tables/WallAndHeader.json").read_bytes())["coupling_beams"]]
    w.bullets([f"The largest wall use falls from 0.998 to {max(r['largest'] for r in data['Walls_By_Storey']):.3f}. The bars of walls and diagonals grow from {steel['before_t']:.0f} to {steel['now_t']:.0f} t. The thickest wall bar is Ø36: Ø40 would leave more than 6 % steel beside a door, NBC 105:2025 Annex A §5.3(4), p. 78.",
               "Review 55 gives 1.47 for the shear of the concrete alone. More bars cannot lower it, because the limit is a stress in the concrete. The steel plate alone carries the whole shear of a pier, use 0.75 in the finished runs. The two strengths are never added.",
               f"The diagonals of the coupling beams need {min(fits):,.0f} to {max(fits):,.0f} mm beside the door, and the pier has 2,000 mm. This counts 59.4 bar diameters for Fe550, NBC 105:2025 Annex A Table 4.3, p. 74, and §5.5(3), p. 79. In nonlinear runs these beams are meant to yield, so their rotation decides: 0.21 of the limit, ACI 318-25 §A.7.2.2(b), p. 624."])
    w.heading("Bars that changed against Trial 1")
    w.bullets(list(CHANGED))
    w.heading("The seven layouts")
    w.table("Linear results", ("", *(r["layout"] for r in rows)), [(label, *(show(r) for r in rows)) for label, show in (
        ("Braces / dampers", lambda r: f"{r['steel_legs']:.0f} / {r['dampers']:.0f}"), ("First period (s)", lambda r: f"{r['T1_s']:.3f}"), ("Drift ULS, limit 2.5 %", lambda r: f"{r['drift_uls']:.2%}"), ("Drift SLS, limit 0.6 %", lambda r: f"{r['drift_sls']:.2%}"),
        *((f"Use, {label[0].lower()}{label[1:]}", lambda r, k=k: "none" if r[k] is None else f"{r[k]:.3f}") for k, label, *_ in layouts_report.KINDS), ("Over", lambda r: f"{r['over']:.0f}"))], widths=(1.7, *[.78] * len(rows)))
    change = data["Change"]
    w.text(f"Against Trial 1 the building is {-min(r['load_change'] for r in change):.1%} lighter, the first period grows by up to {max(r['T1_change'] for r in change):.1%} and the base shear changes by less than {max(abs(r[k]) for r in change for k in ('esm_X_change', 'esm_Y_change')) + 5e-4:.1%}.")
    w.heading("Other sizes that were looked at")
    w.table("Options", ("Option", "Decision", "Reason"), [tuple(r.values()) for r in data["Options"]], widths=(2.3, 1.2, 3.6), words=(0, 1, 2))
    w.heading("Still open")
    w.bullets(list(OPEN))
    w.heading("Sources")
    w.table("Codes, documentation and papers", ("Source", "Place", "Used for"), [s[:3] for s in USED], widths=(2.2, 2, 3), words=(0, 1, 2))
    w.doc.save(str(path))


def main(outputs, source, estimate, along, recorded, target, columns_checked):
    from components.nonlinear_time_history.record_demands import _workbook

    root, found, response, built = load(outputs, source)
    checks, storeys = nonlinear()
    with estimate.open(encoding="utf-8", newline="") as f:
        guess = list(csv.DictReader(f))
    cages = json.loads(gzip.decompress((outputs / members.CAGES).read_bytes()))["columns"]
    for result in found.values():
        result["joints"] = result["joints_present_bars"]                                          # the joints with the bars that are really there
    rows = layouts_report.layout_rows(found, response, built, "T3")
    beams, trusses, columns, walls = beam_floors(found, storeys, guess), truss_beams(found, source / "Tables"), column_floors(found, storeys, cages), wall_floors(found, storeys, source / "Tables")
    level = {r["pier"]: r for r in found["M0"]["walls_present_bars"]}
    for w in walls:
        names = {p for p, r in level.items() if storey_of(r["z_m"] + (4 if r["z_m"] < 47 or 51 < r["z_m"] < 95 else 3.8)) == w["storey"]}
        w["plate_elastic"] = max(r["plate_use"] for result in found.values() for r in result["walls_present_bars"] if r["pier"] in names)
    data = dict(Final_Sizes=size_rows(rows, beams, trusses, columns, walls, checks, guess, table(columns_checked / "Runs.csv")), Beams_By_Storey=beams, Wide_Beams=trusses, Columns_By_Storey=columns, Walls_By_Storey=walls, Layouts=rows, Change=change_rows(rows, response, built),
                Side_Face_Bars=side_rows(source / "Tables"), Force_Along_Beams=[dict({k: float(v) for k, v in r.items() if k != "beam"}, beam=r["beam"]) for r in table(along)], Recorded_Brace_Forces=table(recorded),
                Nonlinear_Runs=checks, Concrete_Strength=concrete_rows(), Column_Strength=table(columns_checked / "Runs.csv"), Column_Ends=table(columns_checked / "Columns_above_80_percent.csv"),
                Grades=table(columns_checked / "Grades.csv"), Wall_Steel=steel_rows(source / "Tables"), Options=[dict(zip(("option", "decision", "reason"), o)) for o in OPTIONS])
    target.mkdir(parents=True, exist_ok=True)
    pictures = figures(target, beams)
    _workbook(target / "Final_Sizes_M0-M6.xlsx", sheets(data, found))
    word(target / "Final_Sizes_M0-M6.docx", data, pictures)
    for name, table_rows in data.items():
        members.write(target / f"{name}.csv", table_rows)
    return data


if __name__ == "__main__":
    for line in main(*(Path(v).resolve() for v in sys.argv[1:8]))["Final_Sizes"]:
        print(" | ".join(str(v) for v in line.values()))
