"""Phased finite-element and stiffness review of the assembled V156 building (scratch diagnostic, no model change).

Phase 1: nodes of the wall openings (lintel/spandrel cells, the beam-hinge stations when the TBI option is on, and the
jamb lines of each opening for one storey). Phase 2: every shear-wall node. Phase 3: every node of the building.

Per phase, on the static tangent K at the unloaded elastic state (components.validation.stiffness_conditioning):
  diagonal check and stiffness contrast per DOF type, symmetry, scaled condition estimate of the principal block K_SS
  (a lower bound of the scaled condition of K), the share of the weakest and strongest scaled modes carried by the set,
  rigid-body residual K r for the six rigid motions (zero away from supports for an objective, consistent assembly),
  stiffness jumps between nodes of one element, shell geometry (aspect, angles, warping), hanging nodes on shell edges,
  and nodal balance after the NBC 105 ESM X static case (components.validation.nodal_transfer).
Phase 3 adds the storey stiffness profile for ESM X and Y and the NBC 105:2025 5.4.1.2 soft-storey screen.

Usage: python opening-wall-building-fe-check.py <scratch_dir> <SHELL|TBI>
Writes <scratch_dir>/fe_check_<mode>.json. Diagnostic numbers only, not engineering acceptance.
"""
import json, math, os, sys, time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
os.chdir(REPO)
SCR, MODE = Path(sys.argv[1]), sys.argv[2].upper()
work = SCR / os.environ.get("FE_CHECK_FOLDER", "V156_copy")  # assembled copy of Saved_Project_V156 (optional mesh variant)
os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "TBI" if MODE == "TBI" else ""

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree
import openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.model.wall_sets import wall_sets
from components.validation import stiffness_conditioning as sc
from components.validation import nodal_transfer as nt
from components.validation import coupled_wall as CW
from components.validation.storey_stiffness_profile import screen
from components.shared.file_hashing import sha256_file

T0 = time.time()
log = lambda *a: print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)
data = json.loads((work / "OpenSees_Complete_Model_Data_V118.json").read_bytes())
# lintel geometry from the historical 2x1 export (mesh-independent ids, axes and spans)
plan = lintel_beam_hinge_plan(json.loads((SCR / "V156_copy" / "OpenSees_Complete_Model_Data_V118.json").read_bytes()),
                              "TBI", with_demand=False)
sets = wall_sets(data)
mp_file = SCR / f"emap_{MODE}.json"
LINK_FACTOR = os.environ.get("LINTEL_LINK_FACTOR", "").strip()  # optional sweep of the TBI rigid-link section factor
if LINK_FACTOR:
    import components.model.lintel_beam_hinge as LBH
    LBH.RIGID_LINK_SECTION_FACTOR = float(LINK_FACTOR)
    MODE = f"{MODE}_f{LINK_FACTOR}"
if os.environ.get("FE_CHECK_FOLDER"):
    MODE = f"{MODE}_{os.environ['FE_CHECK_FOLDER']}"
built = build_complete_model(work, mode="elastic", preload=False, limit_state="ULS", element_map_output=mp_file)
emap = json.loads(mp_file.read_text())
log("built", MODE, len(ops.getNodeTags()), "nodes", len(ops.getEleTags()), "elements")

coords = {int(n): np.array(ops.nodeCoord(n), float) for n in ops.getNodeTags()}
elements = {int(t): [int(n) for n in ops.eleNodes(t)] for t in ops.getEleTags()}
etype = {t: str(ops.eleType(t)) for t in elements}
fixed = {int(n): [int(d) for d in ops.getFixedDOFs(n)] for n in ops.getFixedNodes()}
obj_of = {int(t): k.split(":", 1)[1] for k, ts in emap.items() if k.startswith("AREA:") for t in ts}
cat_of_obj = {str(c["object"]): c["category"] for c in data["shells"]}
floors = sorted({round(g["master_xyz"][2], 9) for g in data["diaphragms"]})
base_z = float(data.get("base_z_m", 0.0))
levels = [base_z] + floors

