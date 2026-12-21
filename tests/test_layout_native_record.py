"""Exercise the native layout recorder without building a tower."""

import csv
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_m6_member_history as fixture
from test_m6_member_history import write

from tools.kobe_recovery import layout_native_inverted as apex
from tools.kobe_recovery import layout_native_record as rec
from tools.kobe_recovery import m6_member_history as members
from tools.kobe_recovery import m6_opening_history as openings

tower = fixture.case


class Gauges:
    def __init__(self, ops, attempt, status, prior, **kwargs):
        self.times = []

    def record(self, t):
        self.times.append(t)


history = SimpleNamespace(
    GridRecorder=Gauges, MAP_FILE="OpenSees_Complete_Element_Map_V118.json"
)


def convert(tower, layout):
    """Derive each test inventory from the M6 geometry fixture."""
    folder, op, mapping = tower
    model = json.loads((folder / members.MODEL).read_bytes())
    con = json.loads((folder / members.CONNECTIVITY).read_bytes())["elements"]
    plan = json.loads((folder / "Native_Device_Assignment.json").read_bytes())
    assembly = json.loads((folder / "Native_Assembly_And_Gravity.json").read_bytes())
    core = {r["source_frame"] for r in plan["links"]}
    links = [
        r
        for r in plan["links"]
        if layout == "M6" or (r["level"] == 13 and layout in ("M2", "M4"))
    ]
    removed = set()
    for e in con:
        if e["category"] != "BRACE":
            continue
        obj = e["etabs_object"]
        if (
            layout == "M0"
            or (e["storey_number"] == 25 and layout not in ("M5", "M6"))
            or (obj not in core and layout in ("M1", "M2"))
        ):
            removed.add(obj)
            del mapping["FRAME:" + obj]
        elif not links:
            op.types[mapping["FRAME:" + obj][0]] = "CorotTruss"
    model["frames"] = [r for r in model["frames"] if r["object"] not in removed]
    write(folder / members.MODEL, model)
    sha = hashlib.sha256((folder / members.MODEL).read_bytes()).hexdigest()
    write(
        folder / members.CONNECTIVITY,
        {"elements": [r for r in con if r.get("etabs_object") not in removed]},
    )
    plan.update(model_sha256=sha, layout=layout, active=len(links), links=links)
    write(folder / "Native_Device_Assignment.json", plan)
    scope = assembly["scope"]
    supports = list(range(32))
    devices = [r["tag"] for r in links]
    scope.update(
        layout=layout,
        physical_supports=supports,
        active_fvd_tags=devices,
        model_sha256=sha,
    )
    lintels = []
    for s in range(1, 26):
        for bay in ("W21", "W22", "W37", "W42"):
            tag = 9000000 + len(lintels)
            obj = "829" if tag == 9000084 else str(len(lintels) + 500)
            lintels.append({"object": obj, "bay": bay, "story": f"Story{s}"})
            mapping["AREA:" + obj] = [tag]
            op.nodes[tag] = [tag * 2, tag * 2 + 1]
            op.coords[tag * 2] = op.coords[tag * 2 + 1] = [12.0, 6.0, s * 3.8]
            op.types[tag] = "ZeroLength"
    write(
        folder / f"{layout}_Coupling_Research_Demand.json",
        {
            "model_data_sha256": sha,
            "header_attachment": "SHARED_NODES",
            "lintels": lintels,
        },
    )
    scope["input_sha256"] = hashlib.sha256(
        (folder / f"{layout}_Coupling_Research_Demand.json").read_bytes()
    ).hexdigest()
    write(folder / "Native_Assembly_And_Gravity.json", assembly)
    write(folder / members.MAPPING, mapping)
    respond, forces = op.eleResponse, op.eleForce
    op.eleResponse = lambda tag, *q: (
        [5.0, op.now, 1000.0]
        if q == ("material", 1, "stressStrainTangent")
        else respond(tag, *q)
    )
    op.eleForce = lambda tag: (
        [0, 0, -5, 0, 0, 0, 0, 0, 5, 0, 0, 0] if tag >= 9000000 else forces(tag)
    )
    op.nodeDisp = lambda n, dof: op.now * (n % 2)
    return {
        "model_sha256": sha,
        "physical_supports": supports,
        "rayleigh_calibration": {"active_fvd_tags": devices},
    }


def recorder(trial):
    factory = rec.m6_recorder if trial["scope"] == "M6" else rec.recorder
    return factory(history, trial)


