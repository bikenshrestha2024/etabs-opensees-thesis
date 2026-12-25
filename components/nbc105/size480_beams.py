"""Size480 beam demands, kN/m model and mm/MPa sections. No modification of source cages.

[REF docs/source/components/nbc105/size480_beams.py.md]
"""
import argparse
from collections import defaultdict
import copy
import csv
from datetime import datetime
from functools import lru_cache
import json
import math
from pathlib import Path
import webbrowser

import numpy as np

from components.nbc105.clause_05_dynamic_characteristics import DRIFT_LIMITS
from components.nbc105 import frame_quarter as q, esm_drift_pdelta as pd
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_run_all import linear_study

D, rc, lin = q.design, q.rc, q.lin
FAMILIES = ("Gravity", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS", "Frame25", "Frame25_PD")


def demand_vectors(g, e, signed):
    """Signed static records stay paired. Bound the separate MRSM peaks.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    if signed:
        return np.maximum(abs(g[..., 4]+e[..., 4])+rc.torsion_moment(g[..., 3]+e[..., 3], 480, 1000),
                          abs(g[..., 4]-e[..., 4])+rc.torsion_moment(g[..., 3]-e[..., 3], 480, 1000))
    return abs(g[..., 4])+abs(e[..., 4])+rc.torsion_moment(abs(g[..., 3])+abs(e[..., 3]), 480, 1000)


def moment(g, e, signed):
    """Largest bending demand of each row in kN·m, with the equivalent moment of torsion.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    return float(np.max(demand_vectors(g, e, signed)))


def require(ok, message):
    """Stop with ``message`` when a check of the inputs fails.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    if not ok:
        raise ValueError(message)


def matched(case, card):
    """Whether a saved result belongs to this model and these settings.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    return (card["model_sha256"] == case.model_sha256 and
            card.get("model_config_sha256", card.get("config_sha256")) == case.config_sha256)


def drift_checks(case, review):
    """Verify all initial and signed NBC drift rows and their model binding before reuse.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    name = case.root.name
    rows = [s for s in q.read_csv(review/"Sources.csv") if s["layout"] == name]
    init = [s for s in q.read_csv(review/"Initial.csv") if s["layout"] == name]
    require(len(init) == 2 and len({s["file"] for s in init}) == 1, "Missing initial cases")
    require(sorted(s["state"] + s["axis"] for s in rows) == ["SLSX", "SLSY", "ULSX", "ULSY"],
            "Require X and Y for both states")
    sources = {s["state"]: s for s in rows}
    cards, records, result = {}, {}, []
    for state, count in (("ULS", 16), ("SLS", 8), ("Initial", 8)):
        path = Path(init[0]["file"] if state == "Initial" else sources[state]["ESM"])
        require(path.resolve().is_relative_to(case.root.resolve()), "Wrong case path")
        card = json.loads(path.read_bytes())
        require(matched(case, card), "Stale drift file")
        if state == "Initial":
            expected = pd.checked_initial_rows(card, case.payload, json.loads(case.config_path.read_bytes()),
                                               static=cards["ULS"])
            cases = {r["case"] for r in expected}
        else:
            require(card["limit_state"] == state and card["combinations"] == count, "Wrong drift records")
            cases = {r["case"] for r in q.read_csv(review/"Combinations.csv") if r["layout"] == name
                     and r["file"] and r["case"].startswith("ESM_"+state+"_")}
        if state != "Initial":
            source = sources[state]
            require(all(r["model"] == case.model_sha256 and r["config"] == case.config_sha256
                        and r["ESM"] == source["ESM"] and r["MRSM"] == source["MRSM"]
                        for r in rows if r["state"] == state), "Mixed review")
            spectra = json.loads(Path(source["MRSM"]).read_bytes())
            for axis in "XY":
                reference = card["esm_axes"][axis]["base_shear_kN"]
                for suffix in ("E0", "Eminus", "Eplus"):
                    s = spectra[axis+"_"+suffix]
                    require(s["model_sha256"] == case.model_sha256 and s["limit_state"] == state
                            and s["support_case"] == "PHYSICAL_32" and s["axis"] == axis
                            and s["mass_participation_percent"] >= 90 and s["displacement_scale_from_7_5"] == 1
                            and math.isclose(s["reference_ESM_base_shear_kN"], reference, rel_tol=1e-7)
                            and math.isclose(s["scaled_modal_base_shear_kN"],
                                             max(reference, s["unscaled_modal_base_shear_kN"]), rel_tol=1e-7),
                            "Check modal reference, participation or force scaling")
        cards[state] = card
        table = q.read_csv(path.with_suffix(".csv"))
        require(len(cases) == count and len(table) == count*25 and
                {(r["case"], int(r["storey"])) for r in table} == {(c, i) for c in cases for i in range(1, 26)},
                "Need all signed storeys")
        for key in sorted(cases):
            rs = sorted((r for r in table if r["case"] == key), key=lambda r: int(r["storey"]))
            records[key] = rs
            for r in rs:
                first, second = (float(r["elastic_drift_"+v]) for v in ("first_order", "pdelta"))
                require(first > 0 and second >= 0 and math.isclose(second/first, float(r["pdelta_ratio"])),
                        "Invalid P-Delta record")
                computed = abs(float(r["storey_gravity_kN"])*second/float(r["storey_shear_kN"]))
                require(math.isclose(float(r["theta"]), computed, abs_tol=1e-9), "Inconsistent stability coefficient")
                if state != "Initial":
                    require(math.isclose(float(r["design_drift"]), second*card["factors"]["amplifier"])
                            and math.isclose(float(r["use"]), float(r["design_drift"])/float(r["limit"]))
                            and float(r["limit"]) == DRIFT_LIMITS[state], "Drift mismatch")
            worst = max(rs, key=lambda r: float(r["elastic_drift_pdelta"]))
            result.append(dict(layout=name, case=key, storey=worst["storey"], state=state,
                               elastic_pct=100*float(worst["elastic_drift_pdelta"]),
                               max_ratio=max(float(r["pdelta_ratio"]) for r in rs),
                               max_theta=max(float(r["theta"]) for r in rs),
                               design_pct="" if state == "Initial" else 100*float(worst["design_drift"]),
                               result="INITIAL ONLY" if state == "Initial" else
                               ("WITHIN" if max(float(r["use"]) for r in rs) <= 1 else "EXCEEDS")))
    return cards["ULS"], json.loads(Path(sources["ULS"]["MRSM"]).read_bytes()), records, result


def frame_pd(ops, data, groups, keep, patterns, records, name):
    """Direct second-order sensitivity. Distribute floor gravity in proportion to column EA.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    bases, xyz = q.domain(ops, data, keep, groups, second_order=True)
    masters = [g["master_tag"] for g in groups]
    corners = pd._corners(data, groups)
    heights = np.diff([xyz[m][2] for m in masters], prepend=0.)
    ids = sorted(keep)
    targets = [(q.FRAME_SOLVER_TAG_BASE+i, None) for i in ids]
    columns = defaultdict(dict)
    for i in ids:
        f = data["frames"][i]
        if f["category"] == "COLUMN":
            n = f["nodes"][1]
            columns[round(xyz[n][2], 5)][n] = f["properties"]["A"]*f["properties"]["E"]
    results, forces, baselines = [], {}, {}
    for key, rows in records.items():
        if not key.startswith("ESM_ULS_"):
            continue
        direction = rows[0]["axis"]
        ai = "XY".index(direction)
        p = np.array([float(r["storey_gravity_kN"]) for r in rows])
        lateral = patterns[key.split("_")[-1]]
        sign = 1 if "_POS_" in key else -1
        loads = {}
        for m, weight in zip(masters, -np.diff(p, append=0.), strict=True):
            dist = columns[round(xyz[m][2], 5)]
            require(len(dist) == 18 and weight > 0, "Review frame gravity distribution")
            for n, ea in dist.items():
                loads[n] = np.array([0., 0., -weight*ea/sum(dist.values()), 0., 0., 0.])
        # Subtract the artificial preload actions. Restore the intact gravity path separately.
        if tuple(p) not in baselines:
            pd._solve(ops, bases, xyz, loads, masters, pdelta=True)
            baselines[tuple(p)] = lin._member_actions(ops, targets)
        loads.update({m: sign*v for m, v in lateral.items()})
        u, reacted = pd._solve(ops, bases, xyz, loads, masters, pdelta=True)
        ends = lin._member_actions(ops, targets)-baselines[tuple(p)]
        ends[:, :6] *= -1
        require(np.isfinite(ends).all(), "Nonfinite second-order force")
        forces[key] = ends.reshape(-1, 2, 6)
        drift = abs(pd.edge_drifts(u, corners, heights)[:, ai]).max(axis=1)
        v = np.cumsum([lateral[m][ai] for m in masters][::-1])[::-1]
        require(np.isfinite(drift).all() and sign*u[-1, ai] > 0, "Invalid second-order displacement")
        results.append(dict(layout=name, case=key, target_kN=v[0], base_kN=abs(reacted[ai]),
                            gravity_kN=p[0], peak_elastic_pct=100*max(drift),
                            storey=int(np.argmax(drift))+1, theta=max(p*drift/v)))
    return forces, results


def extract(root, review, name, *, stability_check=None):
    """Read the saved member forces of one layout and add the frame alone, first order and with P-Delta.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    import openseespy.opensees as ops
    case = load_case(root/name)
    data = case.payload
    path = D.latest_design(case.root, case.model_sha256)
    require(path, "Need matched saved column reinforcement")
    design = json.loads(path.read_bytes())
    require(design["steel_fy_MPa"] == 500 and design["cover_mm"] == D.COVER, "Check grade/cover")
    folders = {r["case"]: Path(r["file"]).parent for r in q.read_csv(review/"Combinations.csv")
               if r["layout"] == name and r["file"] and r["case"].startswith(("ESM_", "MRSM_", "ULS_GRAVITY"))}
    require(len(folders) == 49 and set(folders) == set(design["combinations"]), "Require all 49 combinations")
    for key, folder in folders.items():
        card = json.loads((folder/(key+".json")).read_bytes())
        require(folder.resolve().is_relative_to(case.root.resolve()) and matched(case, card)
                and card["case"] == key, "Review signed force sources")
    a = D.Actions(folders)
    a.adjacent = {}
    place = {int(f["tag"])-q.FRAME_SOLVER_TAG_BASE:j for j, f in enumerate(a.frames)}
    spans = D.beam_zones(data)
    keep = q.retained(data, spans)
    require(len(spans) == 750 and len({s["beam"] for s in spans}) == 750 and
            sum(set(s["segments"]) <= keep for s in spans) == 500, "Unexpected Size480 layout")
    for i, f in enumerate(data["frames"]):
        if f["category"] in ("COLUMN", "BEAM"):
            require(a.frames[place[i]]["object"] == str(f["object"]), "Recorder mapping mismatch")
        if f["category"] == "BEAM":
            require((f["physical_width_m"], f["physical_depth_m"], D._grade(f["properties"]["E"])) ==
                    (.48, 1., 45.), "Expected Size480 M45")
    esm, spectra, records, drifts = drift_checks(case, review)
    groups = sorted(data["diaphragms"], key=lambda g:g["master_xyz"][2])
    quarter = copy.copy(a)
    take = [i for i, key in enumerate(a.names) if key.startswith("ESM_ULS_")]
    quarter.names = [a.names[i] for i in take]
    quarter.frame_e = np.zeros_like(a.frame_e[take])
    patterns = {}
    try:
        balance = q.excitation(ops, data, keep, groups, case.root, esm, spectra, quarter, place, patterns=patterns)
        forces, sens = frame_pd(ops, data, groups, keep, patterns, records, name)
        if stability_check is not None:
            stability_check(ops, data, groups, keep, patterns, records, name, sens)
    finally:
        ops.wipe()
    require(len(balance) == 4 and len(forces) == 16, "Incomplete frame solves")
    ids = [place[i] for i in sorted(keep)]
    # Explicit signed P-Delta solves are separate rows, never negate a second-order solution.
    extra = []
    for i in take:
        for sign in ("POS", "NEG"):
            key = a.names[i].replace("_PM_", "_"+sign+"_")
            row = np.zeros_like(a.frame_g[i])
            row[ids] = a.frame_g[i, ids]+forces[key]
            extra.append(row)
    a.frame_g = np.concatenate([a.frame_g, a.frame_g[take], extra])
    a.frame_e = np.concatenate([a.frame_e, quarter.frame_e, np.zeros_like(extra)])
    a.names += ["Frame25_"+key for key in quarter.names]+["Frame25_PD_"+a.names[i].replace("_PM_", "_"+s+"_")
                                                         for i in take for s in ("POS", "NEG")]
    a.signed += [True]*(len(take)+len(extra))
    require(np.isfinite(a.frame_g).all() and np.isfinite(a.frame_e).all(), "Invalid force data")
    return case, design, a, place, spans, keep, drifts, sens, q.sha256_file(path)


def family(key):
    """Name of the load family of one combination.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    if key == "ULS_GRAVITY":
        return "Gravity"
    if key.startswith("Frame25"):
        return "Frame25_PD" if key.startswith("Frame25_PD") else "Frame25"
    return "_".join(key.split("_")[:2])


def column_values(data, design, a, place):
    """Re-evaluate the saved column cages. Joint and capacity shear follow bar selection.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    out = {}
    for c in design["columns"]:
        i = c["segment"]
        f = data["frames"][i]
        require(c["column"] == str(f["object"]) and c.get("longitudinal_fy_MPa", design["steel_fy_MPa"]) == 500, "Column identity changed")
        cage = rc.saved_cage(c)
        size = c["size_mm"]
        v, keys = a.sets("frame", place[i], [0, 4, 5])
        edge = D.COVER["COLUMN"]+D.HOOP_ALLOWANCE
        use = rc.column_use(cage, -v[:, 0], v[:, 1], v[:, 2], size=size, edge=edge, fck=c["fck_MPa"],
                            fy=500, height_mm=1000*f["length"])
        strength = rc.moment_capacity(rc.column_curve(size, cage, edge, c["fck_MPa"], 500), -v[keys > 0, 0])
        require(np.isfinite(strength).all() and np.isfinite(use).all(), "Check column axial range")
        shear = abs(a.sets("frame", place[i], [1, 2])[0]).max()
        out[c["column"]] = dict(column=c["column"], nodes=f["nodes"], storey=c["storey"], size=size,
                                fck=c["fck_MPa"], height=f["length"], PMM=float(use.max()),
                                Mr=float(strength.min()), V=float(shear), hoops=c["hoops"],
                                steel_ratio=c["steel_ratio"], area=cage.area, diameter=cage.diameter)
    require(len(out) == 450, "Missing column cages")
    return out




def wall_ends(beams, walls, name):
    """Match a hook to the collinear pier below. End-zone continuity still needs drawings.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    by_line = {(w["stack"], round(w["z_m"]/3.8)+1):w for w in walls}
    require(len(by_line) == 225, "Missing wall stacks")
    rows = []
    for key, beam in beams.items():
        for end, kind in enumerate(beam["support"]):
            if kind != "wall":
                continue
            x, y, z = beam["xyz"][end]
            storey = round(z/3.8)
            if beam["axis"] == 0:
                stack = f"X{y:g}_X" + {6:"6-8", 18:"16-18"}[x]
            else:
                require(y in (6, 12), "Unknown Y wall end")
                stack = f"Y{x:g}_X6-12"
            w = by_line[stack, storey]
            require(w["thickness_mm"] == beam["widths"][end] == 600 and w["fck_MPa"] == 45,
                    "Check Size480 boundary geometry")
            bar = w["end_bars"][1] if w["end_bars"] else w["web_bars"][0]
            saved = w["end_hoops"]
            h = saved or D.end_zone_hoops(w["end_zone_mm"], 600, bar, 45)
            require(h is not None, "No feasible local confinement option")
            seat = hook(25, 600, 40)
            # Hook at 450 from transverse wall face, 150 into the collinear pier.
            # Do not infer bar routing or a completed boundary from the adjacent pier schedule.
            fit = (seat["required_mm"] <= 450 <= seat["available_mm"] and
                   w["end_zone_mm"] >= 150+40+h["hoop_mm"]+12.5 and
                   480-2*41 <= 600-2*(40+h["hoop_mm"]))
            rows.append(dict(layout=name, beam=key, end="IJ"[end], storey=storey, pier=w["pier"],
                             zone_mm=w["end_zone_mm"], horizontal_mm=450, tail_mm=300,
                             hoop_basis="PIER RECORD" if saved else "PROPOSED LOCAL ONLY",
                             hoop_mm=h["hoop_mm"], link_max_mm=h["link_mm"], pitch_mm=h["spacing_mm"],
                             Ash_mm2=h["ash_provided_mm2"], required_mm2=h["ash_needed_mm2"],
                             geometry_and_area=fit and h["ash_provided_mm2"] >= h["ash_needed_mm2"],
                             status="VERIFY CONFINED CORE AND HOOK ROUTING"))
    require(len(rows) == 250, "Missing wall supports")
    return rows


def collect(root, review, name, *, stability_check=None, proposal=None):
    """Demands of every beam, column and wall end of one layout.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    case, design, a, place, spans, keep, drifts, sens, sha = extract(root, review, name, stability_check=stability_check)
    if proposal is not None:
        proposal(name, case, design, a, place)
    data = case.payload
    cols = column_values(data, design, a, place)
    wall = defaultdict(list)
    for shell in data["shells"]:
        if shell["category"] == "SHEAR WALL":
            for node in shell["nodes"]:
                wall[node].append(round(shell["properties"]["thickness"]*1000))
    families = {key: [j for j, n in enumerate(a.names) if family(n) == key] for key in FAMILIES}
    require(all(families.values()) and sum(map(len, families.values())) == len(a.names), "Unknown combination")
    beams = {}
    for s in spans:
        ids = s["segments"]
        ix = [place[i] for i in ids]
        fs = [data["frames"][i] for i in ids]
        ends = [fs[0]["nodes"][0], fs[-1]["nodes"][1]]
        xyz = [data["nodes"][str(n)] for n in ends]
        axis = int(np.argmax(abs(np.subtract(*xyz))))
        require(axis < 2 and math.isclose(math.dist(*xyz), 6), "Expected six-metre grid")
        widths = [h*1000*2 if h else min(wall[n]) for h, n in zip(s["half_width_m"], ends)]
        clear = 6-sum(widths)/2000
        g, e = a.frame_g[:, ix], a.frame_e[:, ix]
        require(max(abs(g[..., 0]).max(), abs(e[..., 0]).max()) < 1e-7, "Nonzero beam axial force needs P-M")
        # Keep all cuts at and between the column faces. Keep wall centreline cuts as well.
        x = np.array([[f["start"], f["end"]] for f in fs])
        cuts = np.clip(x, s["start_m"]+s["half_width_m"][0], s["end_m"]-s["half_width_m"][1])
        u = np.clip((cuts-x[:, :1])/(x[:, 1:]-x[:, :1]), 0, 1)
        valid = (x[:, 1] >= cuts[:, 0]) & (x[:, 0] <= cuts[:, 1])
        def at(v):
            return (v[:, :, :1]+u[None, :, :, None]*(v[:, :, 1:]-v[:, :, :1]))[:, valid]
        first, earthquake = at(g), at(e)
        need = np.where(np.asarray(a.signed)[:, None, None],
                        demand_vectors(first, earthquake, True), demand_vectors(first, earthquake, False))
        m = need.max(axis=(1, 2))
        vt = (abs(g)+abs(e)).max(axis=(1, 2))
        gravity = a.shear_gravity[ix]
        turn = (gravity[-1, 1, 4]-gravity[0, 0, 4])/6
        actions = {}
        for label, indices in families.items():
            if label.startswith("Frame25") and ids[0] not in keep:
                continue
            k = max(indices, key=m.__getitem__)
            actions[label] = dict(M=float(m[k]), V=float(vt[indices, 2].max()), T=float(vt[indices, 3].max()),
                                  pair=a.names[k])
        beams[s["beam"]] = dict(nodes=ends, xyz=xyz, axis=axis, widths=widths, clear=clear, actions=actions,
                                 support=["column" if h else "wall" for h in s["half_width_m"]],
                                 simple_V=float(abs(gravity[:, :, 2]-turn).max()))
    return dict(boundary=wall_ends(beams, design["walls"], name), layout=name, model=case.model_sha256, config=case.config_sha256, design=sha,
                beams=beams, columns=cols, drifts=drifts, sensitivity=sens)


class StaggeredFace(rc.Face):
    """Seven D25 bars arranged four outside, three inside the second layer.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    def positions(self, edge):
        return [(edge+12.5, 4*rc.bar_area(25)), (edge+62.5, 3*rc.bar_area(25))]


class RouteFace(rc.Face):
    """Move two bars inward to clear transverse column or wall steel.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    def positions(self, edge):
        return [(edge+12.5, (self.count-2)*rc.bar_area(25)), (edge+62.5, 2*rc.bar_area(25))]


def bar_depth(face, edge):
    """Depth of the bar group of one beam face from the far edge, in mm.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    return 1000-sum(y*area for y, area in face.positions(edge))/face.area


@lru_cache(None)
def menu(edge, split=False):
    """Bar choices of the beam and their bending strength in kN·m.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    choices = []
    for n in (4, 5, 6, 7, 8, 10, 12, 14, 16):
        face = rc.Face(n, 25., 2 if n > 8 or (split and n == 8) else 1)
        if split == "route" and n in (7, 8):
            face = RouteFace(n, 25., 2)
        elif split and n == 7:
            face = StaggeredFace(7, 25., 2)
        if not rc.beam_minimum_ratio(45, 500) <= face.area/(480*1000) <= rc.BEAM_MAX_RATIO:
            continue
        layers = [(1000-y, area) for y, area in face.positions(edge)] + face.positions(edge)
        layers += [(y, 2*rc.bar_area(16)) for y in (350, 650)]
        curve = rc.interaction(480, 1000, layers, 45, 500)
        choices.append((face, float(rc.moment_capacity(curve, 0.))))
    return choices


def pick(demand, edge):
    """Same top and bottom through each span, including the middle and both 2d zones.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    for face, strength in menu(edge):
        if strength >= demand:
            return face, strength
    raise ValueError(f"Beam moment outside the proposed menu at {demand} kNm")


def hook(diameter, support, cover):
    """NBC Annex A 4.4.2. Reserve a hoop and half a bar inside the far face.

    [REF NBC105-2025 Annex A §4.4.2, printed pp. 70-74; docs/source/components/nbc105/size480_beams.py.md]
    """
    required = 500*diameter/(4.85*math.sqrt(45))
    available = support-cover-16-diameter/2
    return dict(required_mm=required, available_mm=available, tail_mm=12*diameter,
                horizontal_ok=available >= required)


def shear_use(face, edge, shear, torque):
    """Four vertical 16 mm legs at 100 mm. Check combined stress, total and outside legs.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    d = bar_depth(face, edge)
    stress = (shear+1600*torque/480)*1000/(480*d)
    conc = rc.table_19(100*face.area/(480*d), 45)
    fs = rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT
    b1, d1 = 480-2*(41+12.5), 1000-2*(edge+12.5)
    outer = torque*1e6/(b1*d1*fs) if stress > conc else 0.
    need = max(outer+shear*1000/(2.5*d1*fs) if stress > conc else 0., max(stress-conc, .4)*480/fs)
    leg = rc.bar_area(16)/100
    return max(stress/rc.table_20(45), need/(4*leg), outer/(2*leg))


def keep_columns_stronger(selected, peaks, beams, adjoining, studies):
    """Drop the selection reserve of beams that would outgrow their column. Their strength still covers the demand.

    The columns of a joint must carry more than 1.2 times the beams that meet there. No roof joint is checked.
    [REF NBC105-2025 Annex A §4.4.4, Eq. 4.4.4, printed p. 74; docs/source/components/nbc105/size480_beams.py.md]
    """
    for study in studies:
        above = {c["nodes"][0]: c["Mr"] for c in study["columns"].values()}
        for c in study["columns"].values():
            node = c["nodes"][1]
            for axis in (0, 1) if node in above else ():
                line = adjoining.get((node, axis), ())
                if line and c["Mr"]+above[node] <= rc.COLUMN_BEAM_RATIO*sum(selected[k][1] for k in line):
                    for k in line:
                        plain = pick(peaks[k], 41+25*beams[k]["axis"])
                        if plain[0].count < selected[k][0].count:
                            selected[k] = plain
    return selected


def choose(studies, *, split=False, route=False):
    """Select once for each geometrically identical beam across all seven layouts.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    schedule, demands, anchors = {}, [], []
    beams = studies[0]["beams"]
    peaks = {key: max(y["M"] for s in studies for y in s["beams"][key]["actions"].values()) for key in beams}
    # A 0.98 selection target is a project reserve, not an NBC acceptance threshold.
    selected = {key: pick(peaks[key]/.98, 41+25*b["axis"]) for key, b in beams.items()}
    adjoining = defaultdict(list)
    for key, b in beams.items():
        for node, kind in zip(b["nodes"], b["support"]):
            if kind == "column":
                adjoining[node, b["axis"]].append(key)
    selected = keep_columns_stronger(selected, peaks, beams, adjoining, studies)
    # Keep heavy mats continuous. Smaller single-row bars can terminate with 36db
    # inside the column, preserving the column-to-beam hierarchy in M0 and M2.
    pending = set(beams)
    while pending:
        group = set()
        stack = [pending.pop()]
        while stack:
            k = stack.pop()
            group.add(k)
            for n in beams[k]["nodes"]:
                for other in adjoining[n, beams[k]["axis"]]:
                    if other in pending:
                        pending.remove(other)
                        stack.append(other)
        largest = max((selected[k] for k in group), key=lambda p:p[0].count)
        # Interleave congested wall anchor mats over two layers along the entire line.
        if split and largest[0].count in (7, 8) and group.intersection(split):
            options = menu(41+25*beams[key]["axis"], True)
            largest = next(p for p in options if p[0].count == largest[0].count)
        elif route and largest[0].count in (7, 8):
            options = menu(41+25*beams[key]["axis"], "route")
            largest = next(p for p in options if p[0].count == largest[0].count)
        if largest[0].count > 6:
            for k in group:
                selected[k] = largest
    for key, ref in beams.items():
        members = [s["beams"][key] for s in studies]
        require(all(all(r[k] == ref[k] for k in ("xyz", "widths", "axis", "support")) for r in members),
                "Do not mix layout geometry")
        edge = 41 + 25*ref["axis"]  # interleave perpendicular 25 mm mats
        peak = max(y["M"] for x in members for y in x["actions"].values())
        face, mr = selected[key]
        per = round(face.positions(edge)[0][1]/rc.bar_area(face.diameter))
        gap = (480-2*41-per*25)/(per-1)
        d = bar_depth(face, edge)
        check = (gap >= 25 and face.area/(480*d) <= .025 and 16*6 >= 65 and ref["clear"] >= 4 and 100 <= min(d/4, 8*25, 100)
                 and 2*(edge+12.5+50*(face.layers-1)+12*25) <= 1000)
        schedule[key] = dict(beam=key, storey=round(ref["xyz"][0][2]/3.8), direction="XY"[ref["axis"]],
                             x_m=ref["xyz"][0][0], y_m=ref["xyz"][0][1], clear_m=ref["clear"],
                             bars_each_face=face.count, diameter_mm=25, layers=face.layers,
                             gap_mm=gap, edge_mm=edge, effective_depth_mm=d, ratio=face.area/480000,
                             links="4 legs D16 @ 100", first_mm=50, side_each="2 D16",
                             Mr_kNm=mr, peak_M_kNm=peak, flexure=peak/mr, detail_screen=check)
        if route:
            schedule[key].update(outer=per, inner=face.count-per)
        for end, (kind, width) in enumerate(zip(ref["support"], ref["widths"])):
            pair = adjoining[ref["nodes"][end], ref["axis"]]
            continuous = len(pair) == 2
            through = min((selected[k][0].count for k in pair), default=0) if continuous else 0
            if continuous:
                details = dict(required_mm=36*25, available_mm=width, tail_mm=0, horizontal_ok=width >= 36*25)
            else:
                details = hook(25, width, 40)
            anchors.append(dict(beam=key, end="IJ"[end], support=kind, detail="through" if continuous else "hook",
                                through_each_face=through, develop_each_face=face.count-through,
                                **details, review="Confirm boundary confinement" if kind == "wall" else "Check routing"))
        for study, member in zip(studies, members):
            capacity = member["simple_V"]+rc.OVERSTRENGTH*2*mr/ref["clear"]
            for group, v in member["actions"].items():
                shear = max(v["V"], capacity)
                vt = shear_use(face, edge, shear, v["T"])
                demands.append(dict(layout=study["layout"], beam=key, group=group, moment_pair=v["pair"],
                                    M_kNm=v["M"], Mr_kNm=mr, V_kN=v["V"], V_capacity_design_kN=capacity,
                                    T_kNm=v["T"], flexure=v["M"]/mr, shear_torsion=vt, use=max(v["M"]/mr, vt)))
    require(len(demands) == 7*(750*5+500*2), "Incomplete beam coverage")
    return schedule, demands, anchors


def joint_checks(study, schedule):
    """Use both directions, no column shear deduction and no beam-confinement enhancement.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    ends, joints, columns = defaultdict(list), [], []
    for k, b in study["beams"].items():
        for n, kind in zip(b["nodes"], b["support"]):
            if kind == "column":
                ends[n, b["axis"]].append(schedule[k])
    by_base = {c["nodes"][0]: c for c in study["columns"].values()}
    for c in study["columns"].values():
        n = c["nodes"][1]
        upper = by_base.get(n)
        require(bool(upper) == (c["storey"] != 25), "Missing column")
        h = c["hoops"]
        size = c["size"]
        forces = []
        for node in c["nodes"]:
            for axis in (0, 1):
                line = ends[node, axis]
                if not line:
                    continue
                require(len(line) <= 2, "Ambiguous beam geometry")
                mb = sum(x["Mr_kNm"] for x in line)
                forces.append(rc.OVERSTRENGTH*mb/c["height"])
                if node != n:
                    continue
                mc = c["Mr"]+(upper["Mr"] if upper else 0.)
                ratio = mc/mb
                # Other joint per 4.4.1.1. Full top and opposite bottom yield per 4.4.1.2.
                demand = 1.25*500*sum(x["bars_each_face"]*rc.bar_area(25) for x in line)/1000
                nominal = 480*size*math.sqrt(c["fck"])/1000
                extra = max(0., demand-nominal)*1000/500
                provided = int(1000//h["spacing_mm"])*h["legs"]*rc.bar_area(h["hoop_mm"])
                confined = (h["ash_provided_mm2"] >= h["ash_needed_mm2"] and h["link_mm"] <= 300
                            and h["spacing_mm"] <= 100 and not h["reason"])
                joints.append(dict(layout=study["layout"], node=n, storey=c["storey"], axis="XY"[axis],
                                   beams="/".join(x["beam"] for x in line), Mc_kNm=mc, Mb_kNm=mb,
                                   ratio=ratio, roof=not upper, strong_column_ok=not upper or ratio > 1.2,
                                   Vjh_kN=demand, Vjc_kN=nominal, Ajh_mm2=extra, proposed_mm2=provided,
                                   legs=h["legs"], hoop_mm=h["hoop_mm"], pitch_mm=h["spacing_mm"],
                                   confinement=confined, joint_ok=confined and extra <= provided))
        d = size-56-c["diameter"]/2
        steel = h["legs"]*rc.bar_area(h["hoop_mm"])/max(h["spacing_mm"], h["middle_spacing_mm"])
        concrete = rc.table_19(100*c["area"]/2/(size*d), c["fck"])
        limit = min(rc.table_20(c["fck"]), concrete+steel*rc.STEEL_FACTOR*rc.STIRRUP_FY_LIMIT/size)
        shear = max(c["V"], *forces)
        columns.append(dict(layout=study["layout"], column=c["column"], storey=c["storey"], PMM=c["PMM"],
                            shear_kN=shear, shear_use=shear*1000/(size*d*limit),
                            steel_ratio=c["steel_ratio"], size_ok=size >= 20*25 and .01 <= c["steel_ratio"] <= .04))
    return joints, columns


def tables(studies, *, split=False, route=False):
    """Turn the studies of all layouts into the result tables.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    require([s["layout"] for s in studies] == [f"M{i}" for i in range(7)], "Require M0 through M6")
    schedule, demands, anchors = choose(studies, split=split, route=route)
    result = dict(Summary=[], Schedule=list(schedule.values()), BeamChecks=demands,
                  Anchorage=anchors, WallEnds=[], Joints=[], Columns=[], BuildingPD=[], FramePD=[])
    for study in studies:
        name = study["layout"]
        joints, cols = joint_checks(study, schedule)
        require(len(joints) == 900 and len(cols) == 450, "Check frame connectivity")
        result["WallEnds"].extend(study["boundary"])
        result["Joints"].extend(joints)
        result["Columns"].extend(cols)
        result["BuildingPD"].extend(study["drifts"])
        result["FramePD"].extend(study["sensitivity"])
        own = [v for v in demands if v["layout"] == name]
        peak = max(own, key=lambda x:x["use"])
        result["Summary"].append(dict(
            layout=name, beam_flags=sum(r["use"] > 1 for r in own),
            **{f:max(x["use"] for x in own if x["group"] == f) for f in FAMILIES},
            peak_beam=peak["beam"], governing=peak["moment_pair"],
            column_flags=sum(max(x["PMM"], x["shear_use"]) > 1 or not x["size_ok"] for x in cols),
            joint_flags=sum(not x["strong_column_ok"] or not x["joint_ok"] for x in joints),
            extra_joint_steel=sum(x["Ajh_mm2"] > 0 for x in joints),
            min_MC_MB=min(x["ratio"] for x in joints if not x["roof"]),
            detail_flags=sum(not x["detail_screen"] for x in schedule.values()),
            seat_flags=sum(not x["horizontal_ok"] for x in anchors),
            wall_detail_flags=sum(not x["geometry_and_area"] for x in study["boundary"]),
            local_hoop_proposals=sum(x["hoop_basis"] == "PROPOSED LOCAL ONLY" for x in study["boundary"]),
            wall_ends_review=sum(x["support"] == "wall" for x in anchors),
            initial_max_ratio=max(x["max_ratio"] for x in study["drifts"] if x["state"] == "Initial"),
            building_drift_flags=sum(x["result"] == "EXCEEDS" for x in study["drifts"]),
            frame_theta=max(x["theta"] for x in study["sensitivity"]),
            model=study["model"], config=study["config"], saved_design=study["design"]))
    return result


def page(data):
    """Build the page of the results as HTML text.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    fields = ["layout", "Gravity", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS",
              "Frame25", "Frame25_PD", "min_MC_MB", "frame_theta"]
    labels = ["Layout", "Gravity", "ESM ULS", "MRSM ULS", "ESM SLS", "MRSM SLS",
              "25%", "25% P–Δ", "Min ΣMc/ΣMb", "Frame θ"]
    rows = data["Summary"]
    flags = sum(v for row in rows for k, v in row.items() if k.endswith("_flags"))
    title = f"{flags} flagged checks" if flags else "No exceedances in the tabulated strength and geometry checks"
    def cell(value):
        return f"{value:.4f}" if isinstance(value, float) else str(value)
    links = " ".join(f'<a href="{name}.csv">{name}</a>' for name in data)
    table = "<tr>"+"".join(f"<th>{x}</th>" for x in labels)+"</tr>"
    for row in rows:
        table += "<tr>"+"".join(f"<td>{cell(row[k])}</td>" for k in fields)+"</tr>"
    schedule = "".join(f'<tr><td>{x["beam"]}</td><td>{x["storey"]}</td><td>{x["direction"]}</td>'
                       f'<td>{x["bars_each_face"]} D25</td><td>{x["layers"]}</td><td>{x["Mr_kNm"]:.1f}</td>'
                       f'<td>{x["flexure"]:.4f}</td></tr>' for x in data["Schedule"])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Size480 beam checks</title>
<style>body{{font:16px/1.55 system-ui;color:#19334a;max-width:1150px;margin:auto;padding:2em}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;text-align:right}}
th,td{{padding:9px}}th{{background:#153655;color:white;position:sticky;top:0}}tr:nth-child(even){{background:#eef5f6}}
a{{color:#075966;padding-right:12px}}aside{{padding:16px;background:#fff1d9;border-left:4px solid #bd6a18}}
input{{padding:8px}}div{{overflow:auto;max-height:540px}}h2{{margin-bottom:.3em}}</style>
<h1>Size480 · Shared beam reinforcement</h1><h2>{title}</h2>
<p>Research proposal · 750 locations · M45 / Fe500 · 480 × 1000 mm · all seven layouts</p>
<p>Values through the 25% P–Δ column are peak beam demand/capacity ratios (limit 1).
Non-roof column/beam resistance must exceed 1.2. Frame θ is a sensitivity diagnostic.</p>
<div><table>{table}</table></div>
<p>{links}</p>
<aside><b>Engineering review required.</b> Confirm wall boundary confinement at 250 ends including local proposals in WallEnds.csv, hook bends,
joint congestion, coupler qualification and construction tolerances. Joint steel must continue through
the joint depth as scheduled. Check slab participation and actual placement before adoption.
This proposal leaves original saved designs unchanged.</aside>
<h2>Design basis</h2>
<p>Each span uses the same bars top and bottom. Provide four-leg D16 links at 100 mm, first link 50 mm,
and two D16 bars per side. Through bars develop 900 mm. Exterior hooks require 300 mm tails.
See Anchorage.csv for drops and straight lengths. No lap splices in joints or plastic hinge zones.</p>
<p>ESM is a ULS comparison for this height. MRSM supplies the primary dynamic forces.
BuildingPD checks the saved intact responses including the separate IS 16700 §7.2(d) initial cases.
FramePD applies full storey gravity by column axial stiffness in the independent frame and restores
intact gravity actions for member checks. Annex B is separate. See NBC 105:2025 §1.3 and Annex A §§4.1–4.5.</p>
<h2>Common schedule</h2><p><label>Find beam <input type="search" id="beam"></label></p>
<div><table><thead><tr><th>Beam<th>Storey<th>Axis<th>Each face<th>Layers<th>Mr kN·m<th>Flexural D/C</tr></thead>
<tbody id="spans">{schedule}</tbody></table></div>
<script>document.querySelector('#beam').oninput=function(){{for(const r of document.querySelectorAll('#spans tr'))
r.hidden=!r.cells[0].textContent.includes(this.value.trim())}}</script></html>"""


def run(root):
    """Run the study of all layouts and save its tables and page.

    [REF docs/source/components/nbc105/size480_beams.py.md]
    """
    root, source = linear_study(root)
    review = max(d for d in (root/"Linear_review").glob("20*") if d.is_dir())
    studies = []
    for i in range(7):
        print(f"Checking M{i}", flush=True)
        studies.append(collect(root, review, f"M{i}"))
    data = tables(studies)
    require(linear_study(root)[1] == source, "Layouts changed during redesign")
    out = root/q.report_folder.NAME/"Beam480"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    for name, rows in data.items():
        with (out/(name+".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    report = out/"Beam480.html"
    report.write_text(page(data), encoding="utf-8", newline="\n")
    q.report_folder.save_index(out, [
        dict(layout="M0-M6", stage="Beam480", report=p.stem, basis=root.name, file=p.name,
             saved=datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
             size_kB=round(p.stat().st_size/1000, 2), state="Proposal", sha256=q.sha256_file(p), source="")
        for p in sorted(out.iterdir())])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    report = run(args.root)
    print(f"[RESULT] {report}")
    if args.open:
        webbrowser.open(report.as_uri())
