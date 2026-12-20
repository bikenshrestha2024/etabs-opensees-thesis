"""Mass-normalized, two-component structural modes with nonlinear Maxwell links.

[REF layout_kernel.py.md] Only used in the separate elastic-frame screen.
"""

import math

import numpy as np
from numba import njit


@njit(cache=True, boundscheck=True)
def integrate(ag, dt, subdivisions, omega, gamma, axial, stiffness, cd, zeta=0.025):
    """Use RK4 for response and independent work quadrature at each internal step.

    q, qdot and signed link force are states. Piston speed follows the inverse
    power law at alpha 0.4. Input, modal damping and device work are in kN m.
    """
    n = len(omega)
    m = len(cd)
    x = np.zeros(2 * n + m)
    tmp = x.copy()
    k = np.zeros((4, len(x)))
    hist = np.zeros((len(ag), len(x)))
    peak_f = np.zeros(m)
    peak_p = np.zeros(m)
    peak_v = np.zeros(m)
    work = np.zeros(m)
    dt_sub = dt / subdivisions
    ext = 0.0
    visc = 0.0
    max_error = 0.0
    peak_input = 0.0
    for i in range(1, len(ag)):
        for b in range(subdivisions):
            for stage in range(4):
                half = stage == 1 or stage == 2
                theta = 0.5 if half else (1.0 if stage == 3 else 0.0)
                w = dt_sub / 3 if half else dt_sub / 6
                part = (b + theta) / subdivisions
                gx = ag[i - 1, 0] * (1 - part) + ag[i, 0] * part
                gy = ag[i - 1, 1] * (1 - part) + ag[i, 1] * part
                for j in range(len(x)):
                    tmp[j] = x[j] + dt_sub * theta * k[stage - 1, j] if stage else x[j]
                for j in range(n):
                    v = tmp[j + n]
                    k[stage, j] = v
                    f = -gamma[j, 0] * gx - gamma[j, 1] * gy
                    c = 2 * zeta * omega[j]
                    ext += w * f * v
                    visc += w * c * v * v
                    k[stage, j + n] = f - c * v - omega[j] ** 2 * tmp[j]
                for a in range(m):
                    force = tmp[2 * n + a]
                    speed = 0.0
                    for j in range(n):
                        k[stage, n + j] -= force * axial[a, j]
                        speed += axial[a, j] * tmp[n + j]
                    r = abs(force) / cd[a]
                    dash = math.copysign(r * r * math.sqrt(r), force)
                    work[a] += w * dash * force
                    k[stage, 2 * n + a] = stiffness[a] * (speed - dash)
            for j in range(len(x)):
                x[j] += dt_sub / 6 * (k[0, j] + 2 * (k[1, j] + k[2, j]) + k[3, j])
                if not math.isfinite(x[j]):
                    raise ValueError("Unstable structural integration")
            total = visc
            for j in range(n):
                total += 0.5 * ((x[j] * omega[j]) ** 2 + x[n + j] ** 2)
            for a in range(m):
                force = x[2 * n + a]
                stroke = -force / stiffness[a]
                for j in range(n):
                    stroke += axial[a, j] * x[j]
                peak_f[a] = max(peak_f[a], abs(force))
                peak_p[a] = max(peak_p[a], abs(stroke))
                r = abs(force) / cd[a]
                peak_v[a] = max(peak_v[a], r * r * math.sqrt(r))
                total += work[a] + 0.5 * force**2 / stiffness[a]
            if not math.isfinite(total + ext):
                raise ValueError("Nonfinite work")
            peak_input = max(peak_input, abs(ext))
            max_error = max(max_error, abs(total - ext))
        hist[i] = x
    return hist, peak_f, peak_p, peak_v, work, ext, visc, max_error, peak_input
