"""Check every member of the present M5 building and of both trials under gravity, ESM and MRSM. It reads saved forces.
Only the frame alone under 25 % of the base shear is solved here, as NBC 105 asks for a dual system.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/check_trials.py <outputs folder> <result folder>

[REF NBC105-2025 Annex A 4, printed pp. 60-74, and Annex B 6, printed pp. 93-94; ANSI/AISC 341-22 F2.3(b), printed p. 9.1-69; README.md beside this file]
"""
import csv
import gzip
import itertools
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
MODEL = "OpenSees_Complete_Model_Data_V118.json"
SHARE = .3                                              # of the expected compression strength, AISC 341-22 F2.3
LEVELS = {51.8: 13, 99.6: 25}
CAGES = "Study33/Cages/M5/FrameSections.json.gz"         # column bars of the present building
DIAGONALS = ROOT / "docs/validation/20261229_REVIEW40/Frames/Tables/WallAndHeader.json"


KINDS = "beams columns joints walls coupling_beams braces beams_present_bars columns_present_bars walls_present_bars walls_raised_bars coupling_beams_present_bars joints_present_bars".split()
PRESENT = "Study40/Frames/Tables"                        # beam and wall bars of the present building
COMMON = "OutriggerBeams/T1/Nonlinear/Adapter/Tables"     # the bars of Trial 1, the same in every layout


def cases(outputs):
    return {"Present": outputs / "Study40/Lower5/Cases/M5", "T1": outputs / "OutriggerBeams/T1/Cases/M5", "T2": outputs / "OutriggerBeams/T2/Cases/M5",
            **{f"{t}_M{i}": outputs / f"OutriggerBeams/{t}/Cases/M{i}" for t in ("T1", "T3") for i in range(7)},
            "Codex_A": outputs / "Study46/BuildPair/EA/A/Cases/M5", "Codex_B": outputs / "Study46/BuildPair/EA/B/Cases/M5"}


def held_columns(payload, actions, place, cages):
    """Bending with axial force of each column with the bars it has now. [REF NBC105-2025 Annex A 4.2, printed p. 65]"""
    import numpy as np
    from types import SimpleNamespace
    from components.nbc105 import rc_section_design as rc

    curves, out = {}, []
    for row in cages:
        bars = [(row["size_mm"] / 2 + y, rc.bar_area(d)) for _, y, d in row["section_bar_centres_mm"]]
        if row["cage"] not in curves:
            curves[row["cage"]] = SimpleNamespace(area=row["steel_mm2"], curve=rc.interaction(row["size_mm"], row["size_mm"], bars, 45., 550.))
        cage, at, worst = curves[row["cage"]], place[row["segment"]], (0., "")
        for k, name in enumerate(actions.names):
            signs = np.array([(-1,) * 3, (1,) * 3] if actions.signed[k] else list(itertools.product((-1, 1), repeat=3)))
            force = actions.frame_g[k, at][:, None, [0, 4, 5]] + actions.frame_e[k, at][:, None, [0, 4, 5]] * signs
            use = rc.column_use(cage, -force[..., 0], force[..., 1], force[..., 2], size=row["size_mm"], edge=56, fck=45, fy=550,
                                height_mm=1e3 * payload["frames"][row["segment"]]["length"], curve=cage.curve)
            worst = max(worst, (float(use.max()), name))
        out.append(dict(column=row["column"], storey=row["storey"], cage=row["cage"], use=worst[0], case=worst[1], reason="" if worst[0] <= 1 else "PRESENT_BARS_TOO_SMALL"))
    return out


def more_shear(row, capacity):
    """Shear in kN above the one that gave the hoops, when the bars that are really there raise the capacity shear.

    Above a brace the pull usually gives the hoops. That shear follows from equilibrium and does not grow with the bars. [REF NBC105-2025 Annex B 6.1, printed p. 93]
    """
    known = max(row["V_analysis_kN"], row["V_capacity_kN"], row.get("V_brace_pull_kN") or 0.)
    return max(capacity - known, 0.)


def installed_zones(spans, table):
    """The spans with the zones of the bars that are really there.

    The common bars of a beam change where the beam with a brace needs it. A layout without that brace has only two zones, and would check its end bars up to midspan.
    """
    kind = {(r["member"], i): r["zone"] for r in table if r["kind"] == "BEAM" for i in json.loads(r["indices"])}
    try:
        return [dict(span, zones=[kind[span["beam"], i] for i in span["segments"]]) for span in spans]
    except KeyError as exc:
        raise ValueError(f"Beam {exc.args[0][0]}: the bars have other pieces.") from exc


