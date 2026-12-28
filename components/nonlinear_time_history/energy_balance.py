"""Relative-motion energy balance recorder for OpenSeesPy transient analysis.

[REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108, Earthquake Eng. Struct. Dyn. 19(1):77-90 (relative energy equation)]
[REF L300 Christopoulos & Filiatrault 2006, Principles of Passive Supplemental Damping and Seismic Isolation, IUSS Press (energy formulation chapter)]
[REF L045 Charney 2008, doi:10.1061/(ASCE)0733-9445(2008)134:4(581) (damping energy as a model check)]

Equation of relative motion under UniformExcitation (kN-m-s model), with the
gravity load P_g held constant after ``loadConst``:
    M u'' + C u' + R(u, u') = P_g - M iota a_g(t)
Integrating u'^T(.) dt from 0 to t gives
    E_K + E_D + E_S + E_V = E_I + W_G
E_I  relative input energy    = -integral(sum_i m_i u'_i a_g,i dt)
W_G  work of constant gravity = P_g . (u - u_0); P_g is recovered at start()
     from the assembled element resisting forces (static equilibrium), so
     P-Delta and axial-shortening work under gravity is balanced, not lost.
E_K  relative kinetic energy  = 1/2 sum_i m_i u'_i^2
E_D  Rayleigh damping energy  = integral((C_R u') . u' dt)
E_S  structural strain + hysteretic energy = sum_struct integral(F_e . du_e)
E_V  elements without Rayleigh damping = sum_device integral(F_e . du_e): FVD, BRB,
     braces, coupling-beam springs and rigid links, so not the dampers alone
Balance error = |E_I + W_G - (E_K+E_D+E_S+E_V)| / max(|E_I| history).

Element forces are ``ops.eleForce`` (static resisting force, global nodal
components). ``ops.reactions('-rayleigh')`` assembles the Rayleigh-only force
at each node, including contributions from shells without an element response.
Integration is trapezoidal over each committed step, so the error contains the
integrator's O(dt^2) discretisation and Newmark (avg. accel.) is energy
conserving for the linear part. Recoverable strain energy is NOT separated from
dissipated hysteretic energy (requires unloading); E_S is their sum.

Units: energy in kN·m (= kJ). Outputs: CSV history and JSON summary.
"""
from __future__ import annotations

from array import array
import csv
import json
import math
from pathlib import Path

import numpy as np

# [REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108] a closed balance within a few percent of the peak
# input energy is the conventional sanity check; 5% is a project default and
# must be stated in the thesis as an adopted tolerance, not a code limit.
DEFAULT_ENERGY_TOLERANCE = 0.05

COLUMNS = ('time_s', 'input_kJ', 'gravity_work_kJ', 'kinetic_kJ', 'rayleigh_kJ', 'strain_hysteretic_kJ',
           'device_kJ', 'sum_kJ', 'error_kJ', 'relative_error')


def _flat(ops, query, tags):
    """One native response of every tag, end to end, as one vector."""
    # Native rows have mixed widths. Convert once instead of boxing into an
    # array('d') one number at a time and copying that array into NumPy.
    out = []
    if tags:
        read = getattr(ops, query)
        for tag in tags:
            out.extend(read(tag))
    return np.asarray(out, dtype=np.float64)


class BaseMotionAudit:
    """Record physical support and other base-node actions on separate channels.

    [REF docs/source/components/nonlinear_time_history/energy_balance.py.md]
    No extra fixities, calls to reactions or changes to the reported base shear.
    """

    def __init__(self, ops, base_z, supports):
        self.ops = ops
        self.nodes = []
        physical = set(map(int, supports))
        for n in sorted(ops.getNodeTags()):
            if abs(ops.nodeCoord(n)[2] - base_z) > 1e-7:
                continue
            self.nodes.append((n, "Support" if n in physical else "Mesh",
                               tuple(ops.nodeMass(n, dof) for dof in (1, 2))))
        if not physical.issubset(n for n, _, _ in self.nodes):
            raise ValueError("A physical support is outside the base plane")

    def before(self, time_s, ground):
        """Read ordinary nodal reactions before the Rayleigh query. [REF docs/source/components/nonlinear_time_history/energy_balance.py.md]"""
        row = {"time_s": time_s, "ground_X_m_s2": ground[0], "ground_Y_m_s2": ground[1]}
        for n, kind, masses in self.nodes:
            r, a = self.ops.nodeReaction(n), self.ops.nodeAccel(n)
            for i, axis in enumerate("XY"):
                prefix = f"{kind}_{n}_{axis}"
                row[prefix + "_ordinary_kN"] = r[i]
                row[prefix + "_relative_m_s2"] = a[i]
                row[prefix + "_mass_t"] = masses[i]
                row[prefix + "_absolute_inertia_kN"] = masses[i] * (a[i] + ground[i])
        return row

    def after(self, row, rayleigh_active):
        """Read the independently assembled damping reaction. [REF docs/source/components/nonlinear_time_history/energy_balance.py.md]"""
        for n, kind, _ in self.nodes:
            r = self.ops.nodeReaction(n) if rayleigh_active else (0., 0.)
            for i, axis in enumerate("XY"):
                row[f"{kind}_{n}_{axis}_rayleigh_kN"] = r[i]
        if not all(map(math.isfinite, row.values())):
            raise ValueError("Nonfinite base audit response")
        return row