def _capture_device_commands(op):
    cards = {}

    def material(kind, tag, k, cd, alpha, gap):
        assert kind == "ViscousDamper" and gap == 0 and tag not in cards
        cards[tag] = (k, cd, alpha)

    def remove(kind, tag):
        assert kind == "element" and op.types.pop(tag) == "TwoNodeLink"
        del op.nodes[tag]

    def add(kind, tag, i, j, *args):
        assert kind == "twoNodeLink" and tag not in op.nodes
        assert args == ("-mat", 1900000 + tag, "-dir", 1)
        assert args[1] in cards
        op.nodes[tag] = [i, j]
        op.types[tag] = "TwoNodeLink"

    op.getEleTags = lambda: list(op.types)
    op.uniaxialMaterial, op.remove, op.element = material, remove, add
    return cards


@pytest.mark.parametrize(
    "layout,cd,steel", [("M2", 5800, 0), ("M4", 6400, 36), ("M6", 6200, 72)]
)
def test_inverted_installation_and_recording(tower, layout, cd, steel):
    folder, op, mapping = tower
    read = apex.design.read
    cards = _capture_device_commands(op)
    # Add two beam segments per apex to the unloaded fixture.
    tips = {}
    for row in read(folder / apex.ASSIGNMENT)["links"]:
        i, j = row["nodes"]
        a, b = op.nodeCoord(i), op.nodeCoord(j)
        xyz = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[2])
        mid = tips.setdefault(xyz, 70000 + len(tips))
        op.coords[mid] = xyz
        tag = 60000 + row["tag"]
        op.nodes[tag] = [mid, j]
        op.types[tag] = "ForceBeamColumn3d"
    model = read(folder / members.MODEL)
    model["nodes"] = op.coords
    write(folder / members.MODEL, model)
    status = convert(tower, layout)
    # The general recorder fixture only drops levels from its element map.
    # Give the installer exactly the subset built for this particular layout.
    kept = {t for tags in mapping.values() for t in tags}
    op.types = {t: k for t, k in op.types.items() if t in kept or t >= 60000}
    assembly = read(folder / "Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    parent = read(folder / apex.ASSIGNMENT)
    parent["workbook_sha256"] = "book"
    write(folder / apex.ASSIGNMENT, parent)
    write(folder / apex.SIZING, {"basis": "original"})
    plan, points = [], []
    for row in parent["links"]:
        i, j = row["nodes"]
        a, b = op.nodeCoord(i), op.nodeCoord(j)
        points.append([i, tips[((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[2])]])
        plan.append(
            dict(
                row,
                kind="FVD",
                storey=row["level"],
                node_i=i,
                node_j=j,
                parameters={"K": 350000.0, "Cd": 5100.0, "alpha": 0.4},
            )
        )
    doc = dict(
        parent,
        links=apex.design.legs(plan, points, cd),
        units_per_bay=2,
        selected="Inverted",
        nominal=cd,
    )
    h = SimpleNamespace(ops=op, read=read, atomic_json=write)
    result = (None, None, None, None, plan, None, None, scope)
    fault = 60000 + parent["links"][0]["tag"]
    op.types[fault] = "CorotTruss"
    with pytest.raises(ValueError, match="Missing native beam"):
        apex.install(h, folder, result, doc, "sha")
    assert not cards and not (folder / ("Parent_" + apex.ASSIGNMENT)).exists()
    op.types[fault] = "ForceBeamColumn3d"
    apex.install(h, folder, result, doc, "sha")
    assert read(folder / ("Parent_" + apex.ASSIGNMENT)) == parent
    assert len(cards) == len(points) == apex.COUNTS[layout]
    assert set(cards.values()) == {(350000.0, cd, 0.4)}
    assert [[r["node_i"], r["node_j"]] for r in plan] == points
    assert all(r["parameters"]["Cd"] == cd for r in plan)
    write(folder / "Native_Assembly_And_Gravity.json", assembly)
    trial = {"scope": layout, "device_layout": "Inverted", "selection_sha256": "sha"}
    gauge = rec.recorder(history, trial)(
        op, folder, status, status, wall_types=(), story_masters=[]
    )
    op.now = 0.01
    gauge.record(op.now)
    rows = read(folder / members.INDEX_FILE)["members"]
    assert Counter(r["kind"] for r in rows) == Counter(
        COLUMN=36, BRACE=steel, FVD=len(points)
    )
    fvds = [r for r in rows if r["kind"] == "FVD"]
    assert {tuple(p) for p in points} == {(r["node_i"], r["node_j"]) for r in fvds}
    assert Counter(r["core_end"] for r in fvds) == {
        "i": len(points) // 2,
        None: len(points) // 2,
    }
    with (folder / members.HISTORY_FILE).open() as f:
        rows = [r for r in csv.DictReader(f) if r["kind"] == "FVD"]
    assert len(rows) == 2 * len(points)
    assert all(int(r["node_j"]) in tips.values() for r in rows)
    write(folder / apex.ASSIGNMENT, parent)
    with pytest.raises(ValueError):
        rec.inventory(folder, mapping, scope, parent, op)


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_HOME"), reason="Private inverted V schedules"
)
@pytest.mark.parametrize("layout", ["M2", "M4", "M6"])
def test_real_selection_matches_steel_work_points(layout):
    home = Path(os.environ["M6_INVERTED_HOME"])
    base = home / "Layouts_Study/Diagonal/Apex/Bases" / layout
    read = apex.design.read
    plan = read(base / "Plan.json")
    model = read(base / members.MODEL)
    doc, _ = apex.selection(home, layout, plan["model_sha256"])
    op = fixture.Domain()
    _capture_device_commands(op)
    op.coords = {int(n): coords for n, coords in model["nodes"].items()}
    for tag, frame in enumerate(model["frames"]):
        if frame["category"] == "BEAM":
            op.types[tag] = "ForceBeamColumn3d"
            op.nodes[tag] = frame["nodes"]
    old = []
    for r in plan["links"]:
        op.types[r["tag"]] = "TwoNodeLink"
        op.nodes[r["tag"]] = r["nodes"]
        group = ("CD" if r["storey"] == 13 else "EF")["XY".index(r["axis"])]
        old.append(dict(r, group=group, solver_tag=r["tag"], level=r["storey"]))
    parent = dict(plan, layout=layout, active=len(old), links=old)
    rows = apex.validate(op, doc, parent, plan["links"])
    assert len(rows) == apex.COUNTS[layout]
    assert all(math.isclose(r["length_m"], math.hypot(3, 3.8)) for r in rows)
    assert all(r["node_j"] != r["parent_nodes"][1] for r in rows)


@pytest.mark.parametrize(
    ("layout", "steel", "fvds"),
    [
        ("M0", 0, 0),
        ("M1", 20, 0),
        ("M2", 0, 20),
        ("M3", 56, 0),
        ("M4", 36, 20),
        ("M5", 112, 0),
        ("M6", 72, 40),
    ],
)
def test_layout(tower, layout, steel, fvds):
    folder, op, _ = tower
    status = convert(tower, layout)
    trial = {"scope": layout}
    cls = recorder(trial)
    gauge = cls(op, folder, status, status, wall_types=(), story_masters=[])
    for t in (0.0025, 0.005, 0.01):
        op.now = t
        gauge.record(t)
    with pytest.raises(ValueError, match="clock"):
        gauge.record(0.01)
    with pytest.raises(ValueError, match="clock"):
        gauge.record(0.02)
    assert gauge.times == [0.0025, 0.005, 0.01]
    index = json.loads((folder / trial["member_index_file"]).read_bytes())
    if layout == "M6":
        assert index == members.inventory(folder, tower[2], op)
    else:
        assert index["layout"] == layout
    assert Counter(m["kind"] for m in index["members"]) == Counter(
        COLUMN=36, BRACE=steel, FVD=fvds
    )
    with (folder / trial["opening_history_file"]).open() as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 400 and float(rows[-1]["signed_work_kJ"]) == pytest.approx(
            0.05
        )
        assert float(rows[-1]["tangent_kN_per_m"]) == 1000.0
    with (folder / trial["member_history_file"]).open() as f:
        rows = list(csv.DictReader(f))
        assert len(rows) == 4 * (36 + steel + fvds)
        assert float(rows[-1]["axial_kN"]) == -7
    with pytest.raises(FileExistsError):
        cls(op, folder, status, status)


@pytest.mark.parametrize("error", ["shared_tag", "repeated_bay", "changed_source"])
def test_reject_unverified_m6(tower, error):
    folder, op, mapping = tower
    status = convert(tower, "M6")
    trial = {"scope": "M6"}
    cls = recorder(trial)
    if error == "shared_tag":
        mapping["AREA:501"] = mapping["AREA:500"]
        write(folder / members.MAPPING, mapping)
    elif error == "repeated_bay":
        demand = folder / "M6_Coupling_Research_Demand.json"
        data = json.loads(demand.read_bytes())
        data["lintels"][0]["bay"] = data["lintels"][1]["bay"]
        write(demand, data)
    else:
        trial["layout_recorder_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        cls(op, folder, status, status)


@pytest.mark.parametrize(
    "error", ["inventory", "wrong_layout", "wrong_slot", "bad_demand", "tamper"]
)
def test_refuse_unverified(tower, error):
    folder, op, _ = tower
    status = convert(tower, "M4")
    trial = {"scope": "M2" if error == "wrong_layout" else "M4"}
    cls = rec.recorder(history, trial)
    if error == "inventory":
        op.types[status["rayleigh_calibration"]["active_fvd_tags"][0]] = "CorotTruss"
    if error == "wrong_slot":
        op.coords[18000001] = [0.0, 0.0, 0.0]
    if error == "bad_demand":
        demand = folder / "M4_Coupling_Research_Demand.json"
        data = json.loads(demand.read_bytes())
        data["lintels"].pop()
        write(demand, data)
    if error == "tamper":
        trial["member_recorder_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        cls(op, folder, status, status)
    assert not (folder / openings.HISTORY_FILE).exists()
    assert not (folder / members.HISTORY_FILE).exists()


@pytest.mark.parametrize(
    "error", ["force_i", "force_j", "swap_sign", "slip", "nan", "width"]
)
@pytest.mark.parametrize("layout", ["M0", "M6"])
def test_dynamic_spring_balance_blocks_bad_sample(tower, error, layout):
    folder, op, _ = tower
    status = convert(tower, layout)
    gauge = recorder({"scope": layout})(op, folder, status, status)
    op.now = 0.005
    gauge.record(op.now)
    before = (folder / openings.HISTORY_FILE).read_bytes()
    member_before = (folder / members.HISTORY_FILE).read_bytes()
    # The last of 100 springs changes only after a committed subdivision.
    bad = 9000099
    forces, disp = op.eleForce, op.nodeDisp

    def changed_force(tag):
        end = forces(tag)
        if tag == bad:
            if error == "force_i":
                end[2] += 2e-8
            elif error == "force_j":
                end[8] -= 2e-8
            elif error == "swap_sign":
                end[2], end[8] = end[8], end[2]
            elif error == "nan":
                end[2] = float("nan")
            elif error == "width":
                return end[:-1]
        return end

    op.eleForce = changed_force
    if error == "slip":
        op.nodeDisp = lambda node, dof: (
            disp(node, dof) + (3e-12 if node == 2 * bad else 0)
        )
    op.now = 0.0075
    with pytest.raises(ValueError, match="9000099"):
        gauge.record(op.now)
    assert gauge._direct_openings.clock == 0.005
    assert (folder / openings.HISTORY_FILE).read_bytes() == before
    assert (folder / members.HISTORY_FILE).read_bytes() == member_before


@pytest.mark.parametrize("layout", ["M4", "M6"])
def test_signed_spring_reversal_and_roundoff(tower, layout):
    folder, op, _ = tower
    status = convert(tower, layout)
    trial = {"scope": layout}
    gauge = recorder(trial)(op, folder, status, status)
    op.now = 0.0025
    gauge.record(op.now)
    force, response = op.eleForce, op.eleResponse
    seen = Counter()

    def reversed_force(tag):
        if tag < 9000000:
            return force(tag)
        seen[tag] += 1
        return [0, 0, 5, 0, 0, 0, 0, 0, -5 + 1e-9, 0, 0, 0]

    op.eleForce = reversed_force
    op.eleResponse = lambda tag, *args: (
        [-5, -0.0025, 1000] if tag >= 9000000 else response(tag, *args)
    )
    op.nodeDisp = lambda n, dof: 0.001 - (0.0025 + 1e-13) * (n % 2)
    op.now = 0.005
    gauge.record(op.now)
    assert seen == Counter(range(9000000, 9000100))
    assert trial["opening_balance"]["springs_per_state"] == 100
    with (folder / openings.HISTORY_FILE).open() as stream:
        rows = list(csv.DictReader(stream))[-100:]
    assert all(
        float(r["shear_kN"]) == -5
        and float(r["slip_m"]) == -0.0025
        and int(r["slip_reversal"]) == 1
        for r in rows
    )
