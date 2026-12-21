"""Native M0–M6 histories at the two outrigger levels and all coupled openings.

[REF layout_native_record.py.md, layout_native_build.py, m6_direct_trial.py]
"""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

if __package__:
    from . import m6_direct_trial as direct
    from . import m6_member_history as members
    from . import m6_opening_history as openings
else:
    import m6_direct_trial as direct
    import m6_member_history as members
    import m6_opening_history as openings

# Counts at levels 13 and 25. Steel core diagonals and dampers use the same bays.
CORE = {"M0": 0, "M1": 20, "M2": 20, "M3": 20, "M4": 20, "M5": 20}
BELT = {"M3", "M4", "M5"}
DAMPED = {"M2", "M4"}
OPENINGS = {
    (f"Story{i}", bay) for i in range(1, 26) for bay in ("W21", "W22", "W37", "W42")
}
# Same-channel consistency tolerances from m6_opening_history.OpeningHistory._write.
FORCE_TOL_KN = 1e-8
SLIP_TOL_M = 1e-12
REL_TOL = 1e-10


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _member(op, model, mapping, links, e, frame, wall, columns, *, inverted=False):
    story, kind, obj, nodes = (
        e["storey_number"],
        e["category"],
        e["etabs_object"],
        e["node_tags"],
    )
    tags = mapping["FRAME:" + obj]
    _require(
        frame["category"] == kind and frame["nodes"] == nodes and len(tags) == 1,
        f"Changed frame {obj}",
    )
    tag = tags[0]
    a, b = (model["nodes"][str(n)] for n in nodes)
    axis, bay = members._bay(story, a, b)
    _require((axis == "Z") == (kind == "COLUMN"), "Incorrect member family")
    role, core_end = "COLUMN", None
    if kind == "BRACE":
        _require(
            frame["hinged_brace"] and frame["release_i"] and frame["release_j"],
            f"Unreleased brace {obj}",
        )
        core = set(nodes) & wall
        role = "CT" if story == 25 else ("CO" if core else "BT")
        if core:
            _require(
                len(core) == len(set(nodes) & columns) == 1,
                "Invalid outrigger endpoints",
            )
            core_end = "i" if nodes[0] in core else "j"
        else:
            _require(set(nodes) <= columns, "Invalid perimeter endpoints")
        if obj in links:
            link = links[obj]
            group = ("CD" if story == 13 else "EF")["XY".index(axis)]
            _require(
                core
                and (role == "CO" or (inverted and role == "CT"))
                and link["level"] == story
                and link["parent_nodes" if inverted else "nodes"] == nodes
                and link["tag"] == link["solver_tag"] == tag
                and (link["axis"], link["bay"], link["group"]) == (axis, bay, group),
                f"Changed native FVD {obj}",
            )
            if inverted:
                apex = model["nodes"][str(link["node_j"])]
                _require(
                    link["nodes"] == [nodes[0], link["node_j"]]
                    and link["node_i"] == nodes[0]
                    and math.dist(apex, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[2]])
                    < 1e-7,
                    f"Changed beam midpoint at {tag}",
                )
                nodes, b = link["nodes"], apex
                core_end = "i" if nodes[0] in wall else None
            kind = "FVD"
    if op is not None:
        _require(
            op.eleType(tag) == members.NATIVE[kind]
            and list(op.eleNodes(tag)) == nodes
            and all(
                math.dist(op.nodeCoord(n), xyz) < 1e-8 for n, xyz in zip(nodes, (a, b))
            ),
            f"Native member mismatch at {tag}",
        )
    return {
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


def inventory(folder, mapping, scope, devices, op=None):
    """Resolve every native brace and FVD, plus the same 36 columns in every case."""
    layout = scope["layout"]
    inverted = scope.get("device_layout") == "Inverted"
    _require(
        inverted == (devices.get("configuration") == "Inverted"),
        "Inconsistent device geometry",
    )
    if inverted:
        _require(
            layout in ("M2", "M4", "M6")
            and scope["selection_sha256"] == devices["selection_sha256"]
            and _digest(folder / "Native_Device_Assignment.json")
            == scope["device_assignment_sha256"],
            "Changed inverted V assignment",
        )
    links = {e["source_frame"]: e for e in devices["links"]}
    _require(
        (layout in CORE or (layout == "M6" and inverted))
        and devices["layout"] == layout
        and scope["model_sha256"] == devices["model_sha256"]
        and len(links)
        == len(devices["links"])
        == devices["active"]
        == (40 if layout == "M6" else 20 if layout in DAMPED else 0)
        and sorted(e["solver_tag"] for e in links.values())
        == sorted(scope["active_fvd_tags"]),
        "Wrong layout or native device assignment",
    )
    model = members._geometry(folder / members.MODEL, scope["model_sha256"])
    frames = {
        e["object"]: e for e in model["frames"] if e["category"] in ("COLUMN", "BRACE")
    }
    elements = json.loads((folder / members.CONNECTIVITY).read_bytes())["elements"]
    rows = []
    for story in (13, 25):
        level = [e for e in elements if e["storey_number"] == story]
        wall = {
            n for e in level if e["category"] == "SHEAR WALL" for n in e["node_tags"]
        }
        columns = {
            n for e in level if e["category"] == "COLUMN" for n in e["node_tags"]
        }
        _require(
            len(columns) == 36 and wall and wall.isdisjoint(columns),
            "Ambiguous transfer nodes",
        )
        current = [
            _member(
                op,
                model,
                mapping,
                links,
                e,
                frames[e["etabs_object"]],
                wall,
                columns,
                inverted=inverted,
            )
            for e in level
            if e["category"] in ("COLUMN", "BRACE")
        ]
        core = (
            20
            if layout == "M6"
            else CORE[layout]
            if story == 13
            else (20 if layout == "M5" else 0)
        )
        belt = (
            36
            if layout == "M6" or (layout in BELT if story == 13 else layout == "M5")
            else 0
        )
        _require(
            len(current) == 18 + core + belt
            and sum(e["role"] == "COLUMN" for e in current) == 18
            and sum(e["core_end"] is not None or e["kind"] == "FVD" for e in current)
            == core,
            f"Incomplete {layout} level {story}",
        )
        rows.extend(current)
    _require(
        len({m["tag"] for m in rows})
        == len(rows)
        == len({m["source_frame"] for m in rows})
        and {m["source_frame"] for m in rows if m["kind"] != "COLUMN"}
        == {obj for obj, e in frames.items() if e["category"] == "BRACE"}
        and {m["source_frame"] for m in rows if m["kind"] == "FVD"} == links.keys()
        and (
            not links
            or all(
                Counter(r["axis"] for r in links.values() if r["level"] == story)
                == {"X": 8, "Y": 12}
                for story in ((13, 25) if layout == "M6" else (13,))
            )
        ),
        "Duplicate or missing mapped members",
    )
    return {
        "model_sha256": scope["model_sha256"],
        "orientation": scope["orientation"],
        "layout": layout,
        "qualification": "DEMAND_ONLY",
        "sign_convention": "UNVERIFIED",
        "members": sorted(rows, key=lambda m: m["tag"]),
    }


class _BalancedSprings:
    """Read each accepted material response once and check both vertical end actions.

    [REF components/model/lintel_beam_hinge.py::build_lintel_beam_hinges]
    The first material acts in global direction 3 of a six-DOF zeroLength.
    """

    def __init__(self, op, headers):
        self.op = op
        self.ends = {tag: (i, j) for _, _, tag, i, j in headers.values()}
        _require(
            len(self.ends) == len(headers) == len(OPENINGS)
            and {(story, bay) for story, bay, *_ in headers.values()} == OPENINGS,
            "Incomplete or duplicated spring inventory",
        )

    def eleResponse(self, tag, *query):
        """Check the native channels before OpeningHistory writes the whole time block."""
        if query != ("material", 1, "stressStrainTangent"):
            raise ValueError(f"Unexpected spring response request at {tag}")
        op = self.op
        i, j = self.ends[tag]
        values = op.eleResponse(tag, *query)
        end = op.eleForce(tag)
        if values is None or len(values) != 3 or end is None or len(end) != 12:
            raise ValueError(f"Incomplete spring response at {tag}")
        shear, slip, _ = values
        delta = op.nodeDisp(j, 3) - op.nodeDisp(i, 3)
        if not (
            math.isfinite(shear)
            and math.isfinite(slip)
            and math.isclose(end[2], -end[8], rel_tol=REL_TOL, abs_tol=FORCE_TOL_KN)
            and math.isclose(end[8], shear, rel_tol=REL_TOL, abs_tol=FORCE_TOL_KN)
            and math.isclose(end[2], -shear, rel_tol=REL_TOL, abs_tol=FORCE_TOL_KN)
            and math.isclose(delta, slip, rel_tol=REL_TOL, abs_tol=SLIP_TOL_M)
        ):
            raise ValueError(
                f"Spring {tag} at {op.getTime():.12g} s failed the end check. "
                f"Fz_i={end[2]}, Fz_j={end[8]}, shear={shear} kN. "
                f"Uz_j-Uz_i={delta}, slip={slip} m."
            )
        return values


class _Openings(openings.OpeningHistory):
    def __init__(self, op, folder, mapping, scope):
        self.op, self.path, self.clock = op, folder / openings.HISTORY_FILE, 0.0
        self.with_tangent = True
        self.headers, self.previous = {}, {}
        path = folder / f"{scope['layout']}_Coupling_Research_Demand.json"
        demand = json.loads(path.read_bytes())
        _require(
            demand["header_attachment"] == "SHARED_NODES"
            and demand["model_data_sha256"] == scope["model_sha256"]
            and _digest(path) == scope["input_sha256"]
            and len(demand["lintels"]) == len(OPENINGS),
            "Missing or changed coupling demand",
        )
        for r in demand["lintels"]:
            obj = r["object"]
            tags = [
                t
                for t in mapping["AREA:" + obj]
                if op.eleType(t).lower() == "zerolength"
            ]
            _require(
                len(tags) == 1 and obj not in self.headers, f"Ambiguous spring at {obj}"
            )
            tag = tags[0]
            i, j = op.eleNodes(tag)
            _require(
                i != j and op.nodeCoord(i) == op.nodeCoord(j),
                f"Invalid spring endpoints at {obj}",
            )
            self.headers[obj] = (r["story"], r["bay"], tag, i, j)
        checked = _BalancedSprings(op, self.headers)
        self._write(0.0)
        # The shared sampler checks gravity. Wrap only the dynamic queries.
        self.op = checked


class _Members(members.MemberHistory):
    def __init__(self, op, folder, index):
        self.op, self.path, self.clock = op, folder / members.HISTORY_FILE, 0.0
        self.keys = [tuple(m[k] for k in members.KEYS) for m in index["members"]]
        with (folder / members.INDEX_FILE).open("x", encoding="utf-8") as f:
            json.dump(index, f, allow_nan=False, indent=2)
        self._write(0.0)


def _register_balance(trial):
    trial.update(
        layout_recorder_sha256=_digest(Path(__file__)),
        opening_balance={
            "springs_per_state": len(OPENINGS),
            "coverage": "gravity and every accepted subdivision",
            "sign": "Fz_j = -Fz_i = shear, Uz_j - Uz_i = slip",
            "force_abs_tol_kN": FORCE_TOL_KN,
            "slip_abs_tol_m": SLIP_TOL_M,
            "rel_tol": REL_TOL,
        },
    )


def _check_start(ops, attempt, trial):
    for name in (members.INDEX_FILE, members.HISTORY_FILE, openings.HISTORY_FILE):
        if (attempt / name).exists():
            raise FileExistsError(attempt / name)
    _require(
        _digest(Path(__file__)) == trial["layout_recorder_sha256"],
        "Changed layout recorder source",
    )
    _require(ops.getTime() == 0.0, "Expected gravity clock")


def _check_clock(time_s, hinges, frames):
    _require(
        math.isfinite(time_s)
        and time_s == frames.op.getTime()
        and time_s > hinges.clock == frames.clock,
        "Native history clock",
    )


def m6_recorder(h, trial):
    """Keep the M6 direct gauges and extend spring checks past gravity."""
    _require(
        trial["scope"] == "M6" and Path(members.MAPPING).name == h.MAP_FILE,
        "Unexpected M6 recorder scope",
    )
    _register_balance(trial)
    base = direct.direct_recorder(h, trial)

    class M6Recorder(base):
        def __init__(self, ops, attempt, *args, **kwargs):
            _check_start(ops, attempt, trial)
            super().__init__(ops, attempt, *args, **kwargs)
            hinges = self._direct_openings
            _require(hinges.with_tangent, "Expected signed M6 material responses")
            hinges.op = _BalancedSprings(ops, hinges.headers)

        def record(self, time_s):
            _check_clock(time_s, self._direct_openings, self._direct_members)
            super().record(time_s)

    return M6Recorder


def recorder(h, trial):
    """Return a subclass for driver.run with gauge_start_s=0.0."""
    layout = trial["scope"]
    _require(
        (
            layout in CORE
            or (layout == "M6" and trial.get("device_layout") == "Inverted")
        )
        and Path(members.MAPPING).name == h.MAP_FILE,
        "Unexpected native recorder scope",
    )
    sources = {
        "member_recorder_sha256": Path(members.__file__),
        "opening_recorder_sha256": Path(openings.__file__),
    }
    _require(
        all(
            p.resolve().parent == Path(__file__).resolve().parent
            for p in sources.values()
        ),
        "Wrong recorder source",
    )
    _register_balance(trial)
    trial.update(
        member_history_file=members.HISTORY_FILE,
        member_index_file=members.INDEX_FILE,
        opening_history_file=openings.HISTORY_FILE,
        **{key: _digest(p) for key, p in sources.items()},
    )

    class LayoutRecorder(h.GridRecorder):
        def __init__(self, ops, attempt, status, prior, **kwargs):
            _check_start(ops, attempt, trial)
            _require(
                all(_digest(p) == trial[key] for key, p in sources.items()),
                "Changed recorder source",
            )
            assembly = json.loads(
                (attempt / "Native_Assembly_And_Gravity.json").read_bytes()
            )
            scope = assembly["scope"]
            _require(
                scope["layout"] == layout
                and scope.get("device_layout") == trial.get("device_layout")
                and scope.get("selection_sha256") == trial.get("selection_sha256")
                and scope["orientation"] in ("XY", "YX")
                and assembly["gravity"]["gravity_frozen"] is True
                and scope["header_attachment"] == "SHARED_NODES"
                and status["model_sha256"] == scope["model_sha256"]
                and status["physical_supports"] == scope["physical_supports"]
                and len(scope["physical_supports"])
                == len(set(scope["physical_supports"]))
                == 32
                and status["rayleigh_calibration"]["active_fvd_tags"]
                == scope["active_fvd_tags"],
                "Wrong gravity state or layout",
            )
            mapping = json.loads((attempt / members.MAPPING).read_bytes())
            devices = json.loads(
                (attempt / "Native_Device_Assignment.json").read_bytes()
            )
            index = inventory(attempt, mapping, scope, devices, ops)
            super().__init__(ops, attempt, status, prior, **kwargs)
            _require(
                getattr(self, "opening_history", None) is None,
                "Duplicate opening history",
            )
            self._direct_openings = _Openings(ops, attempt, mapping, scope)
            self._direct_members = _Members(ops, attempt, index)

        def record(self, time_s):
            _check_clock(time_s, self._direct_openings, self._direct_members)
            super().record(time_s)
            self._direct_openings.record(time_s)
            self._direct_members.record(time_s)

    return LayoutRecorder
