"""Size480 independent stability, wall confinement and reinforcement proposal.

[REF docs/source/components/nbc105/size480_detail.py.md]
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
from functools import lru_cache
import math
from pathlib import Path
import webbrowser

import numpy as np
from scipy.linalg import eigvalsh

from components.nbc105 import size480_beams as b
from components.nbc105.size480_beams import q, D, rc, pd, lin, require


def geometric(project, compression, heights):
    """Floor geometric matrix. Compression is positive, kN and m.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    flat = project.reshape(-1, project.shape[-1])
    return flat.T @ (flat*np.repeat(compression/heights, 2)[:, None])


def elastic_factor(stiffness, geometric_matrix):
    """First positive proportional-load singularity of K - lambda G.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    largest = eigvalsh(geometric_matrix, stiffness, subset_by_index=[len(stiffness)-1]*2)[0]
    require(largest > 0, "No destabilising mode")
    return 1./largest


def floor_stiffness(ops, data, groups, keep):
    """Static condensation by independent unit X, Y and torsion loads on every floor.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    bases, xyz = q.domain(ops, data, keep, groups)
    dofs = [(g["master_tag"], dof) for g in groups for dof in (1, 2, 6)]
    flexibility = []
    for node, dof in dofs:
        load = np.zeros(6)
        load[dof-1] = 1.
        _, disp = lin._solve_static(ops, bases, xyz, {node: load}, dofs)
        flexibility.append(disp)
    f = np.array(flexibility)
    symmetry = np.linalg.norm(f-f.T)/np.linalg.norm(f)
    require(symmetry < 1e-7, "Nonreciprocal frame flexibility")
    f = (f+f.T)/2
    np.linalg.cholesky(f)
    return np.linalg.inv(f), symmetry


