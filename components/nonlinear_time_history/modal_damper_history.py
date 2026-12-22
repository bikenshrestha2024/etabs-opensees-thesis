"""Fluid viscous dampers in the elastic building: nonlinear time history of every ground-motion pair in modal coordinates.

[REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
[REF L197 Wilson (1985), doi:10.1016/0168-874X(85)90004-6] nonlinear link forces as loads on the modes of the elastic structure
[REF L092 Akcelyan, Lignos and Hikino (2018), Eq. 10] Maxwell link: spring K in series with the dashpot F = Cd |v|^alpha sgn(v)
[REF NBC 105:2025 9.3.2.3, 9.3.2.4 and 9.3.3, p. 47]

Only the dampers are nonlinear, so the building keeps the unit responses of ``modal_history.py``. The braces at the damper
positions are softened out of a copy of the project (``prepare_project``), because a Maxwell link has no static stiffness.
The response spectrum run of that copy also solves one unit force pair per damper. With the elongation e = B'u of the
damper ends, the damper force f (tension positive), the slip s of the dashpot and the flexibility G of the building beyond
the retained modes:

    q'' + 2 z w q' + w^2 q = -G_x a_x - G_y a_y - B_m' f / M      e = B_m q + e_static a - G f
    f = K (e - s)                                                  s' = sgn(f) (|f| / Cd)^(1/alpha)

The oscillators are exact for a force that varies linearly within a step and the slip follows the trapezoidal rule; the
coupled step is solved by Newton iteration. No yielding, uplift or strength loss. Solver output only, not code acceptance.
"""
from __future__ import annotations

import csv
import json
import math
import shutil
from pathlib import Path

import numpy as np

from components.linear_time_history import modal_history
from components.shared import component_transfer as transfer

LINKS_FILE = "Damper_Links.csv"
LINK_COLUMNS = ("object", "group", "storey", "bay", "axis", "node_i", "node_j", "K_kN_per_m", "Cd_kN_s_per_m_pow_alpha", "alpha")
BAYS = ("3-AB", "4-AB", "3-GH", "4-GH", "C-23", "C-45", "D-23", "D-45", "F-23", "F-45")  # project placement, FVD Placement.xlsx
SOFTENING = 1.0e-9
DATA_FILE = "OpenSees_Complete_Model_Data_V118.json"


# --------------------------------------------------------------------------- project with damper positions

def read_links(folder):
    """The damper table of a project prepared by ``prepare_project``; an empty list when there is none.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    """
    path = Path(folder) / LINKS_FILE if Path(folder).is_dir() else Path(folder)
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = [{**row, "node_i": int(row["node_i"]), "node_j": int(row["node_j"]), "storey": int(row["storey"]),
                 **{k: float(row[k]) for k in LINK_COLUMNS[-3:]}} for row in csv.DictReader(stream)]
    for row in rows:
        if not (row["K_kN_per_m"] > 0 and row["Cd_kN_s_per_m_pow_alpha"] > 0 and 0 < row["alpha"] <= 1):
            raise ValueError(f"Damper {row['object']} needs K > 0, Cd > 0 and 0 < alpha <= 1")
    return rows


def write_links(folder, rows):
    """Write ``Damper_Links.csv``. [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]"""
    path = Path(folder) / LINKS_FILE
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=LINK_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def damper_positions(data, storeys, bays=BAYS):
    """Rows (object, group, storey, bay, axis, nodes) of the diagonals of the given bays and storeys, C to F as in the Taylor sheet.

    [REF docs/source/components/sections/fvd_placement.py.md]
    """
    from components.sections.fvd_placement import _grid_ends
    ends = {frozenset(_grid_ends(bay)): bay for bay in bays}
    top = {round(g["master_xyz"][2], 6): int(g["storey_number"]) for g in data["diaphragms"]}
    rows = []
    for frame in data["frames"]:
        if frame["category"] != "BRACE":
            continue
        xyz = [[round(float(v), 6) for v in data["nodes"][str(n)]] for n in frame["nodes"]]
        storey, bay = top.get(max(p[2] for p in xyz)), ends.get(frozenset((p[0], p[1]) for p in xyz))
        if storey in storeys and bay:
            axis = "X" if xyz[0][0] != xyz[1][0] else "Y"
            group = "CDEF"[2 * (storey != min(storeys)) + (axis == "Y")] if len(storeys) == 2 else f"{storey}{axis}"
            rows.append(dict(object=str(frame["object"]), group=group, storey=storey, bay=bay, axis=axis, node_i=int(frame["nodes"][0]), node_j=int(frame["nodes"][1])))
    if len(rows) != 2 * len(bays) * len(storeys):
        raise ValueError(f"Expected {2 * len(bays) * len(storeys)} diagonals in the damper bays, found {len(rows)}")
    return rows