def base_motion_check(folder):
    """Compare ordinary reaction increments to the first-storey lower-end cut.

    Applicable to uniform horizontal excitation with other external loads held
    constant after gravity. [REF docs/source/components/nonlinear_time_history/energy_balance.py.md]
    """
    folder = Path(folder)
    zero, data, last = {}, [], -1.
    with (folder / "Base_Motion_Audit.csv").open(encoding="utf-8-sig") as raw, \
         (folder / "Storey_Forces_History.csv").open(encoding="utf-8-sig") as forces:
        source = csv.DictReader(raw)
        columns = source.fieldnames or []
        ids = {key.split("_")[1]: key.split("_")[0] for key in columns if key.endswith("_X_mass_t")}
        if not ids or len(ids) != sum(key.endswith("_X_mass_t") for key in columns):
            raise ValueError("Empty or duplicated base node inventory")
        for row, cut in zip(source, csv.DictReader(forces), strict=True):
            t = float(row["time_s"])
            if not (t > last and (last >= 0. or t == 0.) and
                    math.isclose(t, float(cut["time_s"]), rel_tol=0, abs_tol=1e-9)):
                raise ValueError("Base and floor clocks must align from the gravity baseline")
            last = t
            for axis in "XY":
                def total(group, suffix):
                    return math.fsum(float(row[f"{kind}_{n}_{axis}_{suffix}"])
                                     for n, kind in ids.items() if kind == group)
                a, b = total("Support", "ordinary_kN"), total("Mesh", "ordinary_kN")
                acc = float(row[f"ground_{axis}_m_s2"])
                mass = total("Support", "mass_t") + total("Mesh", "mass_t")
                a0, b0, acc0 = zero.setdefault(axis, (a, b, acc))
                imposed = mass * (acc - acc0)
                section = float(cut[f"S1_total_V{axis}_kN"])
                delta = a - a0 + (b - b0) - imposed - section
                if not math.isfinite(delta):
                    raise ValueError("Missing finite cut or nodal result")
                data.append(dict(time_s=t, axis=axis, support_increment_kN=a-a0, mesh_increment_kN=b-b0,
                                 mass_t=mass, ground_increment_m_s2=acc-acc0, mass_ground_kN=imposed,
                                 cut_kN=section, unadjusted_gap_kN=a-a0-section, residual_kN=delta))
    if len(data) <= 2:
        raise ValueError("Need a gravity state and accepted transient steps")
    return data


def work_groups(groups, active_devices):
    """Assign work once using actual devices independently of Rayleigh exclusions.

    [REF docs/source/components/nonlinear_time_history/energy_balance.py.md]
    """
    damped = list(map(int, groups["structural"]))
    excluded = list(map(int, groups["excluded"]))
    devices = [int(row["tag"]) for row in active_devices]
    tags = damped + excluded
    selected = set(devices)
    if len(set(tags)) != len(tags) or len(selected) != len(devices):
        raise ValueError("Duplicate element in energy ledger")
    if not selected.issubset(excluded):
        raise ValueError("An active device is missing or belongs to the Rayleigh stiffness group")
    return dict(structural_tags=[tag for tag in tags if tag not in selected],
                device_tags=devices, rayleigh_tags=damped)