def stability(ops, data, groups, keep, patterns, records, name, sens):
    """Cross-check OpenSees PDelta against a 75-DOF elastic sway eigenproblem.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    k, symmetry = floor_stiffness(ops, data, groups, keep)
    bases, xyz = q.domain(ops, data, keep, groups, second_order=True)
    masters = [g["master_tag"] for g in groups]
    levels = [xyz[m][2] for m in masters]
    corners = pd._corners(data, groups)
    ids = [i for i in sorted(keep) if data["frames"][i]["category"] == "COLUMN"]
    project = np.zeros((len(ids), 2, len(k)))
    lengths = np.zeros(len(ids))
    floors = defaultdict(list)
    tags = [(q.FRAME_SOLVER_TAG_BASE+i, None) for i in ids]
    for index, i in enumerate(ids):
        col = data["frames"][i]
        low, high = col["nodes"]
        z = xyz[high][2]
        level = int(np.argmin(abs(np.array(levels)-z)))
        lengths[index] = xyz[high][2]-xyz[low][2]
        require(math.isclose(z, levels[level]) and math.isclose(lengths[index], 3.8) and
                np.allclose(xyz[low][:2], xyz[high][:2]), "Check column projection")
        floors[level].append((index, high, col["properties"]["A"]*col["properties"]["E"]))
        for floor, sign in [(level, 1.), (level-1, -1.)]:
            if floor < 0:
                continue
            x, y = np.subtract(xyz[high][:2], xyz[masters[floor]][:2])
            project[index, :, 3*floor:3*floor+3] = sign*np.array([[1, 0, -y], [0, 1, x]])
    results = []
    reference = {s["case"]:s for s in sens}
    for key, rows in records.items():
        initial = key.startswith("IS_INITIAL_")
        if key not in reference and not initial:
            continue
        ai = "XY".index(rows[0]["axis"])
        sign = 1 if "_POS_" in key else -1
        p = np.array([float(r["storey_gravity_kN"]) for r in rows])
        loads = {}
        for j, weight in enumerate(-np.diff(p, append=0.)):
            total = sum(t[2] for t in floors[j])
            for _, n, ea in floors[j]:
                loads[n] = np.array([0., 0., -weight*ea/total, 0., 0., 0.])
        # The intact initial reference already carries the signed 1.5E load.
        # Use one quarter of its ESM force, separately from the NBC design envelope.
        suffix = key.split("_")[-1]
        pattern = patterns[rows[0]["axis"]+suffix if initial else suffix]
        scale = (abs(float(rows[0]["storey_shear_kN"]))/4/sum(v[ai] for v in pattern.values())
                 if initial else 1.)
        loads.update({m: v*scale*sign for m, v in pattern.items()})
        u, reacted = pd._solve(ops, bases, xyz, loads, masters, pdelta=True)
        force = np.concatenate([loads[m][[0, 1, 5]] for m in masters])
        compression = lin._member_actions(ops, tags)[:, 0]
        err = max(abs(sum(compression[i] for i, _, _ in floors[j])-value) for j, value in enumerate(p))
        require(err < .05, "Column axial resultant mismatch")
        g = geometric(project, compression, lengths)
        factor = elastic_factor(k, g)
        require(factor > 1, "Independent elastic sway instability under "+key)
        np.linalg.cholesky(k-g)
        check = np.linalg.solve(k-g, force)
        residual = np.linalg.norm(check-u.ravel())/np.linalg.norm(u)
        require(residual < 1e-5, "OpenSees vs condensed displacement mismatch "+str(residual))
        heights = np.diff(levels, prepend=0.)
        drift1 = abs(pd.edge_drifts(np.linalg.solve(k, force).reshape(-1, 3), corners, heights)[:, ai]).max(axis=1)
        drift2 = abs(pd.edge_drifts(u, corners, heights)[:, ai]).max(axis=1)
        shear = np.cumsum([abs(loads[m][ai]) for m in masters][::-1])[::-1]
        theta = p*drift2/shear
        if not initial:
            require(math.isclose(max(theta), reference[key]["theta"], rel_tol=1e-6), "Inconsistent P-Delta response")
        results.append(dict(layout=name, case=key, basis="IS initial quarter ESM" if initial else "NBC frame",
                            compression_kN=p[0], lateral_kN=abs(reacted[ai]), theta=max(theta),
                            theta_level=int(np.argmax(theta))+1, max_amplification=max(drift2/drift1),
                            peak_elastic_pct=100*max(drift2), elastic_factor=factor, displacement_error=residual,
                            reciprocity_error=symmetry, vertical_error_kN=err))
    require(len(results) == 24, "Missing signed stability cases")
    return results


def base_column(data, design, actions, place, name, tag):
    """M0 and M2 corner line. Align alternate D32 positions with the existing 16 D32 above.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    c = next(x for x in design["columns"] if x["column"] == str(tag))
    upper = next(x for x in design["columns"] if x["column"] == str(tag-1))
    f = data["frames"][c["segment"]]
    require((c["bars"], c["bar_mm"], c["storey"], c["size_mm"], c["fck_MPa"]) == (36, 25, 1, 1100, 45)
            and (upper["bars"], upper["bar_mm"], upper["bundle"], upper["size_mm"]) == (16, 32, 1, 1100)
            and data["frames"][upper["segment"]]["nodes"][0] == f["nodes"][1], "Review corner column line")
    v, cases = actions.sets("frame", place[c["segment"]], [0, 4, 5])
    result = []
    for cage in (rc.Cage(10, 25), rc.Cage(7, 32), rc.Cage(9, 32)):
        u = rc.column_use(cage, -v[:, 0], v[:, 1], v[:, 2], size=1100, edge=56, fck=45, fy=500,
                          height_mm=1000*f["length"])
        require(np.isfinite(u).all(), "Column interaction outside range")
        pitch = (1100-112-cage.diameter)/(cage.per_side-1)
        result.append(dict(layout=name, column=tag, bars=cage.count, diameter=cage.diameter,
                           ratio=cage.area/1100**2, gap_mm=pitch-cage.diameter, governing=actions.names[cases[u.argmax()]],
                           interaction=max(u), selected=cage.count == 32))
    # Restrain every bar line in both directions.
    h = c["hoops"]
    link = pitch+32+2*16
    require(link <= 300 and pitch-cage.diameter >= 48, "Check column bar spacing")
    h.update(hoop_mm=16., legs=9, link_mm=link, spacing_mm=100., middle_spacing_mm=100.,
             ash_provided_mm2=rc.bar_area(16),
             ash_needed_mm2=max(.18*((1100/1020)**2-1), .05)*100*link*45/500)
    require(h["ash_provided_mm2"] >= h["ash_needed_mm2"], "Corner column confinement")
    c.update(bars=32, bars_per_side=9, bar_mm=32., bundle=1, steel_ratio=cage.area/1100**2)
    return result