# ---------------------------------------------------------------- node sets
open_objs = set(plan) | {o for v in sets.values() if v["kind"] == "SPANDREL" for o in v["objects"]}
wall_elems = {t for t, o in obj_of.items() if cat_of_obj.get(o) == "SHEAR WALL" and t in elements}
wall_nodes = {n for t in wall_elems for n in elements[t]}
opening = set()
for o in open_objs:
    for t in emap.get("AREA:" + o, ()):
        if t in elements:
            opening.update(elements[t])
jamb_rows = 0
for oid, r in plan.items():
    ax = r["axis"]
    across = 1 - ax
    plane = coords[int(r["left_bottom"])][across]
    zb = max([z for z in levels if z < r["z_bottom"] - 1e-6], default=base_z)
    for n in wall_nodes:
        c = coords[n]
        if abs(c[across] - plane) < 1e-3 and zb - 1e-6 <= c[2] <= r["z_top"] + 1e-6 and \
                min(abs(c[ax] - r["s_left"]), abs(c[ax] - r["s_right"])) < 1e-3:
            opening.add(n)
            jamb_rows += 1
PHASES = {"1_openings": opening, "2_shear_walls": wall_nodes | opening, "3_building": set(coords)}
log("sets", {k: len(v) for k, v in PHASES.items()}, "jamb hits", jamb_rows)

# ---------------------------------------------------------------- tangent
# openseespy 3.8.0 returns [] for printA('-ret', '-sparse') and exposes no element stiffness response, so the
# launcher-38 route (stiffness_conditioning.tangent_from_domain) cannot form K for this building here. K is assembled
# instead from element resisting forces under unit nodal displacements (exact for these geometrically linear elastic
# elements), zeroLength from its material tangents, then reduced by the rigid-diaphragm transformation
# u_s = u_m + theta_z x (x_s - x_m) on UX, UY, RZ and the fixities. Verified below against the OpenSees ESM X solution.
NAMES = ("UX", "UY", "UZ", "RX", "RY", "RZ")
node_list = sorted(coords)
gidx = {n: i for i, n in enumerate(node_list)}
N6 = 6 * len(node_list)
adj = defaultdict(list)
for t, ns in elements.items():
    for n in ns:
        adj[n].append(t)
gd = {t: np.array([6 * gidx[n] + k for n in ns for k in range(6)]) for t, ns in elements.items()}
rows, cols, vals = [], [], []
for t, ns in elements.items():
    if etype[t] != "ZeroLength":
        continue
    a, b = ns
    if np.linalg.norm(coords[a] - coords[b]) > 1e-9:
        raise RuntimeError(f"zeroLength {t} is not coincident")
    kk = [float(ops.eleResponse(t, "material", str(i), "tangent")[0]) for i in range(1, 7)]
    for i, d in enumerate((3, 1, 2, 4, 5, 6)):  # builder order: shear spring on dir 3, then rigid dirs (global axes)
        ia, ib = 6 * gidx[a] + d - 1, 6 * gidx[b] + d - 1
        rows += [ia, ia, ib, ib]; cols += [ia, ib, ia, ib]; vals += [kk[i], -kk[i], -kk[i], kk[i]]
rows, cols, vals = [np.array(rows, int)], [np.array(cols, int)], [np.array(vals, float)]
base = {t: np.array(ops.eleForce(t), float) for t in elements if etype[t] != "ZeroLength"}
for t, f in base.items():
    if f.size != gd[t].size:
        raise RuntimeError(f"Element {t} force size {f.size} != {gd[t].size}")
for n in node_list:
    for d in range(1, 7):
        ops.setNodeDisp(n, d, 1.0, "-commit")
        col = 6 * gidx[n] + d - 1
        for t in adj[n]:
            if etype[t] == "ZeroLength":
                continue
            f = np.array(ops.eleForce(t), float) - base[t]
            nz = np.abs(f) > 0
            rows.append(gd[t][nz]); cols.append(np.full(int(nz.sum()), col)); vals.append(f[nz])
        ops.setNodeDisp(n, d, 0.0, "-commit")
Kfull = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N6, N6))
log("element-by-element K assembled", Kfull.nnz, "nonzeros")
slave_of = {}
for r_ in ops.getRetainedNodes():
    for c_ in ops.getConstrainedNodes(int(r_)):
        if list(ops.getConstrainedDOFs(int(c_), int(r_))) != [1, 2, 6]:
            raise RuntimeError("Only rigid-diaphragm constraints are handled")
        slave_of[int(c_)] = int(r_)
