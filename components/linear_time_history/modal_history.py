"""Exact modal time history of the elastic building for every ground-motion pair, with all component recorders.

[REF docs/source/components/linear_time_history/modal_history.py.md]
[REF NBC 105:2025 8.1 (pp. 42-43), 9.3.2.2 and 9.3.2.3 (pp. 46-47), 9.3.2.4 and 9.3.3 (p. 47)]
[REF Nigam and Jennings (1969), doi:10.1785/bssa0590020909] exact step for a piecewise-linear accelerogram
[REF Cornwell, Craig and Johnson (1983), doi:10.1002/eqe.4290110507] mode acceleration, static part of the truncated modes

An MRSM run recovers every mode of the gravity-loaded building once. ``UnitResponse`` keeps that recovery per unit modal
displacement for every channel of ``component_history.py`` (archive ``<state>_<axis>_Modal_Unit_Response.npz``), plus the
static response to the inertia load that the retained modes leave out and the gravity state. ``run_suite`` then solves
each modal oscillator exactly and superposes the modes:

    D'' + 2 z w D' + w^2 D = -a(t),      R(t) = sum_m r_m D_m(t) + r_static a(t)

so no equation of the building is solved again. All eight pairs in both orientations take minutes instead of days, and the
integration has no time-step error between the samples of the record. The result is that of a linear direct integration
with the same modal damping; it holds no yielding, no damper and no uplift. Solver output only, not code acceptance.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

from components.nbc105.clause_08_elastic_time_history import record_response_rule
from components.nbc105.constants import GRAVITY_M_S2
from components.shared import component_history as history
from components.shared import component_transfer as transfer
from components.shared.peak_tracker import PeakTracker

ROOT = Path(__file__).resolve().parents[2]
UNIT_SUFFIX = "Modal_Unit_Response.npz"
SCHEMA = "modal-unit-response-v1"
MAX_DAMPING = 0.05  # NBC 105:2025 8.1.1.5, p. 42
MAX_STEP_S = 0.01  # NBC 105:2025 9.3.2.4 b), p. 47
EVENT_FOLDERS = {
    "Gorkha": "KATNP.HNE.NQ.01_a_EW_PEER_Gorkha", "Landers": "RSN879_LANDERS_LCN260", "Northridge": "RSN1086_NORTHR_SYL090",
    "Kobe": "RSN1120_KOBE_TAK000", "Kocaeli": "RSN1165_KOCAELI_IZT090", "Chi-Chi": "RSN1505_CHICHI_TCU068-E",
    "Hector Mine": "RSN1787_HECTOR", "Loma Prieta": "RSN767_LOMAP"}


# --------------------------------------------------------------------------- unit response of the modes (MRSM run)

class UnitResponse:
    """Collect the recovery of every mode of one excitation axis and write it per unit modal displacement.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """

    def __init__(self, data, state, *, roles=None, support_tags):
        self.data, self.plan = data, transfer.build_plan(data, state, roles=roles, tables=transfer.HISTORY_TABLES)
        at = {int(n): i for i, n in enumerate(state["node_tags"])}
        self.floors = history.StoreyTable(data)
        self.floor_rows = np.array([at[m] for m in self.floors.masters])
        self.support_rows = np.array([at[int(n)] for n in support_tags])
        self.layout = history.plan_layout(self.plan)
        self.layout["member"] = history.member_table(data)
        self.layout["support"] = history.support_table(support_tags, state["node_xyz"][self.support_rows])
        self.layout["storey"] = history.table(self.floors.keys, history.STOREY_CHANNELS)
        self.modes, self.omega = [], []

    def blocks(self, element_force, displacement, applied, end_forces, reactions, *, unit):
        """{table: (rows, channels)} of one state. Rate and acceleration channels hold the displacement they derive from.

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        values = transfer.evaluate(self.plan, element_force, displacement, applied)
        out = {name: transfer.table_values(self.plan, name, values) for name in self.plan.tables}
        for name, (source, _) in history.RATES.items():
            k = self.plan.tables[name]["channels"].index(source)
            out[name] = np.column_stack([out[name], out[name][:, k] if unit else np.zeros(len(out[name]))])
        out["member"] = history.member_channels(end_forces)
        out["support"] = np.asarray(reactions, float)
        motion = np.asarray(displacement, float).reshape(-1, 6)[self.floor_rows][:, [0, 1, 5]]
        out["storey"] = self.floors.channels(motion, motion[:, :2] if unit else None)
        return out

    def add_mode(self, omega, scale, *state):
        """One recovered mode: element forces, nodal displacements, inertia, end forces and reactions, times ``scale``.

        ``scale`` turns the recovered amplitude into that of a unit oscillator displacement, participation included.

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        blocks = self.blocks(*state, unit=True)
        self.omega.append(float(omega))
        self.modes.append({name: (block * scale).astype(np.float32) for name, block in blocks.items()})

    def write(self, path, *, axis, participation, effective_mass_t, total_mass_t, static=None, gravity=None, links=None, **labels):
        """Write the archive. ``static`` is the response to the inertia of the truncated modes under 1 m/s2, ``links`` the
        arrays of a project with damper positions (``modal_damper_history.link_arrays``).

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        arrays = {f"{name}__unit": np.stack([mode[name] for mode in self.modes]) for name in self.layout}
        for label, blocks in (("static", static), ("gravity", gravity)):
            if blocks is not None:
                arrays.update({f"{name}__{label}": np.asarray(blocks[name], np.float64) for name in self.layout})
        arrays.update(links or {})
        np.savez_compressed(path, schema=SCHEMA, axis=axis, layout=json.dumps(self.layout), labels=json.dumps(labels),
                            omega_rad_s=self.omega, participation=np.asarray(participation, float),
                            effective_mass_t=np.asarray(effective_mass_t, float), total_mass_t=float(total_mass_t), **arrays)
        return Path(path)


