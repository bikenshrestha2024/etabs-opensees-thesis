"""Component, member, support and storey demands of a time history.

[REF docs/source/components/shared/component_history.py.md]
[REF OpenSees 'eleForce', 'eleResponse', 'nodeDisp', 'nodeVel', 'nodeAccel', 'nodeUnbalance' and 'nodeReaction' commands]

The tables are those of gravity, ESM and MRSM (``component_transfer.py``) plus

``wall_strain``  vertical strain at the ends of every planar wall line and its storey shear strain;
``member``       N, Vy, Vz, T and the moments at both ends of every beam, column and brace (signs of ``member_actions.py``);
``support``      reactions of the supported nodes;
``storey``       floor displacement, storey drift at the master and at the floor edges, total floor acceleration;
``section``      curvature and extreme cover, core and bar strain at both ends of fibre-section members (nonlinear frames).

For every channel the signed maximum and minimum of all accepted steps are kept with their times and with the other
channels of the same row at that time (``peak_tracker.py``), so that a check can use the N, V and M that act together.
``StepRecorder`` serves a running OpenSees analysis; ``components/linear_time_history/modal_history.py`` fills the same
tables by modal superposition. Both write the same files. Solver output only: not design or code acceptance.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from components.shared import component_transfer as transfer
from components.shared import member_actions
from components.shared.peak_tracker import PeakTracker, write_signed_peaks, write_simultaneous_actions

SCHEMA = "component-history-v1"
MODES = ("off", "every_step")  # option ``component_transfer`` of the direct linear and nonlinear runs
MEMBER_CHANNELS = ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_i_kNm", "Mz_i_kNm", "My_j_kNm", "Mz_j_kNm")
SUPPORT_CHANNELS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
STOREY_CHANNELS = ("ux_m", "uy_m", "rz_rad", "drift_X", "drift_Y", "drift_X_at_y_min", "drift_X_at_y_max",
                   "drift_Y_at_x_min", "drift_Y_at_x_max", "total_accel_X_m_s2", "total_accel_Y_m_s2")
SECTION_CHANNELS = ("axial_strain", "curvature_z_1_per_m", "curvature_y_1_per_m", "cover_min_strain", "core_min_strain",
                    "bar_max_strain", "bar_min_strain")
RATES = dict(brace=("elongation_m", "axial_velocity_m_per_s"), coupling_beam=("rotation_rad", "rotation_rate_rad_per_s"))
FILES = dict(transfer.FILES, member="Member_End_Actions", support="Support_Reactions", storey="Storey_Response",
             section="Member_Section_Strains")
GOVERNING = dict(member=MEMBER_CHANNELS, support=SUPPORT_CHANNELS, pier=("N_kN", "V_inplane_kN", "M_inplane_kNm", "M_X_kNm", "M_Y_kNm"),
                 coupling_beam=("V_mid_kN", "M_left_kNm", "M_right_kNm", "N_mid_kN", "rotation_rad"),
                 brace=("N_kN", "elongation_m", "axial_velocity_m_per_s"), section=("core_min_strain", "bar_max_strain"))
COVERAGE = (
    ("Fluid viscous damper sizing", ("brace",), "axial force, elongation (stroke) and true relative axial velocity of every diagonal"),
    ("Braces: outrigger, belt and cap truss", ("brace", "member"), "signed axial force and elongation"),
    ("Confined beam", ("member", "section"), "end moments, shear, torsion, axial force; end curvature and fibre strain"),
    ("Confined column", ("member", "section"), "N with the moments that act at the same time; core and bar strain"),
    ("Confined shear wall", ("pier", "wall_strain"), "simultaneous N, V, M; vertical strain at the wall ends"),
    ("Shear wall with openings, pier and spandrel", ("pier", "coupling_beam"), "wall lines beside each opening and the lintel above it"),
    ("Coupling beam in the wall lintel", ("coupling_beam",), "V, M, N, chord rotation and rotation rate"),
    ("Node-to-node and element-to-element transfer", ("joint",), "joint equilibrium at the stored peak states"),
    ("Rigid diaphragm action", ("diaphragm", "storey_family"), "floor force passed to columns, walls and braces"),
    ("Slab, beam, column, wall and brace load path", ("floor_path",), "force each family passes to the joints of a floor"),
    ("Storey response", ("storey",), "displacement, drift at the master and floor edges, total acceleration"),
    ("Foundation", ("support",), "simultaneous reactions of every support"),
)


# --------------------------------------------------------------------------- tables

def table(keys, channels):
    """One table of a layout: row identities and channel names.

    [REF docs/source/components/shared/component_history.py.md]
    """
    return dict(keys=list(keys), channels=tuple(channels))


class StoreyTable:
    """Floor geometry of the ``storey`` table and the linear map from floor motion to its channels.

    [REF docs/source/components/shared/component_history.py.md]
    """

    def __init__(self, data):
        groups = sorted(data["diaphragms"], key=lambda g: float(g["master_xyz"][2]))
        self.masters = [int(g["master_tag"]) for g in groups]
        centre = np.array([[float(v) for v in g["master_xyz"]] for g in groups])
        box = []
        for g in groups:
            points = np.array([data["nodes"][str(n)][:2] for n in g["slave_node_tags"] if str(n) in data["nodes"]], float)
            box.append(np.r_[points.min(axis=0), points.max(axis=0)])
        self.box, self.centre = np.array(box), centre[:, :2]
        base = float(data.get("base_z_m", 0.0))
        self.height = np.diff(np.r_[base, centre[:, 2]])
        self.keys = [dict(storey=int(g["storey_number"]), z_m=float(z), height_m=float(h), master_node=m)
                     for g, z, h, m in zip(groups, centre[:, 2], self.height, self.masters)]

    def channels(self, motion, acceleration=None):
        """(..., storeys, 11) channels from (..., storeys, 3) floor ux, uy, rz and (..., storeys, 2) total acceleration.

        [REF docs/source/components/shared/component_history.py.md]
        """
        u = np.asarray(motion, float)

        def edge(axis, corner):
            offset = self.box[:, corner] - self.centre[:, 1 - axis]
            below = np.r_[0.0, self.box[1:, corner] - self.centre[:-1, 1 - axis]]
            sign = -1.0 if axis == 0 else 1.0
            low = np.zeros_like(u)
            low[..., 1:, :] = u[..., :-1, :]
            return (u[..., axis] + sign * u[..., 2] * offset - low[..., axis] - sign * low[..., 2] * below) / self.height
        drift = np.diff(np.concatenate([np.zeros_like(u[..., :1, :2]), u[..., :2]], axis=-2), axis=-2) / self.height[:, None]
        accel = np.zeros((*u.shape[:-1], 2)) if acceleration is None else np.asarray(acceleration, float)
        return np.concatenate([u, drift, np.stack([edge(0, 1), edge(0, 3), edge(1, 0), edge(1, 2)], axis=-1), accel], axis=-1)


def member_table(data):
    """``member`` table of all frame elements with the storey of their mid-height.

    [REF docs/source/components/shared/component_history.py.md]
    """
    levels = sorted((float(g["master_xyz"][2]), int(g["storey_number"])) for g in data["diaphragms"])
    keys = []
    for m in member_actions.frame_members(data):
        storey = next((number for z, number in levels if m["z_mid_m"] <= z + 1e-6), "")
        keys.append(dict(solver_tag=m["solver_tag"], object=m["source_object"], category=m["category"], section=m["section"],
                         storey=storey, node_i=m["node_i"], node_j=m["node_j"], length_m=m["length_m"], z_mid_m=m["z_mid_m"]))
    return table(keys, MEMBER_CHANNELS)


def member_channels(end_forces):
    """(..., 8) internal actions of ``MEMBER_CHANNELS`` from (..., 12) local end forces; N tension positive.

    [REF docs/source/components/shared/member_actions.py.md]
    """
    f = np.asarray(end_forces, float)
    return np.concatenate([-f[..., :6], f[..., 10:12]], axis=-1)


def support_table(tags, xyz):
    """``support`` table of the supported nodes.

    [REF docs/source/components/shared/component_history.py.md]
    """
    return table([dict(node=int(n), x_m=float(p[0]), y_m=float(p[1]), z_m=float(p[2])) for n, p in zip(tags, xyz)], SUPPORT_CHANNELS)


def rc_section_points(configuration):
    """Distances (m) of the cover edge, confined-core edge and outer bars from the axes of an RC fibre section.

    [REF components/sections/definitions.py _define_rc]
    """
    q = configuration
    inset = q["cover_mm"] + (0.5 * q["tie_diameter_mm"] if q.get("core_patch_boundary") == "HOOP_CENTRELINE" else 0.0)
    bar = q["cover_mm"] + q["tie_diameter_mm"] + 0.5 * q["bar_diameter_mm"]
    half = 0.5 * np.array([q["width_mm"], q["depth_mm"]])
    return np.array([half, half - inset, half - bar]) * 1e-3


def section_channels(deformation, points):
    """Curvatures and extreme fibre strains from (n, 3+) section deformations (axial, kappa_z, kappa_y).

    [REF OpenSees fibre section: strain = axial - y kappa_z + z kappa_y]
    """
    d = np.asarray(deformation, float)
    reach = np.abs(d[:, 1])[:, None] * points[:, :, 0] + np.abs(d[:, 2])[:, None] * points[:, :, 1]
    return np.column_stack([d[:, :3], d[:, 0] - reach[:, 0], d[:, 0] - reach[:, 1], d[:, 0] + reach[:, 2], d[:, 0] - reach[:, 2]])


def plan_layout(plan):
    """Layout of the plan's tables, with the rate channel of braces and coupling beams added.

    [REF docs/source/components/shared/component_history.py.md]
    """
    return {name: table(t["keys"], (*t["channels"], *([RATES[name][1]] if name in RATES else ())))
            for name, t in plan.tables.items() if name != "joint"}


def layout_plan(layout):
    """A plan without a linear map that carries the component tables of a layout, for ``component_transfer.write_tables``.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    plan = transfer.Plan(0, 0)
    for name in transfer.HISTORY_TABLES:
        if name in layout:
            channels = [c for c in layout[name]["channels"] if name not in RATES or c != RATES[name][1]]
            plan.table(name, channels)
            for key in layout[name]["keys"]:
                plan.row(name, **key)
    return plan


