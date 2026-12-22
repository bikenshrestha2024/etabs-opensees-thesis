"""Diagnose the extra restraint on the TBI lintel beam in the assembled V156 building (scratch only, no repo change).

Builds the TBI elastic model from a scratch copy of Saved_Project_V156, applies NBC ESM X, and reads at the chosen storeys:
spring shear, beam-half end forces (in-plane My, Vz, N), and the forces in every rigid link of the lintel. Then repeats with the
m1->mid_top link modified in the scratch domain to identify which connection carries the restraint.
"""
import json, math, os, shutil, sys
from pathlib import Path

REPO = Path("/home/user/etabs-opensees-thesis")
sys.path.insert(0, str(REPO))
os.chdir(REPO)
# Usage: python diag.py <scratch_dir> <storeys e.g. 1,14,25> <variant>
SCR = Path(sys.argv[1]); STOREYS = [int(s) for s in sys.argv[2].split(",")]
SRC = REPO / "Saved_Project_V156"
work = SCR / "V156_copy"
if not (work / "OpenSees_Complete_Export_Report_V118.json").exists() or not (work / ".prepared").exists():
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(SRC, work)
    from components.model.assembly import prepare_complete_export
    prepare_complete_export(work)
    (work / ".prepared").write_text("ok")

import openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors
from components.validation import coupled_wall as CW
from components.shared.file_hashing import sha256_file

cfg = CW.spectrum_config(dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2,
                              damping=0.05, T1_X=2.0386, T1_Y=1.702))
