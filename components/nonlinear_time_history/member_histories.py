"""Time histories of every beam, column, wall element and pier of a nonlinear run, for hysteresis loops.

[REF docs/source/components/nonlinear_time_history/member_histories.py.md]

Values are sampled at accepted steps at least STEP_S apart and stored as 32-bit numbers in one file, one row per
sample. Peaks between two samples are in the envelope files. Units are kN, m, rad and s.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json

DATA = "Member_History.f32"
INDEX = "Member_History_Index.json"
STEP_S = 0.02
ENDS = ("MZ_I", "MZ_J", "MY_I", "MY_J")
TURNS = ("theta_z_I", "theta_z_J", "theta_y_I", "theta_y_J")
# category: (response, positions in the response, names)
FRAME = {"BEAM": ((("basicForce",), (3, 4), ENDS[2:]), (("chordRotation",), (3, 4), TURNS[2:])),
         "COLUMN": ((("basicForce",), (0, 1, 2, 3, 4), ("N", *ENDS)), (("chordRotation",), (1, 2, 3, 4), TURNS))}
PIER = ("V_kN", "N_kN", "M_kNm")


class MemberHistories:
    """Sample the members of an assembled model into one binary file.

    ``frames`` maps a category to solver tags, ``source`` a tag to its member name. ``piers`` is the pier-force
    sampler of the run, whose last forces are stored beside the members.
    [REF docs/source/components/nonlinear_time_history/member_histories.py.md]
    """

    def __init__(self, ops, folder, *, frames, walls=(), source=None, piers=None, step_s=STEP_S):
        self.ops, self.folder, self.piers, self.step = ops, Path(folder), piers, float(step_s)
        self.calls, self.groups, at = [], [], 0
        source = source or {}
        plan = [(c, tag, parts) for c, parts in FRAME.items() for tag in frames.get(c, ())]
        panels = {tag: self._panels(tag) for tag in walls}
        plan += [("WALL", tag, ((("RCPanel", 1, "panel_strain"), (1,), ("first_vertical_strain",)),
                                (("RCPanel", count, "panel_strain"), (1,), ("last_vertical_strain",)),
                                (("Curvature",), (0,), ("curvature",)), (("ShearDef",), (0,), ("shear_deformation",))))
                 for tag, count in panels.items() if count]
        for category, tag, parts in plan:
            names = []
            for request, places, channels in parts:
                if len(ops.eleResponse(tag, *request) or ()) <= max(places):
                    raise ValueError(f"Element {tag} does not return {request[0]}.")
                self.calls.append((tag, request, places))
                names += channels
            if not self.groups or self.groups[-1]["category"] != category:
                self.groups.append(dict(category=category, channels=names, first=at, members=[]))
            self.groups[-1]["members"].append(source.get(tag, str(tag)))
            self.groups[-1].setdefault("tags", []).append(int(tag))
            at += len(names)
        if piers is not None:
            self.groups.append(dict(category="PIER", channels=list(PIER), first=at,
                                    members=[f"{c['pier']}@{c['z_m']:g}" for c in piers.cuts]))
            at += 3 * len(piers.cuts)
        self.width, self.samples, self.next = at, 0, -np.inf
        self.stream = (self.folder / DATA).open("wb")
        atomic_json(self.folder / INDEX, dict(
            data=DATA, columns=1 + at, first_column="time_s", number="float32, little endian, one row per sample", step_s=self.step,
            groups=self.groups, units="kN, m, rad, s",
            sign="Pier N is positive in compression. Beam and column values are the basic forces and chord rotations of OpenSees."))

    def _panels(self, tag):
        count = 0
        while count < 40 and self.ops.eleResponse(tag, "RCPanel", count + 1, "panel_strain"):
            count += 1
        return count

    def sample(self, time_s):
        """Store the current accepted state when a sample is due."""
        if time_s < self.next - 1e-9:
            return False
        read, row = self.ops.eleResponse, [time_s]
        for tag, request, places in self.calls:
            value = read(tag, *request)
            row.extend([value[k] for k in places])
        if self.piers is not None:
            row.extend(self.piers.latest.ravel())
        row = np.array(row, dtype="<f4")
        if len(row) != 1 + self.width or not np.isfinite(row).all():
            raise ValueError(f"A member response is missing or not finite at {time_s:g} s.")
        self.stream.write(row.tobytes())
        self.samples += 1
        self.next = time_s + self.step
        if self.samples % 10 == 0:
            self.stream.flush()
        return True

    def close(self):
        self.stream.close()


class SavedHistories:
    """Read the member histories of a finished, stopped or running run.

    [REF docs/source/components/nonlinear_time_history/member_histories.py.md]
    """

    def __init__(self, folder):
        folder = Path(folder)
        self.index = json.loads((folder / INDEX).read_text(encoding="utf-8"))
        width = self.index["columns"]
        rows = (folder / DATA).stat().st_size // (4 * width)     # a row that is still being written is left out
        self.data = np.memmap(folder / DATA, dtype="<f4", mode="r", shape=(rows, width)) if rows else np.zeros((0, width), "<f4")
        self.time = np.array(self.data[:, 0])

    def group(self, category):
        """Member names, channel names and an array (sample, member, channel) of one category."""
        for g in self.index["groups"]:
            if g["category"] == category:
                count, size = len(g["members"]), len(g["channels"])
                first = 1 + g["first"]
                return g["members"], g["channels"], self.data[:, first:first + count * size].reshape(len(self.time), count, size)
        raise KeyError(category)

    def member(self, category, name):
        """{channel: history} of the first member with this name."""
        members, channels, data = self.group(category)
        return dict(zip(channels, np.array(data[:, members.index(name)]).T))
