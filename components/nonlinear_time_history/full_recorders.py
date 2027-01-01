"""Record every member and every storey of an NLTHA, for the elastic tower and the nonlinear RC model.

[REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
[REF https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html]

Peak values of all members come from native envelope recorders, so they cost almost nothing per step.
They are saved every PART_SAMPLES steps, so a stopped run keeps them.
Storey forces, column axial forces, support reactions, coupling beams and braces are sampled at each
accepted step. Units are kN, m, rad and s.
"""
from __future__ import annotations

from collections import defaultdict
import csv
import io
import json
import math
import os
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history import wall_steel_plates
from components.nonlinear_time_history.buckling_braces import extension
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

INDEX = "Full_Recorder_Index.json"
STOREY = "Storey_Forces_History.csv"
STOREY_PEAKS = "Storey_Force_Envelopes.csv"
COLUMNS = "Column_Axial_History.csv"
REACTIONS = "Support_Reaction_History.csv"
BEAMS = "Coupling_Beam_History.csv"
BRACES = "Brace_History.csv"
BRACE_PEAKS = "Brace_Envelopes.csv"
REACTION = ("FX_kN", "FY_kN", "FZ_kN", "MX_kNm", "MY_kNm", "MZ_kNm")
GROUPS = ("walls", "columns", "braces", "dampers", "links")
ACTIONS = ("VX_kN", "VY_kN", "N_kN", "MX_kNm", "MY_kNm", "MZ_kNm")
LEVEL_TOLERANCE_M = 1e-3
LOCAL = ("N", "Vy", "Vz", "T", "My", "Mz")


PART_SAMPLES = 100      # accepted steps between two saves of the member peaks
ROOM = 500              # files that OpenSees may hold open. It has room for 509 on Windows and skips every later one without a word
OPEN_FILES = 450        # files of the peaks. The groups with the fewest members beyond this number are read at every accepted step
CORNER_M = 10.0         # a point far outside the section, so OpenSees picks the corner bar
CORNERS = ((1, 1, "Top"), (1, -1, "Bottom"), (-1, 1, "Top2"), (-1, -1, "Bottom2"))
SLAB = ("n11_kN_m", "n22_kN_m", "n12_kN_m", "m11_kNm_m", "m22_kNm_m", "m12_kNm_m", "q13_kN_m", "q23_kN_m")
PLATE_STRAIN = ("eps_11", "eps_22", "gamma_12", "kappa_11", "kappa_22", "kappa_12", "gamma_13", "gamma_23")


def _quietly(action, *args):
    """Skip a file that another program holds open. The values stay in memory and are written at the next save."""
    try:
        action(*args)
    except PermissionError:
        return False
    return True


