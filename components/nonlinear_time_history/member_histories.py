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
from components.model import beam_axial_release

DATA = "Member_History.f32"
INDEX = "Member_History_Index.json"
STEP_S = 0.02
TURNS = ("theta_z_I", "theta_z_J", "theta_y_I", "theta_y_J")
# (response, positions in the response, names). Shear, torsion and axial force are the same at both ends of a member.
FORCES = ("localForce",), (6, 1, 2, 9, 4, 5, 10, 11), ("N", "VY", "VZ", "T", "MY_I", "MZ_I", "MY_J", "MZ_J")
SECTIONS = {end: (("section", number, "deformation"), (0, 1, 2), (f"EPS_{end}", f"KZ_{end}", f"KY_{end}")) for number, end in ((1, "I"), (5, "J"))}
FRAME = {"BEAM": (FORCES, (("chordRotation",), (1, 2, 3, 4), TURNS), *SECTIONS.values()),
         "COLUMN": (FORCES, (("chordRotation",), (1, 2, 3, 4), TURNS), *SECTIONS.values()),
         "BRACE": (FORCES, (("section", 3, "deformation"), (0, 1, 2), ("EPS_MID", "KZ_MID", "KY_MID")))}
PIER = ("V_kN", "N_kN", "M_kNm", "V_OUT_kN", "M_OUT_kNm", "T_kNm")
# The parts of the pier forces in the steel plate: V_kN, N_kN, M_kNm, V_OUT_kN, M_OUT_kNm and T_kNm
PLATE = ("V_PLATE_kN", "N_PLATE_kN", "M_PLATE_kNm", "V_OUT_PLATE_kN", "M_OUT_PLATE_kNm", "T_PLATE_kNm")
COUPLING = ("V_kN", "N_kN", "V_OUT_kN", "T_kNm", "M_kNm", "M_OUT_kNm", "slip_m")


class MemberHistories:
    """Sample the members of an assembled model into one binary file.

    ``frames`` maps a category to solver tags, ``source`` a tag to its member name. ``piers`` is the pier-force
    sampler of the run, whose last forces are stored beside the members. ``hinges`` maps a coupling beam to its
    mid-span hinge. An ``elastic`` model saves the forces of its frames and no section strains.
    [REF docs/source/components/nonlinear_time_history/member_histories.py.md]
    """

    def __init__(self, ops, folder, *, frames, walls=(), source=None, piers=None, hinges=None, elastic=False, step_s=STEP_S):
        self.ops, self.folder, self.piers, self.step = ops, Path(folder), piers, float(step_s)
        self.calls, self.groups, self.scale, at = [], [], [], 0
        source = source or {}
        plan = [(c, tag, self._parts(c, tag, parts, elastic)) for c, parts in FRAME.items() for tag in frames.get(c, ())]
        beams = self._coupling_beams(hinges or {})
        plan += [("COUPLING BEAM", tag, ((("localForce",), order, COUPLING[:6]), (("deformation",), (0,), COUPLING[6:]))) for tag, order, _ in beams]
        source = {**source, **{int(tag): str(name) for name, tag in (hinges or {}).items()}}
        panels = {tag: self._panels(tag) for tag in walls}
        plan += [("WALL", tag, ((("RCPanel", 1, "panel_strain"), (1,), ("first_vertical_strain",)),
                                (("RCPanel", count, "panel_strain"), (1,), ("last_vertical_strain",)),
                                (("Curvature",), (0,), ("curvature",)), (("ShearDef",), (0,), ("shear_deformation",)),
                                (("RCPanel", 1, "panel_stress"), (1,), ("first_vertical_stress",)),
                                (("RCPanel", count, "panel_stress"), (1,), ("last_vertical_stress",))))
                 for tag, count in panels.items() if count]
        for category, tag, parts in plan:
            names = []
            for request, places, channels, *scale in parts:
                if len(ops.eleResponse(tag, *request) or ()) <= max(places):
                    raise ValueError(f"Element {tag} does not return {request[0]}.")
                self.calls.append((tag, request, places))
                self.scale += [scale[0] if scale else 1.] * len(places)
                names += channels
            if not self.groups or self.groups[-1]["category"] != category:
                self.groups.append(dict(category=category, channels=names, first=at, members=[]))
            elif self.groups[-1]["channels"] != names:
                raise ValueError(f"Mixed history channels for {category} at element {tag}. Check element types.")
            self.groups[-1]["members"].append(source.get(tag, str(tag)))
            self.groups[-1].setdefault("tags", []).append(int(tag))
            at += len(names)
        for group in self.groups:
            if group["category"] == "COUPLING BEAM":
                group["length_m"] = [length for *_, length in beams]
        if piers is not None:
            channels = [*PIER, *(PLATE if piers.plates else ())]
            self.groups.append(dict(category="PIER", channels=channels, first=at,
                                    members=[f"{c['pier']}@{c['z_m']:g}" for c in piers.cuts]))
            at += len(channels) * len(piers.cuts)
        self.width, self.samples, self.next = at, 0, -np.inf
        self.stream = (self.folder / DATA).open("wb")
        atomic_json(self.folder / INDEX, dict(
            data=DATA, columns=1 + at, first_column="time_s", number="float32, little endian, one row per sample", step_s=self.step,
            groups=self.groups, units="kN, m, rad, s",
            sign="Pier N is positive in compression. Frame N is positive in tension; the other frame values are the OpenSees local end forces, "
                 "with VY, VZ, MY_I and MZ_I at end I and MY_J, MZ_J and T at end J. Coupling-beam forces are at mid-span: the end moment is M plus or minus V times half the length."))

    def _parts(self, category, tag, parts, elastic):
        """What this member can report. An axial bar has one force. A released beam also reports how much longer it became."""
        read = self.ops.eleResponse
        if not read(tag, "localForce"):
            return ((("axialForce",), (0,), ("N",)),)
        if elastic:
            return parts[:1]
        if category == "BEAM" and read(tag, "section", beam_axial_release.RELEASE_POINT, "deformation"):
            a, b = (np.array(self.ops.nodeCoord(n)) for n in self.ops.eleNodes(tag))
            scale = beam_axial_release.lengthening_factor(float(np.linalg.norm(b - a)))
            return (*parts, (("section", beam_axial_release.RELEASE_POINT, "deformation"), (0,), ("lengthening_m",), scale))
        return parts

    def _coupling_beams(self, hinges):
        """(hinge tag, positions of COUPLING in its local force, beam length) of every coupling beam."""
        ops, parts = self.ops, {}
        for tag in ops.getEleTags() if hinges else ():
            if ops.eleType(tag) == "ElasticTimoshenkoBeam3d":
                ends = [int(n) for n in ops.eleNodes(tag)]
                for node in ends:
                    parts.setdefault(node, []).append((tag, ends))
        out = []
        for tag in map(int, hinges.values()):
            span = np.zeros(3)
            for node in map(int, ops.eleNodes(tag)):        # each half can be several elements in a row
                used = set()
                while following := [v for v in parts.get(node, ()) if v[0] not in used]:
                    piece, ends = following[0]
                    a, b = (np.array(ops.nodeCoord(n)) for n in ends)
                    span += abs(b - a)
                    used.add(piece)
                    node = ends[1] if ends[0] == node else ends[0]
            # The hinge lists its springs as vertical, X, Y, about X, about Y, about Z.
            out.append((tag, (0, 1, 2, 3, 4, 5) if span[0] > span[1] else (0, 2, 1, 4, 3, 5), float(np.linalg.norm(span))))
        return out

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
        row = np.array(row)
        row[1:1 + len(self.scale)] *= self.scale
        row = row.astype("<f4")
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