def resized(beams, folder):
    """The beams whose bars in the table belong to another size."""
    table = lambda name: csv.DictReader((folder / name).open(encoding="utf-8-sig", newline=""))
    size = {r["id"]: (float(r["width_mm"]), float(r["depth_mm"])) for r in table("Sections.csv") if r["kind"] == "BEAM"}
    now = {b["beam"]: (b["width_mm"], b["depth_mm"]) for b in beams}
    return {r["member"] for r in table("Map.csv") if r["kind"] == "BEAM" and any(abs(a - b) > 1e-6 for a, b in zip(size[r["matched_id"]], now[r["member"]]))}


def sharing(beams, name, pieces):
    """The designed zones of a beam that hold at least one of these pieces."""
    return [b for b in beams if b["beam"] == name and set(b["segments"]) & set(pieces)]


def held_beams(payload, actions, place, beams, changed, apex, folder):
    """Beams that keep their size, with the bars they have now: bending with axial force and torsion, and hoops.

    Stronger bars also raise the shear that goes with yielding at both ends, so that shear is taken from the bars that are really there.
    [REF NBC105-2025 Annex A 4.1.2-4.1.3, printed pp. 60-64; IS 456:2000 38.1, 39.1 and 41.4.2]
    """
    import numpy as np
    from components.nbc105 import rc_section_design as rc, reinforcement_design as rd

    table = lambda name: csv.DictReader((folder / name).open(encoding="utf-8-sig", newline=""))
    cages = {r["id"]: r for r in table("Sections.csv")}
    cages = {(r["member"], r["zone"]): cages[r["matched_id"]] for r in table("Map.csv") if r["kind"] == "BEAM"}
    design, curves, out, of = {(b["beam"], b["zone"]): b for b in beams}, {}, [], {}
    for b in beams:
        of.setdefault(b["beam"], []).append(b)
    for span in installed_zones(rd.beam_zones(payload, apex), table("Map.csv")):
        name = span["beam"]
        if name in changed:
            continue
        clear, strong = span["end_m"] - span["start_m"] - sum(h or 0. for h in span["half_width_m"]), {}
        rows = {kind: sharing(of[name], name, [i for i, z in zip(span["segments"], span["zones"]) if z == kind]) for kind in dict.fromkeys(span["zones"])}
        for kind in dict.fromkeys(span["zones"]):
            row, cage = rows[kind][0], cages[name, kind]
            b, d = float(cage["width_mm"]), float(cage["depth_mm"])
            if (b, d) != (row["width_mm"], row["depth_mm"]):
                raise ValueError(f"{name} {kind}: the present bars belong to another size.")
            if cage["id"] not in curves:
                bars = [(z, area) for _, z, area in json.loads(cage["fibres_y_z_mm_area_mm2"])]
                curves[cage["id"]] = [rc.interaction(b, d, [(d / 2 + side * z, area) for z, area in bars], 45., 550.) for side in (1, -1)]
            strong[kind] = [float(rc.moment_capacity(c, 0.)) for c in curves[cage["id"]]]              # hogging, sagging
        sway = lambda ends: rc.OVERSTRENGTH * max(ends[0][1] + ends[1][0], ends[0][0] + ends[1][1]) / clear
        for kind in dict.fromkeys(span["zones"]):
            row, cage = rows[kind][0], cages[name, kind]
            values, where = rd.zone_actions(payload, actions, place, span, kind)
            n, m, twist = -values[:, 0], values[:, 1], rc.torsion_moment(values[:, 2], row["width_mm"], row["depth_mm"])
            bend = [rc.use(np.maximum(need, 0.), rc.moment_capacity(c, n)) for need, c in zip((m + twist, twist - m), curves[cage["id"]], strict=True)]
            more = 0.
            if {"START", "END"} <= set(strong):
                more = sway([strong["START"], strong["END"]]) - sway([[design[name, k][f"Mr_{w}_kNm"] for w in ("hogging", "sagging")] for k in ("START", "END")])
            needed = max(r["hoops"]["needed_mm2_per_m"] + rd.MESH_SHEAR * more_shear(r, r["V_capacity_kN"] + more) * 1e6 / (.87 * 550 * (r["depth_mm"] - 80)) for r in rows[kind])
            given = int(float(cage["legs_y"])) * rc.bar_area(float(cage["link_mm"])) / float(cage["pitch_mm"]) * 1e3
            worst = max(range(2), key=lambda k: bend[k].max())
            flexure, hoop = float(bend[worst].max()), needed / given
            out.append(dict(beam=name, zone=kind, z_m=row["z_m"], cage=cage["id"], bending_use=flexure, hoop_use=hoop, use=max(flexure, hoop), case=actions.names[where[int(bend[worst].argmax())]],
                            reason=";".join(v for v, over in (("PRESENT_BARS_TOO_SMALL", flexure > 1), ("PRESENT_HOOPS_TOO_SMALL", hoop > 1)) if over)))
    return out