owners, eq_of = [], {}
for n in node_list:
    for d in range(1, 7):
        if d in fixed.get(n, ()) or (n in slave_of and d in (1, 2, 6)):
            continue
        eq_of[(n, d)] = len(owners)
        owners.append((n, NAMES[d - 1]))
tr, tc, tv = [], [], []
for n in node_list:
    for d in range(1, 7):
        g = 6 * gidx[n] + d - 1
        if (n, d) in eq_of:
            tr.append(g); tc.append(eq_of[(n, d)]); tv.append(1.0)
        elif n in slave_of and d in (1, 2, 6):
            m = slave_of[n]
            dx, dy = coords[n][:2] - coords[m][:2]
            if (m, d) in eq_of:
                tr.append(g); tc.append(eq_of[(m, d)]); tv.append(1.0)
            if d in (1, 2) and (m, 6) in eq_of:
                tr.append(g); tc.append(eq_of[(m, 6)]); tv.append(-dy if d == 1 else dx)
T = sp.csr_matrix((tv, (tr, tc)), shape=(N6, len(owners)))
K = (T.T @ Kfull @ T).tocsr()
n_eq = K.shape[0]
kinfo = dict(route="element-by-element unit-displacement assembly + rigid-diaphragm transformation",
             constraints="Transformation (rebuilt)", nnz=int(K.nnz))
eq_node = np.array([o[0] for o in owners])
eq_dof = np.array([o[1] for o in owners])
log("tangent", n_eq, "equations")
diag = K.diagonal()
node_eqs = defaultdict(dict)
for i, (n, d) in enumerate(owners):
    node_eqs[n][d] = i

# rigid-body residual on the UNSUPPORTED, UNCONSTRAINED K: zero at every DOF for an objective assembly
centre = np.mean(np.array(list(coords.values())), axis=0)
X = np.array([coords[n] - centre for n in node_list])
near_support = set()  # not needed: Kfull carries no fixity
Kabs = abs(Kfull)
rigid_res = {}
for m, name in enumerate(("TX", "TY", "TZ", "RX", "RY", "RZ")):
    r = np.zeros((len(node_list), 6))
    if m < 3:
        r[:, m] = 1.0
    else:
        w = np.zeros(3); w[m - 3] = 1.0
        r[:, :3] = np.cross(w, X); r[:, 3:] = w
    r = r.ravel()
    # residual relative to the row's force under a unit motion of the largest rigid amplitude (a row-local
    # scale |K||r| understates it near the rotation axis and turns round-off into large ratios)
    res, scale = Kfull @ r, (Kabs @ np.ones(N6)) * np.abs(r).max()
    rel = np.where(scale > 0, np.abs(res) / np.where(scale > 0, scale, 1.0), 0.0)
    rigid_res[name] = rel.reshape(-1, 6)
log("rigid-body residuals formed")
sym = abs(Kfull - Kfull.T).max() / abs(Kfull).max()
log("Kfull relative asymmetry", sym)

# ---------------------------------------------------------------- shell geometry and hanging nodes
shells = {t: ns for t, ns in elements.items() if len(ns) == 4 and "Shell" in etype[t]}
def quad_quality(ns):
    p = [coords[n] for n in ns]
    edges = [np.linalg.norm(p[(i + 1) % 4] - p[i]) for i in range(4)]
    angles = []
    for i in range(4):
        a, b = p[i - 1] - p[i], p[(i + 1) % 4] - p[i]
        angles.append(math.degrees(math.acos(np.clip(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1))))
    nrm = np.cross(p[2] - p[0], p[3] - p[1])
    nrm /= np.linalg.norm(nrm)
    warp = abs((p[1] - p[0]) @ nrm) / (0.5 * (np.linalg.norm(p[2] - p[0]) + np.linalg.norm(p[3] - p[1])))
    return dict(aspect=max(edges) / min(edges), min_angle=min(angles), max_angle=max(angles), warp=warp,
                min_edge=min(edges), max_edge=max(edges))