# --------------------------------------------------------------------------- results

def save_peaks(path, layout, tracker, labels):
    """Signed peak values and times of every channel with the layout, for suite statistics (``load_peaks``).

    [REF docs/source/components/shared/component_history.py.md]
    """
    arrays = {f"{name}__{key}": tracker.tables[name][key] for name in layout for key in ("value", "time")}
    np.savez_compressed(path, layout=json.dumps(layout), labels=json.dumps(labels), **arrays)
    return Path(path)


def load_peaks(path):
    """(layout, {table: (2, rows, channels) maxima and minima}, labels) of ``save_peaks``.

    [REF docs/source/components/shared/component_history.py.md]
    """
    with np.load(path, allow_pickle=False) as archive:
        layout = json.loads(str(archive["layout"]))
        return layout, {name: archive[f"{name}__value"] for name in layout}, json.loads(str(archive["labels"]))


def standard_tables(output_dir, prefix, layout, absolute, *, extra_files=(), **labels):
    """Absolute peaks in the files of ``component_transfer.write_tables``, so the same viewers draw them.

    [REF docs/source/components/shared/component_transfer.py.md]
    """
    plan = layout_plan(layout)
    values, rate = np.zeros(plan.size), np.zeros(plan.size)
    for name, t in plan.tables.items():
        n, first = len(t["channels"]), np.asarray(t["first"], dtype=np.int64)
        if len(first):
            values[first[:, None] + np.arange(n)] = absolute[name][:, :n]
            if name in RATES:
                rate[first + t["channels"].index(RATES[name][0])] = absolute[name][:, n]
    return transfer.write_tables(output_dir, prefix, plan, values, velocity=rate, extra_files=extra_files, **labels)


