"""Record every member and every storey of an NLTHA, for the elastic tower and the nonlinear RC model.

[REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
[REF https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html]

Peak values of all members come from native envelope recorders, so they cost almost nothing per step.
Storey forces, column axial forces, support reactions, coupling beams and braces are sampled at each
accepted step. Units are kN, m, rad and s.
"""
from __future__ import annotations

from collections import defaultdict
import csv
import json
import math
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.buckling_braces import extension
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

INDEX = "Full_Recorder_Index.json"
STOREY = "Storey_Forces_History.csv"
STOREY_PEAKS = "Storey_Force_Envelopes.csv"
COLUMNS = "Column_Axial_History.csv"
REACTIONS = "Support_Reaction_History.csv"
BEAMS = "Coupling_Beam_History.csv"
BRACES = "Brace_History.csv"
GROUPS = ("walls", "columns", "braces", "dampers", "links")
ACTIONS = ("VX_kN", "VY_kN", "N_kN", "MX_kNm", "MY_kNm")
LEVEL_TOLERANCE_M = 1e-3
LOCAL = ("N", "Vy", "Vz", "T", "My", "Mz")


def _response(ops, tag, *names):
    for name in names:
        value = ops.eleResponse(tag, *([name] if isinstance(name, str) else name))
        if value:
            return list(value)
    return []


def native_plan(ops, frames, walls, hinges=()):
    """List the native envelope recorders that this assembled model can serve.

    ``frames`` maps a category to solver tags. Each row holds a file name, tags, the response request and
    the channel names of one element. A response is requested only when the element returns it now.
    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """
    plan = []

    def add(name, tags, request, channels):
        groups = defaultdict(list)
        for tag in tags:
            groups[len(ops.eleResponse(tag, *request) or [])].append(tag)
        good = groups.get(len(channels), [])
        if good:
            plan.append(dict(file=name + ".out", tags=good, request=list(request), channels=list(channels)))

    ends = [f"{c}_{end}" for end in "IJ" for c in LOCAL]
    rotation = ["axial_m", "theta_z_I", "theta_z_J", "theta_y_I", "theta_y_J", "twist"]
    for category, tags in frames.items():
        name = category.title().replace(" ", "_")
        if category == "BRACE":
            add("Brace_Peak_Axial_Force", tags, ("axialForce",), ["N_tension_positive_kN"])
            add("Brace_Peak_Axial_Deformation", tags, ("deformations",), ["extension_m"])
            add("Brace_Peak_Local_Force", tags, ("localForce",), ends)
            add("Brace_Peak_Midspan_Strain", tags, ("section", 3, "deformation"),
                ["axial_strain", "kappa_z_1_per_m", "kappa_y_1_per_m", "twist_1_per_m"])
            continue
        add(f"{name}_Peak_Local_Force", tags, ("localForce",), ends)
        add(f"{name}_Peak_Chord_Rotation", tags, ("chordRotation",), rotation)
        add(f"{name}_Peak_Plastic_Rotation", tags, ("plasticRotation",), rotation)
        for section, end in ((1, "I"), (5, "J")):
            add(f"{name}_Peak_Section_Strain_{end}", tags, ("section", section, "deformation"),
                ["axial_strain", "kappa_z_1_per_m", "kappa_y_1_per_m", "twist_1_per_m"])
    add("Wall_Peak_Shear_Deformation", walls, ("ShearDef",), ["shear_deformation"])
    add("Wall_Peak_Curvature", walls, ("Curvature",), ["curvature_1_per_m"])
    panels = defaultdict(list)
    for tag in walls:
        count = 0
        while count < 40 and ops.eleResponse(tag, "RCPanel", count + 1, "panel_strain"):
            count += 1
        if count:
            panels[count].append(tag)
    for count, tags in sorted(panels.items()):
        for number, edge in ((1, "First"), (count, "Last")):
            for quantity in ("strain", "stress"):
                add(f"Wall_Peak_{edge}_Panel_{quantity.title()}_{count}", tags, ("RCPanel", number, f"panel_{quantity}"),
                    [f"{quantity}_{c}" for c in ("horizontal", "vertical", "shear")])
    return plan