class PeakRecorders:
    """Native envelope recorders that are saved in parts, so a stopped run keeps the peaks up to its last part.

    OpenSees writes an envelope only when its recorder is removed. ``save`` removes each recorder, adds its
    minimum, maximum and absolute values to those of the earlier parts and starts it again.
    A row with ``read`` has no recorder and no open file. ``sample`` asks for its values at every accepted step.
    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    [REF https://github.com/OpenSees/OpenSees/blob/master/SRC/recorder/EnvelopeElementRecorder.cpp (written by the destructor)]
    """

    def __init__(self, ops, folder):
        self.ops, self.folder, self.rows = ops, Path(folder), []

    def add(self, file, tags, request, limit=None, read=False):
        """Record ``request`` of every tag. ``limit`` also keeps the time when a value first reaches it."""
        row = dict(file=file, tags=[int(t) for t in tags], request=list(request), limit=limit, peaks=None, reached=None, read=read, recorder=None, part=None)
        if not read and sum(not r["read"] for r in self.rows) >= ROOM:
            raise RuntimeError(f"OpenSees has no room for the file {file}. It would be lost without a word.")
        self.rows.append(row)
        if not read:
            self._start(row)

    def sample(self):
        """Take the values of the rows without a recorder at the present accepted step."""
        for row in self.rows:
            if row["read"]:
                now = np.array([v for tag in row["tags"] for v in self.ops.eleResponse(tag, *row["request"])])
                old = row["part"]
                row["part"] = np.stack([now, now, abs(now)] if old is None else [np.minimum(old[0], now), np.maximum(old[1], now), np.maximum(old[2], abs(now))])

    def _start(self, row):
        row["recorder"] = int(self.ops.recorder(
            "EnvelopeElement", "-file", str(self.folder / (row["file"] + ".part")), "-precision", 7, "-ele", *row["tags"], *row["request"]))

    def save(self, time_s, restart=True):
        """Bring every peak file up to date with the accepted steps so far."""
        for row in self.rows:
            if row["part"] is not None:
                self._merge(row, row["part"], time_s)
                row["part"] = None
            if row["recorder"] is None:
                continue
            part = self.folder / (row["file"] + ".part")
            self.ops.remove("recorder", row["recorder"])
            row["recorder"] = None
            text = part.read_text(encoding="ascii")
            _quietly(part.unlink)
            if text.strip():
                self._merge(row, np.loadtxt(io.StringIO(text), ndmin=2), time_s)
            if restart:
                self._start(row)

    def _merge(self, row, new, time_s):
        if new.shape[0] != 3 or not np.isfinite(new).all():
            raise ValueError(f"{row['file']} holds an incomplete part.")
        old = row["peaks"]
        row["peaks"] = new if old is None else np.stack([np.minimum(old[0], new[0]), np.maximum(old[1], new[1]), np.maximum(old[2], new[2])])
        if row["limit"] is not None:
            if row["reached"] is None:
                row["reached"] = np.full(new.shape[1], np.nan)
            row["reached"][np.isnan(row["reached"]) & (new[2] >= row["limit"])] = time_s
            np.savetxt(self.folder / (row["file"] + ".first_time"), row["reached"][None], fmt="%.6g")
        target = self.folder / row["file"]
        np.savetxt(target.with_name(target.name + ".new"), row["peaks"], fmt="%.7g")
        _quietly(os.replace, target.with_name(target.name + ".new"), target)


class LiveTable:
    """CSV that grows with the run and is flushed every 20 rows.

    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """

    def __init__(self, path):
        self.stream, self.writer, self.count = Path(path).open("w", newline="", encoding="utf-8"), None, 0

    def add(self, rows):
        for row in rows:
            if self.writer is None:
                self.writer = csv.DictWriter(self.stream, fieldnames=list(row), extrasaction="ignore")
                self.writer.writeheader()
            self.writer.writerow(row)
        self.count += 1
        if self.count % 20 == 0:
            self.stream.flush()

    def close(self):
        self.stream.close()


def _response(ops, tag, *names):
    for name in names:
        value = ops.eleResponse(tag, *([name] if isinstance(name, str) else name))
        if value:
            return list(value)
    return []


