"""R90 standalone seismic analysis. Embedded verbatim by linear_domain.
[REF docs/source/components/model/portable_linear.py.md]
"""
import csv
import math
import time
from pathlib import Path

import numpy as np


def coefficient(period, state, dynamic=False):
    """NBC 105:2025 Table 4-1 soil C, §§6.1 and 7.1. Fixed R90 site and system.

    [REF docs/source/components/model/portable_linear.py.md]
    """
    if not 0 < period <= 6 or state not in ("uls", "sls"):
        raise ValueError("Invalid spectrum period or state")
    shape = 1 + 15*period if dynamic and period < .1 else min(2.5, 2.5/period, 10/period**2)
    return .35 * shape * (1/(3.5*1.4) if state == "uls" else .2/1.2)


def scale_forces(esm, raw):
    """NBC §7.5 p.41. Apply only to forces, story shear and reactions.

    [REF docs/source/components/model/portable_linear.py.md]
    """
    if min(esm, raw) <= 0 or not math.isfinite(esm+raw):
        raise ValueError("Invalid base shear")
    return max(1., esm/raw)


def cqc(values, rho):
    """Complete quadratic combination of modal values. [REF docs/source/components/model/portable_linear.py.md]"""
    matrix = np.asarray(values).reshape(len(rho), -1)
    q = np.sum(matrix * (rho @ matrix), axis=0)
    if not np.all(np.isfinite(q)) or np.any(q < -1.e-9*np.maximum(1., np.sum(matrix**2, axis=0))):
        raise ArithmeticError("Check modal quadratic form")
    return np.sqrt(np.maximum(q, 0)).reshape(np.shape(values)[1:])


class _Sparse:
    """Cache the factor only for byte-identical CSR inputs. Refine against the original matrix."""
    def __init__(self):
        self.identity = None

    def solve(self, *, index_ptr, indices, values, rhs, x, num_eqn, nnz, **options):
        import hashlib
        from scipy.sparse import csr_matrix
        from scipy.sparse.linalg import splu
        h = hashlib.sha256()
        for array in (index_ptr, indices, values):
            h.update(array)
        if self.identity != h.digest():
            self.identity = None
            self.lu = None
            matrix = csr_matrix((np.frombuffer(values, np.float64, nnz).copy(),
                                 np.frombuffer(indices, np.int32, nnz).copy(),
                                 np.frombuffer(index_ptr, np.int32, num_eqn+1).copy()), shape=(num_eqn, num_eqn))
            matrix.sum_duplicates()
            matrix.eliminate_zeros()
            self.norm = float(abs(matrix).sum(axis=1).max())
            self.lu = splu(matrix.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0,
                           options={"SymmetricMode": True})
            self.matrix = matrix
            self.identity = h.digest()
        b = np.frombuffer(rhs, np.float64, num_eqn)
        u = self.lu.solve(b)
        u += self.lu.solve(b-self.matrix@u)
        error = np.max(abs(b-self.matrix@u))
        if not np.isfinite(error) or error > 1.e-10*(self.norm*np.max(abs(u))+np.max(abs(b))):
            return -1
        np.frombuffer(x, np.float64, num_eqn)[:] = u
        return 0


_sparse = _Sparse()


def _setup(second):
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("PythonSparse", {"solver": _sparse, "scheme": "CSR"})
    if second:
        ops.test("NormUnbalance", .001, 30)
        ops.algorithm("ModifiedNewton", "-factoronce")
    else:
        ops.algorithm("Linear", "-factorOnce")
    ops.integrator("LoadControl", 1.)
    ops.analysis("Static")


def _response(expected):
    ops.reactions()
    reactions = np.array([ops.nodeReaction(n) for n in MODEL["supports"]])
    error = reactions[:, :3].sum(axis=0) + expected
    if not np.all(np.isfinite(error)) or np.max(abs(error)) > .05:
        raise RuntimeError(f"Unbalanced forces (kN) {error}")
    return reactions


def _masters():
    return np.asarray([ops.nodeDisp(n) for n in INPUT["masters"]])[:, [0, 1, 5]]


