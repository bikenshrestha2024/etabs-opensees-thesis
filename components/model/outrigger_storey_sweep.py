"""Compare one outrigger at Storeys 3 to 23 for M0 to M6 with NBC 105 ESM and MRSM, ULS and SLS.

[REF docs/source/components/model/outrigger_storey_sweep.py.md]
Uses the unit responses written by outrigger_storey_extract. Adding pinned braces is an exact
low-rank change of the bare-tower stiffness (Woodbury 1950; Sherman and Morrison 1950). Modes
come from a Rayleigh-Ritz basis of bare-tower modes plus the static shape of every added brace.
Results are elastic screening values and not design acceptance.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np

from components.inputs.output_contract import atomic_json
from components.model.outrigger_layout import MODEL, PRESETS, STOREYS, TEMPLATE_STOREY
from components.nbc105.clause_05_dynamic_characteristics import DRIFT_LIMITS, adopted_period_s, empirical_period_s
from components.nbc105.constants import GRAVITY_M_S2
from components.shared.file_hashing import sha256_file

SCOPE = "ELASTIC_SCREENING_NOT_DESIGN_ACCEPTANCE"
SYSTEM = dict(soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05)


def reference_wall_areas(outer, centre, transverse):
    """First-storey net area and gross physical line length, in metres.

    [REF NBC 105:2025 clause 5.1.2, printed pp. 29-30. Model-aligned V10_7,
    NBC Calculator K24:N28 and K32:N35. Fixed two 2 m openings per X line.]
    """
    from components.nbc105.clause_05_dynamic_characteristics import effective_wall_area_m2
    # Each 12 m X line has 2 + 4 + 2 m of solid pier. The transfer floor
    # and lintels above the first-storey openings contribute no base area.
    return dict(X=effective_wall_area_m2([(4 * outer + 4 * centre, 12.)] * 2, 95.),
                Y=effective_wall_area_m2([(6 * transverse, 6.)] * 3, 95.))


WALL_AREA_M2 = reference_wall_areas(.6, .6, .6)
MODES = 40
# Damper-to-spring ratio band used by the sized legs. The screen flags a leg outside it.
BETA_BAND = tuple(-2.5 + 0.1 * i for i in range(41))


class Tower:
    """One limit state of the bare tower with its unit responses.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """

    def __init__(self, folder, m0):
        folder, m0 = Path(folder), Path(m0)
        self.card = json.loads((folder / "Unit_Responses.json").read_text(encoding="utf-8"))
        if self.card["model_sha256"] != sha256_file(m0 / MODEL):
            raise ValueError("The unit responses belong to another M0 model.")
        from components.model.outrigger_layout import CONFIG
        if self.card.get("config_sha256") != sha256_file(m0 / CONFIG) or self.card["limit_state"] != folder.name:
            raise ValueError("The unit response configuration or limit state changed.")
        if self.card["responses_sha256"] != sha256_file(folder / "Unit_Responses.npz"):
            raise ValueError("The unit responses changed after they were written.")
        self.state = self.card["limit_state"]
        payload = json.loads((m0 / MODEL).read_text(encoding="utf-8-sig"))
        raw = np.load(folder / "Unit_Responses.npz")
        self.values, self.gram, self.mass, self.supports = (raw[k] for k in ("eigenvalues", "gram", "mass", "supports"))
        self.u, self.reactions, self.masters = (raw[k] for k in ("vectors", "reactions", "masters"))
        self.nodes = {int(n): i for i, n in enumerate(raw["nodes"])}
        self.braces, self.n_modes = self.card["braces"], len(self.values)
        self.i = np.array([self.nodes[b["node_i"]] for b in self.braces])
        self.j = np.array([self.nodes[b["node_j"]] for b in self.braces])
        self.direction = np.array([b["direction"] for b in self.braces])
        self.stiffness = np.array([b["EA_kN"] / b["length_m"] for b in self.braces])
        self.half_mass = np.array([b["weight_kN"] for b in self.braces]) / GRAVITY_M_S2 / 2
        # Rows are vectors, columns are braces: elongation of each brace in each vector.
        self.stretch = np.einsum("vbk,bk->vb", self.u[:, self.j, :3] - self.u[:, self.i, :3], self.direction)
        floors = sorted(payload["diaphragms"], key=lambda f: f["master_xyz"][2])
        self.xyz = np.array([f["master_xyz"] for f in floors])
        self.heights = np.diff(self.xyz[:, 2], prepend=payload["base_z_m"])
        xy = [np.array([payload["nodes"][str(n)] for n in f["slave_node_tags"] if str(n) in payload["nodes"]])[:, :2]
              for f in floors]
        self.bounds = np.array([[p.min(0), p.max(0)] for p in xy])
        self.breadth = {"X": np.ptp(self.bounds[:, :, 1], axis=1), "Y": np.ptp(self.bounds[:, :, 0], axis=1)}
        self.coordinates = {int(n): p for n, p in payload["nodes"].items()}
        z = np.array([self.coordinates.get(n, (0, 0, -1.0))[2] for n in self.nodes])
        self.floor_of = np.searchsorted(self.xyz[:, 2] - payload["base_z_m"], z - payload["base_z_m"] - 1e-7)
        self.floor_of[z <= payload["base_z_m"] + 1e-7] = 0  # The storey-weight ledger counts base mass at floor 1.
        self.floor_mass = np.array([self.mass[self.floor_of == k, 0].sum() for k in range(len(floors))])
        walls = {n for e in payload["shells"] if e["category"] == "SHEAR WALL" for n in e["nodes"]}
        self.column = np.array([n not in walls for n in self.supports])
        self.support_xy = np.array([self.coordinates[int(n)][:2] for n in self.supports])
        self.support_xy = self.support_xy - self.support_xy[~self.column].mean(0)

    def unit(self, floor, dof):
        """Row of the response to a unit floor load. dof 0, 1 is force and 2 is torque."""
        return self.n_modes + len(self.braces) + 3 * floor + dof


class Layout:
    """The tower with a set of pinned braces switched on.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """

    def __init__(self, tower, active, carried=None):
        self.t, self.active = tower, np.array(sorted(active), dtype=int)
        self.carried = self.active if carried is None else np.array(sorted(carried), dtype=int)
        self.rows = tower.n_modes + self.active
        flexible = tower.stretch[self.rows][:, self.active]
        self.flexible = (flexible + flexible.T) / 2
        self.inverse = np.linalg.inv(np.diag(1 / tower.stiffness[self.active]) + self.flexible)
        self.floor_mass = tower.floor_mass.copy()
        for b in self.carried:
            for node in (tower.i[b], tower.j[b]):
                self.floor_mass[tower.floor_of[node]] += tower.half_mass[b]

    def static(self, coefficients, rows):
        """Combine unit solutions and apply the exact brace correction. Returns weights on the stored vectors."""
        stretch = np.asarray(coefficients) @ self.t.stretch[rows][:, self.active]
        return (np.concatenate([np.asarray(coefficients), -self.inverse @ stretch]), np.concatenate([rows, self.rows]))

    def at_masters(self, solution):
        weights, rows = solution
        return np.tensordot(weights, self.t.u[np.ix_(rows, self.t.masters)].astype(float), 1)

    def reactions(self, solution):
        weights, rows = solution
        return np.tensordot(weights, self.t.reactions[rows], 1)

    def modes(self, count=MODES):
        """Rayleigh-Ritz modes on bare modes plus added-brace shapes."""
        t = self.t
        rows = np.concatenate([np.arange(t.n_modes), self.rows])
        stretch = t.stretch[rows][:, self.active]
        k = stretch * t.stiffness[self.active] @ stretch.T
        k[:t.n_modes, :t.n_modes] += np.diag(t.values)
        cross = t.stretch[:t.n_modes][:, self.active]
        k[:t.n_modes, t.n_modes:] += cross
        k[t.n_modes:, :t.n_modes] += cross.T
        k[t.n_modes:, t.n_modes:] += self.flexible
        m = t.gram[np.ix_(rows, rows)].copy()
        for ends in (t.i, t.j):
            local = t.u[np.ix_(rows, ends[self.carried])][:, :, :3].astype(float)
            m += np.einsum("abk,b,cbk->ac", local, t.half_mass[self.carried], local)
        scale = 1 / np.sqrt(np.diag(m))
        k, m = (scale[:, None] * a * scale for a in (k, m))
        values, basis = np.linalg.eigh((m + m.T) / 2)
        keep = values > 1e-9
        basis = basis[:, keep] / np.sqrt(values[keep])
        reduced = basis.T @ k @ basis
        omega2, shape = np.linalg.eigh((reduced + reduced.T) / 2)
        weights = (scale[:, None] * (basis @ shape[:, :count])).T
        return omega2[:count], weights, rows

    def mass_dot(self, weights, rows, dof):
        """Modal participation of a unit ground motion."""
        t = self.t
        total = t.u[rows][:, :, dof].astype(float) @ t.mass[:, dof]
        for ends in (t.i, t.j):
            total += t.u[np.ix_(rows, ends[self.carried])][:, :, dof].astype(float) @ t.half_mass[self.carried]
        return weights @ total


def design_periods(layout):
    """Rayleigh period with floor rotation restrained, capped at 1.25 times the empirical wall period.

    [REF NBC105-2025 §§5.1.1-5.1.3, printed pp. 28–30] The saved Storey 13 study uses the same procedure.
    """
    from components.equivalent_static.code_basis import esm_period_exponent

    t, result = layout.t, {}
    height = t.xyz[-1, 2]
    weights = layout.floor_mass * GRAVITY_M_S2
    count = len(weights)
    for dof, axis in enumerate("XY"):
        empirical = empirical_period_s(height, "concrete shear-wall", WALL_AREA_M2[axis])
        period = 1.25 * empirical
        for _ in range(12):
            shape = weights * t.xyz[:, 2] ** esm_period_exponent(period)
            force = 0.01 * weights.sum() * shape / shape.sum()
            pushes = layout.at_masters(layout.static(force, np.array([t.unit(k, dof) for k in range(count)])))
            twist = np.array([layout.at_masters(layout.static([1.0], np.array([t.unit(k, 2)]))) for k in range(count)])
            torque = np.linalg.solve(twist[:, :, 5].T, -pushes[:, 5])
            u = pushes[:, dof] + torque @ twist[:, :, dof]
            rayleigh = 2 * math.pi * math.sqrt((weights * u * u).sum() / (GRAVITY_M_S2 * (force * u).sum()))
            adopted = adopted_period_s(empirical, rayleigh)["adopted_s"]
            if abs(adopted - period) < 1e-9:
                break
            period = adopted
        result[axis] = dict(rayleigh_s=rayleigh, empirical_s=empirical, adopted_s=adopted,
                            governed_by="RAYLEIGH" if rayleigh <= 1.25 * empirical else "EMPIRICAL_CAP")
    return result


def _actions(t, reactions, axis):
    """Base overturning moment and the part carried by the column axial couple (kN m)."""
    dof = "XY".index(axis)
    lever = t.support_xy[:, dof]
    # Overturning in X acts about global Y, and in Y about global X.
    own = reactions[..., 4] if axis == "X" else -reactions[..., 3]
    axial = -lever * reactions[..., 2]
    return (own + axial).sum(-1), axial[..., t.column].sum(-1)


def _peaks(t, drift, displacement, moment, couple, axis, factor):
    storey = int(np.argmax(drift.max(axis=1))) + 1
    limit = DRIFT_LIMITS[t.state]
    return dict(axis=axis, drift=float(drift.max() * factor), drift_storey=storey, limit=limit,
                drift_to_limit=float(drift.max() * factor / limit), roof_mm=float(1000 * displacement * factor),
                overturning_MNm=float(abs(moment) / 1000), outrigger_couple_MNm=float(abs(couple) / 1000))


def esm(layout, periods):
    """Static NBC 105 floor forces in X and Y with zero and both 5% eccentricities.

    [REF NBC105-2025 §§5.6, 6.1-6.5, printed pp. 37–39]
    """
    from components.equivalent_static.code_basis import calculate_esm
    from components.nonlinear_time_history.damped_outrigger import _edge_drifts

    t, rows = layout.t, []
    count = len(t.masters)
    stories = [dict(height_m=float(z), dead_load_kN=float(w)) for z, w in zip(t.xyz[:, 2], layout.floor_mass * GRAVITY_M_S2)]
    for dof, axis in enumerate("XY"):
        code = calculate_esm(stories, period_s=periods[axis]["adopted_s"], soil_type=SYSTEM["soil"], zoning_factor_z=SYSTEM["Z"],
                             importance_factor_i=SYSTEM["I"], limit_state=t.state, r_mu=SYSTEM["rmu"], omega_u=SYSTEM["omegau"],
                             omega_s=SYSTEM["omegas"], irregular=True, diagnostic_reference=True)
        force = np.array([row["lateral_force_kN"] for row in code["stories"]])
        factor = code["uls_drift_amplification"] * code["deflection_scale_factor_kd"]
        best = None
        for sign in (0, 1, -1):
            units = np.array([t.unit(k, d) for d in (dof, 2) for k in range(count)])
            solution = layout.static(np.concatenate([force, sign * 0.05 * t.breadth[axis] * force]), units)
            u = layout.at_masters(solution)
            moment, couple = _actions(t, layout.reactions(solution), axis)
            drift = np.abs(_edge_drifts(u, dof, t.bounds, t.xyz, t.heights))
            row = dict(method="ESM", **_peaks(t, drift, abs(u[-1, dof]), moment, couple, axis, factor),
                       eccentricity=sign, base_shear_kN=float(force.sum()), period_s=periods[axis]["adopted_s"])
            best = row if best is None or row["drift"] > best["drift"] else best
        rows.append(best)
    return rows


def mrsm(layout, periods, spectrum):
    """CQC response of 40 modes in X and Y with zero and both 5% eccentricities. Drift carries no force scale.

    [REF NBC105-2025 §§7.1-7.5, printed pp. 40–41]
    """
    from components.nonlinear_time_history.damped_outrigger import _edge_drifts
    from components.response_spectrum.model_analysis import combine, cqc_matrix, design_cd

    t, rows = layout.t, []
    omega2, weights, index = spectrum
    omega = np.sqrt(omega2)
    config = dict(SYSTEM, limit_state=t.state)
    rho = cqc_matrix(omega, SYSTEM["damping"])
    sd = np.array([design_cd(2 * math.pi / w, config) * GRAVITY_M_S2 for w in omega]) / omega2
    masters = np.einsum("mv,vfd->mfd", weights, t.u[np.ix_(index, t.masters)].astype(float))
    support = np.einsum("mv,vsd->msd", weights, t.reactions[index])
    factor = SYSTEM["rmu"] if t.state == "ULS" else 1.0
    for dof, axis in enumerate("XY"):
        gamma = layout.mass_dot(weights, index, dof)
        torque = masters[:, :, 5] @ (0.05 * t.breadth[axis] * layout.floor_mass)
        drifts = np.array([_edge_drifts(u, dof, t.bounds, t.xyz, t.heights) for u in masters])
        moment, couple = _actions(t, support, axis)
        best = None
        for sign in (0, 1, -1):
            q = (gamma + sign * torque) * sd
            drift = combine(q[:, None, None] * drifts, rho)
            row = dict(method="MRSM", **_peaks(t, drift, float(combine(q * masters[:, -1, dof], rho)),
                                               float(combine(q * moment, rho)), float(combine(q * couple, rho)), axis, factor),
                       eccentricity=sign, base_shear_kN=float(combine(q * omega2 * gamma, rho)),
                       period_s=float(2 * math.pi / omega[np.argmax(gamma ** 2)]),
                       mass_percent=float(100 * (gamma ** 2).sum() / layout.floor_mass.sum()))
            best = row if best is None or row["drift"] > best["drift"] else best
        rows.append(best)
    return rows


def damper_legs(review, payload, storey, tower):
    """Move the reviewed inverted-V legs of Storey 13 to another storey. Cap legs stay at the roof.

    [REF docs/source/components/sections/fvd_layout_screen.py.md]
    """
    where = {}
    for tag, p in tower.coordinates.items():
        where.setdefault(tuple(round(v, 4) for v in p), []).append(tag)
    shift = tower.xyz[storey - 1, 2] - tower.xyz[TEMPLATE_STOREY - 1, 2]
    legs = []
    for leg in review["proposed"]:
        ends = []
        for key in ("node_i", "node_j"):
            x, y, z = payload["nodes"][str(leg[key])]
            found = where.get((round(x, 4), round(y, 4), round(z + (shift if leg["storey"] == TEMPLATE_STOREY else 0), 4)), [])
            if len(found) != 1:
                raise ValueError(f"An FVD work point has {len(found)} joints at Storey {storey}.")
            ends.append(found[0])
        legs.append(dict(leg["parameters"], nodes=ends, axis=leg["axis"], role="FVD", object=f"{leg['source_frame']}"))
    return legs


def added_damping_by_axis(layout, spectrum, legs, roof, tables):
    """Added damping of the reviewed legs in the dominant mode of each axis at the design roof amplitude.

    The Maxwell cycle energy and the strain energy follow the existing layout screen. The reduced
    amplitude uses eta = sqrt(10/(5+xi)) >= 0.55 with xi the inherent plus added damping (EN 1998-1 Eq. 3.6).
    NBC 105 gives no rule for this.
    [REF docs/source/components/sections/fvd_layout_screen.py.md]
    """
    from components.sections.fvd_layout_screen import added_damping

    t, result = layout.t, {}
    omega2, weights, rows = spectrum
    top = next(n for n, i in t.nodes.items() if i == t.masters[-1])
    wanted = sorted({n for leg in legs for n in leg["nodes"]} | {top})
    local = np.einsum("mv,vnd->mnd", weights, t.u[np.ix_(rows, [t.nodes[n] for n in wanted])].astype(float))
    for dof, axis in enumerate("XY"):
        k = int(np.argmax(layout.mass_dot(weights, rows, dof) ** 2))
        mode = dict(mode=k + 1, period=2 * math.pi / math.sqrt(omega2[k]), omega=math.sqrt(omega2[k]), generalised_mass=1.0,
                    phi={n: local[k, a] for a, n in enumerate(wanted)})
        eta = 1.0
        for _ in range(60):
            found = added_damping(mode, legs, t.coordinates, top, axis, roof[axis] * eta, tables, BETA_BAND)
            if not math.isfinite(found["xi_maxwell"]) or found["xi_maxwell"] < 0:
                raise ValueError("Invalid added damping in placement screen")
            new = max(0.55, math.sqrt(10 / (5 + 100 * (SYSTEM["damping"] + found["xi_maxwell"]))))
            if abs(new - eta) < 1e-6:
                break
            eta = (new + eta) / 2
        else:
            raise ValueError(f"FVD reduction did not converge for {axis}")
        largest = max(d["amplitude_m"] for d in found["devices"])
        working = [d for d in found["devices"] if d["amplitude_m"] >= 0.05 * largest]
        result[axis] = dict(added_damping_percent=float(100 * found["xi_maxwell"]), reduction=eta,
                            leg_force_kN=float(max(d["peak_force_kN"] for d in working)),
                            leg_stroke_mm=float(1000 * max(d["peak_stroke_m"] for d in working)),
                            working_legs=len(working), damper_ratio=float(max(d["beta"] for d in working)),
                            damper_flag=";".join(sorted({d["flag"] for d in working if d["flag"]})))
    return result


def sweep(tower, damped=None, storeys=STOREYS):
    """Evaluate M0 to M6 at every storey. M2, M4 and M6 without a review repeat their braced twin.

    M1, M3 and M5 keep steel braces. For M2, M4 and M6 the legs replace their host braces. A
    viscous damper has no static stiffness, so ESM sees the layout without those hosts.
    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    results, tables = [], {}
    index = {b["name"]: k for k, b in enumerate(tower.braces)}

    def evaluate(name, storey, active, carried, legs):
        layout = Layout(tower, active, carried)
        periods = design_periods(layout)
        spectrum = layout.modes()
        rows = esm(layout, periods) + mrsm(layout, periods, spectrum)
        extra = {}
        if legs:
            roof = {r["axis"]: r["roof_mm"] / 1000 for r in rows if r["method"] == "MRSM"}
            extra = added_damping_by_axis(layout, spectrum, legs, roof, tables)
        for row in rows:
            row.update(layout=name, storey=storey, limit_state=tower.state, braces=len(layout.active), fvd_legs=len(legs or []),
                       rayleigh_period_s=periods[row["axis"]]["rayleigh_s"])
            if legs:
                row.update(extra[row["axis"]])
                if row["method"] == "MRSM":
                    row["damped_drift"] = row["drift"] * row["reduction"]
            results.append(row)

    evaluate("M0", 0, [], [], None)
    for storey in storeys:
        for name, (belt, cap, is_damped) in PRESETS.items():
            if name == "M0":
                continue
            members = [k for k, b in enumerate(tower.braces) if b["role"] == "CO" and b["storey"] == storey
                       or belt and b["role"] == "BT" and b["storey"] == storey or cap and b["role"] == "CT"]
            if not is_damped:
                evaluate(name, storey, members, members, None)
            elif damped and name in damped:
                review, payload = damped[name]
                hosts = {_host(index, leg, storey) for leg in review["proposed"]}
                if not hosts <= set(members):
                    raise ValueError(f"{name} dampers replace braces outside the layout.")
                evaluate(name, storey, [k for k in members if k not in hosts], members,
                         damper_legs(review, payload, storey, tower))
    return results