def prepare_project(source, target, *, storeys, stiffness, cd, alpha, bays=BAYS):
    """Copy a project, take the stiffness out of the diagonals at the damper positions and write ``Damper_Links.csv``.

    Args:
        storeys: storeys whose diagonals become dampers, for example (23, 25).
        stiffness: K of the damper with its extender (kN/m). cd: one coefficient or {group: coefficient} in kN/(m/s)^alpha.

    Mass and gravity load stay as they are: a damper with its extender weighs about as much as the brace. Results of the
    source project are not copied and the source is not changed.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    """
    source, target = Path(source), Path(target)
    if target.exists():
        raise FileExistsError(f"{target} exists; choose a new folder")
    data = json.loads((source / DATA_FILE).read_text(encoding="utf-8-sig"))
    rows = damper_positions(data, tuple(storeys), bays)
    for row in rows:
        row.update(K_kN_per_m=float(stiffness), Cd_kN_s_per_m_pow_alpha=float(cd[row["group"]] if isinstance(cd, dict) else cd), alpha=float(alpha))
    chosen = {row["object"] for row in rows}
    for frame in data["frames"]:
        if str(frame["object"]) in chosen:
            frame["properties"] = {**frame["properties"], "A": frame["properties"]["A"] * SOFTENING}
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("OpenSees_Analysis_Results", "excel", "*.html", "__pycache__"))
    (target / DATA_FILE).write_text(json.dumps(data), encoding="utf-8")
    write_links(target, rows)
    return rows


# --------------------------------------------------------------------------- unit force pairs (response spectrum run)

def _directions(links, node_tags, node_xyz):
    at = {int(n): i for i, n in enumerate(node_tags)}
    ends = np.array([[at[link["node_i"]], at[link["node_j"]]] for link in links])
    chord = node_xyz[ends[:, 1]] - node_xyz[ends[:, 0]]
    return ends, chord / np.linalg.norm(chord, axis=1)[:, None]


def link_states(ops, unit, frame_set, support_tags, links, gravity, gravity_ends, gravity_reactions, *, pair_kN=100.0):
    """Static response per unit force pair that pushes the ends of each damper apart.

    Returns the blocks of ``unit`` stacked over the dampers and the flexibility (elongation of damper j by a unit pair at k).
    The pair is a member force, not a load: a storey cut through a damper shows the inertia above it in ``APPLIED_ABOVE``
    and the force of the other members in ``TOTAL``; the difference is the damper.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    """
    from components.shared import member_actions
    ends, direction = _directions(links, gravity["node_tags"], gravity["node_xyz"])
    loads = []
    for (i, j), axis in zip(ends, direction):
        load = np.zeros_like(gravity["displacement"])
        load[j, :3], load[i, :3] = pair_kN * axis, -pair_kN * axis
        loads.append(load)
    blocks, flexibility = [], []
    for k in transfer.path_states(ops, gravity, loads, first_tag=990201, tolerance=1.0e-10):
        change = transfer.subtract_state(transfer.read_values(ops, gravity), gravity)
        response = unit.blocks(change["element_force"], change["displacement"], np.zeros_like(loads[k]),
                               member_actions.capture_local_end_forces(ops, frame_set) - gravity_ends,
                               np.array([ops.nodeReaction(int(n)) for n in support_tags], float) - gravity_reactions, unit=True)
        blocks.append({name: block / pair_kN for name, block in response.items()})
        flexibility.append(elongation(change["displacement"], ends, direction) / pair_kN)
    return {name: np.stack([b[name] for b in blocks]) for name in blocks[0]}, np.array(flexibility)


def elongation(displacement, ends, direction):
    """Change of length of every damper for nodal displacements (nodes, 6). [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]"""
    move = np.asarray(displacement, float).reshape(-1, 6)[:, :3]
    return ((move[ends[:, 1]] - move[ends[:, 0]]) * direction).sum(axis=1)


def link_arrays(ops, unit, frame_set, support_tags, links, vectors, node_mass, states):
    """Arrays that ``UnitResponse.write`` adds to the archive of a project with dampers.

    Args:
        vectors: (modes, nodes, 6) eigenvectors. states: result of ``modal_history.truncated_and_gravity_states``.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    """
    gravity = states["gravity_state"]
    ends, direction = _directions(links, gravity["node_tags"], gravity["node_xyz"])
    blocks, flexibility = link_states(ops, unit, frame_set, support_tags, links, gravity, states["gravity_ends"], states["gravity_reactions"])
    return dict(link_modal=np.array([elongation(v, ends, direction) for v in vectors]),
                link_modal_mass=(np.asarray(node_mass, float) * np.asarray(vectors) ** 2).sum(axis=(1, 2)),
                link_static=elongation(states["static_displacement"], ends, direction), link_flexibility=flexibility,
                link_objects=np.array([link["object"] for link in links]), **{f"{name}__link": block for name, block in blocks.items()})