def _edges(u, axis):
    # R90 has common master coordinates and plan bounds at every level.
    i = "XY".index(axis)
    w = INPUT["width"][i]
    du = np.diff(u, axis=0, prepend=np.zeros((1, 3)))
    return (du[:, i, None] + du[:, 2, None]*np.array([-.5*w, .5*w])) / np.diff(INPUT["z"], prepend=0.)[:, None]


def _load_vectors():
    build("gravity", linear=True)
    dead, live = {}, {}
    for tag, name in MODEL["patterns"].items():
        target = live if name == "Live" else dead
        for n, v in zip(ops.getNodeLoadTags(tag), np.reshape(ops.getNodeLoadData(tag), (-1, 6)), strict=True):
            target[n] = target.get(n, 0.) + v
    nodes = sorted(set(dead) | set(live))
    zero = np.zeros(6)
    return nodes, np.array([dead.get(n, zero) for n in nodes]), np.array([live.get(n, zero) for n in nodes])


def _static(vectors, forces=None, axis="X", ecc=0, second=True):
    for tag in ops.getPatterns():
        ops.remove("loadPattern", tag)
    ops.remove("timeSeries", 990001)
    ops.reset()
    ops.wipeAnalysis()
    ops.timeSeries("Linear", 990001)
    ops.pattern("Plain", 990001, 990001)
    expected = np.zeros(3)
    if vectors is not None:
        tags, values = vectors
        expected = values[:, :3].sum(axis=0)
        for tag, v in zip(tags, values, strict=True):
            ops.load(tag, *v)
    if forces is not None:
        i = "XY".index(axis)
        expected[i] += sum(forces)
        for n, f in zip(INPUT["masters"], forces, strict=True):
            ops.load(n, f if i == 0 else 0., f if i else 0., 0., 0., 0.,
                     (2*i-1)*ecc*.05*INPUT["width"][i]*f)
    _setup(second)
    if ops.analyze(1) != 0:
        raise RuntimeError("Static solve failed")
    return _masters(), _response(expected)


def _forces(t, state):
    weights = np.asarray(INPUT["weights"])
    terms = weights*np.power(INPUT["z"], min(2., max(1., .75+.5*t)))
    return coefficient(t, state)*weights.sum()*terms/terms.sum()


def _esm(folder, state, structure, vectors):
    tags, dead, live = vectors
    weights = np.array(INPUT["weights"])
    ref, bases, first = {}, {}, {}
    structure(first=True)
    for i, axis in enumerate("XY"):
        empirical = .075 * INPUT["z"][-1]**.75 / math.sqrt(INPUT["aw"][i])
        seed = _forces(empirical, state)
        u = _static(None, seed, axis, second=False)[0][:, i]
        rayleigh = 2*math.pi*math.sqrt((weights @ (u*u))/(9.81*(seed @ u)))
        t = min(rayleigh, 1.25*empirical)
        forces = _forces(t, state)
        ref[axis] = dict(empirical_s=empirical, rayleigh_s=rayleigh, period_s=t, esm_kN=sum(forces))
        bases[axis] = forces
        for ecc in (-1, 1):
            first[axis, ecc] = _static(None, forces, axis, ecc, False)[0]
        print(state, axis, ref[axis], flush=True)
    structure()
    if state == "uls":
        d, l = INPUT["strengthGravity"]
        u, reactions = _static((tags, d*dead+l*live))
        np.savetxt(folder/"ULS_gravity_supports.csv", np.c_[MODEL["supports"], reactions], delimiter=",")
    records, peak, cache = [], {}, {}
    for name, axis, factor, ecc, d, l in INPUT["schedule"][state]:
        load = (tags, d*dead+l*live)
        if (d, l) not in cache:
            cache[d, l] = _static(load)[0]
        u, reactions = _static(load, factor*bases[axis], axis, ecc)
        lateral = u-cache[d, l]
        plain = factor*first[axis, ecc]
        drift = np.max(abs(_edges(lateral, axis)), axis=1)
        drift0 = np.max(abs(_edges(plain, axis)), axis=1)
        shear = np.cumsum((factor*bases[axis])[::-1])[::-1]
        initial = name.startswith("IS_INITIAL")
        amp = 1 if initial else .85*(3.5 if state == "uls" else 1.)
        group = ("IS_" if initial else "ESM_")+axis
        peak[group] = max(peak.get(group, 0.), float(max(drift)*amp))
        for j, f in enumerate(shear):
            records.append([name, j+1, axis, d, l, factor, ecc, factor*bases[axis][j], f,
                            *lateral[j], drift0[j], drift[j], drift[j]/drift0[j] if drift0[j] else "",
                            "" if initial else amp*drift[j]])
        np.savetxt(folder/(name+"_supports.csv"), np.c_[MODEL["supports"], reactions], delimiter=",")
        print(name, max(drift), flush=True)
    with (folder/(state+"_static.csv")).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("case storey axis D L E ecc Fi_kN V_kN ux_m uy_m rz_rad first pdelta ratio design_drift".split())
        writer.writerows(records)
    return ref, peak