def truncated_inertia(node_mass, eigenvectors, participation, dof):
    """Nodal load (nodes, 6) of 1 m/s2 ground acceleration that the retained modes do not carry: -M (r - sum G_m phi_m).

    [REF Cornwell, Craig and Johnson (1983), doi:10.1002/eqe.4290110507]
    """
    carried = np.tensordot(np.asarray(participation, float), np.asarray(eigenvectors, float), axes=1)
    influence = np.zeros_like(carried)
    influence[:, dof - 1] = 1.0
    return -np.asarray(node_mass, float) * (influence - carried)


def truncated_and_gravity_states(ops, unit, frame_set, support_tags, load, *, first_tag=990101):
    """Return the domain to its gravity equilibrium, then add the truncated inertia.

    Run it after the last modal recovery, which leaves modal displacements in the domain. The loads of the domain stay
    constant; the added pattern is removed. Returns ``static`` and ``gravity`` as blocks of ``unit``, the displacement of the
    first and the state, member end forces and reactions of the second.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    [REF OpenSees 'loadConst', 'system SparseGeneral -piv' and 'algorithm Newton' commands]
    """
    from components.shared import member_actions
    ops.loadConst("-time", 0.0)
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("SparseGeneral", "-piv")
    ops.test("NormDispIncr", 1.0e-8, 20, 0)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")

    def solved(what):
        if ops.analyze(1) != 0:
            raise RuntimeError(f"The {what} did not converge")
        ops.reactions()
        state = transfer.read_values(ops, reference)
        ends = member_actions.capture_local_end_forces(ops, frame_set)
        return state, ends, np.array([ops.nodeReaction(int(n)) for n in support_tags], float)
    reference = transfer.capture_state(ops)
    gravity, gravity_ends, gravity_reactions = solved("gravity state after the modal recovery")
    ops.timeSeries("Constant", first_tag)
    ops.pattern("Plain", first_tag, first_tag)
    for i in np.flatnonzero(np.abs(load).max(axis=1) > 0.0):
        ops.load(int(gravity["node_tags"][i]), *map(float, load[i]))
    try:
        state, ends, reactions = solved("static response of the truncated modes")
    finally:
        ops.remove("loadPattern", first_tag)
        ops.remove("timeSeries", first_tag)
    change = transfer.subtract_state(state, gravity)
    static = unit.blocks(change["element_force"], change["displacement"], load, ends - gravity_ends,
                         reactions - gravity_reactions, unit=False)
    total = unit.blocks(gravity["element_force"], gravity["displacement"], gravity["applied"], gravity_ends,
                        gravity_reactions, unit=False)
    return dict(static=static, gravity=total, static_displacement=change["displacement"], gravity_state=gravity,
                gravity_ends=gravity_ends, gravity_reactions=gravity_reactions)


