"""Read native M6 members at gravity and each accepted Direct increment.

[REF m6_level_layout.py bay, components/sections/brace_lot_plan.py]
[REF components/nonlinear_time_history/component_response.py]
"""

import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

HISTORY_FILE = "Member_History.csv"
INDEX_FILE = "Member_Index.json"
MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
MAPPING = "model/OpenSees_Complete_Element_Map_V118.json"
CONNECTIVITY = "model/OpenSees_Element_Connectivity.json"
KEYS = ("story", "kind", "bay", "tag", "node_i", "node_j")
CHANNELS = ("axial_kN", "extension_m", "Fx_j_kN", "Fy_j_kN", "Fz_j_kN")
FIELDS = ("time_s", *KEYS, *CHANNELS)
NATIVE = {"COLUMN": "ForceBeamColumn3d", "BRACE": "CorotTruss", "FVD": "TwoNodeLink"}
# Keep the solver callback independent of UI and layout-report imports.
X = dict(zip(range(-6, 31, 6), "ABCDFGH"))
Y = dict(zip(range(0, 19, 6), "2345"))


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _read(path):
    return json.loads(path.read_bytes())


def _geometry(path, expected):
    """The compact Direct V118 export stores the nodes and frames before the shells."""
    with path.open("rb") as f:
        _require(
            hashlib.file_digest(f, "sha256").hexdigest() == expected,
            "Changed M6 member model",
        )
        f.seek(0)
        first, mark, _ = f.read(4 * 1024**2).partition(b',"shells":')
        _require(mark, "Missing compact M6 frame prefix")
        return json.loads(first + b"}")


def _bay(story, a, b):
    x, y, z = a
    u, v, w = b
    _require(
        x in X
        and u in X
        and y in Y
        and v in Y
        and abs(z - (story - 1) * 3.8) < 1e-6
        and abs(w - story * 3.8) < 1e-6,
        "M6 member off grid",
    )
    if x == u and y == v:
        return "Z", X[x] + Y[y]
    _require(sorted((abs(x - u), abs(y - v))) == [0, 6], "Invalid diagonal chord")
    if y == v:
        return "X", Y[y] + "-" + X[min(x, u)] + X[max(x, u)]
    return "Y", X[x] + "-" + Y[min(y, v)] + Y[max(y, v)]