def _gravity(profile):
    build(profile, linear=True)
    applied = sum(-sum(ops.getNodeLoadData(t)[2::6]) for t in ops.getPatterns())
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("PythonSparse", {"solver": _sparse, "scheme": "CSR"})
    ops.test("NormDispIncr", 1e-8, 50)
    ops.algorithm("ModifiedNewton", "-factoronce")
    ops.integrator("LoadControl", .2)
    ops.analysis("Static")
    if ops.analyze(5) != 0:
        raise RuntimeError("Gravity failed")
    reactions = _response([0., 0., -applied])
    ops.loadConst("-time", 0.)
    print("gravity", profile, applied, reactions[:, 2].sum(), flush=True)
    return reactions

def _preload_frames(ops, tags, supports, frame_tags):
    """Freeze the axial term for offset-free, unloaded elastic PDelta frames.

    [REF docs/validation/NET20_TANGENT.md]
    """
    if not frame_tags:
        return None
    selected = [(k, t) for k, t in enumerate(tags) if t in frame_tags]
    if len(selected) != len(frame_tags):
        raise ValueError("PDelta transform / frame mismatch")
    ids, elements = map(np.array, zip(*selected))
    nodes = np.array([ops.eleNodes(int(t)) for t in elements], dtype=int)
    unique, mapping = np.unique(nodes, return_inverse=True)
    ij = mapping.reshape(-1, 2)
    xyz = np.array([ops.nodeCoord(int(n)) for n in unique])
    chords = xyz[ij[:, 1]] - xyz[ij[:, 0]]
    length = np.linalg.norm(chords, axis=1)
    if not np.all(length > 0):
        raise ValueError("Degenerate PDelta member")
    axis = chords / length[:, None]
    axial = np.einsum("ij,ij->i", [ops.eleForce(int(t))[6:9] for t in elements], axis)
    index = {n: j for j, n in enumerate(supports)}
    anchors = np.array([[index.get(n, -1) for n in pair] for pair in nodes])
    return ids, unique, ij, axis, length, axial, anchors


def _recover_tangent(ops, data, sizes, baseline, modal, reaction, sign):
    """Recover K(preload) times modal displacement, before participation and CQC.

    [REF docs/validation/NET20_TANGENT.md]
    """
    if data is None:
        return
    ids, nodes, ij, axis, length, axial, anchors = data
    if not np.all(np.asarray(sizes)[ids] == 12):
        raise ValueError("Expected 12 frame end components")
    start = (np.cumsum(sizes)-sizes)[ids, None] + np.arange(3)
    current = np.einsum("ij,ij->i", baseline[start+6] + sign*modal[start+6], axis)
    u = np.array([ops.nodeDisp(int(n))[:3] for n in nodes])
    rel = u[ij[:, 0]] - u[ij[:, 1]]
    transverse = rel - axis * np.sum(rel*axis, axis=1)[:, None]
    delta = sign * ((axial-current)/length)[:, None] * transverse
    modal[start] += delta
    modal[start+6] -= delta
    for j, force in enumerate((delta, -delta)):
        fixed = anchors[:, j] >= 0
        np.add.at(reaction[:, :3], anchors[fixed, j], force[fixed])