data = json.loads((work / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
src_sha = sha256_file(SRC / "OpenSees_Complete_Model_Data_V118.json")
work_sha = sha256_file(work / "OpenSees_Complete_Model_Data_V118.json")
plan = lintel_beam_hinge_plan(data, "TBI", with_demand=False)
slaves = {int(n) for g in data["diaphragms"] for n in g["slave_node_tags"]}
node_use = {}
for s in data["shells"]:
    for n in s["nodes"]:
        node_use.setdefault(int(n), set()).add(s["category"])
for f in data["frames"]:
    for n in f.get("nodes", ()):
        node_use.setdefault(int(n), set()).add("FRAME")

os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "TBI"
mp = SCR / "emap.json"
built = build_complete_model(work, mode="elastic", preload=False, limit_state="ULS", element_map_output=mp)
emap = json.loads(mp.read_text())
geo = CW.geometry(data)
tags = {t for o in geo["piers"].values() for obj in o for t in emap.get("AREA:" + obj, ())}
cplan = CW.cut_plan(geo, emap, {t: ops.eleNodes(t) for t in tags}, shell_lintels=False)
hinge = built["lintel_hinge_tags"]
for tag in ops.getPatterns():
    ops.remove("loadPattern", tag)
esm, forces = CW.esm_forces(work, cfg, "X")
loads = [(n, [f, 0, 0, 0, 0, 0]) for n, f in forces]

chosen = [oid for oid, r in plan.items() if r["story"] in {f"Story{s}" for s in STOREYS} or
          str(r["story"]).replace("Story", "").replace("STORY", "") in {str(s) for s in STOREYS}]
if not chosen:
    print("stories available", sorted({r['story'] for r in plan.values()})[:5]); raise SystemExit(1)


def parts(oid):
    r = plan[oid]
    spring = hinge[oid]
    m1, m2 = ops.eleNodes(spring)
    out = dict(spring=spring, m1=m1, m2=m2, beams=[], links={})
    for t in emap["AREA:" + oid]:
        if t == spring or t not in ops.getEleTags():
            continue
        nodes = ops.eleNodes(t)
        if len(nodes) != 2:
            continue
        a, b = nodes
        if 9_000_000 <= t < 9_500_000:
            out["beams"].append(t)
        else:
            for name, pier in (("mid_top", r["mid_top"]), ("mid_bottom", r["mid_bottom"]), ("left_top", r["left_top"]),
                               ("left_bottom", r["left_bottom"]), ("right_top", r["right_top"]), ("right_bottom", r["right_bottom"])):
                if pier in nodes:
                    out["links"][name] = t
    return out


def k_formula(oid):
    r = plan[oid]
    bf, sf = stiffness_factors(r["ln_m"] / r["depth_m"], "TBI")
    return beam_shear_stiffness(e_kpa=r["e_kpa"], nu=r["nu"], ln_m=r["ln_m"], depth_m=r["depth_m"], tw_m=r["tw_m"],
                                bending_factor=bf, shear_factor=sf)


def solve(label):
    CW._static_setup(ops)
    CW._solve_pattern(ops, 8_300_001, loads)
    state = CW.measure(ops, geo, cplan, hinge)
    rows = {}
    for oid in chosen:
        p = parts(oid); r = plan[oid]
        lf = {t: ops.eleResponse(t, "localForce") for t in p["beams"]}
        # order halves left->right by the axis coordinate of their first node
        ax = r["axis"]
        halves = sorted(p["beams"], key=lambda t: ops.nodeCoord(ops.eleNodes(t)[0])[ax])
        L, R = lf[halves[0]], lf[halves[-1]]
        # localForce: [N, Vy, Vz, T, My, Mz] at i then j; in-plane bending about local y (local z vertical)
        link_f = {}
        for name, t in p["links"].items():
            g = ops.eleResponse(t, "globalForce")
            link_f[name] = dict(tag=t, global_force_on_beam_side=[round(x, 3) for x in g])
        V = ops.eleResponse(p["spring"], "force")[2] if p["spring"] in ops.getEleTags() else None
        k = k_formula(oid)
        rot = state["lintels"][oid]["rotation_rad"]
        rows[oid] = dict(
            story=r["story"], bay=r["bay"], ln_m=r["ln_m"], depth_m=r["depth_m"], tw_m=r["tw_m"], k_formula_kN_m=k,
            spring_shear_kN=V, cut_shear_kN=state["lintels"][oid]["shear_kN"],
            left_half=dict(N_i=L[0], Vz_i=L[2], My_i=L[4], N_j=L[6], Vz_j=L[8], My_j=L[10]),
            right_half=dict(N_i=R[0], Vz_i=R[2], My_i=R[4], N_j=R[6], Vz_j=R[8], My_j=R[10]),
            rotation_rad=rot, rotation_formula_rad=abs(state["lintels"][oid]["shear_kN"]) / (k * r["ln_m"]),
            links=link_f,
            mid_top_is_diaphragm_slave=r["mid_top"] in slaves, mid_bottom_is_diaphragm_slave=r["mid_bottom"] in slaves,
            mid_top_use=sorted(node_use.get(r["mid_top"], ())), mid_bottom_use=sorted(node_use.get(r["mid_bottom"], ())),
            left_top_is_slave=r["left_top"] in slaves, right_top_is_slave=r["right_top"] in slaves)
        rr = rows[oid]
        rr["formula_over_measured"] = rr["rotation_formula_rad"] / abs(rot) if rot else None
    CW._clear_pattern(ops, 8_300_001)
    print(f"== {label}")
    for oid, rr in rows.items():
        print(oid, rr["story"], rr["bay"], "V_spring", round(rr["spring_shear_kN"] or 0, 1), "V_cut", round(rr["cut_shear_kN"], 1),
              "VzL", round(rr["left_half"]["Vz_i"], 1), "VzR", round(rr["right_half"]["Vz_j"], 1),
              "My L_i/L_j/R_i/R_j", [round(rr[h][k], 1) for h, k in (("left_half", "My_i"), ("left_half", "My_j"),
                                                                     ("right_half", "My_i"), ("right_half", "My_j"))],
              "N L/R", round(rr["left_half"]["N_i"], 1), round(rr["right_half"]["N_i"], 1),
              "ratio", round(rr["formula_over_measured"] or 0, 3))
        for name in ("mid_top", "mid_bottom"):
            if name in rr["links"]:
                print("   link", name, rr["links"][name]["global_force_on_beam_side"])
    return rows


results = dict(source_sha256=src_sha, scratch_reassembled_sha256=work_sha, esm_base_shear_kN=esm["base_shear_kN"],
               storeys=STOREYS, variants={})
results["variants"]["V0_as_built"] = solve("V0 as built")

# Variants on the scratch domain only.
next_node = max(ops.getNodeTags()) + 1
next_ele = max(ops.getEleTags()) + 1
mat_free = 29_000_001
ops.uniaxialMaterial("Elastic", mat_free, 1.0e8)


def replace_mid_top(mode):
    global next_node, next_ele
    for oid in plan:
        p = parts(oid); r = plan[oid]
        t = p["links"].get("mid_top")
        if t is None:
            continue
        nodes = ops.eleNodes(t)
        ops.remove("element", t)
        if mode == "remove":
            continue
        if mode == "release_y":
            ops.element("elasticBeamColumn", t, *nodes, 10.0, r["e_kpa"], r["e_kpa"] / 2.4, 10.0, 10.0, 10.0,
                        _vt(r["axis"]), "-releasey", 3)
            continue
        # rigid link m1 -> new coincident node c, then zeroLength c - mid_top with selected translations only
        c = next_node; next_node += 1
        ops.node(c, *ops.nodeCoord(r["mid_top"]))
        a, b = (nodes[0], c) if nodes[1] == r["mid_top"] else (c, nodes[1])
        ops.element("elasticBeamColumn", t, a, b, 10.0, r["e_kpa"], r["e_kpa"] / 2.4, 10.0, 10.0, 10.0,
                    _vt(r["axis"]))
        transverse = 2 if r["axis"] == 0 else 1   # global translation dof normal to the wall plane
        dirs = {"pin": [1, 2, 3], "vertical_transverse": [3, transverse], "vertical_only": [3]}[mode]
        ops.element("zeroLength", next_ele, c, r["mid_top"], "-mat", *([mat_free] * len(dirs)), "-dir", *dirs)
        next_ele += 1


_tr = {}


def _vt(ax):
    if ax not in _tr:
        tag = 29_500_000 + ax
        ops.geomTransf("Linear", tag, 1.0 if ax == 0 else 0.0, 0.0 if ax == 0 else 1.0, 0.0)
        _tr[ax] = tag
    return _tr[ax]


# One variant per process (argv[3]: pin | vertical_transverse | vertical_only | remove), applied to every lintel.
mode = sys.argv[3]
replace_mid_top(mode)
results["variants"][f"V_{mode}"] = solve(f"mid_top link -> {mode}")

out = SCR / f"diag_{sys.argv[3]}.json"
out.write_text(json.dumps(results, indent=1, default=str))
print("wrote", out)