def installed_ends(payload, beams, apex, folder):
    """The end zones of every beam with the strength and steel area of the bars that are really there."""
    from components.nbc105 import rc_section_design as rc, reinforcement_design as rd

    table = lambda name: list(csv.DictReader((folder / name).open(encoding="utf-8-sig", newline="")))
    held, places, of, curves, out = {r["id"]: r for r in table("Sections.csv")}, table("Map.csv"), {}, {}, []
    cages = {(r["member"], r["zone"]): held[r["matched_id"]] for r in places if r["kind"] == "BEAM"}
    for b in beams:
        of.setdefault(b["beam"], []).append(b)
    for span in installed_zones(rd.beam_zones(payload, apex), places):
        for kind in {"START", "END"} & set(span["zones"]):
            cage, pieces = cages[span["beam"], kind], [i for i, z in zip(span["segments"], span["zones"]) if z == kind]
            b, d = float(cage["width_mm"]), float(cage["depth_mm"])
            row = sharing(of[span["beam"]], span["beam"], pieces)[0]
            if (b, d) != (row["width_mm"], row["depth_mm"]):
                raise ValueError(f"{span['beam']} {kind}: the present bars belong to another size.")
            bars = [(z, area) for _, z, area in json.loads(cage["fibres_y_z_mm_area_mm2"])]
            if cage["id"] not in curves:
                curves[cage["id"]] = [float(rc.moment_capacity(rc.interaction(b, d, [(d / 2 + side * z, area) for z, area in bars], 45., 550.), 0.)) for side in (1, -1)]
            hogging, sagging = curves[cage["id"]]                      # bars nearer the middle than 0.3 of the depth stand at the sides
            out.append(dict(row, zone=kind, segments=pieces, Mr_hogging_kNm=hogging, Mr_sagging_kNm=sagging,
                            top_mm2=sum(a for z, a in bars if z > .3 * d), bottom_mm2=sum(a for z, a in bars if z < -.3 * d)))
    return out