# --------------------------------------------------------------------------- solution

def solve_links(elongation_open, modal, omega, damping, mass, flexibility, stiffness, cd, alpha, dt, *, tolerance=1.0e-12, max_iterations=40):
    """Damper forces for the elongation that the building would have without them.

    Args:
        elongation_open: (steps, dampers). modal: (modes, dampers) elongation per unit modal coordinate.
        flexibility: (dampers, dampers) flexibility of the building beyond the retained modes, m/kN.

    Returns force (kN), slip (m), slip rate (m/s) as (steps, dampers), the modal displacement, velocity and acceleration caused
    by the dampers and the number of iterations.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    [REF Nigam and Jennings (1969), doi:10.1785/bssa0590020909]
    """
    E = np.asarray(elongation_open, float)
    steps, count = E.shape
    power = 1.0 / np.broadcast_to(np.asarray(alpha, float), count)
    cd = np.broadcast_to(np.asarray(cd, float), count)
    omega = np.asarray(omega, float)
    zeta = np.broadcast_to(np.asarray(damping, float), omega.shape)
    wd = omega * np.sqrt(1.0 - zeta ** 2)
    pole = -zeta * omega + 1j * wd
    growth = np.exp(pole * dt)
    late = (growth - 1.0 - pole * dt) / (pole ** 2 * dt)
    early = (growth - 1.0) / pole - late
    load = -(np.asarray(modal, float) / np.asarray(mass, float)[:, None])            # modal load of a unit damper force
    base = np.diag(1.0 / np.broadcast_to(np.asarray(stiffness, float), count)) + flexibility - modal.T @ ((late.imag / wd)[:, None] * load)
    base = 0.5 * (base + base.T)
    half = 0.5 * dt
    force, slip, rate = np.zeros((3, steps, count))
    state = np.zeros((steps, len(omega)), complex)
    f = previous = np.zeros(count)
    s, r, y, p = np.zeros(count), np.zeros(count), np.zeros(len(omega), complex), np.zeros(len(omega))
    total = 0
    index = np.arange(count)
    for n in range(1, steps):
        y = growth * y + early * p
        known = E[n] + (y.imag / wd) @ modal - s - half * r
        x = 2.0 * f - previous
        for iteration in range(max_iterations):
            a = np.abs(x) / cd
            g = np.sign(x) * a ** power
            residual = base @ x + half * g - known
            if np.abs(residual).max() <= tolerance:
                break
            tangent = base.copy()
            tangent[index, index] += half * power / cd * a ** (power - 1.0)
            x = x - np.linalg.solve(tangent, residual)
        else:
            raise RuntimeError(f"The damper forces did not converge at step {n}")
        total += iteration
        s = s + half * (r + g)
        previous, f, r = f, x, g
        p = load @ f
        y = y + late * p
        force[n], slip[n], rate[n], state[n] = f, s, r, y
    q = state.imag / wd
    v = state.real - zeta * omega * q
    return dict(force=force, slip=slip, rate=rate, q=q, v=v, a=force @ load.T - 2.0 * zeta * omega * v - omega ** 2 * q, iterations=total / max(1, steps - 1))


