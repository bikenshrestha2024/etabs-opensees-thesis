"""Top-edge (ASDEmbeddedNode) stations on the assembled V156 TBI model: restraint check (scratch only)."""
import json, os, sys
from pathlib import Path
REPO = Path("/home/user/etabs-opensees-thesis"); sys.path.insert(0, str(REPO)); os.chdir(REPO)
SCR = Path(sys.argv[1]); FRACS = json.loads(sys.argv[2]); VARIANT = sys.argv[3]; STOREYS = {f"Story{s}" for s in sys.argv[4].split(",")}
work = SCR / "V156_copy"
import openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan, RIGID_LINK_TAG_BASE, RIGID_LINK_TAG_END, ELEMENT_TAG_BASE
from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors
from components.validation import coupled_wall as CW
cfg = CW.spectrum_config(dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05, T1_X=2.0386, T1_Y=1.702))
data = json.loads((work / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
plan = lintel_beam_hinge_plan(data, "TBI", with_demand=False)
os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "TBI"
mp = SCR / "emap_te.json"
built = build_complete_model(work, mode="elastic", preload=False, limit_state="ULS", element_map_output=mp,
                             lintel_top_edge_fractions=FRACS if FRACS else None)
emap = json.loads(mp.read_text())
geo = CW.geometry(data)
tags = {t for o in geo["piers"].values() for obj in o for t in emap.get("AREA:" + obj, ())}
cplan = CW.cut_plan(geo, emap, {t: ops.eleNodes(t) for t in tags}, shell_lintels=False)
hinge = built["lintel_hinge_tags"]
for tag in ops.getPatterns(): ops.remove("loadPattern", tag)
esm, forces = CW.esm_forces(work, cfg, "X")
loads = [(n, [f, 0, 0, 0, 0, 0]) for n, f in forces]
held = {int(n) for t in ops.getEleTags() if not (RIGID_LINK_TAG_BASE <= t < RIGID_LINK_TAG_END or ELEMENT_TAG_BASE <= t < RIGID_LINK_TAG_BASE)
        for n in ops.eleNodes(t)} | set(ops.getConstrainedNodes())

def top_links(oid):
    r = plan[oid]; zmid = 0.5 * (r["z_bottom"] + r["z_top"]); out = []
    for t in emap["AREA:" + oid]:
        if not (RIGID_LINK_TAG_BASE <= t < RIGID_LINK_TAG_END) or ops.eleType(t) != "ElasticBeam3d":
            continue
        a, b = ops.eleNodes(t)
        za, zb = ops.nodeCoord(a)[2], ops.nodeCoord(b)[2]
        if abs(za - zmid) < 1e-6 and abs(zb - r["z_top"]) < 1e-6:
            kind = "mid_top" if b == r["mid_top"] else ("jamb_top" if b in (r["left_top"], r["right_top"]) else "station_top_held" if b in held else "top_edge_upper")
            out.append((t, a, b, kind))
    return out

_tr = {}
def vt(ax):
    if ax not in _tr:
        _tr[ax] = 29_600_000 + ax
        ops.geomTransf("Linear", _tr[ax], 1.0 if ax == 0 else 0.0, 0.0 if ax == 0 else 1.0, 0.0)
    return _tr[ax]

if VARIANT == "release_top_edge":
    for oid, r in plan.items():
        for t, a, b, kind in top_links(oid):
            if kind == "top_edge_upper":
                ops.remove("element", t)
                ops.element("elasticBeamColumn", t, a, b, 10.0, r["e_kpa"], r["e_kpa"] / 2.4, 10.0, 10.0, 10.0, vt(r["axis"]), "-releasey", 1)

CW._static_setup(ops); CW._solve_pattern(ops, 8_300_001, loads)
state = CW.measure(ops, geo, cplan, hinge)
print("== variant", VARIANT, "fractions", FRACS)
for oid, r in plan.items():
    if r["story"] not in STOREYS: continue
    bf, sf = stiffness_factors(r["ln_m"] / r["depth_m"], "TBI")
    k = beam_shear_stiffness(e_kpa=r["e_kpa"], nu=r["nu"], ln_m=r["ln_m"], depth_m=r["depth_m"], tw_m=r["tw_m"], bending_factor=bf, shear_factor=sf)
    s = state["lintels"][oid]; ratio = abs(s["shear_kN"]) / (k * r["ln_m"]) / abs(s["rotation_rad"])
    m1, m2 = ops.eleNodes(hinge[oid])
    segs = [t for t in emap["AREA:" + oid] if ELEMENT_TAG_BASE <= t < RIGID_LINK_TAG_BASE and ops.eleType(t) == "ElasticTimoshenkoBeam3d"]
    at = {n: (t, i) for t in segs for i, n in enumerate(ops.eleNodes(t))}
    def moment(node):
        t, i = at[node]; return ops.eleResponse(t, "localForce")[4 + 6 * i]
    links = top_links(oid)
    lf = [(kind, [round(x, 1) for x in (ops.eleResponse(t, "globalForce")[0], ops.eleResponse(t, "globalForce")[2], ops.eleResponse(t, "globalForce")[4])]) for t, a, b, kind in links]
    print(oid, r["story"], r["bay"], "V", round(s["shear_kN"], 1), "M_mid", round(moment(m1), 1), round(moment(m2), 1),
          "ratio", round(ratio, 3), "links[Fx,Fz,My at beam end]", lf)