def native_plan(ops, frames, walls, bar_material=None, steel_report=None, slabs=(), *, gaps=None, braces=None, plates=()):
    """List the native envelope recorders that this assembled model can serve.

    ``frames`` maps a category to solver tags. Each row holds a file name, tags, the response request and
    the channel names of one element. A response is requested only when the element returns it now.
    ``bar_material`` is the material tag of the bars. It adds the strain of the corner bars at both member ends.
    ``steel_report`` is the in-model report of the designed steel. It adds stress and strain of the outer cover and core fibres.
    ``slabs`` are the floor shells. They get the peaks of their forces and moments per metre.
    ``braces`` are the fibre braces that can buckle, {tag: row of Buckling_Braces.json}. They get the force at midspan and the stress and
    strain of the tube corners and of the rib tips there, where a buckled brace bends most.
    ``plates`` are the steel plates in the walls. They get the peaks of force per metre and of strain at their four points.
    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """
    plan = []

    def add(name, tags, request, channels):
        groups = defaultdict(list)
        for tag in tags:
            groups[len(ops.eleResponse(tag, *request) or [])].append(tag)
        good = groups.get(len(channels), [])
        if gaps is not None:
            for width, group in groups.items():
                if width != len(channels):
                    gaps.append(dict(file=name + ".out", tags=group, request=list(request),
                                     expected=len(channels), returned=width))
        if good:
            plan.append(dict(file=name + ".out", tags=good, request=list(request), channels=list(channels)))

    ends = [f"{c}_{end}" for end in "IJ" for c in LOCAL]
    rotation = ["axial_m", "theta_z_I", "theta_z_J", "theta_y_I", "theta_y_J", "twist"]
    for category, tags in frames.items():
        name = category.title().replace(" ", "_")
        if category == "BRACE":
            bars = [t for t in tags if t not in (braces or {})]
            if bars:
                add("Brace_Peak_Axial_Force", bars, ("axialForce",), ["N_tension_positive_kN"])
                add("Brace_Peak_Axial_Deformation", bars, ("deformations",), ["extension_m"])
            _brace_fibres(add, tags, braces or {})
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
            if bar_material is None:
                continue
            for y, z, corner in CORNERS:
                add(f"{name}_Peak_Bar_{end}_{corner}", tags,
                    ("section", section, "fiber", y * CORNER_M, z * CORNER_M, int(bar_material), "stressStrain"),
                    ["bar_stress_kN_m2", "bar_strain"])
    layouts = {r.get("section_tag"): r for r in (steel_report or {}).get("layouts", ()) if r.get("core_material_tag")}
    of_frame = (steel_report or {}).get("frame_section", {})
    for category in ("BEAM", "COLUMN") if layouts else ():
        for part, key in (("Cover", "cover_material_tag"), ("Core", "core_material_tag")):
            groups = defaultdict(list)
            for tag in frames.get(category, ()):
                groups[layouts[of_frame[str(tag - FRAME_SOLVER_TAG_BASE)]][key]].append(tag)
            for material, tags in sorted(groups.items()):
                for section, end in ((1, "I"), (5, "J")):
                    for y, z, corner in CORNERS:
                        add(f"{category.title()}_Peak_{part}_{end}_{corner}_{material}", tags,
                            ("section", section, "fiber", y * CORNER_M, z * CORNER_M, int(material), "stressStrain"),
                            [f"{part.lower()}_stress_kN_m2", f"{part.lower()}_strain"])
    # Section Q13/Q23 cannot recover load transfer for thin DKGQ.
    # Preserve the four signed nodal force/moment envelopes for both
    # formulations. Independent extrema must never be added as a free body.
    add("Slab_Peak_Nodal_Actions", slabs, ("forces",),
        [f"node{p}_{c}" for p in range(1, 5) for c in REACTION])
    add("Slab_Peak_Force_Per_Metre", slabs, ("stresses",), [f"{q}_{p}" for p in range(1, 5) for q in SLAB])
    add("Wall_Plate_Peak_Force_Per_Metre", plates, ("stresses",), [f"{q}_{p}" for p in range(1, 5) for q in SLAB])
    add("Wall_Plate_Peak_Strain", plates, ("strains",), [f"{q}_{p}" for p in range(1, 5) for q in PLATE_STRAIN])
    add("Wall_Peak_Shear_Deformation", walls, ("ShearDef",), ["shear_deformation"])
    add("Wall_Peak_Curvature", walls, ("Curvature",), ["curvature_1_per_m"])
    panels = defaultdict(list)
    for tag in walls:
        count = 0
        while count < 40 and ops.eleResponse(tag, "RCPanel", count + 1, "panel_strain"):
            count += 1
        if count:
            panels[count].append(tag)
        elif gaps is not None:
            gaps.append(dict(tags=[tag], request=["RCPanel", 1, "panel_strain"], expected=3, returned=0))
    for count, tags in sorted(panels.items()):
        for number in range(1, count + 1):
            edge = "First" if number == 1 else "Last" if number == count else str(number)
            for quantity in ("strain", "stress"):
                add(f"Wall_Peak_{edge}_Panel_{quantity.title()}_{count}", tags, ("RCPanel", number, f"panel_{quantity}"),
                    [f"{quantity}_{c}" for c in ("horizontal", "vertical", "shear")])
            for quantity, request, part in (("SteelX", "strain_stress_steelX", "steel"),
                                            ("SteelY", "strain_stress_steelY", "steel"), ("Strut1", "strain_stress_concrete1", "concrete"),
                                            ("Strut2", "strain_stress_concrete2", "concrete")):
                add(f"Wall_Peak_{edge}_Panel_{quantity}_{count}", tags, ("RCPanel", number, request), [f"{part}_strain", f"{part}_stress_kN_m2"])
    return plan


