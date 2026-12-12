"""Re-size the outrigger FVD lot with a nonlinear exponent and a stroke taken from an elastic SDOF screen of the design motion.

[REF L116 Tan et al. 2014 (linear optimum Cd); L115 alpha bracket 0.3 to 1.0; L158 series damper-brace rule (K = rho Cd);
 L011 Ozkaya and Gurbuz 2026 (rated force Fmax)]
[REF docs/source/components/sections/fvd_nonlinear_resize.py.md]
Chain per direction: linear Cd per diagonal (Tan screen) -> energy-equivalent nonlinear Cd at stroke u0 and frequency omega ->
peak force Cd (omega u0)^alpha -> capacity check against Fmax -> K from the series rule. The stroke u0 comes from the first-mode cantilever
shape scaled by the elastic SDOF peak displacement of the record; it is a screen to be replaced by the native diagonal recording.
Research sizing only: not a calibration, capacity design, temperature or fatigue check, and not NBC acceptance.
"""
from __future__ import annotations

import math
from pathlib import Path

from components.nbc105.constants import GRAVITY_M_S2

# [REF NBC 105:2025 §1.4, printed p. 7; record acceleration in g]
G = GRAVITY_M_S2
BETA1 = 1.8751040687119611   # first root of cos(b) cosh(b) = -1 (uniform cantilever)
SIGMA1 = 0.7340955137      # (cosh b + cos b) / (sinh b + sin b)


def read_at2_g(path):
    """Read acceleration in g and the time step from a project motion file.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md motion input format]
    """
    dt, vals, seen = None, [], False
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().lower().startswith("time step"):
            dt = float(line.split(":")[1].split()[0]); seen = True; continue
        if seen:
            tok = line.split()
            if len(tok) == 2:           # "Time(sec)  Acc(g)" rows: the acceleration is the second column
                try:
                    float(tok[0]); vals.append(float(tok[1]))
                except ValueError:
                    pass
    if dt is None or not vals:
        raise ValueError("record has no Time Step line or samples")
    return vals, dt


def sdof_peak_response(acc_g, dt, period_s, zeta=0.025):
    """Return peak relative displacement in m using Newmark average acceleration.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md linear SDOF screening]
    """
    if not (period_s > 0 and 0 <= zeta < 1 and dt > 0):
        raise ValueError("need period > 0, 0 <= zeta < 1, dt > 0")
    w = 2 * math.pi / period_s
    m, c, k = 1.0, 2 * zeta * w, w * w
    beta, gamma = 0.25, 0.5
    keff = k + gamma / (beta * dt) * c + m / (beta * dt * dt)
    u = v = 0.0
    a = -acc_g[0] * G
    peak = 0.0
    for ag in acc_g[1:]:
        p = -ag * G
        rhs = (p + m * (u / (beta * dt * dt) + v / (beta * dt) + (1 / (2 * beta) - 1) * a)
               + c * (gamma / (beta * dt) * u + (gamma / beta - 1) * v + dt * (gamma / (2 * beta) - 1) * a))
        un = rhs / keff
        vn = gamma / (beta * dt) * (un - u) + (1 - gamma / beta) * v + dt * (1 - gamma / (2 * beta)) * a
        an = (un - u) / (beta * dt * dt) - v / (beta * dt) - (1 / (2 * beta) - 1) * a
        u, v, a = un, vn, an
        peak = max(peak, abs(u))
    return peak


def cantilever_mode1(x):
    """Evaluate the first uniform-cantilever mode and slope in z/H coordinates.

    [REF docs/source/components/sections/fvd_nonlinear_resize.py.md cantilever approximation]
    """
    b, s = BETA1, SIGMA1
    phi = math.cosh(b * x) - math.cos(b * x) - s * (math.sinh(b * x) - math.sin(b * x))
    dphi = b * (math.sinh(b * x) + math.sin(b * x) - s * (math.cosh(b * x) - math.cos(b * x)))
    return phi, dphi