REMOTE = "Member_History_GitHub.json"


def _restore_member_file(folder):
    """Restore only this recorder, validating both the ZIP and the local index."""
    import hashlib
    import re
    import shutil
    import tempfile
    import zipfile
    from urllib.request import urlopen

    def sha(file):
        with file.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    page = json.loads((folder / REMOTE).read_bytes())
    archive = page["archive"]
    if (not re.fullmatch(r"(?:window_\d\d_M[0-6]|full_Northridge_XY_M[0-6])\.zip", archive["name"])
            or archive["axis"] not in ("XY", "YX") or folder.name != archive["axis"]
            or sha(folder / INDEX) != page["index_sha256"]):
        raise ValueError("Member archive does not match this recorder index.")
    url = ("https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/"
           "depth650-records-20261227/" + archive["name"])
    if url != archive["url"] or shutil.disk_usage(folder).free < archive["bytes"] + page["bytes"] + 2**30:
        raise ValueError("Check the archive URL or free space before retrieving this history.")
    with tempfile.TemporaryDirectory(dir=folder) as work:
        data = Path(work) / DATA
        saved = Path(work) / "response.zip"
        with urlopen(url, timeout=180) as response, saved.open("xb") as stream:
            shutil.copyfileobj(response, stream, 1024 * 1024)
        if saved.stat().st_size != archive["bytes"] or sha(saved) != archive["sha256"]:
            raise ValueError("GitHub ZIP verification failed. Retry the download.")
        with zipfile.ZipFile(saved) as z:
            entry = z.getinfo("NONLINEAR_RC/" + archive["axis"] + "/" + DATA)
            if entry.file_size != page["bytes"]:
                raise ValueError("Unexpected recorder size.")
            with z.open(entry) as source, data.open("xb") as stream:
                shutil.copyfileobj(source, stream, 1024 * 1024)
        if sha(data) != page["sha256"]:
            raise ValueError("Member history checksum mismatch.")
        if not (folder / DATA).exists():
            data.rename(folder / DATA)


class SavedHistories:
    """Read the member histories of a finished, stopped or running run.

    [REF docs/source/components/nonlinear_time_history/member_histories.py.md]
    """

    def __init__(self, folder):
        folder = Path(folder)
        self.index = json.loads((folder / INDEX).read_text(encoding="utf-8"))
        if not (folder / DATA).exists() and (folder / REMOTE).is_file():
            _restore_member_file(folder)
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