class FullRecorders:
    """Start all recorders after gravity and sample the storey actions at every accepted step.

    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """

    def __init__(self, ops, payload, folder, *, wall_tags, supports, devices=(), hinges=None, braces=()):
        self.ops, self.folder = ops, Path(folder)
        present = set(ops.getEleTags())
        frames = defaultdict(list)
        self.source = {}
        for tag, frame in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE):
            if tag in present:
                frames[frame["category"]].append(tag)
                self.source[tag] = str(frame["object"])
        self.devices = [int(d["tag"]) for d in devices]
        self.walls = sorted(set(wall_tags) & present)
        self.hinges = {str(k): int(v) for k, v in (hinges or {}).items()}
        self.supports = [int(n) for n in supports]
        self.fibre_braces = {int(b["tag"]): b for b in braces}
        self.frames = dict(frames)
        floors = sorted(payload["diaphragms"], key=lambda f: f["master_xyz"][2])
        self.base = [float(payload["base_z_m"]), *(float(f["master_xyz"][2]) for f in floors[:-1])]
        self.origin = np.array(floors[0]["master_xyz"][:2], dtype=float)
        self._find_cuts(present)
        self.braces = self.frames.get("BRACE", [])
        self.native = native_plan(ops, self.frames, self.walls)
        for row in self.native:
            ops.recorder("EnvelopeElement", "-file", str(self.folder / row["file"]), "-precision", 7, "-ele", *row["tags"],
                         *row["request"])
        self.streams, self.writers = [], {}
        storey = [f"S{k + 1}_{g}_{a}" for k in range(len(self.base)) for g in ("total", *GROUPS) for a in ACTIONS]
        self._open(STOREY, storey)
        self._open(COLUMNS, [f"C{self.source[t]}_S{k + 1}_N_kN" for t, k in self.column_cuts])
        self._open(REACTIONS, [f"N{n}_{c}_kN" for n in self.supports for c in ("FX", "FY", "FZ")])
        if self.hinges:
            self._open(BEAMS, [f"L{name}_{q}" for name in self.hinges for q in ("V_kN", "slip_m")])
        if self.braces:
            self._open(BRACES, [f"B{self.source[t]}_{q}" for t in self.braces for q in ("N_kN", "extension_m")])
        self.samples = 0
        self.gravity = self.storey_actions()[0]
        self.low = np.full(self.gravity.shape, np.inf)
        self.high = -self.low
        self.when = np.zeros((2, *self.gravity.shape))
        self._index("RECORDING")

    def _open(self, name, channels):
        stream = (self.folder / name).open("w", newline="", encoding="utf-8")
        self.streams.append(stream)
        self.writers[name] = csv.writer(stream)
        self.writers[name].writerow(["time_s", *channels])

    def _find_cuts(self, present):
        """Elements that start at a storey base and rise above it. Their lower-node forces cross the cut."""
        ops, kind = self.ops, {}
        for category, name in (("COLUMN", "columns"), ("BRACE", "braces")):
            kind.update(dict.fromkeys(self.frames.get(category, ()), name))
        kind.update(dict.fromkeys(self.walls, "walls"))
        kind.update(dict.fromkeys(self.devices, "dampers"))
        level = np.array(self.base)
        xyz = {}
        terms, self.column_cuts, self.unread = [], [], []
        for tag in sorted(present):
            nodes = [int(n) for n in ops.eleNodes(tag)]
            for n in nodes:
                if n not in xyz:
                    xyz[n] = ops.nodeCoord(n)
            z = np.array([xyz[n][2] for n in nodes])
            storey = int(np.argmin(abs(level - z.min())))
            if abs(level[storey] - z.min()) > LEVEL_TOLERANCE_M or z.max() - z.min() <= LEVEL_TOLERANCE_M:
                continue
            force = _response(ops, tag, "globalForce", "globalForces", "forces")
            if len(force) != 6 * len(nodes):
                self.unread.append(tag)
                continue
            group = GROUPS.index(kind.get(tag, "links"))
            for k in np.flatnonzero(z - z.min() <= LEVEL_TOLERANCE_M):
                terms.append((tag, 6 * k, storey, group, *(np.array(xyz[nodes[k]][:2]) - self.origin)))
            if kind.get(tag) == "columns":
                self.column_cuts.append((tag, storey))
        if not terms:
            raise ValueError("No member crosses a storey cut.")
        self.tags = sorted({t[0] for t in terms})
        place = {tag: k for k, tag in enumerate(self.tags)}
        self.rows, self.start, self.storey, self.group = (np.array(v) for v in (
            [place[t[0]] for t in terms], [t[1] for t in terms], [t[2] for t in terms], [t[3] for t in terms]))
        self.arm = np.array([t[4:] for t in terms])
        self.column_rows = [k for t, _ in self.column_cuts for k in np.flatnonzero(self.rows == place[t])]

    def storey_actions(self):
        """Force of the structure below on the part above each storey cut, and the column axial forces.

        Moments are about the plan position of the first floor master, with undeformed node positions.
        """
        table = np.zeros((len(self.tags), 48))
        for k, tag in enumerate(self.tags):
            value = _response(self.ops, tag, "globalForce", "globalForces", "forces")
            table[k, :len(value)] = value
        f = np.column_stack([table[self.rows, self.start + d] for d in range(5)])
        x, y = self.arm.T
        part = np.column_stack([f[:, 0], f[:, 1], f[:, 2], f[:, 3] + y * f[:, 2], f[:, 4] - x * f[:, 2]])
        out = np.zeros((len(self.base), len(GROUPS), len(ACTIONS)))
        np.add.at(out, (self.storey, self.group), part)
        return out, f[self.column_rows, 2]

    def sample(self, time_s, reactions_ready=False):
        """Write one row per history file for the current accepted state.

        ``reactions_ready`` says that the static support reactions of this state are already calculated.
        """
        ops = self.ops
        state, axial = self.storey_actions()
        if not np.isfinite(state).all():
            raise ValueError(f"A storey force is not finite at {time_s:g} s.")
        change = state - self.gravity
        for side, better in ((0, change < self.low), (1, change > self.high)):
            self.when[side][better] = time_s
        self.low, self.high = np.minimum(self.low, change), np.maximum(self.high, change)
        full = np.concatenate([change.sum(axis=1, keepdims=True), change], axis=1)
        if not reactions_ready:
            ops.reactions()
        rows = {STOREY: full.ravel(), COLUMNS: axial,
                REACTIONS: [ops.nodeReaction(n, d) for n in self.supports for d in (1, 2, 3)]}
        if self.hinges:
            rows[BEAMS] = [v for tag in self.hinges.values() for v in self._hinge(tag)]
        if self.braces:
            rows[BRACES] = [v for tag in self.braces for v in self._brace(tag)]
        for name, values in rows.items():
            self.writers[name].writerow([f"{time_s:.6g}", *(f"{v:.6g}" for v in values)])
        self.samples += 1
        if self.samples % 20 == 0:
            for stream in self.streams:
                stream.flush()

    def _hinge(self, tag):
        # The mid-span spring lists vertical shear as its first direction.
        return self.ops.eleResponse(tag, "force")[8], self.ops.eleResponse(tag, "deformation")[0]

    def _brace(self, tag):
        force = self.ops.eleResponse(tag, "axialForce")
        if force:
            return force[0], (self.ops.eleResponse(tag, "deformations") or [math.nan])[0]
        local = self.ops.eleResponse(tag, "localForce")
        brace = self.fibre_braces.get(tag)
        return -local[0], extension(self.ops, brace) if brace else math.nan

    def _index(self, status):
        atomic_json(self.folder / INDEX, dict(
            status=status, samples=self.samples, storey_base_z_m=self.base, origin_xy_m=self.origin.tolist(),
            gravity_storey_actions=dict(groups=GROUPS, actions=ACTIONS, values=self.gravity.tolist()),
            unread_elements=self.unread, native=[dict(r, source=[self.source.get(t) for t in r["tags"]]) for r in self.native],
            histories=list(self.writers), units="kN, m, rad, s",
            sign="Storey forces are changes from gravity: the force of the structure below on the part above. N and column axial are positive in compression."))

    def close(self):
        """Flush the files and write the storey envelopes."""
        for stream in self.streams:
            stream.close()
        with (self.folder / STOREY_PEAKS).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(("storey", "group", "action", "min", "min_time_s", "max", "max_time_s"))
            for index in np.ndindex(self.low.shape):
                s, g, a = index
                writer.writerow((s + 1, GROUPS[g], ACTIONS[a], self.low[index], self.when[0][index],
                                 self.high[index], self.when[1][index]))
        self._index("COMPLETE")


def read_peaks(folder, file):
    """Minimum, maximum and absolute peaks of one native envelope file, one row per element.

    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """
    folder = Path(folder)
    index = json.loads((folder / INDEX).read_text(encoding="utf-8"))
    row = next(r for r in index["native"] if r["file"] == file)
    data = np.atleast_2d(np.loadtxt(folder / file))
    if data.shape != (3, len(row["tags"]) * len(row["channels"])) or not np.isfinite(data).all():
        raise ValueError(f"{file} is incomplete.")
    return row, data.reshape(3, len(row["tags"]), -1)