def wall_actions(design, actions):
    """Store paired P and M values for discrete-bar interaction. kN, kN m.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    rows = defaultdict(list)
    for i, cut in enumerate(actions.walls):
        if cut["kind"] == "PIER":
            # The independent model has no wall action rows.
            rows[cut["member"]].append(i)
    wall = actions.__class__.__new__(actions.__class__)
    wall.wall_g, wall.wall_e = actions.wall_g, actions.wall_e
    wall.signed = actions.signed[:len(wall.wall_g)]
    result = []
    for w in design["walls"]:
        a = np.concatenate([wall.sets("wall", j, [0, 4])[0] for j in rows[w["pier"]]])
        require(np.isfinite(a).all() and math.isclose(max(abs(a[:, 1])), w["M_max_kNm"], rel_tol=1e-6),
                "Wall force records differ from saved design")
        result.append((w, -a[:, 0], abs(a[:, 1])))
    require(len(result) == 225, "Check wall records")
    return result


def study(root, review, name, *, capture=None):
    """Member forces, columns and stability of one layout for the detail check.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    extra = {}
    def audit(*args):
        extra["stability"] = stability(*args)

    def propose(key, case, design, actions, place):
        extra["wall"] = wall_actions(design, actions)
        if name in ("M0", "M2"):
            extra["trial"] = [row for tag in (960, 985, 1010, 1035)
                              for row in base_column(case.payload, design, actions, place, name, tag)]
        if capture is not None:
            extra.update(capture(name, case, design, actions))
    return b.collect(root, review, name, stability_check=audit, proposal=propose) | extra

def ratio_checks(ratio):
    """Annex A §5.3 mandatory bounds and separate practical target.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    return dict(code_ratio_ok=.008 <= ratio <= .06, practical=ratio <= .04)


def across(db, ny):
    """Centred cross-section lanes, leaving windows for D25 beam bars.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    a = 244-db/2
    require(ny == 3, "Check wall bar lanes")
    return [-a, 0, a]


@lru_cache(None)
def cages(z):
    """Unbundled perimeter bars, 40 cover, D16 links. Dimensions in mm.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    options = []
    for db in (20, 25, 32):
        offset = 56+db/2
        for nx in range(3, 20):
            ny = 3  # Two face curtains and one central end bar.
            dx = (z-2*offset)/(nx-1)
            dy = np.diff(across(db, ny))
            gap = min(dx, min(dy))-db
            h = max(dx, max(dy))+db+32
            count = 2*(nx+ny-2)
            area = count*rc.bar_area(db)
            ratio = area/(600*z)
            ash = max(.18*(600*z/((z-80)*520)-1), .05)*75*h*45/500
            if (gap >= 40 and h <= 300 and .008 <= ratio <= .06 and ash <= rc.bar_area(16)
                    and 75 <= min(z/4, 100, 8*db)):
                options.append(dict(count=count, db=db, nx=nx, ny=ny, clear_mm=gap, ratio=ratio,
                                    h_mm=h, Ash_req_mm2=ash, end_area=area,
                                    end_capacity_kN=(.4*45*(600*z-area)+.67*500*area)/1000))
    return sorted(options, key=lambda c:(c["ratio"] > .04, c["ratio"], -c["clear_mm"]))


@lru_cache(None)
def curves(z, db, nx, ny, web, cells):
    """Project discrete end bars and two web curtains on both section axes.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    a = rc.bar_area(db)
    edge = 56+db/2
    length = 5*z
    end = [(x, (ny if j in (0, nx-1) else 2)*a) for j, x in enumerate(np.linspace(edge, z-edge, nx))]
    minor = [(y, (nx if j in (0, ny-1) else 2)*2*a) for j, y in enumerate(300+np.array(across(db, ny)))]
    major = end+[(length-x, steel) for x, steel in end]
    major += [(z+(j+.5)*3*z/cells, 2*rc.bar_area(web)) for j in range(cells)]
    minor += [(x, cells*rc.bar_area(web)) for x in (60+web/2, 540-web/2)]
    return rc.interaction(600, length, major, 45, 500), rc.interaction(length, 600, minor, 45, 500)


