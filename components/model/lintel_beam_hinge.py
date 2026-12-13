"""Optional beam-plus-shear-hinge lintel for the assembly (default OFF; the 200 shell panels stay the default).

[REF L112 Naish, Fry, Klemencic & Wallace (2013) ACI Struct J 110(6): Table 5 diagonally reinforced hinge, via components/sections/coupling_beam_hinge.py]
[REF L046 PEER TBI Guidelines v2.03 Table 4-3: coupling-beam stiffness, via components/sections/coupling_beam_hinge.py]
[REF L078 IS 13920:2016 Cl. 10.5.2 diagonal bars, via components/sections/lintel_diagonal_design.py]
[REF docs/source/components/model/lintel_beam_hinge.py.md]

Set OPENSEES_LINTEL_BEAM_HINGE=TBI (or NAISH) to replace each 2-panel lintel wall object listed in
engineering/model_candidates/lintel_wall_objects.json by: two ElasticTimoshenkoBeam halves on the lintel mid-height axis, a mid-span zeroLength
shear hinge (Hysteretic envelope from Vn = Vu/0.87 of the ETABS envelope), and stiff elastic rigid links to the pier-edge and mid-span nodes.
Rigid links are elastic beam elements, not MP constraints, because the floor-level nodes can already be diaphragm slaves.
They are excluded from Rayleigh damping (damping_regions.RIGID_LINK_TAG_BASE).

Hypothesis candidate: Vu per lintel is the user's ETABS spandrel envelope (all 25 storeys, one file named for storey 13). The spandrel-to-bay
map S1..S4 -> W21,W22,W37,W42 is USER-CONFIRMED (2026-12-13).
Not an ETABS equivalence claim and not engineering acceptance.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

DEFAULT_SPANDREL_BAY = {"S1": "W21", "S2": "W22", "S3": "W37", "S4": "W42"}
ELEMENT_TAG_BASE = 9_000_000          # rigid links from RIGID_LINK_TAG_BASE upward (see damping_regions)
RIGID_LINK_TAG_BASE = 9_500_000
MATERIAL_TAG_BASE = 20_000_000
TRANSF_TAG_BASE = 9_800_000
FY_MPA_DEFAULT = 500.0               # user-confirmed Fe500
ALPHA_DEG_DEFAULT = 33.0             # atan((1.5 - 0.2) / 2.0), the assumed diagonal angle
RIGID_AREA_M2 = 10.0
RIGID_INERTIA_M4 = 10.0
HINGE_RIGID_STIFFNESS = 1.0e8        # kN/m and kN m/rad for the non-shear hinge components


def _find(name, override_env):
    override = os.environ.get(override_env, "").strip()
    here = Path(__file__).resolve()
    cands = ([Path(override)] if override else []) + [b / name for b in (here, *here.parents)] + [Path.cwd() / name]
    path = next((q for q in cands if q.is_file()), None)
    if path is None:
        raise FileNotFoundError(f"{name} not found; set {override_env}")
    return path


def lintel_beam_hinge_basis():
    """'' when the option is off, else 'TBI' or 'NAISH' (OPENSEES_LINTEL_BEAM_HINGE)."""
    raw = os.environ.get("OPENSEES_LINTEL_BEAM_HINGE", "").strip().upper()
    if raw in ("", "0", "OFF", "NO", "FALSE"):
        return ""
    if raw in ("1", "ON", "TRUE", "YES"):
        raw = "TBI"
    if raw not in ("TBI", "NAISH"):
        raise ValueError("OPENSEES_LINTEL_BEAM_HINGE must be OFF, TBI or NAISH")
    return raw


def spandrel_bay_map():
    raw = os.environ.get("OPENSEES_LINTEL_SPANDREL_BAY_MAP", "").strip()
    return json.loads(raw) if raw else dict(DEFAULT_SPANDREL_BAY)


def lintel_beam_hinge_plan(data, basis, with_demand=True):
    """{wall object id: record} with geometry from the model shells and the hinge backbone from the ETABS Vu.

    Nothing is invented: Vu is read from the demand JSON, fy and alpha are inputs (Fe500, 33 deg unless overridden), and the
    per-lintel assignment through the spandrel-to-bay map is labelled ASSUMED in every record.
    """
    from components.sections.lintel_diagonal_design import hinge_for_demand
    from components.sections import coupling_beam_hinge as H0
    objects = json.loads(_find(Path("engineering/model_candidates/lintel_wall_objects.json"), "OPENSEES_LINTEL_OBJECTS_JSON").read_text(encoding="utf-8"))["objects"]
    if with_demand:
        demand = json.loads(_find(Path("engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json"), "OPENSEES_LINTEL_DEMAND_JSON").read_text(encoding="utf-8"))
        geo = demand["geometry"]
        vu = {(r["story"], r["spandrel"]): r["vu_kN"] for r in demand["lintels"] if "object" not in r}
        vu_obj = {str(r["object"]): r["vu_kN"] for r in demand["lintels"] if "object" in r}
        demand_source = demand.get("source", "ETABS spandrel envelope" if not vu_obj else "OpenSees elastic analysis")
    else:
        geo, vu, vu_obj, demand_source = {"fck_mpa": 0.0}, {}, {}, "NONE_ELASTIC_STAGE_NO_HINGE"
    bay_to_spandrel = {bay: sp for sp, bay in spandrel_bay_map().items()}
    fy = float(os.environ.get("OPENSEES_LINTEL_FY_MPA", FY_MPA_DEFAULT))
    alpha = float(os.environ.get("OPENSEES_LINTEL_ALPHA_DEG", ALPHA_DEG_DEFAULT))
    by_id = {str(o["id"]): o for o in objects}
    shells = {}
    for s in data["shells"]:
        if str(s["object"]) in by_id:
            shells.setdefault(str(s["object"]), []).append(s)
    plan, cache = {}, {}
    for oid, obj in by_id.items():
        if oid not in shells or len(shells[oid]) != 2:
            raise ValueError(f"lintel {oid} needs exactly 2 shell panels, found {len(shells.get(oid, []))}")
        node_ids = [n for s in shells[oid] for n in s["nodes"]]
        shared = sorted({n for n in node_ids if node_ids.count(n) == 2})
        coord = {n: data["nodes"][str(n)] for n in set(node_ids)}
        xr = max(c[0] for c in coord.values()) - min(c[0] for c in coord.values())
        yr = max(c[1] for c in coord.values()) - min(c[1] for c in coord.values())
        ax = 0 if xr >= yr else 1
        smin = min(c[ax] for c in coord.values()); smax = max(c[ax] for c in coord.values())
        ends = {"L": [n for n, c in coord.items() if abs(c[ax] - smin) < 1e-6], "R": [n for n, c in coord.items() if abs(c[ax] - smax) < 1e-6]}
        if len(shared) != 2 or any(len(v) != 2 for v in ends.values()):
            raise ValueError(f"lintel {oid}: unexpected 2x1 panel topology")
        zs = sorted(c[2] for c in coord.values())
        zb, zt = zs[0], zs[-1]
        def pick(group, z):
            return next(n for n in group if abs(coord[n][2] - z) < 1e-6)
        sp = bay_to_spandrel.get(obj["bay"])
        v = vu_obj.get(oid) if vu_obj else vu.get((obj["story"], sp))
        if with_demand and v is None:
            raise ValueError(f"no ETABS Vu for lintel {oid} ({obj['story']}, bay {obj['bay']}, spandrel {sp})")
        prop = shells[oid][0]["properties"]
        key = (round(v or 0.0, 3), round(prop["E"]), round(prop["nu"], 6), round(prop["thickness"], 6), round(smax - smin, 6), round(zt - zb, 6))
        if not with_demand:
            h = None
        elif key not in cache:
            cache[key] = hinge_for_demand(vu_kN=v, fck_mpa=geo["fck_mpa"], fy_mpa=fy, alpha_deg=alpha, ln_m=smax - smin, depth_m=zt - zb,
                                          tw_m=prop["thickness"], e_kpa=prop["E"], nu=prop["nu"], basis=basis)
        if with_demand:
            h = cache[key]
        plan[oid] = dict(
            object=oid, story=obj["story"], bay=obj["bay"], spandrel=sp, spandrel_bay_map="USER_CONFIRMED", axis=ax,
            left_bottom=pick(ends["L"], zb), left_top=pick(ends["L"], zt), right_bottom=pick(ends["R"], zb), right_top=pick(ends["R"], zt),
            mid_bottom=pick(shared, zb), mid_top=pick(shared, zt), s_left=smin, s_right=smax, z_bottom=zb, z_top=zt,
            ln_m=smax - smin, depth_m=zt - zb, tw_m=prop["thickness"], e_kpa=prop["E"], nu=prop["nu"], vu_kN=v,
            vn_kN=h["design"]["vn_nominal_kN"] if h else None, backbone=h["backbone"] if h else None,
            k_beam_kN_per_m=h["k_beam_kN_per_m"] if h else None, basis=basis, fy_mpa=fy, alpha_deg=alpha, demand_source=demand_source,
            status="HINGE_CANDIDATE_NOT_ACCEPTANCE" if h else "ELASTIC_STAGE_BEAM_NO_HINGE_NOT_ACCEPTANCE")
    return plan


def build_lintel_beam_hinges(ops, data, plan):
    """Create nodes, elements and materials in the open domain; returns {object id: [element tags]} and a label dict per element tag."""
    from components.sections import coupling_beam_hinge as H
    node_tags = [int(n) for n in data["nodes"]] + [int(g["master_tag"]) for g in data["diaphragms"]]
    next_node = max(node_tags) + 1
    elem = ELEMENT_TAG_BASE; link = RIGID_LINK_TAG_BASE; tr = TRANSF_TAG_BASE; mat = MATERIAL_TAG_BASE
    element_map, labels, mats, rigid_tags = {}, {}, {}, []
    ops.uniaxialMaterial("Elastic", mat, HINGE_RIGID_STIFFNESS); k_rigid = mat; mat += 1
    transf_h = {}

    def hz(ax):
        nonlocal tr
        if ax not in transf_h:
            tr += 1; transf_h[ax] = tr
            ops.geomTransf("Linear", tr, 0.0, 0.0, 1.0)
        return transf_h[ax]
    transf_v = {}

    def vt(ax):
        nonlocal tr
        if ax not in transf_v:
            tr += 1; transf_v[ax] = tr
            ops.geomTransf("Linear", tr, 1.0 if ax == 0 else 0.0, 0.0 if ax == 0 else 1.0, 0.0)
        return transf_v[ax]
    for oid, r in plan.items():
        ax = r["axis"]; zmid = 0.5 * (r["z_bottom"] + r["z_top"])
        xyz = data["nodes"][str(r["left_bottom"])]
        def at(s):
            p = [xyz[0], xyz[1], zmid]; p[ax] = s; return p
        smid = 0.5 * (r["s_left"] + r["s_right"])
        nl, nr, m1, m2 = next_node, next_node + 1, next_node + 2, next_node + 3; next_node += 4
        ops.node(nl, *at(r["s_left"])); ops.node(nr, *at(r["s_right"])); ops.node(m1, *at(smid)); ops.node(m2, *at(smid))
        e, nu, tw, h, ln = r["e_kpa"], r["nu"], r["tw_m"], r["depth_m"], r["ln_m"]
        bf, sf = H.stiffness_factors(ln / h, r["basis"])
        g = e / (2 * (1 + nu)); area = tw * h
        iy = tw * h ** 3 / 12.0 * bf; iz = h * tw ** 3 / 12.0
        av = ((sf * e * area) if sf is not None else 5.0 / 6.0 * g * area) / g
        tags = []
        for a, b in ((nl, m1), (m2, nr)):
            elem += 1; tags.append(elem)
            ops.element("ElasticTimoshenkoBeam", elem, a, b, e, g, area, 1.0e-3 * area, iy, iz, 5.0 / 6.0 * area, av, hz(ax))
            labels[elem] = dict(source_object=oid, category="LINTEL_BEAM", property="ElasticTimoshenkoBeam", nodes=[a, b], lintel_beam_hinge=True)
        bb = r["backbone"]
        if bb is None:      # elastic stage: no yielding, rigid mid-span shear spring; beam stiffness is the literature effective value
            mkey = None; mats[mkey] = k_rigid
        else:
            (s1, f1), (s2, f2), (s3, f3) = bb["points"]
            mkey = tuple(round(x, 9) for x in (s1, f1, s2, f2, s3, f3))
        if mkey not in mats:
            mats[mkey] = mat; mat += 1
            ops.uniaxialMaterial("Hysteretic", mats[mkey], f1, s1, f2, s2, f3, s3, -f1, -s1, -f2, -s2, -f3, -s3, 1.0, 1.0, 0.0, 0.0, 0.0)
        elem += 1; tags.append(elem)
        ops.element("zeroLength", elem, m1, m2, "-mat", mats[mkey], k_rigid, k_rigid, k_rigid, k_rigid, k_rigid, "-dir", 3, 1, 2, 4, 5, 6)
        labels[elem] = dict(source_object=oid, category="LINTEL_SHEAR_HINGE", property="Hysteretic Naish2013 Table5" if bb else "rigid elastic (elastic stage)", nodes=[m1, m2], vu_kN=r["vu_kN"], vn_kN=r["vn_kN"], status=r["status"])
        for beam_node, pier_nodes in ((nl, (r["left_bottom"], r["left_top"])), (nr, (r["right_bottom"], r["right_top"])),
                                      (m1, (r["mid_top"],)), (m2, (r["mid_bottom"],))):
            for pn in pier_nodes:
                link += 1; rigid_tags.append(link); tags.append(link)
                a, b = (pn, beam_node) if data["nodes"][str(pn)][2] < zmid else (beam_node, pn)
                ops.element("elasticBeamColumn", link, a, b, RIGID_AREA_M2, e, g, RIGID_INERTIA_M4, RIGID_INERTIA_M4, RIGID_INERTIA_M4, vt(ax))
                labels[link] = dict(source_object=oid, category="LINTEL_RIGID_LINK", property="elasticBeamColumn rigid", nodes=[a, b], lintel_beam_hinge=True)
        element_map[oid] = tags
    return element_map, labels


def env_value_for_choice(choice):
    """GUI/config choice text -> OPENSEES_LINTEL_BEAM_HINGE value ('' keeps the shell panels)."""
    text = str(choice or "").upper()
    if "COUPLING BEAM" not in text:
        return ""
    return "NAISH" if "NAISH" in text else "TBI"


def preview_text(choice, model_script=""):
    """Plain-text summary for the GUI preview button; reads the model data JSON next to the model script, builds nothing."""
    basis = env_value_for_choice(choice)
    if not basis:
        return "Shell panels selected: the 200 ETABS lintel shell panels stay as they are. Nothing is converted."
    cands = []
    if model_script:
        cands += [Path(model_script).resolve().parent / "OpenSees_Complete_Model_Data_V118.json"]
    cands += [Path.cwd() / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"]
    path = next((c for c in cands if c.is_file()), None)
    if path is None:
        return "Model data JSON not found next to the model script; the conversion will still run at build time."
    plan = lintel_beam_hinge_plan(json.loads(path.read_text(encoding="utf-8")), basis)
    vu = [r["vu_kN"] for r in plan.values()]
    return (f"{len(plan)} lintels: 200 shell panels removed, replaced by {len(plan)} coupling beams (2 Timoshenko halves, 1 mid-span shear hinge, "
            f"6 rigid links each) tied to the same pier and floor nodes.\nStiffness basis {basis}; Vu {min(vu):.0f} to {max(vu):.0f} kN from the ETABS spandrel envelope; "
            f"Vn = Vu/0.87, fy {next(iter(plan.values()))['fy_mpa']:.0f} MPa.\nSpandrel-to-bay map S1-S4 = W21, W22, W37, W42 (user-confirmed). Candidate only, not acceptance.")


def demand_json_for_choice(choice, model_dir):
    """GUI demand choice -> path of the OpenSees-derived Vu JSON ('' keeps the ETABS envelope); the file must exist."""
    if "OPENSEES" not in str(choice or "").upper():
        return ""
    path = Path(model_dir) / "Lintel_Vu_OpenSees_Elastic.json"
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found: press 'Analyze lintel Vu in OpenSees' first, or choose the ETABS envelope")
    return str(path)
