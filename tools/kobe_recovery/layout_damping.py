"""Separate M6 damping sensitivity at the 346 common Kobe stations.

[REF layout_damping.py.md] Does not change the 112 case comparison.
"""

import numpy as np
from scipy.integrate import solve_ivp

from . import layout_report as report
from . import layout_screen as screen


def project(md, ag, coeff):
    """Independent DOP853 replay of modal equations under linearly interpolated input."""
    w = 2 * np.pi / md["periods"]
    n = len(w)
    g = md["gammas"]
    p = md["axial"]
    ag = np.asarray(ag)
    times = 0.01 * np.arange(len(ag))
    loading = ag @ g.T

    def rhs(t, x):
        i = min(int(t * 100), len(times) - 2)
        f = x[2 * n :]
        v = x[n : 2 * n]
        speed = np.sign(f) * (abs(f) / screen.CD) ** 2.5
        accel = (
            -w * w * x[:n]
            - coeff * v
            - f @ p
            - loading[i]
            - (t * 100 - i) * (loading[i + 1] - loading[i])
        )
        return np.concatenate((v, accel, screen.K * (p @ v - speed)))

    sol = solve_ivp(
        rhs,
        (0, times[-1]),
        np.zeros(2 * n + len(p)),
        t_eval=times,
        method="DOP853",
        atol=1e-11,
        rtol=1e-8,
        max_step=0.00125,
    )
    screen.require(sol.success and len(sol.t) == len(times), "Integration failed")
    h = sol.y.T
    u, d, _, _ = screen.response(md, ag, h)
    base = -(h[:, :n] * w * w + h[:, n : 2 * n] * coeff + h[:, 2 * n :] @ p) @ g
    return np.column_stack([u[:, -1], base, abs(d).max(axis=1), u[:, 12] - u[:, 11]])


def audit(root, records):
    direct = root.resolve().parent / report.DIRECT
    md, _ = screen.basis(root, "M6")
    suite = screen.load_suite(records)
    out = []
    for axis in ("XY", "YX"):
        m = suite["Kobe", axis]
        folder = root / "Runs" / screen.case_id("M6", m)
        screen.validate(folder, screen.identity(root, "M6", m))
        original = report.shared_grid(folder / "Response.csv")
        reference = report.shared_grid(
            direct / f"Response_Checkpoints/M6_Kobe_3p45s_{axis}.csv"
        )
        receipt = direct / axis / "Native_Assembly_And_Gravity.json"
        damp = screen.read(receipt)["damping"]
        screen.require(
            damp["method"] == "INITIAL_STIFFNESS_STRUCTURAL_REGIONS"
            and damp["target_damping_ratio"] == 0.025
            and m.dt_s == 0.01,
            "Damping or clock mismatch",
        )
        ag = np.column_stack((m.x_m_s2[:346], m.y_m_s2[:346]))
        w = 2 * np.pi / md["periods"]
        alpha = damp["alpha_mass_per_s"]
        beta = damp["beta_initial_stiffness_s"]
        control = project(md, ag, 0.05 * w)
        discrepancy = abs(original - control).max(axis=0) / abs(original).max(axis=0)
        screen.require(max(discrepancy) < 0.001, "Independent modal replay differs")
        sensitivity = project(md, ag, alpha + beta * w * w)
        for i, name in enumerate(report.CHANNELS):
            peak = max(abs(reference[:, i]))
            out.append(
                {
                    "assignment": axis,
                    "channel": name,
                    "pilot_peak": peak,
                    "screen_peak": max(abs(original[:, i])),
                    "projected_rayleigh_peak": max(abs(sensitivity[:, i])),
                    "control_error_pct": 100 * discrepancy[i],
                    "rayleigh_peak_change_pct": 100
                    * (max(abs(sensitivity[:, i])) / peak - 1),
                    "rayleigh_history_error_pct": 100
                    * max(abs(sensitivity[:, i] - reference[:, i]))
                    / peak,
                    "alpha": alpha,
                    "beta": beta,
                    "pilot_T1": damp["fundamental_period_s"],
                    "screen_T1": md["periods"][0],
                    "source_sha256": screen.sha(receipt),
                    "run_sha256": screen.sha(folder / "Complete.json"),
                }
            )
    screen.csv_table(root / "Damping.csv", out)
    return out


if __name__ == "__main__":
    for row in audit(screen.ROOT, screen.DEFAULT_RECORDS):
        print(
            row["assignment"],
            row["channel"],
            round(row["rayleigh_peak_change_pct"], 2),
            round(row["rayleigh_history_error_pct"], 2),
        )
