"""Reduced-order model of one lateral direction of the outrigger building, for fast damper sweeps.

[REF Tan et al. 2014 (L116, outrigger damper acts on core rotation); L158 series damper-brace rule; Newmark 1959 average acceleration]
[REF docs/source/components/nonlinear_time_history/outrigger_rom.py.md]
A uniform Euler-Bernoulli cantilever (one lumped mass per storey, massless rotations, Rayleigh damping) whose first period is set to the
period of the full model for that direction. Each outrigger diagonal acts as a Maxwell link (spring K in series with a dashpot Cd|v|^alpha)
on the stroke  u = c * theta  at the outrigger node, c = arm * sin(diagonal angle); the link forces return as a moment
M = n_diagonals * n_parallel * F * c on that rotation. Newmark average acceleration with Newton iteration; the damper tangent is a rank-one update.

Screening tool only: not the building model, not a calibration, not NBC 105 acceptance. A cantilever with one calibrated period cannot reproduce
the higher modes, wall nonlinearity, outrigger flexibility or torsion of the full OpenSees model; compare against full runs before using a result.
"""
from __future__ import annotations

import math

import numpy as np

from components.nbc105.constants import GRAVITY_M_S2 as G


def build_cantilever(n_storey, height_m, period_s, storey_mass, zeta=0.025):
    """(M, K, C, h): 2N-DOF matrices (u_i, theta_i for i = 1..N) with EI scaled so the first period equals ``period_s``.

    [REF docs/source/components/nonlinear_time_history/outrigger_rom.py.md]
    """
    n = int(n_storey)
    h = height_m / n
    m = np.asarray(storey_mass, float)
    if m.shape != (n,) or not np.all(m > 0):
        raise ValueError("storey_mass needs one positive value per storey")
    k = np.zeros((2 * n + 2, 2 * n + 2))
    ke = np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]]) / h**3
    for e in range(n):
        idx = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        k[np.ix_(idx, idx)] += ke
    k = k[2:, 2:]                              # node 0 fixed
    mm = np.zeros(2 * n)
    mm[0::2] = m
    mass = np.diag(mm)

    def periods(kk):
        keep = np.arange(0, 2 * n, 2)
        off = np.arange(1, 2 * n, 2)
        kc = kk[np.ix_(keep, keep)] - kk[np.ix_(keep, off)] @ np.linalg.solve(kk[np.ix_(off, off)], kk[np.ix_(off, keep)])
        w2 = np.sort(np.linalg.eigvals(np.linalg.solve(np.diag(m), kc)).real)
        return 2 * math.pi / np.sqrt(w2[:2])
    t1 = periods(k)[0]
    k = k * (t1 / period_s) ** 2               # period scales with 1/sqrt(EI)
    t1, t2 = periods(k)
    w1, w2 = 2 * math.pi / t1, 2 * math.pi / t2
    a0 = 2 * zeta * w1 * w2 / (w1 + w2)
    b0 = 2 * zeta / (w1 + w2)
    return mass, k, a0 * mass + b0 * k, h, (float(t1), float(t2))


def maxwell_force(u, ud_old, dt, K, Cd, alpha, v_floor=1e-7):
    """Maxwell link (spring K in series with dashpot Cd|v|^alpha): (force, new dashpot elongation, dF/du) for the total stroke ``u``.

    [REF L158, damper and brace in series, repo citation]
    """
    def f_d(ud):
        v = (ud - ud_old) / dt
        return Cd * max(abs(v), v_floor) ** alpha * math.copysign(1.0, v) if v != 0 else 0.0
    lo, hi = min(u, ud_old) - abs(u - ud_old) - 1e-12, max(u, ud_old) + abs(u - ud_old) + 1e-12
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if K * (u - mid) - f_d(mid) > 0:       # spring pull still exceeds dashpot force -> dashpot moves toward u
            lo = mid
        else:
            hi = mid
    ud = 0.5 * (lo + hi)
    f = K * (u - ud)
    v = (ud - ud_old) / dt
    ct = Cd * alpha * max(abs(v), v_floor) ** (alpha - 1) / dt
    return f, ud, K * ct / (K + ct)


