"""Stiffness-matrix conditioning check for any assembled OpenSees domain.

Diagnostic only. A small condition number does not verify a model, and a large
one is not by itself an error: it says how many significant digits of a solve
are at risk and which nodes and degrees of freedom are responsible.

Works on the main assembled building (32 physical supports plus the 44
shear-wall mesh points, which stay shell-connected nodes and are never treated
as supports) and on any research domain, such as the tools/kobe_recovery M6
cuts. Units are those of the model (kN, m in this thesis).

Consolidates the dense check in tools/kobe_recovery/joint_condition.py
(condition(), SVD of K and of D K D with D_ii = |K_ii|^-1/2). That function is
unchanged; tests/test_stiffness_conditioning.py proves both give the same
numbers. This module adds a sparse 1-norm route for the whole building.

[REF docs/source/components/validation/stiffness_conditioning.py.md]
"""
from __future__ import annotations

import math

# Double-precision unit roundoff (IEEE 754 binary64). A solve's relative error
# is bounded by roughly kappa times this, so log10(kappa) estimates the decimal
# digits at risk (standard perturbation result; see the source note).
UNIT_ROUNDOFF = 2.0 ** -53
DENSE_LIMIT = 2500  # largest system solved by full SVD (about 50 MB of doubles)
DOF_NAMES = {(3, 6): ("UX", "UY", "UZ", "RX", "RY", "RZ"), (3, 3): ("UX", "UY", "UZ"),
             (2, 3): ("UX", "UY", "RZ"), (2, 2): ("UX", "UY")}