def installed_joints(payload, actions, place, ends, cages):
    """Strong columns and joint shear with the bars that are really there, beside the check of each design alone.

    One set of bars for all layouts makes many beams stronger than one layout asks for. The columns and joints must carry that strength.
    [REF NBC105-2025 Annex A 4.4.1.2 and 4.4.4, printed pp. 70-74]
    """
    import numpy as np
    from components.nbc105 import rc_section_design as rc, reinforcement_design as rd

    joints, curves, stacks, out = rd._joints(payload, ends), {}, {}, []
    shaken = [k for k, name in enumerate(actions.names) if not name.endswith("ULS_GRAVITY")]
    for row in cages:
        if row["cage"] not in curves:
            curves[row["cage"]] = rc.interaction(row["size_mm"], row["size_mm"], [(row["size_mm"] / 2 + y, rc.bar_area(d)) for _, y, d in row["section_bar_centres_mm"]], 45., 550.)
        values, where = actions.sets("frame", place[row["segment"]], [0, 4, 5])
        strength = float(np.nan_to_num(rc.moment_capacity(curves[row["cage"]], -values[np.isin(where, shaken), 0])).min())
        stacks.setdefault((round(row["x_m"], 4), round(row["y_m"], 4)), {})[row["storey"]] = dict(row, strength=strength)
    for (x, y), stack in stacks.items():
        for storey, row in sorted(stack.items()):
            frame, above, node = payload["frames"][row["segment"]], stack.get(storey + 1), payload["frames"][row["segment"]]["nodes"][1]
            faces = sum(len(s) for s in joints.get(node, {}).values())
            for axis, sides in joints.get(node, {}).items():
                need, total = rd._beam_sum(sides), row["strength"] + (above["strength"] if above else 0.)
                width = min(max(s["width_mm"] for s in sides.values()), row["size_mm"])
                supply = {4: 1.5, 3: 1.2}.get(faces, 1.) * width * row["size_mm"] * math.sqrt(45.) / 1e3
                tension = max(sides[s]["top_mm2"] + (sides[-s]["bottom_mm2"] if -s in sides else 0.) for s in sides)
                demand, hoops = 1.25 * 550 * tension / 1e3 - rc.OVERSTRENGTH * need / frame["length"], row["hoops"]
                steel = max(demand - supply, 0.) * 1e3 / 550
                given = math.floor(min(s["depth_mm"] for s in sides.values()) / hoops["spacing_mm"]) * hoops["legs"] * rc.bar_area(hoops["hoop_mm"])
                out.append(dict(node=node, column=row["column"], storey=storey, x_m=x, y_m=y, z_m=float(payload["nodes"][str(node)][2]), direction="XY"[axis], beam_faces=faces, column_moment_kNm=total,
                                beam_moment_kNm=need, ratio=total / need, needed=rc.COLUMN_BEAM_RATIO, roof=above is None,
                                strong_column="WAIVED_AT_ROOF" if above is None else "PASS" if total > rc.COLUMN_BEAM_RATIO * need else "FAIL", joint_shear_kN=demand, joint_strength_kN=supply,
                                joint_steel_needed_mm2=steel, joint_steel_provided_mm2=given, joint_shear="PASS" if steel <= given else "FAIL"))
    return out


def held_walls(actions, bars, **options):
    """Wall piers with the bars they have now, through the same checks as the design. The horizontal bars are compared with the steel that is needed."""
    from unittest.mock import patch
    from components.nbc105 import reinforcement_design as rd

    stacks = {}
    for row in actions.walls:
        if row["kind"] == "PIER":
            plane, _, extent = row["member"].split("_", 2)
            stacks.setdefault((plane, extent), {}).setdefault(row["member"], float(row["z_low_m"]))
    order = [name for storeys in stacks.values() for _, name in sorted((low, name) for name, low in storeys.items())]
    menu = []
    for name in order:
        w = bars[name]
        edge = w["end_ratio"] if w["end_bars"] else w["web_ratio"]
        steel = w["thickness_mm"] * (w["web_ratio"] * (w["length_mm"] - 2 * w["end_zone_mm"]) + 2 * edge * w["end_zone_mm"])
        menu.append((name, ((steel, tuple(w["web_bars"]), w["web_ratio"], (*w["end_bars"], edge) if w["end_bars"] else None, edge),)))
    turn = iter(menu)
    with patch.object(rd.rc, "wall_choices", lambda *_, **__: next(turn)[1]):
        out = rd.design_walls(actions, **options)
    for (name, ((_, web, *_rest),)), row in zip(menu, out, strict=True):
        if row["pier"] != name or tuple(row["web_bars"]) != web:
            raise ValueError(f"{name}: the bars reached another pier.")
        row["horizontal_use"] = row["horizontal_needed_mm2_per_m"] / (bars[name]["horizontal_ratio"] * row["thickness_mm"] * 1e3)
        row["use"] = max(row["use"], row["horizontal_use"])
        if row["horizontal_use"] > 1:
            row["reason"] = ";".join(v for v in (row["reason"], "PRESENT_HORIZONTAL_BARS_TOO_SMALL") if v)
    return out