quality = {t: quad_quality(ns) for t, ns in shells.items()}
tags_all = np.array(sorted(coords))
tree = cKDTree(np.array([coords[n] for n in tags_all]))
constrained_nodes = {int(c) for r_ in ops.getRetainedNodes() for c in ops.getConstrainedNodes(int(r_))}
hanging = []
for t, ns in shells.items():
    for i in range(4):
        a, b = coords[ns[i]], coords[ns[(i + 1) % 4]]
        L = np.linalg.norm(b - a)
        for j in tree.query_ball_point(0.5 * (a + b), 0.5 * L + 1e-6):
            n = int(tags_all[j])
            if n in ns:
                continue
            s = (coords[n] - a) @ (b - a) / L ** 2
            if 1e-6 < s < 1 - 1e-6 and np.linalg.norm(a + s * (b - a) - coords[n]) < 1e-5:
                hanging.append(dict(element=t, object=obj_of.get(t), node=n, s=round(float(s), 4),
                                    constrained=n in constrained_nodes,
                                    node_elements=sorted({etype[e] for e, es in elements.items() if n in es})))
log("hanging scan", len(hanging))

# ---------------------------------------------------------------- spectra modes (weakest/strongest scaled)
d_inv = 1.0 / np.sqrt(diag)
A = sp.diags(d_inv) @ K @ sp.diags(d_inv)
A = 0.5 * (A + A.T)
try:
    w_lo, v_lo = spla.eigsh(A.tocsc(), k=6, sigma=0.0, which="LM")
    try:  # many identical rigid links cluster the top of the spectrum; bound the ARPACK effort
        w_hi, v_hi = spla.eigsh(A, k=6, which="LA", tol=1e-6, maxiter=3000)
    except spla.ArpackNoConvergence as exc:
        w_hi, v_hi = exc.eigenvalues, exc.eigenvectors
        if not len(w_hi):  # Gershgorin bound with unit diagonal: lambda_max <= max row sum of |A|
            w_hi, v_hi = np.array([float(abs(A).sum(axis=1).max())]), None
    spectral = dict(lambda_min=float(w_lo.min()), lambda_max=float(w_hi.max()),
                    kappa2_scaled=float(w_hi.max() / w_lo.min()),
                    lambda_max_route="ARPACK" if v_hi is not None else "Gershgorin upper bound")
except Exception as exc:  # noqa: BLE001
    spectral, v_lo, v_hi, w_lo, w_hi = dict(error=str(exc)), None, None, None, None
log("eigs", spectral)

def mode_rows(vals, vecs, S_idx, label):
    rows = []
    if vecs is None:
        return rows
    for k in np.argsort(vals):
        v = vecs[:, k] ** 2
        top = np.argsort(-v)[:5]
        rows.append(dict(which=label, eigenvalue=float(vals[k]), share_in_set=float(v[S_idx].sum() / v.sum()),
                         top=[dict(node=int(eq_node[i]), dof=str(eq_dof[i]), share=float(v[i]),
                                   object=next((obj_of[e] for e, es in elements.items() if int(eq_node[i]) in es
                                                and e in obj_of), None),
                                   elements=sorted({etype[e] for e, es in elements.items() if int(eq_node[i]) in es}))
                              for i in top]))
    return rows

# ---------------------------------------------------------------- ESM X static case and nodal transfer
cfg = CW.spectrum_config(dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2,
                              damping=0.05, T1_X=2.0386, T1_Y=1.702))
for tag in ops.getPatterns():
    ops.remove("loadPattern", tag)