def dof_name(ndm, ndf, k):
    """Name of the k-th (1-based) degree of freedom of a node. [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    names = DOF_NAMES.get((ndm, ndf))
    return names[k - 1] if names else f"DOF{k}"


def _np():
    import numpy as np
    return np


def _scipy_sparse():
    try:
        import scipy.sparse as sp
        import scipy.sparse.linalg as spla
    except ImportError:
        return None, None
    return sp, spla


def from_coo(rows, cols, values, n):
    """Sum duplicate COO entries into a matrix: scipy CSC if available, else dense. [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    np = _np()
    rows, cols, values = (np.asarray(x) for x in (rows, cols, values))
    if not (rows.shape == cols.shape == values.shape):
        raise ValueError("COO arrays differ in length")
    if rows.size and (min(rows.min(), cols.min()) < 0 or max(rows.max(), cols.max()) >= n):
        raise ValueError("COO index outside the system size")
    sp, _ = _scipy_sparse()
    if sp is not None:
        return sp.csc_matrix((values.astype(float), (rows, cols)), shape=(n, n))
    dense = np.zeros((n, n))
    np.add.at(dense, (rows, cols), values)
    return dense


def _is_sparse(k):
    sp, _ = _scipy_sparse()
    return sp is not None and sp.issparse(k)


def _diagonal(k):
    np = _np()
    return np.asarray(k.diagonal(), dtype=float)


def diagonal_review(k, owners, *, limit=25):
    """Zero, negative or nonfinite diagonals and stiffness contrast per DOF type.

    Compare diagonals only within one DOF type: translations (kN/m) and
    rotations (kN m/rad) have different units.
    [REF docs/source/components/validation/stiffness_conditioning.py.md]
    """
    np = _np()
    diag = _diagonal(k)
    if len(owners) != diag.size:
        raise ValueError("One owner (node, dof name) is needed per equation")
    bad = [dict(equation=i, node=owners[i][0], dof=owners[i][1], diagonal=float(d) if math.isfinite(d) else str(d),
                problem="NONFINITE" if not math.isfinite(d) else ("ZERO" if d == 0 else "NEGATIVE"))
           for i, d in enumerate(diag) if not math.isfinite(d) or d <= 0]
    contrast = []
    for name in sorted({o[1] for o in owners}):
        idx = [i for i, o in enumerate(owners) if o[1] == name and math.isfinite(diag[i]) and diag[i] > 0]
        if not idx:
            continue
        values = diag[idx]
        lo, hi = int(np.argmin(values)), int(np.argmax(values))
        contrast.append(dict(dof=name, equations=len(idx), min_diagonal=float(values[lo]),
                             min_node=owners[idx[lo]][0], max_diagonal=float(values[hi]),
                             max_node=owners[idx[hi]][0], ratio=float(values[hi] / values[lo])))
    return dict(nonpositive_or_nonfinite_count=len(bad), nonpositive_or_nonfinite=bad[:limit],
                contrast_by_dof=contrast)


def asymmetry(k):
    """||K - K^T||_F / ||K||_F (0 for a symmetric tangent). [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    np = _np()
    if _is_sparse(k):
        d = k - k.T
        norm = math.sqrt(float(k.multiply(k).sum()))
        return math.sqrt(float(d.multiply(d).sum())) / norm if norm else 0.0
    norm = float(np.linalg.norm(k))
    return float(np.linalg.norm(k - k.T)) / norm if norm else 0.0


def scaled(k):
    """D K D with D_ii = |K_ii|^-1/2 (same scaling as joint_condition.condition). [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    np = _np()
    diag = np.abs(_diagonal(k))
    if not (np.isfinite(diag).all() and (diag > 0).all()):
        raise ValueError("Diagonal scaling needs every |K_ii| finite and positive")
    s = 1.0 / np.sqrt(diag)
    if _is_sparse(k):
        sp, _ = _scipy_sparse()
        d = sp.diags(s)
        return (d @ k @ d).tocsc()
    return k * s[:, None] * s[None, :]


def _top(vector, owners, top):
    np = _np()
    v = np.abs(np.asarray(vector, dtype=float))
    total = float((v ** 2).sum()) or 1.0
    return [dict(node=owners[j][0], dof=owners[j][1], share=float(v[j] ** 2 / total))
            for j in np.argsort(-v)[:top]]


def condition_dense(k, owners, *, top=4):
    """2-norm condition of K and of D K D by full SVD, with extreme directions.

    Returns the same raw, scaled, scaled_min and scaled_max values as
    tools/kobe_recovery/joint_condition.condition for a nonsingular matrix.
    [REF docs/source/components/validation/stiffness_conditioning.py.md]
    """
    np = _np()
    a = k.toarray() if _is_sparse(k) else np.asarray(k, dtype=float)
    if not np.isfinite(a).all():
        raise ValueError("Matrix contains nonfinite entries")
    raw = np.linalg.svd(a, compute_uv=False)
    _, s, vh = np.linalg.svd(scaled(a))
    # Numerical rank tolerance of numpy.linalg.matrix_rank: max(m, n) * eps * sigma_max.
    singular = any(v[-1] <= a.shape[0] * 2 * UNIT_ROUNDOFF * v[0] for v in (raw, s))
    return dict(norm="2", method="DENSE_SVD",
                raw=math.inf if singular else float(raw[0] / raw[-1]),
                scaled=math.inf if singular else float(s[0] / s[-1]),
                scaled_min=float(s[-1]), scaled_max=float(s[0]),
                weakest_direction=_top(vh[-1], owners, top),
                strongest_direction=_top(vh[0], owners, top))


def condition_sparse(k, owners, *, top=4, iterations=40, seed=0):
    """1-norm condition estimate of K and D K D for the whole building.

    ||A||_1 is exact; ||A^-1||_1 comes from scipy's onenormest (block 1-norm
    estimator of Higham and Tisseur 2000) driven by an LU factorization.
    Directions: inverse iteration on (D K D)^T (D K D) for the weakest and
    power iteration for the strongest. These are estimates, labelled as such.
    [REF docs/source/components/validation/stiffness_conditioning.py.md]
    """
    np = _np()
    sp, spla = _scipy_sparse()
    if sp is None:
        raise RuntimeError("The sparse route needs scipy; install it or lower the system size")

    def kappa1(a):
        a = sp.csc_matrix(a)
        try:
            lu = spla.splu(a)
        except RuntimeError:  # exactly singular factor
            return math.inf, None
        n = a.shape[0]
        inv = spla.LinearOperator((n, n), matvec=lu.solve, rmatvec=lambda x: lu.solve(x, trans="T"),
                                  dtype=float)
        norm = float(abs(a).sum(axis=0).max())
        return norm * float(spla.onenormest(inv)), lu

    raw, _ = kappa1(k)
    a = scaled(k)
    est, lu = kappa1(a)
    rng = np.random.default_rng(seed)
    weak = strong = rng.standard_normal(a.shape[0])
    if lu is not None:
        for _ in range(iterations):
            weak = lu.solve(lu.solve(weak, trans="T"))
            weak /= np.linalg.norm(weak)
    for _ in range(iterations):
        strong = a.T @ (a @ strong)
        strong /= np.linalg.norm(strong)
    return dict(norm="1 (estimate)", method="SPARSE_LU_ONENORMEST", raw=raw, scaled=est,
                weakest_direction=_top(weak, owners, top) if lu is not None else [],
                strongest_direction=_top(strong, owners, top))


def digits_at_risk(kappa):
    """log10(kappa): decimal digits a solve may lose (16 available in double). [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    return math.inf if not math.isfinite(kappa) else math.log10(max(kappa, 1.0))


def analyse(k, owners, *, dense_limit=DENSE_LIMIT, top=4):
    """Full review: diagonal check, asymmetry and condition by the right route. [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    n = k.shape[0]
    if k.shape != (n, n) or len(owners) != n:
        raise ValueError("Square matrix and one owner per equation are required")
    diag = diagonal_review(k, owners)
    result = dict(equations=n, asymmetry=asymmetry(k), diagonal=diag)
    if diag["nonpositive_or_nonfinite_count"]:
        result.update(status="SINGULAR_OR_UNSTABLE_DIAGONAL", condition=None,
                      note="Fix the listed DOFs first (free rotation without stiffness, missing "
                           "restraint or a failed element). Scaling and conditioning need positive diagonals.")
        return result
    cond = condition_dense(k, owners, top=top) if n <= dense_limit else condition_sparse(k, owners, top=top)
    cond["digits_at_risk_raw"] = digits_at_risk(cond["raw"])
    cond["digits_at_risk_scaled"] = digits_at_risk(cond["scaled"])
    result.update(status="SINGULAR" if not math.isfinite(cond["scaled"]) else "COMPUTED", condition=cond,
                  note="Diagnostic numbers, not acceptance. Read the weakest direction for the "
                       "nodes that control conditioning.")
    return result


def equation_owners(ops, *, constraints="Transformation"):
    """Map each free equation of the current analysis to (node, DOF name). [REF docs/source/components/validation/stiffness_conditioning.py.md]"""
    ndm = (
        int(ops.getNDM()[0])
        if isinstance(ops.getNDM(), (list, tuple))
        else int(ops.getNDM())
    )
    constrained = set(ops.getConstrainedNodes())
    if constrained and constraints != "Transformation":
        raise ValueError(
            "The independent equation map requires Transformation for multipoint constraints"
        )
    owners = {}
    for node in ops.getNodeTags():
        dofs = list(ops.nodeDOFs(node))
        width = len(ops.nodeDisp(node))
        physical = list(range(1, width + 1))
        if node in constrained:
            parents = ops.getRetainedNodes(node)
            if len(parents) != 1 or parents[0] in constrained:
                raise ValueError(
                    f"Cannot establish unique retained equation ownership at node {node}"
                )
            parent = parents[0]
            local = set(ops.getConstrainedDOFs(node))
            retained = ops.getRetainedDOFs(parent, node)
            parent_eqs = ops.nodeDOFs(parent)
            if not local or not retained or not local <= set(physical):
                raise ValueError(f"Invalid multipoint constraint at node {node}")
            physical = [k for k in physical if k not in local]
            if dofs[len(physical) :] != [parent_eqs[j - 1] for j in retained]:
                raise ValueError(f"Retained equation order differs at node {node}")
            dofs = dofs[: len(physical)]
        for k, eq in zip(physical, dofs, strict=True):
            if eq >= 0:
                if eq in owners:
                    raise ValueError(f"Equation {eq} owned twice")
                owners[eq] = (int(node), dof_name(ndm, width, k))
    n = int(ops.systemSize())
    if sorted(owners) != list(range(n)):
        raise ValueError(
            f"Equations do not map one-to-one onto nodes ({len(owners)} of {n})"
        )
    return [owners[i] for i in range(n)]


def _state(ops):
    return (
        ops.getTime(),
        [
            (ops.nodeDisp(node), ops.nodeVel(node), ops.nodeAccel(node))
            for node in ops.getNodeTags()
        ],
    )


class SparseTangentCapture:
    """Keep the CSR tangent supplied to the PythonSparse linear solve.

    [REF docs/source/components/validation/stiffness_conditioning.py.md]
    """

    def __init__(self):
        self.matrix = None

    def solve(self, **data):
        from scipy.sparse import csr_matrix
        from scipy.sparse.linalg import splu

        np = _np()
        size, count = data["num_eqn"], data["nnz"]
        self.matrix = csr_matrix(
            (
                np.frombuffer(data["values"], dtype=np.float64, count=count),
                np.frombuffer(data["indices"], dtype=np.int32, count=count),
                np.frombuffer(data["index_ptr"], dtype=np.int32, count=size + 1),
            ),
            shape=(size, size),
            copy=True,
        )
        try:
            rhs = np.frombuffer(data["rhs"], dtype=np.float64, count=size)
            np.frombuffer(data["x"], dtype=np.float64, count=size)[:] = splu(
                self.matrix.tocsc()
            ).solve(rhs)
        except RuntimeError:
            return -1  # Retain the assembled tangent when factorization fails.
        return 0


def tangent_from_domain(ops, *, dense_limit=DENSE_LIMIT, constraints="Transformation"):
    """Form the static tangent at the committed state and return (K, owners, info).

    Assemble K using a zero-increment GimmeMCK step. Try the UmfPack
    sparse export, PythonSparse callback, then the size-limited dense route.
    Call on a standalone diagnostic domain. The analysis objects are replaced.
    [REF docs/source/components/validation/stiffness_conditioning.py.md]
    """
    np = _np()
    before = _state(ops)

    def setup(system, *options):
        ops.wipeAnalysis()
        ops.constraints(constraints)
        ops.numberer("RCM")
        ops.system(system, *options)
        ops.test("NormDispIncr", 1.0e-8, 1)
        ops.algorithm("Linear")
        ops.integrator("GimmeMCK", 0.0, 0.0, 1.0)
        ops.analysis("Transient")
        ops.initialize()

    setup("UmfPack")
    n = int(ops.systemSize())
    if n <= 0:
        raise ValueError("No active equations in the diagnostic domain")
    status = ops.analyze(1, 0.0)
    try:
        coo = ops.printA("-ret", "-sparse", 0)
        k = from_coo(coo["rowIndices"], coo["colIndices"], coo["values"], n)
        route = "UmfPack printA -sparse"
    except Exception:  # noqa: BLE001 - OpenSees uses its own exception for unsupported options.
        if _state(ops) != before:
            raise RuntimeError("Sparse extraction changed the diagnostic state")
        try:
            capture = SparseTangentCapture()
            setup("PythonSparse", {"solver": capture, "scheme": "CSR"})
            status = ops.analyze(1, 0.0)
            k = capture.matrix
            if k is None or k.shape != (n, n):
                raise RuntimeError("PythonSparse did not export the expected tangent")
            route = "PythonSparse CSR callback"
        except Exception as exc:  # optional solver capability check
            if _state(ops) != before:
                raise RuntimeError(
                    "PythonSparse extraction changed the diagnostic state"
                ) from exc
            if n > dense_limit:
                raise RuntimeError(
                    f"No usable sparse matrix export. {n} equations exceed the dense limit {dense_limit}. "
                    "Use launcher 38 with a verified saved matrix or a sparse-capable OpenSees build."
                ) from exc
            setup("FullGeneral")
            status = ops.analyze(1, 0.0)
            # OPS_printA returns Matrix::data in column-major order.
            k = np.array(ops.printA("-ret")).reshape(n, n, order="F")
            route = "FullGeneral printA (column-major)"
    owners = equation_owners(ops, constraints=constraints)
    if _state(ops) != before:
        raise RuntimeError(
            "Forming the tangent changed the committed clock or nodal state"
        )
    return (
        k,
        owners,
        {
            "route": route,
            "constraints": constraints,
            "numberer": "RCM",
            "assembly_code": status,
        },
    )