def raised_walls(actions, bars, rounds=8):
    """The present wall bars with more bars only in the piers that need them. No size changes. Returns the bars, the changed piers and the check.

    A pier keeps its end bars. Its web bars go up one step of the design table at a time, its horizontal bars to the size the check asks for.
    The web bars of a pier are never less than those of the pier above, so that every bar can run down. [REF NBC105-2025 Annex A 5.1-5.8, printed pp. 76-80]
    """
    from components.nbc105 import rc_section_design as rc

    bars, changed = {k: dict(v) for k, v in bars.items()}, {}
    for _ in range(rounds):
        out, step = held_walls(actions, bars), {}
        for row in out:
            wall = bars[row["pier"]]
            if row["horizontal_use"] > 1:
                step.setdefault(row["pier"], {}).update(horizontal_bars=row["horizontal_bars"], horizontal_ratio=row["horizontal_ratio"])
            if set(row["reason"].split(";")) - {"", "PRESENT_HORIZONTAL_BARS_TOO_SMALL"}:
                steps = sorted({(rc.web_ratio(b, wall["thickness_mm"]), tuple(b)) for b in rc.WEB_BARS})
                ratio, chosen = next(v for v in steps if v[0] > wall["web_ratio"] * 1.0001)
                step.setdefault(row["pier"], {}).update(web_bars=list(chosen), web_ratio=ratio)
        if not step:
            return bars, changed, out
        for name, values in step.items():
            bars[name].update(values)
            changed.setdefault(name, {}).update(values)
        for name in sorted(step, key=lambda k: -bars[k]["z_m"]):                       # down from the changed pier to the first one with enough
            for wall in sorted((w for w in bars.values() if w["stack"] == bars[name]["stack"] and w["z_m"] < bars[name]["z_m"]), key=lambda w: -w["z_m"]):
                if "web_bars" not in step[name] or wall["web_ratio"] >= bars[name]["web_ratio"] * .9999:
                    break
                values = dict(web_bars=bars[name]["web_bars"], web_ratio=bars[name]["web_ratio"])
                wall.update(values)
                changed.setdefault(wall["pier"], {}).update(values)
    raise ValueError("The wall bars did not settle.")


def most_bars(bars, asked):
    """One set of wall bars for all layouts: each pier takes the most that any layout asks for. The input stays as it is."""
    out = {k: dict(v) for k, v in bars.items()}
    for changes in asked:
        for pier, values in changes.items():
            for kind in ("web", "horizontal"):
                if values.get(f"{kind}_ratio", 0.) > out[pier][f"{kind}_ratio"]:
                    out[pier].update({f"{kind}_bars": values[f"{kind}_bars"], f"{kind}_ratio": values[f"{kind}_ratio"]})
    return out


def diagonal_use(shear, moment, axial, angle, area, span=2.):
    """Force of the diagonal bars over their design strength. The larger of V and 2M/L is taken. [REF NBC105-2025 Annex A 5.5, printed pp. 78-80]"""
    return (max(abs(shear), 2 * abs(moment) / span) / math.sin(angle) + abs(axial) / math.cos(angle)) * 1000 / (1.74 * 550 * area)


def held_coupling_beams(actions, bars):
    """Coupling beams with the diagonals they have now, with the signs of each load case kept where the method keeps them."""
    out = []
    for i, wall in enumerate(actions.walls):
        if wall["kind"] != "COUPLING_BEAM":
            continue
        row = bars[wall["member"]]
        angle, worst = math.radians(row["diagonal_angle_deg"]), (0., "")
        for (k, name), face in itertools.product(enumerate(actions.names), range(2)):
            g, e = actions.wall_g[k, i, face], actions.wall_e[k, i, face]
            for total in ([abs(g) + abs(e)] if name.startswith("MRSM") else [g + e, g - e]):
                worst = max(worst, (float(diagonal_use(total[1], total[4], total[0], angle, row["diagonal_provided_mm2"])), name))
        out.append(dict(beam=wall["member"], z_m=float(wall["z_low_m"]), use=worst[0], case=worst[1], reason="" if worst[0] <= 1 else "PRESENT_DIAGONALS_TOO_SMALL"))
    return out


