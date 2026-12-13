"""Research-only coupled reduced-order response history; not CSI FNA or NBC acceptance.

[REF L197 Wilson 1985, doi:10.1016/0168-874X(85)90004-6, Table 1, Eqs. 1-3]
[REF Akcelyan et al. 2018, L092, Eq. 10; L199 Lin et al. 2015, doi:10.1016/j.soildyn.2015.05.002, Sec. 2]
Use consistent units kN, m, s (including fractional-power Cd); no project defaults.
"""
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.integrate import solve_ivp


def _matrix(x, n, name, positive=True):
    a = np.asarray(x, dtype=float)
    if a.shape != (n, n) or not np.isfinite(a).all() or not np.allclose(a, a.T, rtol=1e-10, atol=1e-12):
        raise ValueError(f'{name} must be finite, symmetric and {n} by {n}')
    if positive:
        cho_factor(a)
    elif np.linalg.eigvalsh(a)[0] < -1e-12 * max(1., np.linalg.norm(a, 2)):
        raise ValueError(f'{name} must be positive semidefinite')
    return a


def ritz_basis(mass, stiffness, seeds, count):
    """Mass-orthonormal block Ritz basis, seeded by actual load and device forces.
    Requires SPD matrices after independently verified constraint/massless-DOF treatment.
    Rejects rank deficiency instead of silently returning fewer vectors.
    [REF L197 Table 1]
    """
    n = len(mass)
    M, K = _matrix(mass, n, 'mass'), _matrix(stiffness, n, 'stiffness')
    S = np.asarray(seeds, float)
    if S.ndim != 2 or S.shape[0] != n or not np.isfinite(S).all() or not 1 <= count <= n or S.shape[1] == 0:
        raise ValueError('invalid Ritz seeds or count')
    factor = cho_factor(K)
    Q = []
    frontier = [S[:, j] for j in range(S.shape[1])]
    while frontier and len(Q) < count:
        new = []
        for rhs in frontier:
            x = cho_solve(factor, rhs)
            norm0 = np.sqrt(max(0., x @ M @ x))
            for _ in range(2):
                for q in Q:
                    x -= q * (q @ M @ x)
            norm = np.sqrt(max(0., x @ M @ x))
            if norm0 == 0 or norm <= 1e-10 * norm0:
                continue
            q = x / norm
            Q.append(q)
            new.append(M @ q)
            if len(Q) == count:
                return np.column_stack(Q)
        frontier = new
    raise ValueError('Ritz basis exhausted before requested rank')


def solve_reduced_fvd(mass, stiffness, inherent_damping, device_map, loads, times,
                      basis, cd, alpha, ks, force_rate, *, rtol=1e-8, atol=1e-10):
    """Solve coupled Galerkin equations with gap-free Maxwell device force states.

    B rows are work-conjugate device extensions; load samples are nodal forces,
    not acceleration. Host K/C exclude explicit Maxwell contributions. Zero initial
    perturbation and force assumed. No geometric or material host evolution.
    force_rate(f, v, c, a, k) is the existing scalar Maxwell constitutive function.
    No automatic static condensation, preprocessing, ETABS recovery or acceptance.
    [REF L092 Eq. 10; L197 Eqs. 1-3; L199 Sec. 2]
    """
    n = len(mass)
    M = _matrix(mass, n, 'mass')
    K = _matrix(stiffness, n, 'stiffness')
    C = _matrix(inherent_damping, n, 'inherent damping', False)
    B, P, t, V = map(lambda x: np.asarray(x, float), (device_map, loads, times, basis))
    if t.ndim != 1 or len(t) < 2 or t[0] != 0 or np.any(np.diff(t) <= 0):
        raise ValueError('time must start at zero and strictly increase')
    if B.ndim != 2 or B.shape[1] != n or V.ndim != 2 or V.shape[0] != n or not 1 <= V.shape[1] <= n or P.shape != (len(t), n):
        raise ValueError('inconsistent input dimensions')
    d, r = B.shape[0], V.shape[1]
    cd, alpha, ks = map(lambda x: np.asarray(x, float), (cd, alpha, ks))
    if any(x.shape != (d,) for x in (cd, alpha, ks)) or not all(np.isfinite(x).all() for x in (B,P,t,V,cd,alpha,ks)):
        raise ValueError('nonfinite inputs or inconsistent device parameter dimensions')
    if np.any(cd <= 0) or np.any(ks <= 0) or np.any(alpha <= 0) or np.any(alpha > 1) or not callable(force_rate):
        raise ValueError('requires positive Cd/Ks and 0 < alpha <= 1 and a force law')
    if not (np.isfinite(rtol) and np.isfinite(atol) and rtol > 0 and atol > 0):
        raise ValueError('invalid solver tolerances')
    Mr, Kr, Cr, Br = V.T @ M @ V, V.T @ K @ V, V.T @ C @ V, B @ V
    mf = cho_factor(Mr)
    Pr = P @ V
    def rhs(s, y):
        q, v, f = y[:r], y[r:2*r], y[2*r:2*r+d]
        p = np.array([np.interp(s, t, Pr[:, j]) for j in range(r)])
        dv = Br @ v
        df = np.array([force_rate(fj, vj, cj, aj, kj) for fj, vj, cj, aj, kj in zip(f,dv,cd,alpha,ks)])
        a = cho_solve(mf, p - Cr @ v - Kr @ q - Br.T @ f)
        return np.r_[v, a, df, f*(dv-df/ks), v @ p, v @ Cr @ v]
    sol = solve_ivp(rhs, (t[0],t[-1]), np.zeros(2*r+2*d+2), t_eval=t,
                    method='Radau', rtol=rtol, atol=atol, max_step=float(np.min(np.diff(t))))
    if not sol.success or sol.y.shape[1] != len(t) or not np.isfinite(sol.y).all():
        raise RuntimeError('incomplete or nonfinite reduced history: ' + sol.message)
    q, v, f = sol.y[:r].T, sol.y[r:2*r].T, sol.y[2*r:2*r+d].T
    dissipated = sol.y[2*r+d:2*r+2*d].T
    kinetic = .5*np.einsum('ti,ij,tj->t',v,Mr,v)
    strain = .5*np.einsum('ti,ij,tj->t',q,Kr,q)
    spring = np.sum(f*f/(2*ks), axis=1)
    residual = sol.y[-2] - sol.y[-1] - dissipated.sum(axis=1) - kinetic - strain - spring
    return dict(time=t, displacement=q@V.T, velocity=v@V.T, force=f,
                stroke=q@Br.T, dashpot_dissipation=dissipated, energy_residual=residual,
                input_work=sol.y[-2], inherent_dissipation=sol.y[-1], spring_energy=spring)