class DampedModel(modal_history.ModalModel):
    """The unit responses of a project with damper positions, with the dampers in place.

    [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
    """

    method = "NLTHA_MODAL_DAMPERS"
    scope = ("Nonlinear Maxwell dampers in a linear elastic building: no yielding, uplift or strength loss, no vendor data. "
             "Not code acceptance.")

    def __init__(self, folder, links, state="ULS", *, cd_factor=1.0, **options):
        super().__init__(folder, state, **options)
        self.links = [dict(link, Cd_kN_s_per_m_pow_alpha=link["Cd_kN_s_per_m_pow_alpha"] * cd_factor) for link in links]
        self.cases = []
        with np.load(self.folder / f"{state}_X_{modal_history.UNIT_SUFFIX}", allow_pickle=False) as x, \
                np.load(self.folder / f"{state}_Y_{modal_history.UNIT_SUFFIX}", allow_pickle=False) as y:
            if "link_modal" not in x.files:
                raise ValueError(f"The response spectrum run has no damper positions: run it for a project with {LINKS_FILE}")
            if x["link_objects"].tolist() != [link["object"] for link in links]:
                raise ValueError("The damper table and the response spectrum run hold different dampers")
            count = len(self.omega)
            parts = [archive["link_modal"][:count] for archive in (x, y)]
            sign = np.where((parts[0] * parts[1]).sum(axis=1) < 0.0, -1.0, 1.0)            # each run has its own eigenvector signs
            gamma = [self.participation[0], self.participation[1] * sign]
            self.modal, self.mass = parts[0], x["link_modal_mass"][:count]
            self.gamma = np.array(gamma)
            use_x = np.abs(gamma[0]) >= np.abs(gamma[1])
            unit = np.where(use_x[:, None], self.unit[:count], self.unit[count:])
            self.unit_q = (unit / np.where(use_x, gamma[0], gamma[1])[:, None]).astype(np.float32)
            self.static_elongation = np.stack([x["link_static"], y["link_static"]])
            flexibility = 0.5 * (x["link_flexibility"] + x["link_flexibility"].T)
            inverse = self.modal.T / (self.omega ** 2 * self.mass)
            self.flexibility = flexibility - inverse @ self.modal
            size = len(links)
            blocks = np.concatenate([x[f"{name}__link"].reshape(size, -1) for name in self.layout], axis=1)
        self.residual = np.where(self.kind < 2, blocks - inverse @ self.unit_q, 0.0).astype(np.float32)

    def motions(self, solved, ground, dt, zeta, *, label=()):
        """Oscillators of both directions and the motion added by the dampers; the damper histories are kept as peaks.

        [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
        """
        open_ = sum((motion[0] * gamma) @ self.modal for motion, gamma in zip(solved, self.gamma))
        if self.static_correction:
            open_ = open_ + np.asarray(ground) @ self.static_elongation
        K, cd, alpha = (np.array([link[k] for link in self.links]) for k in LINK_COLUMNS[-3:])
        result = solve_links(open_, self.modal, self.omega, zeta, self.mass, self.flexibility, K, cd, alpha, dt)
        self.last = dict(result, dt=dt)
        power = result["force"] * result["rate"]
        energy = 0.5 * dt * (power[1:] + power[:-1]).sum(axis=0)
        total = result["slip"] + result["force"] / K
        at = np.abs(result["force"]).argmax(axis=0)
        for k, link in enumerate(self.links):
            self.cases.append(dict(
                zip(("event", "orientation"), label), object=link["object"], group=link["group"], storey=link["storey"], bay=link["bay"], axis=link["axis"],
                force_kN=float(np.abs(result["force"][:, k]).max()), force_time_s=float(at[k] * dt),
                piston_stroke_mm=float(1000 * np.abs(result["slip"][:, k]).max()), piston_velocity_m_per_s=float(np.abs(result["rate"][:, k]).max()),
                elongation_mm=float(1000 * np.abs(total[:, k]).max()), residual_slip_mm=float(1000 * abs(result["slip"][-1, k])), energy_kJ=float(energy[k])))
        return [*solved, (result["q"], result["v"], result["a"], result["force"], np.gradient(result["force"], dt, axis=0))]

    def response(self, motions, ground):
        """As ``ModalModel.response`` with the motion and the forces of the dampers added.

        [REF docs/source/components/nonlinear_time_history/modal_damper_history.py.md]
        """
        out = super().response(motions[:2], ground)
        *device, force, force_rate = motions[2]
        for columns, motion in zip(self.columns, device):
            out[:, columns] += motion.astype(np.float32) @ self.unit_q[:, columns]
        for columns, motion in zip(self.columns, (force, force_rate)):
            out[:, columns] -= motion.astype(np.float32) @ self.residual[:, columns]
        return out

    def write_demands(self, output_dir, prefix):
        """Write the damper demand of every case and of the suite: mean and largest value of the pair maxima.

        [REF NBC 105:2025 9.3.3, p. 47]
        """
        out, channels = Path(output_dir), ("force_kN", "piston_stroke_mm", "piston_velocity_m_per_s", "elongation_mm", "energy_kJ")
        by = {}
        for row in self.cases:
            by.setdefault(row["object"], {}).setdefault(row["event"], []).append(row)
        rows = []
        for link in self.links:
            pairs = by[link["object"]]
            row = {k: link[k] for k in LINK_COLUMNS}
            for channel in channels:
                worst = {event: max(r[channel] for r in runs) for event, runs in pairs.items()}
                top = max(worst, key=worst.get)
                row.update({f"{channel}_mean": float(np.mean(list(worst.values()))), f"{channel}_max": worst[top], f"{channel}_max_event": top})
            rows.append(row)
        paths = []
        for name, table in (("Cases", self.cases), ("Suite", rows)):
            path = out / f"{prefix}_Damper_{name}.csv"
            with path.open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(table[0]))
                writer.writeheader()
                writer.writerows({k: f"{v:.7g}" if isinstance(v, float) else v for k, v in row.items()} for row in table)
            paths.append(path)
        return paths