storey = {}
transfer = None
for axis in ("X", "Y"):
    esm, forces = CW.esm_forces(work, cfg, axis)
    dof = 0 if axis == "X" else 1
    CW._static_setup(ops)
    CW._solve_pattern(ops, 9100 + dof, [(n, [f if i == dof else 0.0 for i in range(6)]) for n, f in forces])
    masters = sorted(((g["master_xyz"][2], int(g["master_tag"])) for g in data["diaphragms"]))
    disp = [ops.nodeDisp(m, dof + 1) for _, m in masters]
    fz = sorted(((coords[n][2], f) for n, f in forces))
    rows = []
    for i, (z, m) in enumerate(masters):
        shear = sum(f for zz, f in fz if zz >= z - 1e-6)
        drift = disp[i] - (disp[i - 1] if i else 0.0)
        rows.append((i + 1, shear / drift if drift else float("nan")))
    storey[axis] = rows
    if axis == "X":
        transfer = nt.analyse(nt.snapshot_from_domain(ops, label="V156 " + MODE, state="ESM X ULS elastic"))
        # independent check of the assembled K: solve K u = F and compare with the OpenSees displacements
        F = np.zeros(n_eq)
        for nn, f in forces:
            F[eq_of[(int(nn), 1)]] += f
        u_mine = spla.spsolve(K.tocsc(), F)
        u_ops = np.array([ops.nodeDisp(int(nn), NAMES.index(d) + 1) for nn, d in owners])
        verify = dict(max_abs_u_opensees=float(np.abs(u_ops).max()),
                      max_abs_difference=float(np.abs(u_mine - u_ops).max()),
                      relative=float(np.abs(u_mine - u_ops).max() / np.abs(u_ops).max()),
                      residual_K_u_ops_minus_F=float(np.abs(K @ u_ops - F).max() / np.abs(F).max()))
        log("K verification", verify)
        lintel_ratio = None
        if built.get("lintel_hinge_tags"):
            from components.sections.coupling_beam_hinge import beam_shear_stiffness, stiffness_factors
            geo = CW.geometry(data)
            ptags = {t for o in geo["piers"].values() for obj in o for t in emap.get("AREA:" + obj, ())}
            cplan = CW.cut_plan(geo, emap, {t: ops.eleNodes(t) for t in ptags}, shell_lintels=False)
            state = CW.measure(ops, geo, cplan, built["lintel_hinge_tags"])
            ratios = []
            for oid, r in plan.items():
                bf, sf = stiffness_factors(r["ln_m"] / r["depth_m"], "TBI")
                k = beam_shear_stiffness(e_kpa=r["e_kpa"], nu=r["nu"], ln_m=r["ln_m"], depth_m=r["depth_m"],
                                         tw_m=r["tw_m"], bending_factor=bf, shear_factor=sf)
                st = state["lintels"][oid]
                if st["rotation_rad"]:
                    ratios.append(abs(st["shear_kN"]) / (k * r["ln_m"]) / abs(st["rotation_rad"]))
            lintel_ratio = dict(count=len(ratios), min=float(min(ratios)), median=float(np.median(ratios)),
                                max=float(max(ratios)))
            log("lintel V/(k ln theta)", lintel_ratio)
    CW._clear_pattern(ops, 9100 + dof)
log("static cases done")
soft = screen({("ESM", ax): rows for ax, rows in storey.items()})

# ---------------------------------------------------------------- per-phase report
def jumps(S):
    out = defaultdict(list)
    for t, ns in elements.items():
        if not any(n in S for n in ns):
            continue
        for d in ("UX", "UY", "UZ", "RX", "RY", "RZ"):
            vals = [(diag[node_eqs[n][d]], n) for n in ns if d in node_eqs.get(n, {})]
            if len(vals) > 1:
                lo, hi = min(vals), max(vals)
                out[d].append((hi[0] / lo[0], t, lo[1], hi[1]))
    rows = []
    for d, v in sorted(out.items()):
        v.sort(key=lambda x: -x[0])
        r = np.array([x[0] for x in v])
        rows.append(dict(dof=d, pairs=len(v), p50=float(np.median(r)), p99=float(np.percentile(r, 99)),
                         max=float(r.max()), worst=[dict(ratio=float(x[0]), element=x[1], type=etype[x[1]],
                                                        object=obj_of.get(x[1]), soft_node=x[2], stiff_node=x[3])
                                                   for x in v[:3]]))
    return rows

def property_jumps(S):
    cells = {str(c["object"]): c["properties"] for c in data["shells"]}
    edge = defaultdict(list)
    for t, ns in shells.items():
        if t in obj_of and any(n in S for n in ns):
            for i in range(4):
                edge[frozenset((ns[i], ns[(i + 1) % 4]))].append(t)
    worst = []
    for e, ts in edge.items():
        if len(ts) < 2:
            continue
        et = [cells[obj_of[t]]["E"] * cells[obj_of[t]]["thickness"] for t in ts]
        worst.append((max(et) / min(et), ts))
    worst.sort(key=lambda x: -x[0])
    return dict(shared_edges=len(worst), max_Et_ratio=worst[0][0] if worst else None,
                worst=[dict(ratio=w, elements=ts, objects=[obj_of[t] for t in ts]) for w, ts in worst[:3]])