def _divided(table, channels, divisor):
    """A tracker table with its force channels divided by ``divisor``."""
    if divisor == 1.0:
        return table
    scale = np.array([1.0 / divisor if transfer.is_force(c) else 1.0 for c in channels])
    return dict(value=table["value"] * scale, time=table["time"], together=table["together"] * scale)


def write_case(output_dir, prefix, layout, tracker, *, case, state, method, basis, baselines=None, model_sha256=None,
               checks=None, notes=(), extra_files=(), simultaneous=True, force_divisor=1.0):
    """Write every table of one time history; return the paths, index last.

    ``baselines`` maps a table to the constant gravity state that is added to its extremes (totals); a table without one
    holds the values as they were tracked. ``force_divisor`` is the ductility factor of an elastic history (NBC 105:2025
    8.1.3.2, p. 43): it divides the forces of the history, not the gravity state and no displacement.

    [REF docs/source/components/shared/component_history.py.md]
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    head, baselines, paths = dict(method=method, response_case=case, limit_state=state), baselines or {}, []
    for name, t in layout.items():
        if not t["keys"]:
            continue
        args = t["keys"], t["channels"], _divided(tracker.tables[name], t["channels"], force_divisor)
        paths.append(write_signed_peaks(out / f"{prefix}_{FILES[name]}_Signed_Peaks.csv", *args, head=head,
                                        baseline=baselines.get(name)))
        if simultaneous and name in GOVERNING:
            paths.append(write_simultaneous_actions(out / f"{prefix}_{FILES[name]}_Simultaneous.csv", *args, head=head,
                                                    governing=GOVERNING[name], baseline=baselines.get(name)))
    labels = dict(case=case, state=state, method=method, basis=basis, model_sha256=model_sha256, steps=tracker.steps)
    paths.append(save_peaks(out / f"{prefix}_Peak_Values.npz", layout, tracker, labels))
    absolute = {name: np.abs(_divided(tracker.tables[name], t["channels"], force_divisor)["value"]).max(axis=0)
                for name, t in layout.items()}
    note = ["Absolute peaks of the change from the gravity state; every value is an independent peak of the history. The signed "
            "totals with gravity and the simultaneous actions are in the _Signed_Peaks and _Simultaneous files."]
    paths += standard_tables(out, prefix, layout, absolute, case=case, state=state, method=method, basis=basis,
                             model_sha256=model_sha256, checks=checks, notes=[*note, *notes], extra_files=extra_files)
    index = dict(schema=SCHEMA, **head, basis=basis, model_sha256=model_sha256, accepted_states=tracker.steps,
                 force_divisor=force_divisor,
                 tables={name: dict(rows=len(t["keys"]), channels=list(t["channels"]), gravity_added=name in baselines)
                         for name, t in layout.items()},
                 coverage=[dict(topic=topic, tables=[t for t in tables if t in layout or t == "joint"], channels=text)
                           for topic, tables, text in COVERAGE],
                 files=[p.name for p in paths], notes=list(notes),
                 scope="Solver output for component design and method comparison; not design or code acceptance.")
    path = out / f"{prefix}_Component_History_Index.json"
    path.write_text(json.dumps(index, indent=2, allow_nan=False), encoding="utf-8")
    return [*paths, path]


def suite_statistics(cases):
    """Pair envelopes and their mean over the pairs, per table and sense.

    Args:
        cases: {pair: [peak values of its two orientations]}, each ``{table: (2, rows, channels)}``.

    Returns:
        {table: dict(mean=(2, rows, channels), extreme=(2, rows, channels), absolute=(rows, channels))}. ``absolute``
        is the mean over the pairs of the largest absolute value of the pair.

    NBC 105:2025 8.1.3 and 9.3.3 (pp. 42, 47) use the mean of the maxima for more than seven motions and the maximum for
    fewer; 9.3.2.3 (p. 47) asks for two analyses per pair with the directions interchanged. The envelope of the two is taken here.

    [REF docs/source/components/shared/component_history.py.md]
    """
    out = {}
    for name in next(iter(cases.values()))[0]:
        high = np.stack([np.max([run[name][0] for run in runs], axis=0) for runs in cases.values()])
        low = np.stack([np.min([run[name][1] for run in runs], axis=0) for runs in cases.values()])
        out[name] = dict(mean=np.stack([high.mean(axis=0), low.mean(axis=0)]),
                         extreme=np.stack([high.max(axis=0), low.min(axis=0)]),
                         absolute=np.maximum(np.abs(high), np.abs(low)).mean(axis=0),
                         largest=np.maximum(np.abs(high), np.abs(low)).max(axis=0))
    return out


def write_suite(output_dir, prefix, layout, statistics, *, state, method, pairs, force_divisor=1.0, model_sha256=None, notes=(),
                extra_files=()):
    """Suite tables: mean and largest pair value of every channel, forces divided by ``force_divisor``.

    With more than seven pairs the standard tables hold the mean, with fewer the maximum (NBC 105:2025 8.1.3, 9.3.3);
    the code does not settle exactly seven, so the maximum is used there and the index says so. ``force_divisor`` is the
    ductility factor of an elastic history (8.1.3.2) and 1 for a nonlinear one.

    [REF docs/source/components/shared/component_history.py.md]
    """
    import csv

    from components.nbc105.clause_08_elastic_time_history import record_response_rule
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    use_mean = record_response_rule(len(pairs)) == "AVERAGE"
    statistic = "MEAN_OF_PAIR_MAXIMA" if use_mean else "MAXIMUM_OF_PAIR_MAXIMA"
    head, paths, chosen = dict(method=method, response_case="SUITE", limit_state=state, statistic=statistic), [], {}
    for name, t in layout.items():
        scale = np.array([1.0 / force_divisor if transfer.is_force(c) else 1.0 for c in t["channels"]])
        s = {key: value * scale for key, value in statistics[name].items()}
        chosen[name] = s["absolute"] if use_mean else s["largest"]
        if not t["keys"]:
            continue
        path = out / f"{prefix}_{FILES[name]}_Statistics.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow([*head, *t["keys"][0], *(f"{c}{suffix}" for c in t["channels"]
                                                     for suffix in ("_mean_max", "_mean_min", "_largest", "_smallest", "_mean_abs"))])
            block = np.stack([s["mean"][0], s["mean"][1], s["extreme"][0], s["extreme"][1], s["absolute"]], axis=-1)
            for key, row in zip(t["keys"], block.reshape(len(block), -1)):
                writer.writerow([*head.values(), *map(transfer._text, key.values()), *(f"{v:.7g}" for v in row)])
        paths.append(path)
    basis = statistic + ("" if force_divisor == 1.0 else f"_FORCES_DIVIDED_BY_{force_divisor:g}")
    paths += standard_tables(out, prefix, layout, chosen, case="SUITE", state=state, method=method, basis=basis,
                             model_sha256=model_sha256, notes=[f"{len(pairs)} pairs: {', '.join(pairs)}", *notes],
                             extra_files=[*paths, *extra_files])
    return paths, chosen


# --------------------------------------------------------------------------- running analysis

class StepRecorder:
    """Record every table at each accepted step of a running OpenSees time history.

    Create it on the solved gravity state, before the excitation; call ``step()`` after every accepted step and
    ``finish()`` at the end. Peaks are changes from the gravity state, which is added back in the signed peak files.
    The applied load of a step is the nodal load minus mass times relative acceleration, so the storey and floor
    closures show the damping force. Full states are kept at the largest base shear in each direction for the
    joint-by-joint transfer.

    Args:
        sections: {frame section name: RC section configuration} for the fibre-section strains; None leaves them out.
        history_step_s: least time between two rows of the history file; peaks always use every step.

    [REF docs/source/components/shared/component_history.py.md]
    """

    HISTORY = ("storey", "base", "brace", "coupling_beam")

    def __init__(self, ops, data, output_dir, prefix, *, roles=None, sections=None, support_nodes=None, history_step_s=0.0,
                 joint_states=True, **labels):
        self.ops, self.data, self.roles, self.labels = ops, data, roles, labels
        self.out, self.prefix, self.joint_states = Path(output_dir), prefix, joint_states
        self.out.mkdir(parents=True, exist_ok=True)
        self.reference = state = transfer.capture_state(ops)
        self.plan = transfer.build_plan(data, state, roles=roles, tables=transfer.HISTORY_TABLES)
        self.nodes = state["node_tags"].tolist()
        at = {n: i for i, n in enumerate(self.nodes)}
        self.floors = StoreyTable(data)
        self.floor_rows = np.array([at[m] for m in self.floors.masters])
        fixed = state["node_fixed"][:, 0] & state["node_fixed"][:, 2] if support_nodes is None else np.isin(
            state["node_tags"], np.asarray(list(support_nodes), dtype=np.int64))
        self.support_rows = np.flatnonzero(fixed)
        self.mass = np.array([transfer._six(ops.nodeMass(n)) for n in self.nodes])
        members = member_table(data)
        present = set(state["element_tags"].tolist())
        self.member_rows = [i for i, key in enumerate(members["keys"]) if key["solver_tag"] in present
                            and len(ops.eleResponse(key["solver_tag"], "localForce") or ()) == 12]
        members["keys"] = [members["keys"][i] for i in self.member_rows]
        self.member_tags = [key["solver_tag"] for key in members["keys"]]
        self.layout = plan_layout(self.plan)
        self.layout["member"] = members
        self.layout["support"] = support_table(state["node_tags"][fixed], state["node_xyz"][fixed])
        self.layout["storey"] = table(self.floors.keys, STOREY_CHANNELS)
        self._prepare_sections(sections or {}, members["keys"])
        self.rate = self.plan.columns - self.plan.offset["u"]
        moving = (self.rate >= 0) & (self.plan.columns < self.plan.offset["p"])
        self.rate = self.plan.rows[moving], self.rate[moving], self.plan.values[moving]
        self.tracker = PeakTracker({name: (len(t["keys"]), len(t["channels"])) for name, t in self.layout.items()})
        self.zero = {name: 0.0 for name in self.layout}
        self.baselines = self._blocks(state, self._member_forces(), None)
        self.peak_state, self.closure = {}, 0.0
        self.history_step, self.last_history = float(history_step_s), -math.inf
        self.history_path = self.out / f"{prefix}_Component_History.f32"
        self.history = self.history_path.open("wb")
        self.history_rows = 0

    def _prepare_sections(self, sections, keys):
        rows, points, self.section_calls = [], [], []
        for key in keys:
            configuration = sections.get(key["section"])
            count = len(self.ops.eleResponse(key["solver_tag"], "integrationPoints") or ()) if configuration else 0
            for end, number in (("i", 1), ("j", count)) if count else ():
                rows.append(dict(solver_tag=key["solver_tag"], object=key["object"], category=key["category"],
                                 section=key["section"], storey=key["storey"], end=end))
                points.append(rc_section_points(configuration))
                self.section_calls.append((key["solver_tag"], number))
        if rows:
            self.layout["section"], self.section_points = table(rows, SECTION_CHANNELS), np.array(points)

    def _member_forces(self):
        respond = self.ops.eleResponse
        return np.array([respond(tag, "localForce") for tag in self.member_tags], float).reshape(-1, 12)

    def _nodal(self, query):
        return np.array([transfer._six(query(n)) for n in self.nodes])

    def _blocks(self, state, members, motion):
        """{table: (rows, channels)} of one state; ``motion`` is (velocity, relative acceleration, ground acceleration)."""
        values = transfer.evaluate(self.plan, state["element_force"], state["displacement"], state["applied"])
        blocks = {name: transfer.table_values(self.plan, name, values) for name in self.plan.tables}
        rows, columns, weights = self.rate
        rate = np.zeros(self.plan.size) if motion is None else np.bincount(
            rows, weights=weights * motion[0].ravel()[columns], minlength=self.plan.size)
        for name, (source, _) in RATES.items():
            k = self.plan.tables[name]["channels"].index(source)
            blocks[name] = np.column_stack([blocks[name], transfer.table_values(self.plan, name, rate)[:, k]])
        blocks["member"] = member_channels(members)
        blocks["support"] = state["reaction"][self.support_rows]
        floor = state["displacement"][self.floor_rows][:, [0, 1, 5]]
        accel = None if motion is None else motion[1][self.floor_rows][:, :2] + motion[2]
        blocks["storey"] = self.floors.channels(floor, accel)
        if "section" in self.layout:
            respond = self.ops.eleResponse
            strain = [respond(tag, "section", number, "deformation") for tag, number in self.section_calls]
            blocks["section"] = section_channels(strain, self.section_points)
        return blocks

    def step(self, ground_acceleration=(0.0, 0.0)):
        """Take the present committed state; ``ground_acceleration`` is that of X and Y in m/s2.

        [REF docs/source/components/shared/component_history.py.md]
        """
        ops, time = self.ops, float(self.ops.getTime())
        state = transfer.read_values(ops, self.reference)
        relative = self._nodal(ops.nodeAccel)
        state["applied"] = state["applied"] - self.mass * relative
        blocks = self._blocks(state, self._member_forces(), (self._nodal(ops.nodeVel), relative, np.asarray(ground_acceleration, float)))
        change = {name: block - (0.0 if name == "section" else self.baselines[name]) for name, block in blocks.items()}
        self.tracker.update([time], {name: block[None] for name, block in change.items()})
        base = change["support"].sum(axis=0)
        self._keep_peak_states(time, state, base)
        self._write_history(time, change, base)

    def _keep_peak_states(self, time, state, base):
        if not self.joint_states:
            return
        for axis in (0, 1):
            if abs(base[axis]) > self.peak_state.get(axis, (0.0,))[0]:
                self.peak_state[axis] = (abs(float(base[axis])), time, {k: state[k] for k in ("element_force", "displacement",
                                                                                             "applied", "reaction")})

    def _write_history(self, time, change, base):
        if time - self.last_history < self.history_step - 1e-9:
            return
        self.last_history = time
        np.concatenate([[time], *(base if name == "base" else change[name].ravel() for name in self.HISTORY)]).astype(
            "<f4").tofile(self.history)
        self.history_rows += 1

    def history_columns(self):
        """[table, row identity, channel] of every column of the history file.

        [REF docs/source/components/shared/component_history.py.md]
        """
        columns = [["time", "", "time_s"]]
        for name in self.HISTORY:
            if name == "base":
                columns += [["base", "sum of support reactions", c] for c in SUPPORT_CHANNELS]
                continue
            t = self.layout[name]
            label = dict(storey="storey", brace="solver_tag", coupling_beam="object")[name]
            columns += [[name, str(key[label]), c] for key in t["keys"] for c in t["channels"]]
        return columns

    def finish(self, *, notes=(), checks=None):
        """Close the history, write the joint transfer of the stored states and every table; return the paths.

        [REF docs/source/components/shared/component_history.py.md]
        """
        self.history.close()
        columns = self.history_columns()
        layout_path = self.out / f"{self.prefix}_Component_History_Layout.json"
        layout_path.write_text(json.dumps(dict(
            schema=SCHEMA, file=self.history_path.name, dtype="little-endian float32", rows=self.history_rows, columns=columns,
            values="change from the gravity state",
            read="numpy.fromfile(file, '<f4').reshape(-1, len(columns))")), encoding="utf-8")
        extra = [self.history_path, layout_path]
        labels = {k: self.labels[k] for k in ("state", "method", "model_sha256") if k in self.labels}
        if self.peak_state:
            full = transfer.build_plan(self.data, self.reference, roles=self.roles)
            for axis, (_, time, kept) in sorted(self.peak_state.items()):
                state = dict(self.reference, **kept)
                values = transfer.evaluate(full, state["element_force"], state["displacement"], state["applied"])
                name = f"AT_MAX_BASE_SHEAR_{'XY'[axis]}"
                extra += transfer.write_tables(
                    self.out, f"{self.prefix}_{name}", full, values, case=f"{self.labels['case']}_{name}",
                    basis="TOTAL_STATE_AT_ONE_TIME", checks=transfer.balance_checks(full, state, values),
                    notes=[f"State at t = {time:.6g} s, gravity included. The applied load is nodal load minus mass times "
                           "acceleration; what is left at a joint or storey cut is the damping force."], **labels)
        baselines = {name: b for name, b in self.baselines.items() if name != "section"}
        return write_case(self.out, self.prefix, self.layout, self.tracker, baselines=baselines, notes=notes, checks=checks,
                          extra_files=extra, **self.labels)


def recorder_for_model(ops, folder, output_dir, prefix, **options):
    """``StepRecorder`` of the assembled project in ``folder``: its model data and its confirmed brace roles.

    [REF docs/source/components/shared/component_history.py.md]
    """
    data, config = ((Path(folder) / f"OpenSees_Complete_Model_{part}_V118.json").read_bytes() for part in ("Data", "Config"))
    options.setdefault("model_sha256", hashlib.sha256(data).hexdigest())
    return StepRecorder(ops, json.loads(data.decode("utf-8-sig")), output_dir, prefix,
                        roles=json.loads(config.decode("utf-8-sig")).get("display_member_roles"), **options)


def read_history(layout_path):
    """(columns, array) of a history file written by ``StepRecorder``.

    [REF docs/source/components/shared/component_history.py.md]
    """
    path = Path(layout_path)
    layout = json.loads(path.read_text(encoding="utf-8"))
    values = np.fromfile(path.parent / layout["file"], "<f4")
    width = len(layout["columns"])
    return layout["columns"], values[:values.size // width * width].reshape(-1, width)
