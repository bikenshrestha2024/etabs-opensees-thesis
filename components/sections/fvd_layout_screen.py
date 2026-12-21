"""Elastic modal screen of FVD layouts: added damping ratio and device demand per layout, basis and direction.

For each layout of fvd_layout_study:
1. The layout's damper braces are softened to SOFTENING x their elastic stiffness through OpenSees
   parameters (stiffness_sensitivity.Parameters, launcher 40), because a Maxwell damper carries no static
   stiffness; every other brace stays as built. Values are restored afterwards.
2. Eigen analysis (stiffness_sensitivity.periods, launcher 40). For each direction the mode with the largest effective mass
   in that direction is used. Its shape is scaled so the roof diaphragm master moves the given amplitude.
3. Each device's axial deformation amplitude is the modal relative displacement of its two end nodes
   projected on the chord. The energy per cycle comes from the existing finite-stiffness Maxwell cycle
   (devices.maxwell_harmonic_cycle, L010 Eq. 5 and 6), tabulated once per alpha against the one group it
   depends on (MaxwellTable). The pure dashpot value (devices.fvd_harmonic_energy_coefficient) is reported
   beside it.
4. Added damping ratio xi = sum(W_j) / (4 pi E_s), with E_s = 0.5 omega^2 sum(m phi^2) the peak modal strain
   energy: the energy relation already used by devices.size_fvd_harmonic_coefficient (L010).

The same roof amplitude is used for every layout, so layouts are compared under the same motion. A nonlinear
alpha makes xi depend on that amplitude: use the elastic roof displacement of the design run (launchers 23
or 24) or of the device set's own screen. Screen only: one mode per direction, elastic structure, no
interaction between modes. Diagnostic, not acceptance. Units: m, kN, s, t.

[REF docs/source/components/sections/fvd_layout_screen.py.md]
"""
from __future__ import annotations

import bisect
import math

SOFTENING = 1e-6
DIRECTION_DOF = {"X": 0, "Y": 1}


def modal_basis(ops, modes, solver="PythonSparse"):
    """Periods, shapes and effective masses of the first modes of the current domain. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    from components.validation.stiffness_sensitivity import periods as eigen_periods
    periods = eigen_periods(ops, modes, solver)
    nodes = [int(n) for n in ops.getNodeTags()]
    masses = {n: [float(m) for m in ops.nodeMass(n)] for n in nodes}
    out = []
    for k, period in enumerate(periods, 1):
        phi = {n: [float(v) for v in ops.nodeEigenvector(n, k)] for n in nodes}
        generalised = sum(m * v * v for n in nodes for m, v in zip(masses[n], phi[n]))
        if not generalised > 0 or not math.isfinite(period):
            raise ValueError(f"Mode {k} has no mass or no finite period.")
        effective = {}
        for d, i in DIRECTION_DOF.items():
            gamma = sum(masses[n][i] * phi[n][i] for n in nodes if len(phi[n]) > i) / generalised
            effective[d] = gamma * gamma * generalised
        out.append(dict(mode=k, period=period, omega=2 * math.pi / period, phi=phi, generalised_mass=generalised,
                        effective_mass=effective))
    total = {d: sum(m[i] for m in masses.values() if len(m) > i) for d, i in DIRECTION_DOF.items()}
    for m in out:
        m["effective_mass_ratio"] = {d: m["effective_mass"][d] / total[d] if total[d] > 0 else None
                                     for d in DIRECTION_DOF}
    return out


def dominant(basis, direction):
    """The mode with the largest effective mass in a direction. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    return max(basis, key=lambda m: m["effective_mass"][direction])