def _host(index, leg, storey):
    name = str(leg["source_frame"])
    if leg["storey"] != TEMPLATE_STOREY or storey == TEMPLATE_STOREY:
        return index[name]
    return index[f"Layout_CO_S{storey:02d}_{name}"]


def optimum(results):
    """Lowest governing drift by layout, limit state, method and axis, and over both axes.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    groups = {}
    for row in results:
        if row["layout"] == "M0":
            continue
        for axis in (row["axis"], "GOVERNING"):
            table = groups.setdefault((row["layout"], row["limit_state"], row["method"], axis), {})
            value = np.array([row.get("damped_drift", row["drift"]), row["roof_mm"] * row.get("reduction", 1.0)
                              if row["method"] == "MRSM" else row["roof_mm"]])
            table[row["storey"]] = np.maximum(table.get(row["storey"], 0.0), value)
    base = {}
    for row in results:
        if row["layout"] == "M0":
            for axis in (row["axis"], "GOVERNING"):
                key = (row["limit_state"], row["method"], axis)
                base[key] = max(base.get(key, 0.0), row["drift"])
    rows = []
    for (layout, state, method, axis), both in sorted(groups.items()):
        table = {storey: float(value[0]) for storey, value in both.items()}
        roof = {storey: float(value[1]) for storey, value in both.items()}
        ranked = sorted(table, key=table.get)
        best = table[ranked[0]]
        rows.append(dict(layout=layout, limit_state=state, method=method, axis=axis, storey=ranked[0], drift=best,
                         reduction_from_M0_percent=100 * (1 - best / base[state, method, axis]),
                         within_one_percent=sorted(s for s in table if table[s] <= 1.01 * best),
                         drift_at_13=table.get(TEMPLATE_STOREY), limit=DRIFT_LIMITS[state], roof_storey=min(roof, key=roof.get), roof_mm=min(roof.values())))
    return rows


def write_results(out, results, sources):
    """Save the full table, the ranking and their sources. [REF docs/source/components/model/outrigger_storey_sweep.py.md]"""
    out = Path(out)
    best = optimum(results)
    for name, rows in (("Outrigger_Storey_Sweep.csv", results), ("Outrigger_Storey_Optimum.csv", best)):
        fields = list(dict.fromkeys(key for row in rows for key in row))
        with (out / name).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows(rows)
    atomic_json(out / "Outrigger_Storey_Sweep.json", dict(scope=SCOPE, system=SYSTEM, wall_area_m2=WALL_AREA_M2, sources=sources,
                                                          results=results, optimum=best))
    return best


STUDY = "Outrigger_Storey_Study"
STATES = ("ULS", "SLS")


def _damped_reviews(layouts):
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _identity
    from components.ui.studio_device_workflow import _receipt

    found = {}
    for name, (_, _, damped) in PRESETS.items():
        if not damped or not (layouts / name / MODEL).is_file():
            continue
        case = load_case(layouts / name)
        path = _receipt(case)
        if not path.is_file():
            print(f"[SKIPPED] {name} has no saved FVD sizing review", flush=True)
            continue
        review = json.loads(path.read_bytes())
        if review["identity"] != _identity(case):
            raise ValueError(f"The {name} sizing review belongs to another model. Recheck sizing.")
        found[name] = (review, case.payload)
    return found


def solve_state(layouts, state):
    """Extract unit responses when they are missing or out of date, then sweep one limit state.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    layouts = Path(layouts)
    folder, m0 = layouts / STUDY / state, layouts / "M0"
    try:
        tower = Tower(folder, m0)
    except (OSError, KeyError, ValueError):
        from components.model.outrigger_storey_extract import extract

        layout = json.loads((m0 / "OpenSees_Complete_Model_Config_V118.json").read_text(encoding="utf-8-sig"))["outrigger_layout"]
        folder.mkdir(parents=True, exist_ok=True)
        extract(m0, Path(layout["source_export"]), state, folder)
        tower = Tower(folder, m0)
    damped = _damped_reviews(layouts)
    results = sweep(tower, damped)
    sources = dict(M0=tower.card["model_sha256"], responses=tower.card["responses_sha256"],
                   **{name: review["identity"]["model_sha256"] for name, (review, _) in damped.items()})
    atomic_json(folder / "Sweep.json", dict(results=results, sources=sources))