def _brace_fibres(add, tags, braces):
    """Midspan force and fibres of the braces that can buckle, one set of files for every section size."""
    sizes = defaultdict(list)
    for tag in tags:
        if tag in braces:
            sizes[braces[tag]["width_m"], braces[tag]["wall_m"], tuple(braces[tag].get("ribs_m") or ()), bool(braces[tag].get("round"))].append(tag)
    if sizes:
        add("Brace_Peak_Midspan_Force", [t for t in tags if t in braces], ("section", 3, "force"), ["N_tension_positive_kN", "Mz_kNm", "My_kNm", "T_kNm"])
    for number, ((width, wall, ribs, is_round), own) in enumerate(sizes.items(), 1):
        corner = (width - wall) / 2
        places = [("Tube", y * corner, z * corner, name) for y, z, name in CORNERS]
        if is_round:    # the four ends of the two axes, because a round tube has no corners
            places = [("Tube", y * corner, z * corner, name) for (y, z), name in zip(((1, 0), (-1, 0), (0, 1), (0, -1)), (c[2] for c in CORNERS))]
        if ribs:
            tip = width / 2 + ribs[0]
            places += [("Rib", y * tip, z * tip, name) for (y, z), name in zip(((1, 0), (-1, 0), (0, 1), (0, -1)), (c[2] for c in CORNERS))]
        for part, y, z, name in places:
            add(f"Brace_Peak_{part}_Fibre_{name}_{number}", own, ("section", 3, "fiber", y, z, "stressStrain"), ["steel_stress_kN_m2", "steel_strain"])


class BracePeaks:
    """Smallest and largest force and extension of every brace with their times, from the values of every accepted step.

    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """

    def __init__(self, members):
        self.members = list(members)
        self.low = np.full((len(self.members), 2), np.inf)
        self.high, self.when = -self.low, np.full((2, *self.low.shape), np.nan)

    def add(self, time_s, values):
        """``values`` lists force and extension of one brace after the other."""
        now = np.asarray(values, float).reshape(-1, 2)
        self.when[0][now < self.low], self.when[1][now > self.high] = time_s, time_s
        self.low, self.high = np.fmin(self.low, now), np.fmax(self.high, now)

    def write(self, folder):
        with (Path(folder) / BRACE_PEAKS).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(("member", *(f"{q}{side}{end}" for q, unit in (("N", "_kN"), ("extension", "_m")) for side in ("_min", "_max") for end in (unit, "_time_s"))))
            for k, member in enumerate(self.members):
                writer.writerow((member, *(f"{v[k, q]:.7g}" for q in (0, 1) for v in (self.low, self.when[0], self.high, self.when[1]))))