def members(name, case, share, outputs, tables=None):
    """All members designed for the saved forces, with the brace pull that leaves ``share`` in the pushed brace."""
    sys.path.insert(0, str(ROOT))
    from components.nbc105 import reinforcement_design as rd
    from components.shared.file_hashing import sha256_file

    payload, sha = json.loads((case / MODEL).read_bytes()), sha256_file(case / MODEL)
    folders = rd.design_folders(case, sha)
    actions, place, quarter = rd.gather(payload, sha, folders, frame_alone=case)         # the frame alone under 25 % of the base shear is solved here
    steel = any(payload["frames"][i]["category"] == "BRACE" for i in place)
    actions.pulls = rd.brace_pulls(payload, place, residual=share if steel else 0.)             # no steel brace, no pull
    common = name.startswith(("T1_", "T3_"))                                                   # one set of bars for all layouts, also in the new beams
    folder = outputs / PRESENT if not common else tables or outputs / COMMON
    if share:                                           # NBC load combinations as they are. The second view keeps the 2.75 of Annex B 6.2 for steel frames
        actions.adjacent = {}
    beams = rd.design_beams(payload, actions, place)
    for row in beams:
        if "brace_pull_basis" in row:
            row["brace_pull_basis"] = "EXPECTED_TENSION_LESS_0.3_EXPECTED_COMPRESSION" if share else "EXPECTED_TENSION_ZERO_COMPRESSION"
    columns, joints = rd.design_columns(payload, actions, place, beams)
    walls = rd.design_walls(actions)
    present = json.loads((folder / "WallAndHeader.json" if common else DIAGONALS).read_bytes())
    new_size = resized(beams, folder) if common else set()                                      # these beams have no bars of their size yet
    held, apex = present["coupling_beams"], set(actions.pulls)
    clear = {str(z["beam"]): z["end_m"] - z["start_m"] - sum(h or 0 for h in z["half_width_m"]) for z in rd.beam_zones(payload, apex) if z.get("apex_node") in apex}
    cages = json.loads(gzip.decompress((outputs / CAGES).read_bytes()))["columns"]
    return dict(name=name, share=share, model_sha256=sha, cases=len(folders), pull_kN=max(actions.pulls.values(), default=0.), frame_alone=quarter, clear_spans_m=clear, beams=beams, columns=columns, joints=joints,
                walls=walls, coupling_beams=rd.design_coupling_beams(actions, walls), braces=rd.design_braces(payload, actions, place),
                beams_present_bars=held_beams(payload, actions, place, beams, new_size if common else set(clear), apex, folder) if share else [], new_size=sorted(new_size),
                joints_present_bars=installed_joints(payload, actions, place, installed_ends(payload, beams, apex, folder), cages) if share and common and not new_size else [],
                columns_present_bars=held_columns(payload, actions, place, cages) if share else [],
                **(wall_results(actions, {w["pier"]: w for w in present["walls"]}) if share else {}),
                coupling_beams_present_bars=held_coupling_beams(actions, {r["beam"]: r for r in held}) if share else [])


def softest(rows, state, axis):
    """Smallest storey stiffness over the storey above and over the mean of the three above, NBC 105:2025 §5.4.1.2, p. 33."""
    from components.nbc105 import sizing_schedule

    storeys, out = sizing_schedule.centered_stiffness(rows, state, axis), {}
    for test in ("adjacent", "three"):
        lowest = min((r for r in storeys if r[test] is not None), key=lambda r: r[test])
        out.update({f"stiffness_{test}_{axis}": lowest[test], f"stiffness_{test}_storey_{axis}": lowest["storey"]})
    return out