def plot(results, path):
    """Governing drift against outrigger storey, one panel per limit state and method.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    from matplotlib.figure import Figure

    styles = {"M1": ("#1b6ca8", "-"), "M3": ("#c8553d", "-"), "M5": ("#3a7d44", "-"),
              "M2": ("#1b6ca8", "--"), "M4": ("#c8553d", "--"), "M6": ("#3a7d44", "--")}
    figure = Figure(figsize=(11, 7.5), layout="constrained")
    for panel, (state, method) in zip(figure.subplots(2, 2, sharex=True).flat, [(s, m) for s in STATES for m in ("ESM", "MRSM")]):
        rows = [r for r in results if r["limit_state"] == state and r["method"] == method]
        panel.axhline(100 * max(r["drift"] for r in rows if r["layout"] == "M0"), color="#777777", linewidth=1, label="M0")
        for name, (color, line) in styles.items():
            curve = {}
            for r in rows:
                if r["layout"] == name:
                    curve[r["storey"]] = max(curve.get(r["storey"], 0), r.get("damped_drift", r["drift"]))
            if curve:
                panel.plot(list(curve), [100 * v for v in curve.values()], color=color, linestyle=line, marker="o", markersize=3, label=name)
        panel.set_title(f"{state} {method}, limit {100 * DRIFT_LIMITS[state]:.1f} %", loc="left", fontsize=10)
        panel.set_ylabel("Largest storey drift %")
        panel.set_xticks(STOREYS)
        panel.grid(alpha=0.25)
    for panel in figure.axes[-2:]:
        panel.set_xlabel("Outrigger storey")
    figure.legend(*figure.axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=7, frameon=False)
    figure.savefig(path, dpi=150)


def damper_review(layouts, results):
    """Write the brace, joint and rating evidence beside the sweep.

    [REF docs/source/components/sections/fvd_replacement_review.py.md]
    """
    from components.sections import definitions
    from components.sections import fvd_replacement_review as review
    from tools.kobe_recovery import apex_capacity

    damped = _damped_reviews(layouts)
    if not {"M2", "M4", "M6"} <= set(damped):
        return None
    first = damped["M2"][0]
    screens = [apex_capacity.screen(first["archive"], name) for name in ("M2", "M4", "M6")]
    template = definitions.RC_SECTION_CONFIG["RC_BEAM_600x800_FIBER"]
    side = int(template["bars_per_side"])
    same = dict(fy_MPa=500.0, fc_MPa=36.0)  # Fe500 and 0.8 x M45, so only the bars differ.
    cages = {"Joint study trial, 6 x 32 mm per face": dict(bars_per_face=6, total_bars=12, diameter_mm=32.0, **same),
             f"Nonlinear model template, {side} x {template['bar_diameter_mm']:g} mm per face": dict(
                 bars_per_face=side, total_bars=4 * (side - 1), diameter_mm=template["bar_diameter_mm"], **same)}
    return review.save(Path(layouts) / STUDY, review.build(first, results, screens, cages))


def run_study(layouts, states=STATES):
    """Solve both limit states at the same time, then write the tables, chart and damper review.

    [REF docs/source/components/model/outrigger_storey_sweep.py.md]
    """
    layouts = Path(layouts).resolve()
    out = layouts / STUDY
    out.mkdir(exist_ok=True)
    jobs = []
    for state in states:
        log = (out / f"{state}.log").open("wb")
        jobs.append((state, log, subprocess.Popen([sys.executable, "-W", "ignore", "-u", "-m", "components.model.outrigger_storey_sweep",
                                                   str(layouts), "--solve", state], stdout=log, stderr=subprocess.STDOUT)))
    bad = []
    for state, log, process in jobs:
        if process.wait():
            bad.append(state)
        log.close()
    if bad:
        raise RuntimeError("The sweep stopped for " + ", ".join(bad) + f". See the log in {out}.")
    results, sources = [], {}
    for state in STATES:
        path = out / state / "Sweep.json"
        if path.is_file():
            part = json.loads(path.read_text(encoding="utf-8"))
            results += part["results"]
            sources[state] = part["sources"]
    if len({s["M0"] for s in sources.values()}) != 1:
        raise ValueError("The two limit states used different models. Run both again.")
    best = write_results(out, results, sources)
    if set(sources) == set(STATES):
        plot(results, out / "Outrigger_Storey_Sweep.png")
        damper_review(layouts, results)
    return best


def main(argv=None):
    """[REF docs/source/components/model/outrigger_storey_sweep.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("layouts", type=Path, help="Folder with M0 to M6")
    parser.add_argument("--solve", choices=STATES, help="Solve one limit state in this process")
    args = parser.parse_args(argv)
    if args.solve:
        return solve_state(args.layouts, args.solve)
    for row in run_study(args.layouts):
        if row["axis"] == "GOVERNING":
            print(f"{row['limit_state']} {row['method']:4} {row['layout']}  best storey {row['storey']:2}  drift {100 * row['drift']:.3f} %"
                  f"  ({row['reduction_from_M0_percent']:+.1f} % from M0)  lowest roof movement at {row['roof_storey']}")


if __name__ == "__main__":
    main()