def diagonal_stroke(sd_m, height_m, z_outrigger_m, arm_m, sin_diag):
    """Diagonal axial amplitude: first-mode rotation at the outrigger level x arm x sin(diagonal angle).

    Roof displacement = Gamma phi(1) Sd with Gamma phi(1) = 1.566 for a uniform cantilever; rotation = U phi'(x) / (H phi(1)).

    [REF components/sections/fvd_nonlinear_resize.py cantilever_mode1 and geometric stroke projection]
    """
    phi1, _ = cantilever_mode1(1.0)
    gamma = 0.7830                      # integral(phi)/integral(phi^2) for the normalisation above
    roof = gamma * phi1 * sd_m
    _, dphi = cantilever_mode1(z_outrigger_m / height_m)
    theta = roof * dphi / (height_m * phi1)
    return dict(roof_displacement_m=roof, rotation_rad=theta, stroke_m=theta * arm_m * sin_diag)


def resize(model, screen, sd_by_dir_m, omega_by_dir, alphas=(0.3, 0.4, 0.5, 0.7, 1.0), fmax_kN=None, z_outrigger_m=None, n_parallel=1):
    """Nonlinear Cd, K, peak force and capacity status per direction and exponent. ``screen`` is fvd_screening_from_model.screen_linear_fvd.

    ``n_parallel`` identical dampers act in parallel on each diagonal: they share the stroke, so forces, Cd and K add and the diagonal
    capacity is n_parallel x Fmax. Cd/K are reported per diagonal and per single damper.

    [REF components/sections/damped_outrigger_analysis.py and LITERATURE/Components/VERIFIED_SOURCE_VALUES.md damper source cards]
    """
    from components.sections import fvd_screening_from_model as scr
    from components.sections import damped_outrigger_analysis as dm
    from components.sections import modelling_validation_literature as ml
    from components.sections import verified_source_values as vsv
    n = int(n_parallel)
    if n < 1:
        raise ValueError('n_parallel must be >= 1')
    fmax = n * (float(vsv.value("ozkaya2026.fvd.Fmax")) if fmax_kN is None else float(fmax_kN))
    H = screen["height_m"]
    diags = scr.co_diagonal_geometry(model)
    out = []
    for d, dres in screen["directions"].items():
        ds = [x for x in diags if x["direction"] == d]
        zo = z_outrigger_m if z_outrigger_m is not None else sum(x["z_mid_m"] for x in ds) / len(ds)
        sin_d = sum(x["sin_theta"] for x in ds) / len(ds)
        arm = sum(x["arm_m"] for x in ds) / len(ds)
        kb = sum(x["kb_kN_m"] for x in ds) / len(ds)
        st = diagonal_stroke(sd_by_dir_m[d], H, zo, arm, sin_d)
        u0, w = st["stroke_m"], omega_by_dir[d]
        cd_lin = dres["Cd_per_diagonal_kN_s_m"]
        for a in alphas:
            cd = cd_lin / dm.equivalent_linear_cd(1.0, a, w, u0)
            peak = cd * (w * u0) ** a
            cap_ok = peak <= fmax
            cd_cap = cd if cap_ok else fmax / (w * u0) ** a
            rho = ml.l158_rho(cd=cd_cap, alpha=a, kb=kb, omega=w, delta_d0=u0, u_tot=u0)
            out.append(dict(direction=d, alpha=a, stroke_m=u0, velocity_m_s=w * u0, Cd_linear_kN_s_m=cd_lin,
                            Cd_energy_equivalent=cd, peak_force_kN=peak, capacity_ok=cap_ok,
                            Cd_capacity_limited=cd_cap, share_of_target_damping=cd_cap / cd, K_kN_m=rho * cd_cap, n_parallel=n, Cd_per_damper=cd_cap / n, K_per_damper=rho * cd_cap / n,
                            peak_force_per_damper_kN=peak / n, capacity_per_diagonal_kN=fmax,
                            rho=rho, zo_m=zo, rotation_rad=st["rotation_rad"], Sd_m=sd_by_dir_m[d]))
    return out