class FullRecorders:
    """Start all recorders after gravity and sample the storey actions at every accepted step.

    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """

    def __init__(self, ops, payload, folder, *, wall_tags, supports, devices=(), hinges=None, braces=(), peaks=None,
                 bar_material=None, yield_strain=None, steel_report=None):
        self.ops, self.folder = ops, Path(folder)
        present = set(ops.getEleTags())
        frames = defaultdict(list)
        self.source = {}
        for tag, frame in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE):
            if tag in present:
                frames[frame["category"]].append(tag)
                self.source[tag] = str(frame["object"])
        self.devices = [int(d["tag"]) for d in devices]
        # ``wall_tags`` is a list of solver tags, or a mapping of the export's shell index to its tag.
        self.shells = {str(k): int(v) for k, v in wall_tags.items()} if isinstance(wall_tags, dict) else {}
        self.walls = sorted(set(self.shells.values() if self.shells else wall_tags) & present)
        self.plates = sorted(wall_steel_plates.placed(ops).values())
        self.hinges = {str(k): int(v) for k, v in (hinges or {}).items()}
        self.supports = [int(n) for n in supports]
        self.fibre_braces = {int(b["tag"]): b for b in braces}
        self.frames = dict(frames)
        floors = sorted(payload["diaphragms"], key=lambda f: f["master_xyz"][2])
        self.base = [float(payload["base_z_m"]), *(float(f["master_xyz"][2]) for f in floors[:-1])]
        self.origin = np.array(floors[0]["master_xyz"][:2], dtype=float)
        self._find_cuts(present)
        self.braces = self.frames.get("BRACE", [])
        self.slabs = [t for t in sorted(present - set(self.walls) - set(self.plates)) if ops.eleType(t).startswith("Shell")]
        self.unavailable = []
        self.native = native_plan(ops, self.frames, self.walls, bar_material, steel_report, self.slabs, gaps=self.unavailable, braces=self.fibre_braces,
                                  plates=self.plates)
        self.peaks = peaks or PeakRecorders(ops, folder)
        spare = max(0, len(self.native) - OPEN_FILES)
        small = {row["file"] for row in sorted(self.native, key=lambda r: len(r["tags"]))[:spare]}
        for row in self.native:
            self.peaks.add(row["file"], row["tags"], row["request"], yield_strain if "_Peak_Bar_" in row["file"] else None, read=row["file"] in small)
        self.time_s = 0.0
        self.streams, self.writers = [], {}
        storey = [f"S{k + 1}_{g}_{a}" for k in range(len(self.base)) for g in ("total", *GROUPS) for a in ACTIONS]
        self._open(STOREY, storey)
        self._open(COLUMNS, [f"C{self.source[t]}_S{k + 1}_N_kN" for t, k in self.column_cuts])
        self._open(REACTIONS, [f"N{n}_{c}" for n in self.supports for c in REACTION])
        if self.hinges:
            self._open(BEAMS, [f"L{name}_{q}" for name in self.hinges for q in ("V_kN", "slip_m")])
        if self.braces:
            self._open(BRACES, [f"B{self.source[t]}_{q}" for t in self.braces for q in ("N_kN", "extension_m")])
        self.brace_peaks = BracePeaks(self.source[t] for t in self.braces)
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
        kind.update(dict.fromkeys((*self.walls, *self.plates), "walls"))
        kind.update(dict.fromkeys(self.devices, "dampers"))
        level = np.array(self.base)
        xyz, self.storey_of, self.place_of = {}, {}, {}      # storey of the members, and of every element
        members = {t for tags in self.frames.values() for t in tags} | set(self.walls)
        terms, self.column_cuts, self.unread = [], [], []
        for tag in sorted(present):
            nodes = [int(n) for n in ops.eleNodes(tag)]
            for n in nodes:
                if n not in xyz:
                    xyz[n] = ops.nodeCoord(n)
            z = np.array([xyz[n][2] for n in nodes])
            # A beam and a slab belong to the storey below their floor.
            self.place_of[tag] = max(0, int(np.searchsorted(level, z.mean() - LEVEL_TOLERANCE_M, side="right")) - 1)
            if tag in members or ops.eleType(tag).startswith("Shell"):
                self.storey_of[tag] = self.place_of[tag]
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

    def storey_actions(self, shared=None):
        """Force of the structure below on the part above each storey cut, and the column axial forces.

        Moments are about the plan position of the first floor master, with undeformed node positions.
        """
        table = np.zeros((len(self.tags), 48))
        for k, tag in enumerate(self.tags):
            value = shared.get(tag) if shared is not None else None
            if value is None:
                value = _response(self.ops, tag, "globalForce", "globalForces", "forces")
            table[k, :len(value)] = value
        f = np.column_stack([table[self.rows, self.start + d] for d in range(6)])
        x, y = self.arm.T
        part = np.column_stack([f[:, 0], f[:, 1], f[:, 2], f[:, 3] + y * f[:, 2], f[:, 4] - x * f[:, 2],
                                f[:, 5] + x * f[:, 1] - y * f[:, 0]])
        out = np.zeros((len(self.base), len(GROUPS), len(ACTIONS)))
        np.add.at(out, (self.storey, self.group), part)
        return out, f[self.column_rows, 2]

    def sample(self, time_s, reactions_ready=False, *, shared=None):
        """Write one row per history file for the current accepted state.

        ``reactions_ready`` says that the static support reactions of this state are already calculated.
        """
        ops = self.ops
        state, axial = self.storey_actions(shared)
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
                REACTIONS: [ops.nodeReaction(n, d) for n in self.supports for d in range(1, 7)]}
        if self.hinges:
            rows[BEAMS] = [v for tag in self.hinges.values() for v in self._hinge(tag)]
        if self.braces:
            rows[BRACES] = [v for tag in self.braces for v in self._brace(tag)]
            self.brace_peaks.add(time_s, rows[BRACES])
        for name, values in rows.items():
            self.writers[name].writerow([f"{time_s:.15g}", *(f"{v:.10g}" for v in values)])
        self.samples += 1
        self.time_s = time_s
        if self.samples % 20 == 0:
            for stream in self.streams:
                stream.flush()
        self.peaks.sample()
        if self.samples % PART_SAMPLES == 0:
            _quietly(self.save)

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
            status=status, samples=self.samples, through_s=self.time_s, storey_base_z_m=self.base, origin_xy_m=self.origin.tolist(),
            unavailable_responses=self.unavailable, fibre_corner_yz={name: (y, z) for y, z, name in CORNERS},
            devices=self.devices, coupling_hinges=self.hinges,
            shell_elements=dict(slab=self.slabs, steel_plate=self.plates, wall=self.walls),
            slab_force_note="Use signed same-step nodal actions for cuts. DKGQ section transverse shear is unavailable.",
            gravity_storey_actions=dict(groups=GROUPS, actions=ACTIONS, values=self.gravity.tolist()),
            frame_tag_base=FRAME_SOLVER_TAG_BASE, storey_of=self.storey_of, wall_shell_tags=self.shells,
            unread_elements=self.unread, native=[dict(r, source=[self.source.get(t) for t in r["tags"]]) for r in self.native],
            histories=list(self.writers), units="kN, m, rad, s",
            sign="Storey forces are changes from gravity: the force of the structure below on the part above. N and column axial are positive in compression."))

    def save(self, restart=True):
        """Save the member and storey peaks up to now."""
        self.peaks.save(self.time_s, restart)
        if self.braces:
            self.brace_peaks.write(self.folder)
        with (self.folder / STOREY_PEAKS).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(("storey", "group", "action", "min", "min_time_s", "max", "max_time_s"))
            for index in np.ndindex(self.low.shape):
                s, g, a = index
                writer.writerow((s + 1, GROUPS[g], ACTIONS[a], self.low[index], self.when[0][index],
                                 self.high[index], self.when[1][index]))
        self._index("RECORDING" if restart else "COMPLETE")

    def close(self):
        """Save the peaks and close the files. Also called when a run stops early."""
        for stream in self.streams:
            stream.close()
        self.save(restart=False)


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