def _spectrum(folder, state, references):
    """NBC §§7.1–7.5. Reuse the current gravity state and one modal field for both axes."""
    import gc
    global _sparse
    _sparse = _Sparse()
    gc.collect()
    _gravity(state)
    lam = np.array(ops.eigen("PythonSparse", 40, {"solver": SparseEigen(), "scheme": "CSR"}))
    if len(lam) != 40 or not np.all(np.isfinite(lam) & (lam > 0)):
        raise RuntimeError("Invalid spectrum modes")
    omega = np.sqrt(lam)
    periods = 2*math.pi/omega
    if np.max(omega)/(2*math.pi) >= 33:
        raise RuntimeError("NBC 7.3 missing mass correction needed")
    props = ops.modalProperties("-return")
    part = np.array([props["partiFactor"+k] for k in ("MX", "MY", "MZ", "RMX", "RMY", "RMZ")]).T
    coverage = [float(props["partiMassRatiosCumuM"+k][-1]) for k in "XY"]
    if not all(90 <= x <= 100.001 for x in coverage):
        raise RuntimeError(f"Check modal mass {coverage}")
    beta = omega[None, :]/omega[:, None]
    rho = .02*(1+beta)*beta**1.5/((1-beta**2)**2+.01*beta*(1+beta)**2)
    nodes = [n for n in ops.getNodeTags() if ops.nodeMass(n, 3) > 0.]
    mass = np.array([ops.nodeMass(n, 3) for n in nodes])
    k = np.searchsorted(INPUT["z"], [ops.nodeCoord(n, 3)-1.e-7 for n in nodes])
    free = np.array([ops.nodeCoord(n, 3)>1.e-7 for n in nodes])
    fm = np.bincount(k, weights=mass*free, minlength=len(INPUT["z"]))
    tags = ops.getEleTags()
    supports = MODEL["supports"]
    def forces():
        return np.concatenate([ops.eleForce(n) for n in tags])
    def rsa(dof, sa, mode):
        ops.responseSpectrumAnalysis(dof, "-Tn", 0., 6., "-Sa", sa, sa, "-mode", mode)
    frames = _preload_frames(ops, tags, supports, PDELTA_TAGS)
    rsa(1, 0., 1)
    baseline = forces()
    # RSA sets modal trial displacements. Match the zero-spectrum state used for end forces.
    ops.reactions()
    zero_reactions = np.array([ops.nodeReaction(n) for n in supports])
    sizes = [len(ops.eleForce(tag)) for tag in tags]
    if not np.all(np.isfinite(baseline)):
        raise RuntimeError("Invalid element force response")
    rows = []
    # One displacement eigenfield per mode, normalized to unit participation.
    modal = np.empty((len(lam), len(baseline)))
    for j, t in enumerate(periods):
        mode = j+1
        sa = 9.81*coefficient(t, state, dynamic=True)
        eigen = np.array([ops.nodeEigenvector(n, mode)[:3] for n in nodes])
        gm = float(mass @ np.sum(eigen**2, axis=1))
        if not gm > 0:
            raise RuntimeError("Zero generalized mass")
        torque = fm @ np.array([ops.nodeEigenvector(n, mode, 6) for n in INPUT["masters"]])
        level = np.array([np.bincount(k, weights=mass*free*eigen[:, i], minlength=len(fm)) for i in range(2)])
        excite = int(np.argmax(abs(part[j])))
        factor = part[j, excite]
        if abs(factor) < 1.e-20:
            raise RuntimeError("No participation factor to recover mode")
        rsa(excite+1, sa/abs(factor), mode)
        sign = np.sign(factor)
        ops.reactions()
        reaction = (np.array([ops.nodeReaction(n) for n in supports])-zero_reactions)*sign
        modal[j] = (forces()-baseline)*sign
        _recover_tangent(ops, frames, sizes, baseline, modal[j], reaction, sign)
        rows.append((gm, torque, level, _masters()*sign, reaction, sa))
    results = {}
    np.savetxt(folder/(state+"_modes.csv"), np.c_[periods, part[:, :2], props["partiMassRatiosMX"],
               props["partiMassRatiosMY"]], delimiter=",", header="T_s,GammaX,GammaY,massX_pct,massY_pct")
    for i, axis in enumerate("XY"):
        for label, ecc in (("E0", 0), ("Eplus", 1), ("Eminus", -1)):
            key = axis+"_"+label
            gamma = np.array([part[j,i]+ecc*.05*INPUT["width"][i]*torque/gm
                              for j,(gm,torque,*_) in enumerate(rows)])
            raw = float(cqc(np.array([gm*sa*part[j,i]*gamma[j]
                                      for j,(gm,_,_,_,_,sa) in enumerate(rows)]), rho))
            scale = scale_forces(references[axis]["esm_kN"], raw)
            shear = scale*cqc(np.array([np.cumsum(level[i,::-1])[::-1]*gamma[j]*sa
                                         for j,(_,_,level,_,_,sa) in enumerate(rows)]), rho)
            reactions = scale*cqc(np.array([row[4]*gamma[j] for j,row in enumerate(rows)]), rho)
            resultant = scale*float(cqc(np.array([row[4][:, i].sum()*gamma[j] for j,row in enumerate(rows)]), rho))
            if not math.isclose(resultant, scale*raw, rel_tol=1.e-4, abs_tol=.001):
                raise ArithmeticError(f"{state} {key} support resultant {resultant} vs spectral base {scale*raw} kN")
            amp = 3.5 if state == "uls" else 1.
            drift = amp*cqc(np.array([_edges(row[3], axis)*gamma[j] for j,row in enumerate(rows)]), rho)
            disp = amp*cqc(np.array([row[3][:, i]*gamma[j] for j,row in enumerate(rows)]), rho)
            peak = float(drift.max())
            results[key] = dict(raw_kN=raw, scale=scale, scaled_kN=scale*raw, drift=peak, support_kN=resultant,
                                mass_pct=coverage[i], displacement_factor=1., storey=int(np.argmax(drift)//2+1))
            prefix = state+"_"+key
            np.savetxt(folder/(prefix+"_stories.csv"), np.c_[INPUT["z"], shear, disp, drift], delimiter=",",
                       header="z_m,scaled_V_kN,design_disp_m,drift_edge1,drift_edge2")
            np.savetxt(folder/(prefix+"_supports.csv"), np.c_[supports, reactions], delimiter=",")
            # Combine each component independently. Never treat the positive envelope as concurrent.
            envelope = np.concatenate([cqc(modal[:, p:p+16384]*gamma[:,None], rho)
                                       for p in range(0, len(baseline), 16384)])
            np.savez_compressed(folder/(prefix+"_elements.npz"), tags=tags, sizes=sizes,
                                global_end_forces=scale*envelope)
            print(state, key, results[key], flush=True)
    return results


def run_standalone(stage="all", output=None):
    """Solve a fresh domain per stiffness profile. Never reuse a saved result.

    [REF docs/source/components/model/portable_linear.py.md]
    """
    from datetime import datetime
    from threadpoolctl import threadpool_limits
    if stage not in ("all", "gravity", "uls", "sls"):
        raise ValueError(stage)
    folder = Path(output) if output else Path(__file__).resolve().parent / (
        MODEL["layout"] + "_py_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    folder.mkdir(exist_ok=False)
    print(folder, flush=True)
    report = dict(layout=MODEL["layout"], model_sha256=MODEL["model_sha256"],
                  inputs=INPUT, solver=ops.version(), stage=stage)
    with threadpool_limits(limits=1):
        if stage in ("all", "gravity"):
            reactions = _gravity("gravity")
            np.savetxt(folder/"gravity_supports.csv", np.c_[MODEL["supports"], reactions], delimiter=",")
            report["gravity_kN"] = float(reactions[:, 2].sum())
            if abs(report["gravity_kN"]-INPUT["fullWeight"]) > .05:
                raise RuntimeError("Incorrect D + L")
        if stage != "gravity":
            vectors = _load_vectors()
            for state in (("uls", "sls") if stage == "all" else (stage,)):
                ref, peak = _esm(folder, state, STRUCTURES[state], vectors)
                spectra = _spectrum(folder, state, ref)
                limit = INPUT["driftLimit"][state]
                report[state] = dict(reference=ref, peak=peak, mrsm=spectra, limit=limit,
                    esm_role="comparison" if state == "uls" else "serviceability",
                    esm_drift_ok=max(peak["ESM_"+a] for a in "XY") <= limit,
                    mrsm_drift_ok=max(v["drift"] for v in spectra.values()) <= limit)
    (folder/"complete.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
    return folder