def inventory(folder, mapping, op=None):
    """Resolve the two physical levels to assembled solver tags, never export tags."""
    assembly = _read(folder / "Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    devices = _read(folder / "Native_Device_Assignment.json")
    links = {r["source_frame"]: r for r in devices["links"]}
    _require(
        scope["layout"] == devices["layout"] == "M6"
        and assembly["gravity"]["gravity_frozen"] is True
        and scope["header_attachment"] == "SHARED_NODES"
        and scope["orientation"] in ("XY", "YX")
        and scope["model_sha256"] == devices["model_sha256"]
        and len(links) == len(devices["links"]) == devices["active"] == 40
        and sorted(r["solver_tag"] for r in links.values())
        == sorted(scope["active_fvd_tags"]),
        "Unexpected M6 gravity or FVD assignment",
    )
    model = _geometry(folder / MODEL, scope["model_sha256"])
    frames = {
        e["object"]: e for e in model["frames"] if e["category"] in ("COLUMN", "BRACE")
    }
    con = _read(folder / CONNECTIVITY)["elements"]
    members = []
    counts = Counter()
    for story in (13, 25):
        level = [e for e in con if e["storey_number"] == story]
        wall = {
            n for e in level if e["category"] == "SHEAR WALL" for n in e["node_tags"]
        }
        columns = {
            n for e in level if e["category"] == "COLUMN" for n in e["node_tags"]
        }
        _require(
            len(columns) == 36 and wall.isdisjoint(columns), "Ambiguous transfer nodes"
        )
        for e in level:
            kind = e["category"]
            if kind not in ("COLUMN", "BRACE"):
                continue
            obj = e["etabs_object"]
            frame = frames[obj]
            nodes = e["node_tags"]
            tags = mapping["FRAME:" + obj]
            _require(
                frame["category"] == kind
                and frame["nodes"] == nodes
                and len(tags) == 1,
                "Changed member mapping",
            )
            tag = tags[0]
            a, b = (model["nodes"][str(n)] for n in nodes)
            axis, bay = _bay(story, a, b)
            _require(
                (axis == "Z") == (kind == "COLUMN"), "Member family and axis differ"
            )
            core_end = None
            role = "COLUMN"
            if kind == "BRACE":
                _require(
                    frame["hinged_brace"] and frame["release_i"] and frame["release_j"],
                    "Unreleased M6 brace",
                )
                core = set(nodes) & wall
                role = "CT" if story == 25 else ("CO" if core else "BT")
                if core:
                    link = links.get(obj)
                    group = ("CD" if story == 13 else "EF")["XY".index(axis)]
                    _require(
                        len(core) == len(set(nodes) & columns) == 1
                        and link
                        and link["level"] == story
                        and link["nodes"] == nodes
                        and link["solver_tag"] == link["tag"] == tag
                        and (link["axis"], link["bay"], link["group"])
                        == (axis, bay, group),
                        "Changed core to column FVD",
                    )
                    core_end = "i" if nodes[0] in core else "j"
                    kind = "FVD"
                else:
                    _require(
                        set(nodes) <= columns and obj not in links,
                        "Misplaced steel brace",
                    )
            if op is not None:
                _require(
                    op.eleType(tag) == NATIVE[kind]
                    and list(op.eleNodes(tag)) == nodes
                    and all(
                        math.dist(op.nodeCoord(n), xyz) < 1e-8
                        for n, xyz in zip(nodes, (a, b))
                    ),
                    f"M6 native member mismatch at {tag}",
                )
            counts[story, kind] += 1
            members.append(
                {
                    "story": story,
                    "kind": kind,
                    "bay": bay,
                    "tag": tag,
                    "node_i": nodes[0],
                    "node_j": nodes[1],
                    "source_frame": obj,
                    "role": role,
                    "core_end": core_end,
                    "xyz_i": a,
                    "xyz_j": b,
                }
            )
        _require(
            (counts[story, "FVD"], counts[story, "BRACE"], counts[story, "COLUMN"])
            == (20, 36, 18),
            "Incomplete truss level",
        )
    _require(
        len({m["tag"] for m in members}) == 148
        and {m["source_frame"] for m in members if m["kind"] == "FVD"} == links.keys(),
        "Duplicate or missing members",
    )
    return {
        "model_sha256": scope["model_sha256"],
        "orientation": scope["orientation"],
        "qualification": "DEMAND_ONLY",
        "sign_convention": "UNVERIFIED",
        "members": sorted(members, key=lambda m: m["tag"]),
    }


def sample(op, tag, kind):
    """Signed basic extension and axial force, with global resisting force at j."""
    q = op.eleResponse(tag, "basicForce")
    u = op.eleResponse(tag, "basicDeformation")
    f = op.eleForce(tag)
    size = 6 if kind == "COLUMN" else 1
    if not (
        q
        and u
        and f
        and len(q) == len(u) == size
        and len(f) == 12
        and math.isfinite(q[0])
        and math.isfinite(u[0])
        and all(map(math.isfinite, f))
    ):
        raise ValueError(f"Invalid native member response at {tag}")
    return q[0], u[0], f[6], f[7], f[8]


class MemberHistory:
    """Append a complete sample after all queries succeed. Never advance the domain."""

    def __init__(self, op, directory, mapping):
        self.op = op
        self.path = directory / HISTORY_FILE
        self.clock = 0.0
        metadata = directory / INDEX_FILE
        if self.path.exists() or metadata.exists():
            raise FileExistsError("M6 member history already exists")
        index = inventory(directory, mapping, op)
        self.keys = [tuple(m[k] for k in KEYS) for m in index["members"]]
        with metadata.open("x", encoding="utf-8") as f:
            json.dump(index, f, allow_nan=False, indent=2)
        self._write(0.0)

    def _write(self, t):
        _require(t == self.op.getTime(), "Member history native clock")
        rows = [(t, *key, *sample(self.op, key[3], key[1])) for key in self.keys]
        with self.path.open("x" if t == 0 else "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if t == 0:
                writer.writerow(FIELDS)
            writer.writerows(rows)

    def record(self, time_s):
        _require(math.isfinite(time_s) and time_s > self.clock, "Member history clock")
        self._write(time_s)
        self.clock = time_s


def _blocks(stream, keys, times):
    """Consume one complete member block per accepted state, leaving a live tail alone."""
    _require(
        stream.readline().rstrip("\r\n") == ",".join(FIELDS),
        "Unexpected member history header",
    )
    labels = [list(map(str, key)) for key in keys]
    for t in times:
        block = []
        for label in labels:
            line = stream.readline()
            parts = line.rstrip("\r\n").split(",")
            _require(
                line.endswith("\n")
                and len(parts) == len(FIELDS)
                and parts[1:7] == label
                and abs(float(parts[0]) - t) < 1e-9,
                f"Missing or invalid member history at {t:g} s",
            )
            values = tuple(map(float, parts[7:]))
            _require(all(map(math.isfinite, values)), "Nonfinite member response")
            block.append(values)
        yield t, block


def _verified_index(folder):
    index = inventory(folder, _read(folder / MAPPING))
    _require(index == _read(folder / INDEX_FILE), "Changed member index")
    return index


def validate_prefix(folder, clock):
    """Cold preflight. Read only one member block at a time and reject extra rows."""
    members = _verified_index(folder)["members"]
    keys = [tuple(m[k] for k in KEYS) for m in members]
    with (folder / HISTORY_FILE).open(encoding="utf-8") as f:
        for _ in _blocks(f, keys, clock):
            pass
        extra = f.readline()
        _require(
            not extra.endswith("\n")
            or float(extra.split(",", 1)[0]) > clock[-1] + 1e-8,
            "Extra member rows",
        )


def read_members(folder: Path, end: float):
    """Read through a known committed time for live plotting, including the preload."""
    if __package__:
        from .m6_committed_summary import rows
        from .m6_device_records import _clock
    else:
        from m6_committed_summary import rows
        from m6_device_records import _clock
    folder = Path(folder)
    p = _read(folder / "Progress.json")
    assembly = _read(folder / "Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    trial = p.get("step_trial")
    _require(
        p["scope"] == scope
        and p["layout"] == "M6"
        and scope["orientation"] == p["orientation"] == folder.name[:2]
        and scope["motion"]["event"] == "Kobe"
        and scope["motion"]["runtime_dt_s"] == 0.01
        and isinstance(trial, dict)
        and trial == assembly.get("step_trial")
        and trial.get("member_history_file") == HISTORY_FILE
        and trial.get("member_index_file") == INDEX_FILE
        and re.fullmatch("[a-f0-9]{64}", str(trial.get("member_recorder_sha256", "")))
        and p["target_s"] == 40.94
        and math.isfinite(end)
        and 0 <= end <= p["accepted_s"] + 1e-9 <= 40.94 + 2e-9,
        "Expected committed M6 member prefix",
    )
    index = _verified_index(folder)
    members = index["members"]
    keys = [tuple(m[k] for k in KEYS) for m in members]
    series = []
    for m in members:
        m.update({k: [] for k in CHANNELS})
        series.append([m[k] for k in CHANNELS])
    times = []
    with (
        (folder / "Committed_Iterations.csv").open(encoding="utf-8-sig") as steps,
        (folder / HISTORY_FILE).open() as history,
    ):
        for t, block in _blocks(history, keys, _clock(rows(steps), p, end)):
            times.append(t)
            for arrays, values in zip(series, block):
                for a, v in zip(arrays, values):
                    a.append(v)
    return dict(**index, time_s=times, end_s=times[-1])