class EnergyBalanceRecorder:
    """Accumulate the relative energy balance after each converged step.

    [REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108; L300 Christopoulos & Filiatrault 2006]
    Inputs:
      ops                  OpenSeesPy module with a built, analysed domain.
      structural_tags      frame/core/slab element tags (E_S).
      device_tags          FVD/BRB/brace/coupling-beam spring/link element tags (E_V).
      ground_accel         {dof(1-based): callable(t)->a_g in model units (m/s2)}.
      alpha_m, beta_k      Rayleigh coefficients in use (0 if none).
      rayleigh_tags        optional inventory of elements assigned stiffness damping.
      stiffness_basis      initial or committed stiffness, for receipt metadata.
      append_only_history  enable constant-time peak tracking when rows are
                           only appended by this recorder (default False).
      kinds                optional {element tag: kind of member}. The energy of
                           every element is then kept too, and ``kind_rows`` holds
                           its sum for each kind.
    Limitations:
      Do not edit, reorder, replace or clear rows during append-only recording.
      Use the default history scan for callers that mutate history.
    Call ``start(t0)`` once after gravity/loadConst and ``step(t)`` after
    each converged ``ops.analyze``.
    """

    def __init__(self, ops, *, structural_tags, device_tags=(), ground_accel,
                 alpha_m=0., beta_k=0., rayleigh_tags=None, mass_nodes=None,
                 append_only_history=False, stiffness_basis='committed', kinds=None):
        self.ops = ops
        self.kinds, self.kind_rows = kinds, []
        self.structural = [int(t) for t in structural_tags]
        self.devices = [int(t) for t in device_tags]
        self.ground = {int(k): v for k, v in ground_accel.items()}
        self.alpha_m, self.beta_k = float(alpha_m), float(beta_k)
        if stiffness_basis not in ('initial', 'committed'):
            raise ValueError('Rayleigh stiffness basis must be initial or committed')
        self.stiffness_basis = stiffness_basis
        self.rayleigh_tags = [int(t) for t in rayleigh_tags] if rayleigh_tags is not None else None
        self._rayleigh_nodes = tuple(ops.getNodeTags()) if self.alpha_m or self.beta_k else ()
        nodes = (self._rayleigh_nodes or ops.getNodeTags()) if mass_nodes is None else mass_nodes
        self.mass = {}
        for n in nodes:
            ndf = len(ops.nodeDisp(n))
            m = [float(ops.nodeMass(n, d + 1)) for d in range(ndf)]
            if any(abs(x) > 0 for x in m):
                self.mass[int(n)] = m
        self._ele_nodes = {t: [int(n) for n in ops.eleNodes(t)]
                           for t in set(self.structural) | set(self.devices)}
        self._disp_nodes = sorted({node for nodes in self._ele_nodes.values() for node in nodes})
        self._mass = np.array([x for m in self.mass.values() for x in m])
        self._mass_dof = np.array([d for m in self.mass.values() for d in range(1, len(m) + 1)], dtype=int)
        self._velocity_index = None
        if self._rayleigh_nodes:
            offsets, at = {}, 0
            for n in self._rayleigh_nodes:
                size = len(ops.nodeDisp(n))
                offsets[n] = range(at, at + size)
                at += size
            self._velocity_index = np.array([i for n in self.mass for i in offsets[n]], dtype=np.intp)
            self._velocity_size = at
        self.rows = []
        self._append_only_history = append_only_history
        self._peak_input = 0.
        self.energy = dict(input=0., rayleigh=0., strain=0., device=0.)

    # -- state snapshots -------------------------------------------------
    def _rayleigh_power(self, velocities):
        if not self._rayleigh_nodes:
            return 0.
        ops = self.ops
        ops.reactions('-rayleigh')
        return float(_flat(ops, 'nodeReaction', self._rayleigh_nodes) @ velocities)

    def _snapshot(self, t):
        ops = self.ops
        # Same committed velocities for kinetic energy and damping power.
        # Keep all massless nodes in the Rayleigh sum and preserve mass order.
        velocities = _flat(ops, 'nodeVel', self._rayleigh_nodes or self.mass)
        vel = velocities
        if self._velocity_index is not None:
            if velocities.size != self._velocity_size:
                raise ValueError("Nodal velocity width changed during energy recording.")
            vel = velocities[self._velocity_index]
        momentum = self._mass * vel
        # Ground motion input power uses the relative nodal velocity.
        ground = tuple((float(acc(t)), float(momentum[self._mass_dof == dof].sum()))
                       for dof, acc in self.ground.items())
        p_in = -math.fsum(a * p for a, p in ground)
        return dict(t=float(t), p_in=p_in, ground=ground, p_d=self._rayleigh_power(velocities), kin=.5 * float(momentum @ vel),
                    u=_flat(ops, 'nodeDisp', self._disp_nodes),
                    f=_flat(ops, 'eleForce', self.structural + self.devices))

    def _connect(self):
        """Position of every element force and of the displacement it works on, for each element group."""
        ops, first, size = self.ops, {}, 0
        for n in self._disp_nodes:
            count = len(ops.nodeDisp(n))
            first[n] = range(size, size + count)
            size += count
        self._work, at = [], 0
        for tags in (self.structural, self.devices):
            force, disp = array('q'), array('q')
            for tag in tags:
                dofs = [d for n in self._ele_nodes[tag] for d in first[n]]
                count = len(ops.eleForce(tag))
                dofs = dofs[:count]
                force.extend(range(at, at + len(dofs)))
                disp.extend(dofs)
                at += count
            self._work.append((np.array(force, dtype=np.int64), np.array(disp, dtype=np.int64)))
        self._force_count = at
        if self.kinds is not None:
            from components.nonlinear_time_history.member_energy import REST

            tags = self.structural + self.devices
            place = {tag: k for k, tag in enumerate(tags)}
            owner = [np.repeat([place[t] for t in group], [min(len(ops.eleForce(t)), sum(len(first[n]) for n in self._ele_nodes[t])) for t in group])
                     for group in (self.structural, self.devices)]
            self._owner = np.concatenate(owner).astype(np.int64)
            named = [self.kinds.get(tag, REST) for tag in tags]
            self._kind_names = [*dict.fromkeys(self.kinds.values()), REST] if REST in named else list(dict.fromkeys(self.kinds.values()))
            self._kind_of = np.array([self._kind_names.index(name) for name in named], dtype=np.int64)
            self._element_energy = np.zeros(len(tags))

    def start(self, t0=0.):
        """Record the reference state (energies zero at t0).

        Must be called on a converged static (gravity) state: the nodal sum of
        element resisting forces then equals the constant gravity load P_g.
        """
        self._connect()
        self._prev = self._snapshot(t0)
        self.input_audit = [(float(t0), 0., 0., 0.)]
        self._kin0 = self._prev['kin']
        self._u0 = self._prev['u']
        self._gravity_load = np.zeros(len(self._u0))
        for force, disp in self._work:
            np.add.at(self._gravity_load, disp, self._prev['f'][force])
        self._append(t0)

    def _gravity_work(self):
        return float(self._gravity_load @ (self._prev['u'] - self._u0))

    def step(self, t):
        """Trapezoidal energy increments from the previous committed state."""
        cur = self._snapshot(t)
        prev = self._prev
        if len(cur['f']) != self._force_count:
            raise ValueError('An element returned a different number of forces than at the start.')
        dt = cur['t'] - prev['t']
        self.energy['input'] += .5 * (prev['p_in'] + cur['p_in']) * dt
        # Compare two endpoint quadratures under linear acceleration and
        # momentum interpolation. Keep the established power check unchanged.
        if self.ground:
            delta = -.25 * dt * math.fsum((a + b) * (p + q)
                        for (a, p), (b, q) in zip(prev["ground"], cur["ground"]))
            paired = self.input_audit[-1][2] + delta
            work = self.energy["input"]
            self.input_audit.append((float(t), work, paired, work - paired))
        self.energy['rayleigh'] += .5 * (prev['p_d'] + cur['p_d']) * dt
        change = cur['u'] - prev['u']
        for group, (force, disp) in zip(('strain', 'device'), self._work):
            du = change[disp]
            self.energy[group] += .5 * float(prev['f'][force] @ du + cur['f'][force] @ du)
        if self.kinds is not None:
            force, disp = (np.concatenate(v) for v in zip(*self._work))
            self._element_energy += np.bincount(self._owner, .5 * (prev['f'][force] + cur['f'][force]) * change[disp], len(self._element_energy))
        self._prev = cur
        self._append(t)

    def _append(self, t):
        e = self.energy
        kin = self._prev['kin'] - self._kin0
        wg = self._gravity_work()
        total = kin + e['rayleigh'] + e['strain'] + e['device']
        if self._append_only_history:
            current = abs(e['input'])
            # Preserve current-first max semantics, including current NaN.
            # Prior NaNs cannot replace a finite historical maximum.
            peak = max(current, self._peak_input) or 0.
            self._peak_input = max(self._peak_input, current)
        else:
            peak = max([abs(e['input'])] + [abs(r['input_kJ']) for r in self.rows]) or 0.
        err = e['input'] + wg - total
        if self.kinds is not None:
            total_of = np.bincount(self._kind_of, self._element_energy, len(self._kind_names))
            self.kind_rows.append(dict(time_s=float(t), **{f'{name}_kJ': float(v) for name, v in zip(self._kind_names, total_of)}))
        self.rows.append(dict(time_s=float(t), input_kJ=e['input'], gravity_work_kJ=wg, kinetic_kJ=kin,
                              rayleigh_kJ=e['rayleigh'], strain_hysteretic_kJ=e['strain'],
                              device_kJ=e['device'], sum_kJ=total, error_kJ=err,
                              relative_error=(abs(err) / peak) if peak > 0 else 0.))

    def member_energy(self):
        """{element tag: energy taken since the start, in kJ}. Empty without ``kinds``."""
        return {} if self.kinds is None else dict(zip(self.structural + self.devices, self._element_energy.tolist()))

    # -- outputs ---------------------------------------------------------
    def summary(self, tolerance=DEFAULT_ENERGY_TOLERANCE):
        """Return the JSON-ready summary and PASS/FAIL against ``tolerance``.

        [REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108] error normalised by peak |E_I|.
        """
        return energy_balance_check(self.rows, tolerance)

    def write(self, folder, *, tolerance=DEFAULT_ENERGY_TOLERANCE, stem='Energy_Balance'):
        """Write ``<stem>.csv`` and ``<stem>.json`` into ``folder``; return summary."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / (stem + '.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(self.rows)
        if self.ground and getattr(self, "input_audit", None):
            with (folder / (stem + "_InputAudit.csv")).open("w", newline="", encoding="utf-8") as fh:
                audit = csv.writer(fh)
                audit.writerow(("time_s", "endpoint_power_kJ", "mean_accel_momentum_kJ", "difference_kJ"))
                audit.writerows(self.input_audit)
        out = self.summary(tolerance)
        beta_key = 'betaKinit_s' if self.stiffness_basis == 'initial' else 'betaKcomm_s'
        out.update(alphaM_per_s=self.alpha_m, **{beta_key: self.beta_k},
                   rayleigh_work_source='ASSEMBLED_NODE_RAYLEIGH_REACTIONS',
                   structural_element_count=len(self.structural),
                   device_element_count=len(self.devices),
                   mass_node_count=len(self.mass))
        if self.rayleigh_tags is not None:
            out['assigned_stiffness_damping_element_count'] = len(self.rayleigh_tags)
        (folder / (stem + '.json')).write_text(json.dumps(out, indent=2, allow_nan=False),
                                               encoding='utf-8')
        return out


def energy_balance_check(rows, tolerance=DEFAULT_ENERGY_TOLERANCE):
    """PASS when max |E_I - sum| / max |E_I| <= tolerance.

    [REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108] Input: rows with COLUMNS keys. Output: dict.
    A run with no input energy (zero excitation) is NOT_EVALUATED, not PASS.
    """
    tol = float(tolerance)
    if not math.isfinite(tol) or not 0 < tol < 1:
        raise ValueError('energy tolerance must be a fraction in (0, 1)')
    if not rows:
        return dict(status='NOT_EVALUATED_NO_STEPS', tolerance=tol)
    peak = max(abs(r['input_kJ']) for r in rows)
    if not all(math.isfinite(r[k]) for r in rows for k in COLUMNS):
        return dict(status='FAIL_NONFINITE', tolerance=tol)
    if peak <= 0:
        return dict(status='NOT_EVALUATED_NO_INPUT_ENERGY', tolerance=tol)
    worst = max(rows, key=lambda r: abs(r['error_kJ']))
    rel = abs(worst['error_kJ']) / peak
    last = rows[-1]
    return dict(
        status='PASS' if rel <= tol else 'FAIL',
        tolerance=tol, max_relative_error=rel, time_of_max_error_s=worst['time_s'],
        peak_input_kJ=peak,
        final=dict((k, last[k]) for k in COLUMNS),
        reference='[REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108; L300 Christopoulos & Filiatrault 2006]',
        scope='Numerical energy-closure check; not a structural acceptance criterion',
    )