def device_amplitude(phi, node_i, node_j, xyz_i, xyz_j, scale):
    """Axial deformation amplitude of a device from the modal shape. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    chord = [b - a for a, b in zip(xyz_i, xyz_j)]
    length = math.sqrt(sum(c * c for c in chord))
    rel = [phi[node_j][i] - phi[node_i][i] for i in range(3)]
    return abs(sum(r * c for r, c in zip(rel, chord)) / length) * abs(scale)


BETA_LOG10 = tuple(-3 + 0.05 * i for i in range(121))  # beta from 1e-3 to 1e3


class MaxwellTable:
    """Finite-K Maxwell cycle ratios against beta for one alpha, built once from devices.maxwell_harmonic_cycle.

    Under harmonic total deformation u at frequency omega, the Maxwell damper K (u - x) = Cd |x'|^alpha sgn(x')
    reduces, with x = u xi and t = tau / omega, to (sin tau - xi) = beta |xi'|^alpha sgn(xi'),
    beta = Cd omega^alpha u^(alpha - 1) / K. So the cycle heat over the pure-dashpot energy, the peak force over
    Cd (omega u)^alpha and the peak dashpot stroke over u depend on beta and alpha only. The table holds them on
    a log grid; values between points are interpolated linearly in log(ratio) against log(beta). Below 1e-3 the spring is rigid
    (ratios 1); above 1e3 the end values (near 0) are used and the row is flagged.
    [REF docs/source/components/sections/fvd_layout_screen.py.md]
    """

    def __init__(self, alpha, grid=BETA_LOG10):
        from components.sections.devices import fvd_harmonic_energy_coefficient, maxwell_harmonic_cycle
        if len(grid) < 2 or any(b <= a for a, b in zip(grid, grid[1:])):
            raise ValueError("The beta grid needs at least two increasing log10 values.")
        self.alpha, self.rows = float(alpha), []
        u, period, cd = 0.01, 1.0, 1000.0
        omega = 2 * math.pi / period
        dashpot = cd * fvd_harmonic_energy_coefficient(amplitude_m=u, period_s=period, alpha=self.alpha)
        for lb in grid:
            k = cd * omega ** self.alpha * u ** (self.alpha - 1) / 10 ** lb
            c = maxwell_harmonic_cycle(amplitude_m=u, period_s=period, K_kN_m=k, Cd_kN_s_m_alpha=cd, alpha=self.alpha)
            self.rows.append((lb, c["cycle_heat_kNm"] / dashpot, c["peak_sampled_force_kN"] / (cd * (omega * u) ** self.alpha),
                              c["peak_sampled_dashpot_stroke_m"] / u))

    def ratios(self, beta):
        """(heat ratio, force ratio, stroke ratio, flag) at beta. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
        lb = math.log10(beta)
        if lb <= self.rows[0][0]:
            return (*self.rows[0][1:], "")
        if lb >= self.rows[-1][0]:
            return (*self.rows[-1][1:], "SPRING-DOMINATED: BETA ABOVE TABLE")
        i = bisect.bisect_right([r[0] for r in self.rows], lb) - 1
        (l0, *a), (l1, *b) = self.rows[i], self.rows[i + 1]
        w = (lb - l0) / (l1 - l0)
        # Log-log interpolation: above beta ~ 1 the ratios fall as powers of beta.
        return (*(math.exp(math.log(max(x, 1e-300)) + w * (math.log(max(y, 1e-300)) - math.log(max(x, 1e-300))))
                 for x, y in zip(a, b)), "")


def cycle_energy(amplitude, period, K, Cd, alpha, tables, grid=BETA_LOG10):
    """Finite-K Maxwell energy per cycle, peak force and stroke, and the pure-dashpot energy. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    from components.sections.devices import fvd_harmonic_energy_coefficient
    if amplitude <= 0:
        return dict(maxwell_kNm=0.0, dashpot_kNm=0.0, peak_force_kN=0.0, peak_stroke_m=0.0, beta=None, flag="")
    if alpha not in tables:
        tables[alpha] = MaxwellTable(alpha, grid)
    omega = 2 * math.pi / period
    beta = Cd * omega ** alpha * amplitude ** (alpha - 1) / K
    heat, force, stroke, flag = tables[alpha].ratios(beta)
    dashpot = Cd * fvd_harmonic_energy_coefficient(amplitude_m=amplitude, period_s=period, alpha=alpha)
    return dict(maxwell_kNm=dashpot * heat, dashpot_kNm=dashpot, peak_force_kN=Cd * (omega * amplitude) ** alpha * force,
                peak_stroke_m=amplitude * stroke, beta=beta, flag=flag)


def added_damping(mode, devices, coordinates, roof_node, direction, roof_amplitude, tables, grid=BETA_LOG10):
    """Added damping ratio and per-device demand for one mode and one set of sized devices. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    i = DIRECTION_DOF[direction]
    roof = mode["phi"][roof_node][i]
    if abs(roof) <= 1e-12:
        raise ValueError(f"Mode {mode['mode']} does not move the roof in {direction}.")
    scale = roof_amplitude / roof
    strain_energy = 0.5 * mode["omega"] ** 2 * mode["generalised_mass"] * scale * scale
    rows, maxwell, dashpot = [], 0.0, 0.0
    for d in devices:
        n_i, n_j = d["nodes"]
        u = device_amplitude(mode["phi"], n_i, n_j, coordinates[n_i], coordinates[n_j], scale)
        e = cycle_energy(u, mode["period"], d["K"], d["Cd"], d["alpha"], tables, grid)
        maxwell += e["maxwell_kNm"]
        dashpot += e["dashpot_kNm"]
        rows.append(dict(object=d["object"], role=d["role"], axis=d["axis"], amplitude_m=u, **e))
    denominator = 4 * math.pi * strain_energy
    return dict(xi_maxwell=maxwell / denominator, xi_dashpot=dashpot / denominator,
                strain_energy_kNm=strain_energy, devices=rows)


