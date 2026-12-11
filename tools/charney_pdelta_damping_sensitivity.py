"""[REF docs/source/tools/charney_pdelta_damping_sensitivity.py.md]
[REF L045 Charney, J. Struct. Eng. 134(4) 581-592 (2008), Eqs. 6, 7, 11]

Diagnostic only: how much does P-Delta (geometric) stiffness change Rayleigh damping ratios of a shear-building idealisation?

Reads a CSV of storeys (top to bottom): ``storey, height_m, weight_kN, stiffness_kN_per_m``. Builds M = W/g, K0 (storey springs), and
Kg (negative springs of size P_i/h_i, with P_i the weight of that storey and all storeys above it). Rayleigh coefficients are fitted
on the initial-stiffness (K0) frequencies of two chosen modes. It then reports, for the first modes of K_t = K0 + Kg:
  committed: C = a0 M + a1 K_t   (the formulation recorded by the NLTHA runner, Rayleigh "committed")
  initial  : C = a0 M + a1 K0    (damping measured by Eq. 11 in the K_t modes)
No solver, ETABS or OpenSees is used; nothing in the thesis model changes. A shear-building idealisation is not the building:
the result is an order-of-magnitude check, and says nothing about stiffness loss from yielding.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from components.nbc105.constants import GRAVITY_M_S2
from components.sections.rayleigh_damping_charney2008 import (
    damping_ratio, frequencies_and_modes, modal_strain_energy_ratio, rayleigh_coefficients, storey_stiffness_matrix)

REQUIRED_COLUMNS = ("storey", "height_m", "weight_kN", "stiffness_kN_per_m")


def read_storeys(path):
    """Read the storey CSV (top to bottom); every numeric value must be finite and positive."""
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("storey CSV has no rows")
    missing = [c for c in REQUIRED_COLUMNS if c not in rows[0]]
    if missing:
        raise ValueError("storey CSV lacks columns: " + ", ".join(missing))
    names, h, w, k = [], [], [], []
    for number, row in enumerate(rows, start=2):
        names.append(str(row["storey"]).strip())
        for key, bucket in (("height_m", h), ("weight_kN", w), ("stiffness_kN_per_m", k)):
            value = float(row[key])
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"row {number}: {key} must be finite and positive")
            bucket.append(value)
    return names, np.array(h), np.array(w), np.array(k)


def analyse(heights_m, weights_kN, stiffness_kN_per_m, modes=None, zeta=0.05, report_modes=3, g=GRAVITY_M_S2):
    """Return a result dict. ``modes`` are 1-based mode numbers used to fit the two Rayleigh coefficients on K0 frequencies (default 1 and min(9, storeys))."""
    h = np.asarray(heights_m, float); w = np.asarray(weights_kN, float); k = np.asarray(stiffness_kN_per_m, float)
    n = len(k)
    if not (len(h) == len(w) == n) or n < 2:
        raise ValueError("need at least two storeys with equal-length height, weight and stiffness lists")
    if not (0.0 < zeta < 0.2):
        raise ValueError("zeta must be between 0 and 0.2")
    m1, m2 = (1, min(9, n)) if modes is None else (int(modes[0]), int(modes[1]))
    if not (1 <= m1 < m2 <= n):
        raise ValueError("modes must satisfy 1 <= first < second <= number of storeys")
    M = np.diag(w / g)
    K0 = storey_stiffness_matrix(k)
    p = np.cumsum(w)                       # storey axial load: this storey and all above (top-down numbering)
    theta = p / (h * k)                    # storey stability coefficient P/(h*k)
    Kg = storey_stiffness_matrix(-p / h)
    Kt = K0 + Kg
    if np.linalg.eigvalsh(Kt).min() <= 0.0:
        raise ValueError("K0 + Kg is not positive definite (a storey buckles in this idealisation): damping comparison not defined")
    w0, _ = frequencies_and_modes(M, K0)
    wt, pht = frequencies_and_modes(M, Kt)
    a0, a1 = rayleigh_coefficients(zeta, zeta, float(w0[m1 - 1]), float(w0[m2 - 1]))
    c_initial = a0 * M + a1 * K0
    r = min(report_modes, n)
    rows = []
    for j in range(r):
        z_committed = damping_ratio(float(wt[j]), a0, a1)
        z_initial = modal_strain_energy_ratio(pht[:, j], c_initial, M, float(wt[j]))
        rows.append(dict(mode=j + 1, period_K0_s=float(2 * np.pi / w0[j]), period_Kt_s=float(2 * np.pi / wt[j]),
                         zeta_committed_Kt=float(z_committed), zeta_initial_K0=float(z_initial),
                         change_committed_vs_initial_percent=float(100.0 * (z_committed / z_initial - 1.0))))
    return dict(alpha_M=a0, beta_K=a1, fitted_modes=[m1, m2], target_zeta=zeta, g_m_s2=g, storeys=n,
                theta_max=float(theta.max()), theta_by_storey=[float(t) for t in theta], modes=rows,
                limitations="Shear-building idealisation; geometric stiffness only; no yielding; not an acceptance check.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("storey_csv", help="CSV: storey,height_m,weight_kN,stiffness_kN_per_m (top storey first)")
    ap.add_argument("--modes", type=int, nargs=2, default=None, metavar=("I", "J"), help="1-based modes used to fit the coefficients (default 1 and min(9, storeys))")
    ap.add_argument("--zeta", type=float, default=0.05)
    ap.add_argument("--report-modes", type=int, default=3)
    ap.add_argument("--out", help="optional folder; writes charney_pdelta_damping_sensitivity.json there (never inside a source export)")
    args = ap.parse_args(argv)
    names, h, w, k = read_storeys(args.storey_csv)
    result = analyse(h, w, k, modes=args.modes, zeta=args.zeta, report_modes=args.report_modes)
    result["storey_names"] = names
    print(f"theta_max = {result['theta_max']:.4f}; alpha_M = {result['alpha_M']:.5f} 1/s; beta_K = {result['beta_K']:.6f} s")
    print("mode  T(K0) s  T(Kt) s  zeta committed-Kt %  zeta initial-K0 %  change %")
    for r in result["modes"]:
        print(f"{r['mode']:>4}  {r['period_K0_s']:7.3f}  {r['period_Kt_s']:7.3f}  {100*r['zeta_committed_Kt']:18.3f}  {100*r['zeta_initial_K0']:16.3f}  {r['change_committed_vs_initial_percent']:8.2f}")
    print(result["limitations"])
    if args.out:
        out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
        (out / "charney_pdelta_damping_sensitivity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