def response(name, case, state="ULS"):
    """Weight, periods, base shears, drifts and storey stiffness from the closed runs of one building. Refuses a building without 32 supports or without 90 % mass."""
    run = max(p for p in (case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks").iterdir() if (p / f"DRIFT_{state}/ESM_Drift_and_PDelta.json").is_file())
    read = lambda pattern: json.loads(max(case.glob(pattern)).read_bytes())
    gravity, modal = read("02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json"), read(f"04_MODAL/RUNS/{state}/*/02_RESULTS/NBC105_Modal_V111.json")
    drift, spectrum = json.loads((run / f"DRIFT_{state}/ESM_Drift_and_PDelta.json").read_bytes()), read(f"05_MRSM/RUNS/{state}/*/02_RESULTS/MRSM_Results_V132.json")
    if gravity["support_count"] != 32 or min(modal[f"cumulative_U{a}_percent"] for a in "XY") < 90:
        raise ValueError(f"{name}: not 32 supports, or the modes hold less than 90 % of the mass.")
    with (run / f"DRIFT_{state}/ESM_Drift_and_PDelta.csv").open(encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))
    row = dict(trial=name, state=state, load_kN=gravity["applied_downward_load_kN"], reaction_kN=gravity["total_vertical_reaction_kN"], T1_s=modal["rows"][0]["period_s"])
    for a in "XY":
        cases = {k: v for k, v in spectrum.items() if k.startswith(a)}
        peak, storey = max((s["design_drift_ratio"], s["story_number"]) for v in cases.values() for s in v["stories"])
        row.update({f"mass_{a}_pct": modal[f"cumulative_U{a}_percent"], f"rayleigh_{a}_s": drift["esm_axes"][a]["rayleigh_s"],
                    f"ESM_shear_{a}_kN": drift["esm_axes"][a]["base_shear_kN"], f"MRSM_shear_{a}_kN": cases[a + "_E0"]["scaled_modal_base_shear_kN"],
                    f"ESM_drift_{a}": drift["summary"][a]["design_drift"], f"MRSM_drift_{a}": peak, f"MRSM_storey_{a}": storey,
                    f"theta_{a}": drift["summary"][a]["theta_max"], f"drift_limit_{a}": drift["summary"][a]["limit"], **softest(table, state, a)})
    return row


def wall_results(actions, bars):
    """The present wall bars, the raised ones, and the use of the horizontal bars under the load cases alone."""
    now, (_, changed, out) = held_walls(actions, bars), raised_walls(actions, bars)
    return dict(walls_present_bars=now, walls_raised_bars=out, wall_bar_changes=changed,
                horizontal_use_under_load=max(r["horizontal_use"] for r in held_walls(actions, bars, shear_factor=1.)))


def joint_result(row):
    """Use the inverse strength ratio and the joint steel check. Keep the explicit roof waiver."""
    scwb, shear = row.get("strong_column"), row.get("joint_shear")
    if scwb not in {"PASS", "FAIL", "WAIVED_AT_ROOF"} or shear not in {"PASS", "FAIL"}:
        raise ValueError("Missing or invalid joint status")
    waived = scwb == "WAIVED_AT_ROOF"
    if waived != row["roof"]:
        raise ValueError("Inconsistent joint roof waiver")
    ratio, limit = float(row["ratio"]), float(row["needed"])
    demand, supply = float(row["joint_steel_needed_mm2"]), float(row["joint_steel_provided_mm2"])
    if (not all(math.isfinite(x) for x in (ratio, limit, demand, supply))
            or min(demand, supply, ratio) < 0 or limit <= 0):
        raise ValueError("Invalid joint response")
    flags = []
    if not waived and (scwb == "FAIL" or ratio <= limit):
        flags.append("STRONG_COLUMN")
    if shear == "FAIL" or demand > supply:
        flags.append("JOINT_SHEAR")
    column_use = 0. if waived else limit / ratio if ratio else math.inf
    link_use = demand / supply if supply else math.inf if demand else 0.
    return dict(use=max(column_use, link_use), reason=";".join(flags))


def summary(result):
    """Largest use and the members that are over, for each kind."""
    out = []
    for kind in KINDS:
        rows = result.get(kind)
        if not rows:
            continue
        if kind.startswith("joints"):
            rows = [joint_result(r) for r in rows]
        value = lambda r: float(r.get("use") or r.get("governing_use") or 0.)
        over = [r for r in rows if r.get("reason")]
        out.append(dict(trial=result["name"], share_after_buckling=result["share"], kind=kind, checked=len(rows), largest_use=max(map(value, rows)),
                        over=len(over), reasons="; ".join(sorted({v for r in over for v in r["reason"].split(";")}))))
    return out


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def one(job):
    return members(*job)


if __name__ == "__main__":
    outputs, target = Path(sys.argv[1]), Path(sys.argv[2])
    names, tables = sys.argv[3:] or ["Present", "T1", "T2"], None
    if "--tables" in names:                                                                     # other common bars for T1_M0 to T1_M6 or T3_M0 to T3_M6
        tables = Path(names.pop(names.index("--tables") + 1))
        names.remove("--tables")
    jobs = [(n, cases(outputs)[n], s, outputs, tables) for n in names for s in (SHARE, 0.)]
    target.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(4, len(jobs))) as pool:
        found = list(pool.map(one, jobs))
    lines = [row for r in found for row in summary(r)]
    write(target / "Summary.csv", lines)
    write(target / "Response.csv", [response(n, case, s) for n in names for case in [cases(outputs)[n]] for s in ("ULS", "SLS") if any(case.glob(f"05_MRSM/RUNS/{s}/*/02_RESULTS/MRSM_Results_V132.json"))])
    for r in found:
        (target / f"{r['name']}_{'AISC' if r['share'] else 'ZERO'}.json").write_text(json.dumps(r), "utf8")
    for row in lines:
        print(row["trial"], row["share_after_buckling"], row["kind"], row["checked"], round(row["largest_use"], 3), row["over"], row["reasons"][:120])