def finish_unit_response(ops, unit, path, *, axis, modes, properties, node_mass, frame_set, support_tags, links=(), **labels):
    """Add the truncated-mode and gravity states to ``unit`` and write its archive; return the path.

    Args:
        modes: solver mode numbers in the order of ``add_mode``.
        properties: ``ops.modalProperties('-return')`` of the same eigen solution.
        node_mass: (nodes, 6) nodal mass in the node order of ``unit``.
        links: damper positions of the project (``modal_damper_history.read_links``); their unit force pairs are solved too.

    The archive is written without the two extra states when the static step fails, so that a finished response spectrum
    run is never lost; the modal history then works without the static correction and says so.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    pick = [int(m) - 1 for m in modes]
    participation = np.asarray(properties["partiFactorM" + axis], float)[pick]
    tags = sorted(int(n) for n in ops.getNodeTags())
    vectors = np.array([[transfer._six(ops.nodeEigenvector(n, int(m))) for n in tags] for m in modes])
    load = truncated_inertia(node_mass, vectors, participation, "XY".index(axis) + 1)
    extra = {}
    try:
        states = truncated_and_gravity_states(ops, unit, frame_set, support_tags, load)
        extra.update(static=states["static"], gravity=states["gravity"])
        if links:
            from components.nonlinear_time_history.modal_damper_history import link_arrays
            extra["links"] = link_arrays(ops, unit, frame_set, support_tags, links, vectors, node_mass, states)
    except RuntimeError as error:
        print("[MODAL UNIT RESPONSE] written without the static correction:", error, flush=True)
    return unit.write(path, axis=axis, participation=participation,
                      effective_mass_t=np.asarray(properties["partiMassM" + axis], float)[pick],
                      total_mass_t=float(properties["totalFreeMass"]["XYZ".index(axis)]), truncated_load_kN=float(load.sum(axis=0)["XYZ".index(axis)]),
                      **extra, **labels)


# --------------------------------------------------------------------------- oscillators

def oscillators(omega, damping, acceleration, dt):
    """Relative displacement, velocity and acceleration (steps, modes) of unit oscillators at rest, exact between samples.

    With l = -z w + i w_d the complex variable s = D' - conj(l) D obeys s' = l s - a(t), a first-order recursion whose
    coefficients are exact for an acceleration that varies linearly within the step.

    Args:
        omega: circular frequencies (rad/s). damping: one ratio or one per mode, below 1.
        acceleration: ground acceleration samples (m/s2) at the constant interval ``dt`` (s).

    [REF Nigam and Jennings (1969), doi:10.1785/bssa0590020909]
    """
    from scipy.signal import lfilter
    omega, a = np.asarray(omega, float), np.asarray(acceleration, float)
    zeta = np.broadcast_to(np.asarray(damping, float), omega.shape)
    if not ((zeta >= 0) & (zeta < 1)).all() or not (omega > 0).all() or not dt > 0:
        raise ValueError("Oscillators need positive frequencies, 0 <= damping < 1 and a positive step")
    D, V = np.empty((len(a), len(omega))), np.empty((len(a), len(omega)))
    for m, (w, z) in enumerate(zip(omega, zeta)):
        wd = w * math.sqrt(1.0 - z * z)
        pole = complex(-z * w, wd)
        growth = np.exp(pole * dt)
        whole = (growth - 1.0) / pole
        late = (growth - 1.0 - pole * dt) / (pole * pole * dt)
        now, before = -late, late - whole
        s = lfilter([now, before], [1.0, -growth], a.astype(complex), zi=np.array([-now * a[0]]))[0]
        D[:, m] = s.imag / wd
        V[:, m] = s.real - z * w * D[:, m]
    return D, V, -a[:, None] - 2.0 * zeta * omega * V - omega ** 2 * D


def refine(acceleration, dt, max_step):
    """The record at ``dt / n`` with n chosen so that the step is at most ``max_step``; straight lines between samples.

    [REF NBC 105:2025 9.3.2.4, p. 47]
    """
    n = max(1, math.ceil(dt / max_step - 1e-9))
    if n == 1:
        return np.asarray(acceleration, float), dt
    index = np.arange((len(acceleration) - 1) * n + 1) / n
    return np.interp(index, np.arange(len(acceleration)), acceleration), dt / n


def rayleigh_ratios(omega, damping, period_1, period_2):
    """Modal damping ratios of Rayleigh damping calibrated to ``damping`` at two periods, for a check against direct integration.

    [REF components/shared OpenSees_Step13_Analysis_Basis_V115 rayleigh_coefficients]
    """
    w1, w2 = 2.0 * math.pi / period_1, 2.0 * math.pi / period_2
    omega = np.asarray(omega, float)
    return damping / (w1 + w2) * (w1 * w2 / omega + omega)


# --------------------------------------------------------------------------- superposition

class ModalModel:
    """The two unit-response archives of one MRSM run (X and Y excitation of the same building state).

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """

    method = "LTHA_MODAL"
    scope = "Linear elastic: no yielding, damper, uplift or strength loss. Not code acceptance."

    def __init__(self, folder, state="ULS", *, modes=None, static_correction=True):
        self.folder, self.state = Path(folder), state
        axes = []
        for axis in "XY":
            path = self.folder / f"{state}_{axis}_{UNIT_SUFFIX}"
            if not path.is_file():
                raise FileNotFoundError(f"{path.name} is missing: run the modal response spectrum analysis of this state first")
            with np.load(path, allow_pickle=False) as archive:
                axes.append({key: archive[key] for key in archive.files})
        x, y = axes
        self.layout = json.loads(str(x["layout"]))
        self.labels = json.loads(str(x["labels"]))
        if self.layout != json.loads(str(y["layout"])) or not np.allclose(x["omega_rad_s"], y["omega_rad_s"], rtol=1e-9):
            raise ValueError("The X and Y archives do not describe the same building state")
        count = len(x["omega_rad_s"]) if modes is None else min(int(modes), len(x["omega_rad_s"]))
        self.omega = x["omega_rad_s"][:count]
        self.participation = [a["participation"][:count] for a in axes]
        self.mass_ratio = [float(a["effective_mass_t"][:count].sum() / a["total_mass_t"]) for a in axes]
        self.static_correction = static_correction and all(f"{n}__static" in a for a in axes for n in self.layout)
        self.gravity = {n: x[f"{n}__gravity"] for n in self.layout if f"{n}__gravity" in x} or None
        self.slices, self.kind, unit, static = {}, [], [], []
        first = 0
        for name, t in self.layout.items():
            size = len(t["keys"]) * len(t["channels"])
            self.slices[name] = slice(first, first + size)
            first += size
            kinds = [self._kind(name, c) for c in t["channels"]]
            self.kind.append(np.tile(np.array(kinds, dtype=np.int8), len(t["keys"])))
            unit.append(np.concatenate([a[f"{name}__unit"][:count].reshape(count, size) for a in axes]))
            static.append(np.stack([np.where(self.kind[-1] == 0, a[f"{name}__static"].ravel(), 0.0) if self.static_correction
                                    else np.zeros(size) for a in axes]))
        self.kind = np.concatenate(self.kind)
        self.unit, self.static = np.concatenate(unit, axis=1), np.concatenate(static, axis=1).astype(np.float32)
        self.columns = [np.flatnonzero(self.kind == k) for k in range(3)]
        accel = self.columns[2]
        channel = np.concatenate([np.tile(np.arange(len(t["channels"])), len(t["keys"])) for t in self.layout.values()])[accel]
        self.accel_axis = channel - history.STOREY_CHANNELS.index("total_accel_X_m_s2")

    @staticmethod
    def _kind(table, channel):
        if table in history.RATES and channel == history.RATES[table][1]:
            return 1
        return 2 if table == "storey" and channel.startswith("total_accel") else 0

    def motions(self, solved, ground, dt, zeta, *, label=()):
        """What ``response`` needs for one case: here the oscillators alone. ``modal_damper_history`` adds the dampers.

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        return solved

    def response(self, motions, ground):
        """(steps, channels) change from the gravity state.

        ``motions`` is, for X and Y, the (displacement, velocity, acceleration) of the oscillators under the component that
        acts in that direction; ``ground`` the (steps, 2) ground acceleration.

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        ground = np.asarray(ground, np.float32)
        out = np.concatenate([motion[0] for motion in motions], axis=1).astype(np.float32) @ self.unit
        for k in (1, 2):
            columns = self.columns[k]
            out[:, columns] = np.concatenate([motion[k] for motion in motions], axis=1).astype(np.float32) @ self.unit[:, columns]
        if self.static_correction:
            out += ground @ self.static
        out[:, self.columns[2]] += ground[:, self.accel_axis]
        return out

    def blocks(self, values):
        """{table: (steps, rows, channels)} views of a response.

        [REF docs/source/components/linear_time_history/modal_history.py.md]
        """
        return {name: values[:, s].reshape(len(values), len(self.layout[name]["keys"]), -1) for name, s in self.slices.items()}


# --------------------------------------------------------------------------- records and suite

def registered_records(root=ROOT, folder="Input_Records_V141", events=None):
    """The matched pairs of the register, SHA-256 checked: name, X and Y in m/s2, step (s).

    [REF docs/ground_motions/seismomatch_20261104/matched_component_register.csv]
    """
    from components.inputs.records import _read_peer_text_record
    root = Path(root)
    register = root / "docs" / "ground_motions" / "seismomatch_20261104" / "matched_component_register.csv"
    digest = {}
    with register.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            digest[row["event"], row["component"]] = row["matched_sha256"]
    records = []
    for event, name in EVENT_FOLDERS.items():
        if events and event not in events and name not in events:
            continue
        parts = []
        for component, file in (("A", "X.txt"), ("B", "Y.txt")):
            path = root / folder / name / file
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest[event, component]:
                raise ValueError(f"{event} component {component} is not the registered matched record")
            values, dt, _ = _read_peer_text_record(str(path))
            parts.append((np.asarray(values, float) * GRAVITY_M_S2, float(dt)))
        if parts[0][1] != parts[1][1]:
            raise ValueError(f"The components of {event} have different sampling intervals")
        n = max(len(p[0]) for p in parts)
        records.append(dict(event=event, folder=name, dt=parts[0][1], a=[np.pad(p[0], (0, n - len(p[0]))) for p in parts]))
    return records


def run_case(model, motions, ground, dt, *, block=256, history_tables=("base", "roof")):
    """Superpose one orientation in blocks of steps; return the tracker and the compact history array.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    tracker = PeakTracker({name: (len(t["keys"]), len(t["channels"])) for name, t in model.layout.items()})
    lines = []
    for first in range(0, len(ground), block):
        part = slice(first, first + block)
        blocks = model.blocks(model.response([[m[part] for m in motion] for motion in motions], ground[part]))
        times = np.arange(first, first + len(ground[part])) * dt
        tracker.update(times, blocks)
        lines.append(np.column_stack([times, blocks["support"].sum(axis=1), blocks["storey"][:, -1, :3]]))
    return tracker, np.concatenate(lines)