def simulate(acc_g, dt_rec, *, n_storey, height_m, period_s, storey_mass, outrigger_node, c_m, n_links, K=None, Cd=None, alpha=1.0,
             zeta=0.025, dt=0.0025, max_iter=30, tol=1e-9):
    """Peak roof displacement (m), peak link force (kN), peak stroke (m), energy dissipated in the link dashpots and ground input work (kN m) for one direction.

    ``n_links`` is the total number of identical Maxwell links (diagonals x dampers in parallel); K and Cd are per link. K, Cd = None runs
    the bare cantilever. ``acc_g`` is the ground acceleration in g sampled at ``dt_rec``.
    [REF L302 Newmark 1959, doi:10.1061/JMCEA3.0000098, average acceleration, repo citation]
    """
    mass, k, c, h, (t1, t2) = build_cantilever(n_storey, height_m, period_s, storey_mass, zeta)
    n2 = mass.shape[0]
    nd = int(outrigger_node)
    if not 1 <= nd <= n_storey:
        raise ValueError("outrigger_node must be 1..n_storey")
    e = np.zeros(n2)
    e[2 * (nd - 1) + 1] = 1.0                  # rotation DOF of the outrigger node
    r = np.zeros(n2)
    r[0::2] = 1.0
    gam, beta = 0.5, 0.25
    a0, a1 = 1.0 / (beta * dt * dt), gam / (beta * dt)
    khat = k + a0 * mass + a1 * c
    inv = np.linalg.inv(khat)
    ie = inv @ e
    ee = float(e @ ie)
    acc = np.asarray(acc_g, float) * G
    n_t = int(round((len(acc) - 1) * dt_rec / dt)) + 1
    tt = np.arange(n_t) * dt
    ag = np.interp(tt, np.arange(len(acc)) * dt_rec, acc)
    d = np.zeros(n2); v = np.zeros(n2); a = np.zeros(n2)
    ud = 0.0
    out = dict(period_s=t1, period2_s=t2, peak_roof_m=0.0, peak_force_kN=0.0, peak_stroke_m=0.0, e_link_kNm=0.0, e_input_kNm=0.0, n_steps=n_t - 1,
               max_newton_iterations=0)
    for i in range(1, n_t):
        # Newmark predictors
        p = -mass @ (r * ag[i])
        eff = p + mass @ (a0 * d + (1.0 / (beta * dt)) * v + (1 / (2 * beta) - 1) * a) + c @ (a1 * d + (gam / beta - 1) * v + dt * (gam / (2 * beta) - 1) * a)
        dn = d.copy()
        f = 0.0
        ud_n, kt = ud, 0.0
        for it in range(max_iter):
            th = float(e @ dn)
            if K is not None:
                f, ud_n, dfdu = maxwell_force(c_m * th, ud, dt, K, Cd, alpha)
                m_link = n_links * f * c_m
                kt = n_links * c_m * c_m * dfdu
            else:
                m_link, kt = 0.0, 0.0
            res = eff - khat @ dn - m_link * e
            # rank-one update for the link tangent
            corr = inv @ res
            corr = corr - (kt * ie * float(e @ corr)) / (1.0 + kt * ee)
            dn = dn + corr
            out["max_newton_iterations"] = max(out["max_newton_iterations"], it + 1)
            if float(np.max(np.abs(corr))) < tol:
                break
        th = float(e @ dn)
        if K is not None:
            f, ud_n, _ = maxwell_force(c_m * th, ud, dt, K, Cd, alpha)
            ud_old_step, ud_new_step = ud, ud_n
            ud = ud_n
            out["peak_force_kN"] = max(out["peak_force_kN"], abs(f))
            out["peak_stroke_m"] = max(out["peak_stroke_m"], abs(c_m * th))
            out["e_link_kNm"] += n_links * f * (ud_new_step - ud_old_step)      # work done in the dashpots = energy dissipated
        out["e_input_kNm"] += float(p @ (dn - d))
        an = a0 * (dn - d) - (1.0 / (beta * dt)) * v - (1 / (2 * beta) - 1) * a
        vn = v + dt * ((1 - gam) * a + gam * an)
        d, v, a = dn, vn, an
        out["peak_roof_m"] = max(out["peak_roof_m"], abs(float(d[2 * (n_storey - 1)])))
    return out


def sweep(acc_g, dt_rec, base, cases):
    """Run ``simulate`` for each dict in ``cases`` (override of base keyword arguments) and return the list of result dicts with the case.

    [REF docs/source/components/nonlinear_time_history/outrigger_rom.py.md]
    """
    rows = []
    for case in cases:
        kw = dict(base)
        kw.update(case)
        res = simulate(acc_g, dt_rec, **kw)
        res["case"] = dict(case)
        rows.append(res)
    return rows