def choice(group, z, minimum, min_web):
    """Select a shared cage from paired actions, never downgrade the web below its design.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    axial = np.concatenate([n for _, _, n, _ in group])
    moments = np.concatenate([m for _, _, _, m in group])
    cross = np.array([w["M_out_of_plane_kNm"] for _, w, _, _ in group])[:, None]
    extremes = np.array([[w["N_min_kN"], w["N_max_kN"]] for _, w, _, _ in group])
    push = max(w["end_zone_push_kN"] for _, w, _, _ in group)
    steel = max(max(w["vertical_needed_mm2"], w["joint_steel_needed_mm2"]) for _, w, _, _ in group)
    web_req = max(min_web, max(w["web_ratio"] for _, w, _, _ in group))
    options = []
    for web in (12, 16, 20, 25):
        cells = max(math.ceil(3*z/200), math.ceil(web_req*3*z*600/(2*rc.bar_area(web))-1e-8))
        spacing = 3*z/cells
        if spacing >= 100:
            options.append((2*cells*rc.bar_area(web), web, cells, spacing))
    for area, web, cells, spacing in sorted(options):
        for c in cages(z):
            total = 2*c["end_area"]+area
            if c["end_capacity_kN"] < push or c["end_area"] < minimum or total < steel:
                continue
            strong, weak = curves(z, c["db"], c["nx"], c["ny"], web, cells)
            if max(rc.use(moments, rc.moment_capacity(strong, axial))) > 1:
                continue
            if rc.use(cross, rc.moment_capacity(weak, extremes)).max() > 1:
                continue
            return c | dict(web_db=web, web_pitch=spacing, web_cells=cells, web_ratio=area/(3*z*600),
                            total_mm2=total, hoop_db=16, pitch_mm=75, Ash_mm2=rc.bar_area(16)), strong, weak
    raise ValueError("No common wall cage for "+group[0][1]["pier"]+" at "+str((push, steel, web_req, minimum)))


def walls(studies):
    """One boundary cage for each wall end of all layouts, with its checks.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    groups = defaultdict(list)
    for study in studies:
        for w, n, m in study["wall"]:
            z = w["end_zone_mm"]
            require(w["thickness_mm"] == 600 and w["fck_MPa"] == 45 and w["length_mm"] == 5*z
                    and z in (400, 800, 1200), "Review wall geometry and grade")
            groups[w["stack"], round(w["z_m"]/3.8)//5].append((study["layout"], w, n, m))
    checks, above = {}, {}
    for stack, band in sorted(groups, reverse=True):
        group = groups[stack, band]
        z = group[0][1]["end_zone_mm"]
        require(len(group) == 35 and all(w["end_zone_mm"] == z for _, w, _, _ in group), "Wall band mismatch")
        cage, major, minor = choice(group, z, *above.get(stack, (0, 0)))
        above[stack] = cage["end_area"], cage["web_ratio"]
        for name, w, n, m in group:
            shear = D.rc_wall_shear_design(thickness_mm=600, wall_length_mm=5*z, fck_mpa=45, fy_mpa=500,
                vertical_ratio=cage["total_mm2"]/(600*5*z), horizontal_spacing_mm=100.,
                factored_shear_kn=w["V_kN"], rectangular=True)
            needed = shear["required_horizontal_mm2"]
            horizontal = max(needed*10 if needed is not None else math.inf, w["horizontal_needed_mm2_per_m"])
            ui = max(rc.use(m, rc.moment_capacity(major, n)))
            uo = max(rc.use(w["M_out_of_plane_kNm"], rc.moment_capacity(minor, [w["N_min_kN"], w["N_max_kN"]])))
            use = max(ui, uo, w["end_zone_push_kN"]/cage["end_capacity_kN"], w["shear_use"],
                      horizontal/(20*rc.bar_area(20)), w["joint_steel_needed_mm2"]/cage["total_mm2"])
            checks[name, w["pier"]] = dict(layout=name, pier=w["pier"], storey=round(w["z_m"]/3.8)+1,
                zone_mm=z, original_ratio=w["end_ratio"], trigger=w["end_zone_required"], **cage,
                **ratio_checks(cage["ratio"]),
                major=ui, minor=uo, compression_kN=w["end_zone_push_kN"], shear_use=w["shear_use"],
                horizontal_needed_mm2_m=horizontal, horizontal="2 curtains D20 at 100", use=use,
                is_reference=w["reference_flags"], core_review=w["core_review"])
    require(len(checks) == 1575, "Wall schedule coverage")
    return checks

@lru_cache(None)
def lanes(count, db, ny):
    """Maximise nominal steel-to-steel clearance across one wall row on a half-mm grid.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    vertical = across(db, ny)
    # Earliest feasible next position leaves maximum space for the bars to its right.
    for gap in np.arange(40., -0.1, -.5):
        pos = []
        y = -186.5
        for _ in range(count):
            separation = (25+db)/2+gap
            for v in vertical:
                if abs(y-v) < separation:
                    y = v+separation
            if y > 186.5:
                break
            pos.append(float(y))
            y += 50
        if len(pos) == count:
            return pos, float(gap)
    raise ValueError("No nominal route")


def detailing(studies, *, route=False):
    """Anchorage, joints and wall ends of the common beam schedule.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    checks = walls(studies)
    split = {r["beam"] for study in studies for r in study["boundary"]
             if checks[study["layout"], r["pier"]]["db"] == 32}
    result = b.tables(studies, split=split, route=route)
    for row in result["Schedule"]:
        outer = math.ceil(row["bars_each_face"]/row["layers"])
        if not route:
            row.update(outer=outer, inner=row["bars_each_face"]-outer)
    result["WallChecks"] = list(checks.values())
    result["Stability"] = [v for study in studies for v in study["stability"]]
    result["BaseColumns"] = studies[0]["trial"] + studies[2]["trial"]
    schedule = {r["beam"]:r for r in result["Schedule"]}
    anchors = {}
    for row in result["Anchorage"]:
        r = schedule[row["beam"]]
        turn = row["detail"] == "hook"
        # Horizontal lengths measured from the inner face. Reserve separate tails per layer.
        length = 450+60*(r["layers"]-1) if turn else 900
        free = 1000-2*(r["edge_mm"]+12.5+50*(r["layers"]-1)+row["tail_mm"])
        ok = (450 if turn else length) >= row["required_mm"] and length <= row["available_mm"] and free >= 25
        row.update(horizontal_ok=ok, longest_mm=length, vertical_reserve_mm=free,
                   review="Check bend arcs and 3D routing" if turn else
                   "Develop surplus bars, check cutoff" if row["develop_each_face"] else "Continuous")
        anchors[row["beam"], row["end"]] = row
    updated = []
    for original in result["WallEnds"]:
        name, beam, end = (original[k] for k in ("layout", "beam", "end"))
        r = schedule[beam]
        c = checks[name, original["pier"]]
        a = anchors[beam, end]
        require(a["support"] == "wall" and a["detail"] == "hook" and c["storey"] == r["storey"], "Pier mismatch")
        positions, gap = lanes(r["outer"], c["db"], c["ny"])
        updated.append(dict(layout=name, beam=beam, end=end, pier=c["pier"], storey=c["storey"],
            previous=original["hoop_basis"], zone_mm=c["zone_mm"], end_bars=c["count"], db=c["db"],
            hoop_mm=c["hoop_db"], link_mm=c["h_mm"], pitch_mm=c["pitch_mm"], Ash_mm2=c["Ash_mm2"],
            required_mm2=c["Ash_req_mm2"], first_hook_mm=450, longest_mm=a["longest_mm"], tail_mm=300,
            inner_offsets_mm=" / ".join(map(str, positions[:r["inner"]])), wall_offsets_mm=" / ".join(map(str, across(c["db"], c["ny"]))),
            beam_offsets_mm=" / ".join(map(str, positions)), nominal_gap_mm=gap,
            geometry_and_area=a["horizontal_ok"] and c["Ash_mm2"] >= c["Ash_req_mm2"] and gap >= 0,
            review="TIGHT" if gap < 10 else "CHECK IN 3D"))
    result["WallEnds"] = updated
    for row in result["Summary"]:
        name = row["layout"]
        own = [v for v in updated if v["layout"] == name]
        stable = [v for v in result["Stability"] if v["layout"] == name]
        local = [v for v in checks.values() if v["layout"] == name]
        row["prior_local_only"] = row.pop("local_hoop_proposals")
        row.update(wall_detail_flags=sum(not v["geometry_and_area"] for v in own),
                   tight_rows=sum(v["review"] == "TIGHT" for v in own),
                   seat_flags=sum(not v["horizontal_ok"] for v in anchors.values()),
                   wall_flags=sum(v["use"] > 1 or not v["code_ratio_ok"] for v in local),
                   max_wall_use=max(v["use"] for v in local), max_end_ratio=max(v["ratio"] for v in local),
                   is_reference_flags=sum(bool(v["is_reference"]) for v in local),
                   min_elastic_factor=min(v["elastic_factor"] for v in stable),
                   initial_frame_theta=max(v["theta"] for v in stable if v["basis"].startswith("IS")))
    return result


def page(data):
    """Build the page of the results as HTML text.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    links = "".join(f'<a href="{k}.csv">{k} ({len(v):,})</a>' for k, v in data.items())
    rows = ""
    for row in data["Summary"]:
        flags = sum(row[k] for k in ("wall_flags","wall_detail_flags","column_flags","joint_flags",
                    "detail_flags","beam_flags","seat_flags","building_drift_flags"))
        rows += (f"<tr><th>{row['layout']}</th><td>{flags}</td><td>{row['prior_local_only']}</td>"
                 f"<td>{row['max_wall_use']:.4f}</td><td>{row['max_end_ratio']:.2%}</td>"
                 f"<td>{row['tight_rows']}</td><td>{row['frame_theta']:.3f}</td>"
                 f"<td>{row['initial_frame_theta']:.3f}</td><td>{row['min_elastic_factor']:.3f}</td>"
                 f"<td>{row['is_reference_flags']}</td></tr>")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Size480 | Detail review</title>
<style>body{{font:16px/1.5 system-ui;color:#15304a;margin:4% auto;max-width:1150px;padding:1em}}
table{{border-collapse:collapse;width:100%}}th,td{{padding:.6em;text-align:right;border-bottom:1px solid #ccd}}
thead{{background:#15304a;color:white}}a{{display:inline-block;color:#056769;margin:5px 14px 5px 0}}
aside{{padding:1em;background:#fff2cd}}h2{{margin-bottom:.2em}}</style>
<h1>Size480 · Wall ends and independent frame</h1>
<aside>Research proposal. Construction detailing remains open. Review all hook paths, crossing walls, hoops,
slab steel, foundation development, splices and tolerances with the engineer. Tight means less than 10 mm
nominal clearance in a single row, a coordination warning. Original models and cages stay unchanged.</aside>
<h2>Gravity, ESM, MRSM and 25% frame</h2>
<table><thead><tr><th>Case</th><th>Screen flags</th><th>Former local ends</th><th>Wall use</th><th>End steel</th>
<th>Tight ends</th><th>Frame θ</th><th>IS trial θ</th><th>Sway factor</th><th>IS reference flags</th></tr></thead>
<tbody>{rows}</tbody></table>
<p>Screen flags count calculated strength, drift, seat and detail exceptions. Tight routes and IS comparison flags
are separate. NBC 105:2025 Annex A §5.3 allows 0.8–6% with 4% practical. Each wall end gets D16 links at 75 mm.
M0 and M2 columns 960, 985, 1010 and 1035 use 32 D32 and nine D16 legs per direction at 100 mm. Check alternate bar continuations above each base.</p>
<h2>Independent stability</h2><p>Signed NBC quarter-frame and separate IS 16700:2023 §7.2(d) initial-load trials.
The factor scales the current axial force pattern to the first elastic sway singularity.
θ is diagnostic. Local curvature, yielding and collapse are outside this calculation.</p>
<h2>Download tables</h2>{links}<p>For each anchor check the corresponding schedule, wall end and joint records.
Ratios are dimensionless. Dimensions are mm unless labelled otherwise.</p></html>"""
def run(root):
    """Run the study of all layouts and save its tables and page.

    [REF docs/source/components/nbc105/size480_detail.py.md]
    """
    root, source = b.linear_study(root)
    review = max(d for d in (root/"Linear_review").glob("20*") if d.is_dir())
    studies = []
    for i in range(7):
        print(f"Checking M{i}", flush=True)
        studies.append(study(root, review, f"M{i}"))
    data = detailing(studies)
    require(b.linear_study(root)[1] == source, "Layouts changed during redesign")
    out = root/q.report_folder.NAME/"Detail480"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True)
    for name, rows in data.items():
        with (out/(name+".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    report = out/"Detail480.html"
    report.write_text(page(data), encoding="utf-8", newline="\n")
    q.report_folder.save_index(out, [
        dict(layout="M0-M6", stage="Detail480", report=p.stem, basis=root.name, file=p.name,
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
