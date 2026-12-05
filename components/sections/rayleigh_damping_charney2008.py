"""Rayleigh/Caughey damping and its change under stiffness loss (Charney 2008): coefficients, modal strain energy ratio and approaches A, B, C.

[REF L045 Charney, J. Struct. Eng. 134(4) 581-592 (2008), doi:10.1061/(ASCE)0733-9445(2008)134:4(581), Eqs. 5-7, 11 and Approaches A-C]
[REF components/sections/verified_source_values.py (register keys charney2008.*)]
[REF docs/source/components/sections/rayleigh_damping_charney2008.py.md]

Comparison/diagnostic module, no solver coupling. Eq. 6: xi_i = a0/(2 w_i) + a1 w_i/2. Eq. 7 solves the two coefficients from two (xi, w) pairs:
  the general two-ratio solution is implemented; for equal ratios xi it reduces to a0 = 2 xi w_k w_n/(w_k + w_n), a1 = 2 xi/(w_k + w_n).
Eq. 11 (modal strain energy): xi_j = phi_j' C phi_j / (2 w_j phi_j' M phi_j), exact for classical damping, approximate otherwise.
Approach A: C = a0 M + a1 K0 fixed from the initial stiffness (nonclassical once K changes). B: a0, a1 from K0 but C = a0 M + a1 K_t updated.
C: a0, a1 recomputed from the tangent frequencies at the same two damping ratios.

Limitations: Charney's conclusions (amplified or reduced damping as members yield) are qualitative statements about his models; this module reproduces the algebra,
not his results. Local-stiffness (element-level) amplification beyond the algebra here is not implemented.
"""
from __future__ import annotations

import numpy as np

from components.sections import verified_source_values as vsv


def rayleigh_coefficients(xi_k: float, xi_n: float, w_k: float, w_n: float) -> tuple:
    """Eq. 7: solve [xi_k; xi_n] = 1/2 [[1/w_k, w_k], [1/w_n, w_n]] [a0; a1]. Returns (a0, a1). [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    if w_k <= 0 or w_n <= 0 or abs(w_k - w_n) < 1e-12:
        raise ValueError("two distinct positive frequencies are required")
    A = 0.5 * np.array([[1.0 / w_k, w_k], [1.0 / w_n, w_n]])
    a0, a1 = np.linalg.solve(A, np.array([xi_k, xi_n], dtype=float))
    return float(a0), float(a1)


def damping_ratio(w: float, a0: float, a1: float) -> float:
    """Eq. 6: xi(w) = a0/(2 w) + a1 w/2. [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    return a0 / (2.0 * w) + a1 * w / 2.0


def damping_matrix(m: np.ndarray, k: np.ndarray, a0: float, a1: float) -> np.ndarray:
    """C = a0 M + a1 K. [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    return a0 * np.asarray(m, dtype=float) + a1 * np.asarray(k, dtype=float)


def modal_strain_energy_ratio(phi: np.ndarray, c: np.ndarray, m: np.ndarray, w: float) -> float:
    """Eq. 11: xi = phi' C phi / (2 w phi' M phi). [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    phi = np.asarray(phi, dtype=float)
    return float(phi @ np.asarray(c, dtype=float) @ phi / (2.0 * w * (phi @ np.asarray(m, dtype=float) @ phi)))


def frequencies_and_modes(m: np.ndarray, k: np.ndarray) -> tuple:
    """Undamped eigenpairs of K phi = w^2 M phi (symmetric positive definite), ascending; returns (w, Phi) with Phi columns M-normalised. [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    m = np.asarray(m, dtype=float)
    k = np.asarray(k, dtype=float)
    L = np.linalg.cholesky(m)
    Li = np.linalg.inv(L)
    vals, vecs = np.linalg.eigh(Li @ k @ Li.T)
    return np.sqrt(np.clip(vals, 0.0, None)), Li.T @ vecs


def approach_damping_ratios(m: np.ndarray, k0: np.ndarray, kt: np.ndarray, modes: tuple, xi: float) -> dict:
    """Damping ratio in the first-listed ``modes`` (0-based, two entries) of the tangent-stiffness system for approaches A, B and C.

    The two coefficients are fitted at the initial-stiffness frequencies of ``modes`` with ratio ``xi`` (A and B) or at the tangent frequencies (C).
    Ratios are measured by Eq. 11 on the tangent-stiffness modes, so A (nonclassical) is approximate, as the paper states.
     [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    w0, _ = frequencies_and_modes(m, k0)
    wt, phit = frequencies_and_modes(m, kt)
    i, j = modes
    a0, a1 = rayleigh_coefficients(xi, xi, w0[i], w0[j])
    ta0, ta1 = rayleigh_coefficients(xi, xi, wt[i], wt[j])
    cA = damping_matrix(m, k0, a0, a1)
    cB = damping_matrix(m, kt, a0, a1)
    cC = damping_matrix(m, kt, ta0, ta1)
    out = {}
    for name, c in (("A", cA), ("B", cB), ("C", cC)):
        out[name] = [modal_strain_energy_ratio(phit[:, q], c, m, wt[q]) for q in range(len(wt))]
    return out


def charney_example() -> dict:
    """Numbers printed for the Fig. 1 structure: xi = 0.02 in modes 1 and 3 gives a0 = 0.183, a1 = 0.00128; dashpots 41.7 and 111 kN s/m. [REF L045 Charney 2008 (Eqs. 5-7, 11); docs/source/components/sections/rayleigh_damping_charney2008.py.md]"""
    g = lambda k: vsv.value("charney2008.example." + k)
    return {"xi": g("xi"), "a0": g("a0"), "a1": g("a1"), "mass": g("mass"), "k_stiffness": g("k_dashpot_stiffness"),
            "c_mass": g("c_mass_dashpot"), "c_stiff": g("c_stiff_dashpot")}