HISTORY_COLUMNS = ("time_s", *(f"base_{c}" for c in history.SUPPORT_CHANNELS), "roof_ux_m", "roof_uy_m", "roof_rz_rad")


def run_suite(mrsm_dir, output_dir, *, state="ULS", damping=MAX_DAMPING, r_mu=1.0, events=None, max_step_s=MAX_STEP_S, modes=None,
              static_correction=True, rayleigh_periods=None, records=None, case_tables=True, progress=print, dampers=None, cd_factor=1.0,
              amplitude=1.0):
    """Solve every registered pair in both orientations and write case and suite tables.

    Args:
        mrsm_dir: output folder of the modal response spectrum run of the same state (both axes).
        damping: ratio of every mode (at most 5 %, NBC 105:2025 8.1.1.5); with ``rayleigh_periods`` the ratio at these two
            periods and Rayleigh values elsewhere.
        r_mu: ductility factor that divides the member actions of the tables (8.1.3.2, p. 43); displacements are not divided.
        max_step_s: largest output step (9.3.2.4, p. 47); a coarser record is interpolated linearly.
        dampers: damper table (``modal_damper_history.read_links``) for a run whose archives hold the damper positions;
            ``cd_factor`` multiplies their coefficients. amplitude: factor on every record.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    if not 0 < damping <= MAX_DAMPING:
        raise ValueError("NBC 105:2025 8.1.1.5 limits linear viscous damping to 5 %")
    started = time.perf_counter()
    if dampers:
        from components.nonlinear_time_history.modal_damper_history import DampedModel
        model = DampedModel(mrsm_dir, dampers, state, cd_factor=cd_factor, modes=modes, static_correction=static_correction)
    else:
        model = ModalModel(mrsm_dir, state, modes=modes, static_correction=static_correction)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    zeta = damping if rayleigh_periods is None else rayleigh_ratios(model.omega, damping, *rayleigh_periods)
    records = registered_records(events=events) if records is None else records
    sha, method = model.labels.get("model_sha256"), model.method
    basis = "ELASTIC_CHANGE_FROM_GRAVITY" + ("" if r_mu == 1.0 else f"_FORCES_DIVIDED_BY_R_MU_{r_mu:g}")
    peaks, rows, paths = {}, [], []
    for record in records:
        fine = [refine(amplitude * a, record["dt"], max_step_s) for a in record["a"]]
        dt = fine[0][1]
        solved = [oscillators(model.omega, zeta, a, dt) for a, _ in fine]
        for orientation, order in (("XY", (0, 1)), ("YX", (1, 0))):
            tick = time.perf_counter()
            ground = np.column_stack([fine[order[0]][0], fine[order[1]][0]])
            motions = model.motions([solved[order[0]], solved[order[1]]], ground, dt, zeta, label=(record["event"], orientation))
            tracker, line = run_case(model, motions, ground, dt)
            case = f"{record['event'].replace(' ', '_').replace('-', '_')}_{orientation}"
            peaks.setdefault(record["event"], []).append({n: t["value"].copy() for n, t in tracker.tables.items()})
            np.savez_compressed(out / f"{state}_{case}_Base_Roof_History.npz", columns=np.array(HISTORY_COLUMNS), history=line.astype(np.float32))
            if case_tables:
                paths += history.write_case(
                    out, f"{state}_{case}", model.layout, tracker, case=case, state=state, method=method, basis=basis,
                    baselines=model.gravity, model_sha256=sha, force_divisor=r_mu,
                    notes=["Elastic modal superposition; all steps of the record at the exact oscillator solution."])
            base, storey = tracker.tables["support"], tracker.tables["storey"]
            rows.append(dict(
                event=record["event"], orientation=orientation, steps=len(ground), step_s=dt,
                base_shear_X_kN=float(np.abs(line[:, 1]).max()), base_shear_Y_kN=float(np.abs(line[:, 2]).max()),
                roof_ux_m=float(np.abs(line[:, 7]).max()), roof_uy_m=float(np.abs(line[:, 8]).max()),
                drift_X=float(np.abs(storey["value"][:, :, [3, 5, 6]]).max()), drift_Y=float(np.abs(storey["value"][:, :, [4, 7, 8]]).max()),
                floor_acceleration_X_g=float(np.abs(storey["value"][:, :, 9]).max() / GRAVITY_M_S2),
                floor_acceleration_Y_g=float(np.abs(storey["value"][:, :, 10]).max() / GRAVITY_M_S2),
                support_uplift_kN=_uplift(model, base, r_mu), wall_time_s=time.perf_counter() - tick))
            progress(f"[MODAL LTHA] {case}: {len(ground)} steps of {dt:g} s, base shear {rows[-1]['base_shear_X_kN']:.0f} / "
                     f"{rows[-1]['base_shear_Y_kN']:.0f} kN, roof {rows[-1]['roof_ux_m']:.4f} / {rows[-1]['roof_uy_m']:.4f} m "
                     f"({rows[-1]['wall_time_s']:.1f} s)")
    summary = out / f"{state}_Modal_LTHA_Case_Summary.csv"
    with summary.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    statistics = history.suite_statistics(peaks)
    info = dict(
        schema="modal-ltha-suite-v1", method=method, limit_state=state, model_sha256=sha, modes=len(model.omega),
        shortest_period_s=float(2 * math.pi / model.omega[-1]), effective_mass_ratio=dict(zip("XY", model.mass_ratio)),
        damping_ratio=damping, rayleigh_periods_s=rayleigh_periods, static_correction_of_truncated_modes=model.static_correction,
        max_step_s=max_step_s, r_mu=r_mu, pairs=list(peaks), response_rule=record_response_rule(len(peaks)),
        clauses="NBC 105:2025 8.1.1.5, 8.1.3, 8.1.3.2 (pp. 42-43), 9.3.2.3, 9.3.2.4, 9.3.3 (p. 47)",
        orientation_rule="both orientations of a pair are solved and enveloped before the suite statistic",
        elapsed_s=time.perf_counter() - started,
        record_amplitude=amplitude, scope=model.scope)
    if dampers:
        info.update(dampers=len(dampers), cd_factor=cd_factor)
    index = out / f"{state}_Modal_LTHA_Suite.json"
    index.write_text(json.dumps(info, indent=2, allow_nan=False), encoding="utf-8")
    demands = model.write_demands(out, state) if dampers else []
    suite_paths, chosen = history.write_suite(
        out, f"{state}_SUITE", model.layout, statistics, state=state, method=method, pairs=list(peaks), force_divisor=r_mu,
        model_sha256=sha, extra_files=[summary, index, *demands])
    return dict(rows=rows, statistics=statistics, chosen=chosen, layout=model.layout, info=info, paths=paths, suite_paths=suite_paths,
                pairs={event: {name: np.maximum(np.abs(runs[0][name]).max(axis=0), np.abs(runs[1][name]).max(axis=0))
                               for name in ("storey_family", "storey")} for event, runs in peaks.items()})


def _uplift(model, base, divisor):
    """Largest net tension of a support in kN (gravity plus the smallest vertical reaction); 0 when all stay compressed."""
    if model.gravity is None:
        return 0.0
    lowest = model.gravity["support"][:, 2] + base["value"][1, :, 2] / divisor
    return float(max(0.0, -lowest.min()))


# --------------------------------------------------------------------------- comparison with the response spectrum

COMPARED = (  # table, key that groups its rows, force channel, response channel of LTHA and its design channel in the MRSM table
    ("coupling_beam", "spandrel", ("V_mid_kN", "M_left_kNm"), ("rotation_rad", "design_rotation_rad")),
    ("brace", "family", ("N_kN",), ("elongation_m", "design_elongation_m")),
    ("brace", "family", (), ("axial_velocity_m_per_s", "design_pseudo_velocity_m_per_s")),
    ("pier", "set", ("N_kN", "V_X_kN", "V_Y_kN", "M_X_kNm", "M_Y_kNm"), None))


def mrsm_reference(mrsm_dir, layout, state="ULS"):
    """Response spectrum results of the X and Y case without accidental torsion, in the row order of ``layout``.

    Returns the ``MRSM_Results_V132.json`` cases with their component tables: ``{axis: dict(scale=, stories=, tables=)}``.
    Tables hold the values scaled to the base shear of the equivalent static method (NBC 105:2025 7.5, p. 41).

    [REF docs/source/components/response_spectrum/model_analysis.py.md]
    """
    folder = Path(mrsm_dir)
    cases = json.loads((folder / "MRSM_Results_V132.json").read_text(encoding="utf-8-sig"))
    out = {}
    for axis in "XY":
        tables = {}
        for name in ("storey_family", "coupling_beam", "brace", "pier"):
            with (folder / f"{state}_{axis}_E0_{transfer.FILES[name]}.csv").open(encoding="utf-8-sig", newline="") as stream:
                tables[name] = list(csv.DictReader(stream))
            if len(tables[name]) != len(layout[name]["keys"]):
                raise ValueError(f"The {name} table of the response spectrum run does not match the modal archive")
        case = cases[f"{axis}_E0"]
        out[axis] = dict(scale=float(case["force_scale"]), stories=case["stories"], tables=tables)
    return out


def _storey_values(result, mrsm, r_mu):
    """Storey shear and drift over the height: every pair, the suite value and the response spectrum."""
    family, floors = result["layout"]["storey_family"], result["layout"]["storey"]
    rows = [i for i, k in enumerate(family["keys"]) if k["family"] == "TOTAL" and k["cut"] == "BOTTOM"]
    values = {}
    for axis, drift in (("X", (3, 5, 6)), ("Y", (4, 7, 8))):
        k = "XY".index(axis)
        reference = mrsm[axis]
        shear = np.array([float(reference["tables"]["storey_family"][i][f"F{axis.lower()}_kN"]) for i in rows])
        values[axis] = dict(
            storey=[family["keys"][i]["storey"] for i in rows], z=[floors["keys"][j]["z_m"] for j in range(len(rows))],
            shear_pairs=np.stack([p["storey_family"][rows, k] / r_mu for p in result["pairs"].values()]),
            shear_suite=result["chosen"]["storey_family"][rows, k], shear_mrsm=shear / reference["scale"], shear_mrsm_scaled=shear,
            drift_pairs=np.stack([p["storey"][:, list(drift)].max(axis=1) for p in result["pairs"].values()]),
            drift_mrsm=np.array([s["design_drift_ratio"] for s in reference["stories"]]))
        values[axis]["drift_suite"] = getattr(values[axis]["drift_pairs"], "mean" if len(result["pairs"]) > 7 else "max")(axis=0)
    return values


def compare_with_mrsm(result, mrsm_dir, output_dir, *, r_mu, state="ULS"):
    """Write the suite against the response spectrum: storey table, component table and figure; return the paths.

    Forces are the elastic forces divided by ``r_mu`` against the response spectrum forces before the base shear scaling
    of 7.5 (both follow C(T)/(R_mu Omega_u)) and after it. Drifts, elongations and rotations are not divided; the response
    spectrum gives them multiplied by R_mu (5.5.1.1). The response spectrum value of a component is the larger of its X and Y case.

    [REF NBC 105:2025 7.5 (p. 41), 8.1.3.2 (p. 43) and 5.5.1.1 (p. 36)]
    """
    if not math.isclose(r_mu, result["info"]["r_mu"]):
        raise ValueError("The suite tables were divided by another ductility factor")
    out, mrsm = Path(output_dir), mrsm_reference(mrsm_dir, result["layout"], state)
    storey, paths = _storey_values(result, mrsm, r_mu), []
    path = out / f"{state}_Modal_LTHA_vs_MRSM_Storeys.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["axis", "storey", "z_m", "ltha_shear_kN", "mrsm_shear_kN", "mrsm_shear_scaled_kN", "shear_ratio",
                         "ltha_drift", "mrsm_design_drift", "drift_ratio", *(f"{e}_shear_kN" for e in result["pairs"]),
                         *(f"{e}_drift" for e in result["pairs"])])
        for axis, v in storey.items():
            for i, number in enumerate(v["storey"]):
                line = [v["shear_suite"][i], v["shear_mrsm"][i], v["shear_mrsm_scaled"][i], v["shear_suite"][i] / v["shear_mrsm"][i],
                        v["drift_suite"][i], v["drift_mrsm"][i], v["drift_suite"][i] / v["drift_mrsm"][i],
                        *v["shear_pairs"][:, i], *v["drift_pairs"][:, i]]
                writer.writerow([axis, number, v["z"][i], *(f"{x:.7g}" for x in line)])
    paths.append(path)
    path = out / f"{state}_Modal_LTHA_vs_MRSM_Components.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["table", "group", "channel", "ltha", "mrsm", "mrsm_scaled", "ltha_over_mrsm", "ltha_over_mrsm_scaled"])
        for name, group, forces, response in COMPARED:
            t = result["layout"][name]
            members = {}
            for i, key in enumerate(t["keys"]):
                if name != "pier" or key["kind"] == "PIER":
                    members.setdefault(key[group], []).append(i)
            pairs = [(c, c) for c in forces] + ([response] if response else [])
            size = {c: max(abs(float(row[reference])) for a in "XY" for row in mrsm[a]["tables"][name]) for c, reference in pairs}
            for label, rows in members.items():
                for channel, reference in pairs:
                    ltha = float(result["chosen"][name][rows, t["channels"].index(channel)].max())
                    scaled = max(abs(float(mrsm[a]["tables"][name][i][reference])) for a in "XY" for i in rows)
                    plain = max(abs(float(mrsm[a]["tables"][name][i][reference])) / (mrsm[a]["scale"] if channel in forces else 1.0)
                                for a in "XY" for i in rows)
                    if plain < 1e-6 * size[channel]:  # round-off, such as the axial force of the middle pier
                        continue
                    writer.writerow([name, label, channel, *(f"{x:.6g}" for x in (ltha, plain, scaled, ltha / plain, ltha / scaled))])
    paths.append(path)
    path = out / f"{state}_Modal_LTHA_vs_MRSM.png"
    comparison_figure(storey, r_mu).savefig(path, dpi=200)
    return [*paths, path]


def comparison_figure(storey, r_mu):
    """Storey shear and drift over the height: the pairs, the suite value and the response spectrum.

    [REF docs/source/components/linear_time_history/modal_history.py.md]
    """
    from matplotlib.figure import Figure
    figure = Figure(figsize=(11.2, 5.6), layout="constrained")
    axes = figure.subplots(1, 4, sharey=True)
    handles = {}
    for place, (axis, quantity) in enumerate((("X", "shear"), ("Y", "shear"), ("X", "drift"), ("Y", "drift"))):
        plot, v = axes[place], storey[axis]
        factor = 1e-3 if quantity == "shear" else 100.0
        z = np.array(v["z"])
        for line in v[f"{quantity}_pairs"]:
            handles["Each pair"], = plot.plot(line * factor, z, color="#B9B9B9", linewidth=1.0)
        handles["Modal time history, suite value"], = plot.plot(v[f"{quantity}_suite"] * factor, z, color="#257DE0", linewidth=2.4)
        handles["Response spectrum (MRSM)"], = plot.plot(v[f"{quantity}_mrsm"] * factor, z, color="#F47230", linewidth=2.4)
        if quantity == "shear":
            handles["MRSM scaled to the static base shear (7.5)"], = plot.plot(v["shear_mrsm_scaled"] * factor, z, color="#F47230",
                                                                                linewidth=1.4, linestyle=(0, (4, 3)))
        plot.set_xlabel(f"Storey shear {axis} / R\u03bc = {r_mu:g} (MN)" if quantity == "shear" else f"Storey drift {axis} (%)")
        plot.set_xlim(left=0.0)
        plot.grid(True, color="#E3E3E3", linewidth=0.6)
        plot.set_axisbelow(True)
        plot.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Height above base (m)")
    figure.legend(list(handles.values()), list(handles), loc="outside lower center", ncols=4, frameon=False)
    return figure


def main(argv=None):
    """Command line of launcher 45. [REF docs/programs/MODAL_TIME_HISTORY.md]"""
    import argparse
    parser = argparse.ArgumentParser(description="Modal time history of every registered ground-motion pair, from a finished MRSM run.")
    parser.add_argument("--mrsm-dir", required=True, help="Output folder of the response spectrum run (both axes, same limit state)")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--state", choices=("ULS", "SLS"), default="ULS")
    parser.add_argument("--r-mu", type=float, required=True, help="Ductility factor that divides the member actions (8.1.3.2)")
    parser.add_argument("--damping-percent", type=float, default=100 * MAX_DAMPING)
    parser.add_argument("--rayleigh-periods", type=float, nargs=2, metavar=("T1", "T2"),
                        help="Rayleigh damping with the ratio at these periods; default: the same ratio in every mode")
    parser.add_argument("--events", nargs="+", choices=list(EVENT_FOLDERS), help="Default: all eight pairs")
    parser.add_argument("--max-step-s", type=float, default=MAX_STEP_S)
    parser.add_argument("--modes", type=int, help="Use only the first N modes of the archive")
    parser.add_argument("--no-static-correction", action="store_true", help="Leave out the static response of the truncated modes")
    parser.add_argument("--suite-tables-only", action="store_true", help="Do not write the tables of every single case")
    parser.add_argument("--model-folder", help="Assembled project of the response spectrum run; lists the suite results in OpenSees Studio")
    parser.add_argument("--check-only", action="store_true", help="Check the archives and the records, solve nothing")
    options = parser.parse_args(argv)
    if options.model_folder:
        with np.load(Path(options.mrsm_dir) / f"{options.state}_X_{UNIT_SUFFIX}", allow_pickle=False) as archive:
            expected = json.loads(str(archive["labels"]))["model_sha256"]
        data = Path(options.model_folder) / "OpenSees_Complete_Model_Data_V118.json"
        if hashlib.sha256(data.read_bytes()).hexdigest() != expected:
            parser.error("--model-folder is not the project of this response spectrum run")
    if options.check_only:
        model, records = ModalModel(options.mrsm_dir, options.state), registered_records(events=options.events)
        print(f"[MODAL LTHA CHECK] {len(model.omega)} modes, mass X/Y {model.mass_ratio[0]:.4f} / {model.mass_ratio[1]:.4f}, "
              f"{model.unit.shape[1]} channels, {len(records)} pairs with the registered SHA-256")
        return 0
    result = run_suite(options.mrsm_dir, options.output_dir, state=options.state, damping=options.damping_percent / 100.0,
                       r_mu=options.r_mu, events=options.events, max_step_s=options.max_step_s, modes=options.modes,
                       static_correction=not options.no_static_correction, rayleigh_periods=options.rayleigh_periods,
                       case_tables=not options.suite_tables_only)
    compared = compare_with_mrsm(result, options.mrsm_dir, options.output_dir, r_mu=options.r_mu, state=options.state)
    for path in compared:
        print("[MODAL LTHA]", path)
    if options.model_folder:
        from components.inputs.output_contract import record_gui_analysis_outputs
        run = record_gui_analysis_outputs(
            options.model_folder, "LTHA", f"MODAL_LTHA_{len(result['pairs'])}_PAIRS", options.state, model_sha256=expected,
            status="COMPLETED_SOLVER_ONLY", files=[*compared, *result["suite_paths"]], snapshot=True)
        print("[MODAL LTHA] listed in OpenSees Studio:", run)
    print(f"[MODAL LTHA] {result['info']['response_rule']} over {len(result['pairs'])} pairs; {result['info']['elapsed_s']:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