def screen(ops, enumeration, devices, *, roof_amplitude, modes=12, solver="PythonSparse", bases=None,
           beta_grid=BETA_LOG10):
    """Screen every layout of one export on every basis. roof_amplitude: {"X": m, "Y": m}. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    from components.sections import fvd_layout_study as fl
    from components.validation import stiffness_sensitivity as ss
    bases = tuple(bases or fl.BASES)
    geometry = ss._geometry(ops)
    coordinates = {n: xyz for n, xyz in geometry["nodes"].items()}
    roof_node = ss.storeys_from_domain(ops)["nodes"][-1]
    variants = [dict(name=lay["layout"], changes=[dict(property="E", factor=SOFTENING,
                                                       tags=[d["solver_tag"] for d in lay["devices"]])])
                for lay in enumeration["layouts"]]
    params = ss.Parameters(ops, geometry, variants)
    unsupported = {u["element"] for u in params.unsupported}
    tables, rows, details = {}, [], []
    try:
        bare = modal_basis(ops, modes, solver)
        for lay, variant in zip(enumeration["layouts"], variants):
            missed = sorted({d["object"] for d in lay["devices"] if d["solver_tag"] in unsupported})
            params.restore()
            params.apply(geometry, variant)
            basis = modal_basis(ops, modes, solver)
            for basis_name in bases:
                sized = fl.size(lay, devices, basis_name)
                for direction in ([lay["direction"]] if lay["direction"] != "XY" else ["X", "Y"]):
                    mode = dominant(basis, direction)
                    ref = dominant(bare, direction)
                    result = added_damping(mode, [d for d in sized if d["axis"] == direction], coordinates,
                                           roof_node, direction, roof_amplitude[direction], tables, beta_grid)
                    peak = max(result["devices"], key=lambda r: r["peak_force_kN"])
                    rows.append(dict(layout=lay["layout"], roles=lay["roles"], storeys=lay["outrigger_storeys"],
                                     direction=direction, basis=basis_name,
                                     devices=sum(1 for d in sized if d["axis"] == direction),
                                     total_horizontal_coefficient=sum(d["horizontal_coefficient"] for d in sized
                                                                      if d["axis"] == direction),
                                     mode=mode["mode"], period=mode["period"], bare_period=ref["period"],
                                     effective_mass_ratio=mode["effective_mass_ratio"][direction],
                                     xi_maxwell=result["xi_maxwell"], xi_dashpot=result["xi_dashpot"],
                                     peak_force_kN=peak["peak_force_kN"], peak_force_object=peak["object"],
                                     max_amplitude_m=max(r["amplitude_m"] for r in result["devices"]),
                                     not_softened=";".join(missed),
                                     flags=";".join(sorted({r["flag"] for r in result["devices"] if r["flag"]})),
                                     status="SCREENED" if not missed else "SOME DAMPER BRACES NOT SOFTENED"))
                    details += [dict(layout=lay["layout"], basis=basis_name, direction=direction, **r)
                                for r in result["devices"]]
    finally:
        params.restore()
        params.remove()
    return dict(rows=rows, devices=details, unsupported=params.unsupported, roof_node=roof_node,
                roof_amplitude=dict(roof_amplitude), modes=modes, softening=SOFTENING)


def rank(rows, key="xi_maxwell"):
    """Rank layouts within each direction and basis, highest added damping first. [REF docs/source/components/sections/fvd_layout_screen.py.md]"""
    out = []
    groups = {}
    for r in rows:
        groups.setdefault((r["direction"], r["basis"]), []).append(r)
    for (direction, basis), group in sorted(groups.items()):
        for k, r in enumerate(sorted(group, key=lambda r: -r[key]), 1):
            out.append(dict(r, rank=k))
    return out