report = dict(mode=MODE, source_sha256=sha256_file(REPO / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"),
              work_sha256=sha256_file(work / "OpenSees_Complete_Model_Data_V118.json"),
              equations=n_eq, nodes=len(coords), elements=len(elements),
              element_types=dict(sorted(defaultdict(int, {k: sum(1 for v in etype.values() if v == k)
                                                          for k in set(etype.values())}).items())),
              tangent=kinfo, spectral=spectral, asymmetry_Kfull=float(sym), asymmetry=sc.asymmetry(K), phases={},
              storey_stiffness={ax: rows for ax, rows in storey.items()}, soft_storey=soft,
              K_verification_esm_x=verify, lintel_shear_over_formula=lintel_ratio,
              transfer=dict(status=transfer["status"], counts=transfer["counts"],
                            support_reaction_total=transfer["support_reaction_total"]))
for name, S in PHASES.items():
    idx = np.array([i for i in range(n_eq) if eq_node[i] in S])
    ownS = [owners[i] for i in idx]
    KSS = K[idx][:, idx]
    dr = sc.diagonal_review(KSS, ownS)
    try:
        cond = sc.condition_dense(KSS.toarray(), ownS) if len(idx) <= 2500 else sc.condition_sparse(KSS, ownS)
        cond.pop("weakest_direction", None); cond.pop("strongest_direction", None)
        cond["digits_at_risk_scaled"] = sc.digits_at_risk(cond["scaled"])
        cond["digits_at_risk_raw"] = sc.digits_at_risk(cond["raw"])
    except Exception as exc:  # noqa: BLE001
        cond = dict(error=str(exc))
    rb = {}
    rows_S = np.array([gidx[n] for n in S])
    for m, rel in rigid_res.items():
        sub = rel[rows_S]
        k = np.unravel_index(np.argmax(sub), sub.shape)
        wn = int(node_list[rows_S[k[0]]])
        rb[m] = dict(max_relative=float(sub.max()), dofs_over_1e_8=int((sub > 1e-8).sum()), worst_node=wn,
                     worst_dof=NAMES[k[1]], worst_elements=sorted({etype[e] for e in adj[wn]}))
    sh = [quality[t] for t in shells if any(n in S for n in shells[t])]
    q = dict(shells=len(sh))
    if sh:
        for key in ("aspect", "min_angle", "max_angle", "warp"):
            vals = np.array([x[key] for x in sh])
            q[key] = dict(min=float(vals.min()), p50=float(np.median(vals)), max=float(vals.max()))
        q["aspect_over_4"] = int(sum(x["aspect"] > 4 for x in sh))
        q["angle_outside_45_135"] = int(sum(x["min_angle"] < 45 or x["max_angle"] > 135 for x in sh))
        q["warp_over_0.01"] = int(sum(x["warp"] > 0.01 for x in sh))
    hang = [h for h in hanging if h["node"] in S or any(n in S for n in shells[h["element"]])]
    free = [f for f in transfer["free_dof_imbalance"] if f["node"] in S]
    report["phases"][name] = dict(
        nodes=len(S), equations=int(len(idx)), diagonal=dr, condition_principal_block=cond,
        weak_modes=mode_rows(w_lo, v_lo, idx, "weakest") if w_lo is not None else [],
        strong_modes=mode_rows(w_hi, v_hi, idx, "strongest") if v_hi is not None else [],
        rigid_body=rb, shell_quality=q,
        hanging_nodes=dict(count=len(hang), unconstrained=sum(not h["constrained"] for h in hang), first=hang[:5]),
        diagonal_jumps=jumps(S), shell_Et_jumps=property_jumps(S),
        esm_x_free_dof_flags_in_set=len(free), esm_x_free_dof_worst=free[:3])
    log("phase", name, "done")
out = SCR / f"fe_check_{MODE}.json"
out.write_text(json.dumps(report, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
log("wrote", out)
