import csv
import hashlib
import json
import math
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_cold_replay as replay
from tools.kobe_recovery import m6_level_layout as layout
from tools.kobe_recovery import m6_member_history as history


class Domain:
    now = 0.0
    invalid = None

    def __init__(self):
        self.types, self.nodes, self.coords = {}, {}, {}

    def getTime(self):
        return self.now

    def eleType(self, tag):
        return self.types[tag]

    def eleNodes(self, tag):
        return self.nodes[tag]

    def nodeCoord(self, n):
        return self.coords[n]

    def eleResponse(self, tag, query):
        sign = -1 if self.now > 0.005 else 1
        value = {"basicForce": 7.0, "basicDeformation": 0.001}[query]
        if self.invalid == tag and query == "basicDeformation":
            return [math.nan]
        return [sign * value] + [0] * (
            5 if self.types[tag] == "ForceBeamColumn3d" else 0
        )

    def eleForce(self, tag):
        a, b = map(self.nodeCoord, self.eleNodes(tag))
        q = self.eleResponse(tag, "basicForce")[0]
        f = [q * (v - u) / math.dist(a, b) for u, v in zip(a, b)]
        return [-x for x in f] + [0] * 3 + f + [0] * 3


def write(path, data):
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


@pytest.fixture
def case(tmp_path):
    folder = tmp_path / "XY"
    (folder / "model").mkdir(parents=True)
    op = Domain()
    steel = [
        "A3B3",
        "G3H3",
        "A4B4",
        "G4H4",
        "A3A4",
        "B2B3",
        "B4B5",
        "G2G3",
        "G4G5",
        "H3H4",
        "B2C2",
        "C2D2",
        "D2F2",
        "F2G2",
        "B5C5",
        "C5D5",
        "D5F5",
        "F5G5",
    ]
    fvd = [
        "B3C3",
        "F3G3",
        "B4C4",
        "F4G4",
        "C2C3",
        "C4C5",
        "F2F3",
        "F4F5",
        "D2D3",
        "D4D5",
    ]
    columns = sorted({bay[i : i + 2] for bay in steel for i in (0, 2)})
    mapping, frames, con, links = {}, [], [], []
    for story in (13, 25):

        def node(grid, j, story=story):
            xyz = [
                6 * ("ABCDFGH".index(grid[0]) - 1),
                6 * (int(grid[1]) - 2),
                3.8 * (story - 1 + j),
            ]
            n = 100 * (story - 1 + j) + 10 * "ABCDFGH".index(grid[0]) + int(grid[1])
            op.coords[n] = xyz
            return n

        walls = []
        for name in columns + steel + fvd:
            kind = "COLUMN" if name in columns else "BRACE"
            a, b = name[:2], name[-2:]
            for left, right in [(a, b)] if a == b else [(a, b), (b, a)]:
                tag = 2000 + len(frames)
                obj = str(tag + 700)
                pair = [node(left, 0), node(right, 1)]
                mapping["FRAME:" + obj] = [tag]
                op.nodes[tag] = pair
                op.types[tag] = "ForceBeamColumn3d" if a == b else "CorotTruss"
                con.append(
                    {
                        "category": kind,
                        "storey_number": story,
                        "etabs_object": obj,
                        "node_tags": pair,
                    }
                )
                frames.append(
                    {
                        "category": kind,
                        "object": obj,
                        "nodes": pair,
                        "hinged_brace": a != b,
                        "release_i": a != b,
                        "release_j": a != b,
                    }
                )
                if name in fvd:
                    op.types[tag] = "TwoNodeLink"
                    walls.append(pair[int(left in columns)])
                    axis, bay = layout.bay(*map(op.nodeCoord, pair))
                    links.append(
                        {
                            "level": story,
                            "source_frame": obj,
                            "nodes": pair,
                            "axis": axis,
                            "bay": bay,
                            "tag": tag,
                            "solver_tag": tag,
                            "group": ("CD" if story == 13 else "EF")["XY".index(axis)],
                        }
                    )
        con.append(
            {"category": "SHEAR WALL", "storey_number": story, "node_tags": walls}
        )
    model = folder / history.MODEL
    write(model, {"nodes": op.coords, "frames": frames, "shells": []})
    sha = hashlib.sha256(model.read_bytes()).hexdigest()
    write(folder / history.MAPPING, mapping)
    write(folder / history.CONNECTIVITY, {"elements": con})
    write(
        folder / "Native_Device_Assignment.json",
        {"layout": "M6", "active": 40, "links": links, "model_sha256": sha},
    )
    scope = {
        "layout": "M6",
        "orientation": "XY",
        "model_sha256": sha,
        "header_attachment": "SHARED_NODES",
        "active_fvd_tags": [e["tag"] for e in links],
        "motion": {"event": "Kobe", "runtime_dt_s": 0.01},
    }
    trial = {
        "member_recorder_sha256": "1" * 64,
        "member_index_file": history.INDEX_FILE,
        "member_history_file": history.HISTORY_FILE,
        "max_iterations": 24,
        "tolerance": 1e-7,
    }
    write(
        folder / "Native_Assembly_And_Gravity.json",
        {"scope": scope, "step_trial": trial, "gravity": {"gravity_frozen": True}},
    )
    write(
        folder / "Progress.json",
        {
            "layout": "M6",
            "orientation": "XY",
            "scope": scope,
            "step_trial": trial,
            "accepted_s": 0.01,
            "accepted_states": 3,
            "failed_attempts": 1,
            "target_s": 40.94,
        },
    )
    (folder / "Committed_Iterations.csv").write_text(
        "time_s,dt_s,iterations,tolerance,failed_attempts\n0.005,0.005,3,1e-7,1\n0.01,0.005,3,1e-7,1\n"
    )
    return folder, op, mapping


def record(case):
    folder, op, mapping = case
    recorder = history.MemberHistory(op, folder, mapping)
    for t in (0.005, 0.01):
        op.now = t
        recorder.record(t)
    return recorder


def test_accepted_native_history_and_substep_prefix(case):
    folder, op, mapping = case
    rec = record(case)
    data = history.read_members(folder, 0.01)
    assert data["time_s"] == [0, 0.005, 0.01] and len(data["members"]) == 148
    assert (
        data["sign_convention"] == "UNVERIFIED"
        and data["qualification"] == "DEMAND_ONLY"
    )
    json.dumps(data, allow_nan=False)
    for m in data["members"]:
        assert m["extension_m"] == [0.001, 0.001, -0.001]
        assert m["axial_kN"] == [7.0, 7.0, -7.0]
        if m["kind"] == "COLUMN":
            assert m["Fz_j_kN"] == m["axial_kN"]
        else:
            assert m["bay"] == layout.bay(m["xyz_i"], m["xyz_j"])[1]
            assert m["Fz_j_kN"][-1] == pytest.approx(-7 * 3.8 / math.hypot(6, 3.8))
        assert (m["kind"] == "FVD") == bool(m["core_end"])
    with pytest.raises(FileExistsError):
        history.MemberHistory(op, folder, mapping)
    with pytest.raises(ValueError, match="clock"):
        rec.record(0.01)
    with pytest.raises(ValueError, match="clock"):
        rec.record(0.02)
    with pytest.raises(ValueError):
        history.read_members(folder, 0.011)
    with pytest.raises(ValueError):
        history.read_members(folder, 0.007)


def test_failed_read_does_not_publish_partial_time(case):
    folder, op, mapping = case
    rec = history.MemberHistory(op, folder, mapping)
    baseline = rec.path.read_bytes()
    op.invalid = max(op.types)
    op.now = 0.005
    with pytest.raises(ValueError, match="response"):
        rec.record(0.005)
    assert rec.path.read_bytes() == baseline and rec.clock == 0


@pytest.mark.parametrize(
    "fault", ["duplicate", "wrong_type", "reversed", "wrong_bay", "model"]
)
def test_reject_misassigned_member(case, fault):
    folder, op, mapping = case
    tag = max(op.types)
    if fault == "duplicate":
        mapping["FRAME:2700"] = [tag]
    elif fault == "wrong_type":
        op.types[tag] = "CorotTruss"
    elif fault == "reversed":
        op.nodes[tag].reverse()
    elif fault == "wrong_bay":
        path = folder / "Native_Device_Assignment.json"
        js = json.loads(path.read_bytes())
        js["links"][-1]["bay"] = "3-BC"
        write(path, js)
    else:
        with (folder / history.MODEL).open("a") as f:
            f.write(" ")
    with pytest.raises(ValueError):
        history.MemberHistory(op, folder, mapping)
    assert not (folder / history.HISTORY_FILE).exists()


@pytest.mark.parametrize("fault", ["partial", "tag", "nonfinite", "time"])
def test_reader_rejects_invalid_block_and_stops_at_snapshot(case, fault):
    folder, _, _ = case
    rec = record(case)
    with rec.path.open() as f:
        data = list(csv.reader(f))
    if fault == "partial":
        data.pop()
    else:
        data[-1][{"tag": 4, "nonfinite": 7, "time": 0}[fault]] = {
            "tag": "34",
            "nonfinite": "nan",
            "time": "0.3",
        }[fault]
    with rec.path.open("w", newline="") as f:
        csv.writer(f).writerows(data)
    assert history.read_members(folder, 0.005)["time_s"] == [0, 0.005]
    with pytest.raises(ValueError):
        history.read_members(folder, 0.01)


def test_native_small_elements_with_reversal():
    """Check the exact native query shapes and force direction on an isolated domain."""
    op = pytest.importorskip("openseespy.opensees")
    op.wipe()
    try:
        op.model("basic", "-ndm", 3, "-ndf", 6)
        op.node(1, 0.0, 0.0, 0.0)
        op.node(2, 6.0, 0.0, 3.8)
        op.node(3, 0.0, 0.0, 3.8)
        op.uniaxialMaterial("Elastic", 1, 3.0e7)
        op.element("corotTruss", 1, 1, 2, 0.024, 1)
        op.element("twoNodeLink", 2, 1, 2, "-mat", 1, "-dir", 1)
        op.geomTransf("PDelta", 1, 1.0, 0.0, 0.0)
        op.section("Elastic", 1, 3.0e7, 1.0, 0.1, 0.1, 2.0e7, 0.1)
        op.beamIntegration("Lobatto", 1, 1, 3)
        op.element("forceBeamColumn", 3, 1, 3, 1, 1)
        op.fix(1, *[1] * 6)
        op.fix(2, 0, 1, 1, 1, 1, 1)
        op.fix(3, 1, 1, 0, 1, 1, 1)
        op.timeSeries("Linear", 1)
        op.pattern("Plain", 1, 1)
        op.load(2, 200.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        op.load(3, 0.0, 0.0, -100.0, 0.0, 0.0, 0.0)
        op.system("BandGeneral")
        op.numberer("Plain")
        op.constraints("Plain")
        op.test("NormDispIncr", 1.0e-10, 15)
        op.algorithm("Newton")
        op.integrator("LoadControl", 1)
        op.analysis("Static")
        for sign in (1, -1):
            if sign == -1:
                op.integrator("LoadControl", -2)
            assert op.analyze(1) == 0
            before = op.getTime()
            brace, link, col = [
                history.sample(op, t, k)
                for t, k in enumerate(("BRACE", "FVD", "COLUMN"), 1)
            ]
            assert op.getTime() == before
            assert brace[0] == pytest.approx(op.eleResponse(1, "axialForce")[0])
            assert brace[1] == pytest.approx(
                math.hypot(6 + op.nodeDisp(2, 1), 3.8) - math.hypot(6, 3.8)
            )
            assert link[1] == pytest.approx(op.nodeDisp(2, 1) * 6 / math.hypot(6, 3.8))
            assert link[4] == pytest.approx(link[0] * 3.8 / math.hypot(6, 3.8))
            assert brace[2] + link[2] == pytest.approx(sign * 200)
            assert col[0] == pytest.approx(-sign * 100)
            assert col[1] == pytest.approx(op.nodeDisp(3, 3))
            assert col[4] == pytest.approx(-sign * 100)
    finally:
        op.wipe()


def test_complete_cold_archive_requires_every_member_and_index(case):
    folder, _, _ = case
    rec = record(case)
    source = Path(replay.direct.__file__).resolve()
    trial = {
        "member_index_file": history.INDEX_FILE,
        "member_history_file": history.HISTORY_FILE,
        "member_recorder_sha256": replay.digest(Path(history.__file__)),
        "trial_sha256": replay.digest(source),
    }

    def verify():
        return replay.member_evidence(folder.resolve(), trial, 0.01, 2)

    expected = {k: trial[k] for k in replay.MEMBER_KEYS}
    assert verify() == expected
    data = rec.path.read_bytes()
    rec.path.write_bytes(data + b"0.02,incomplete")
    assert verify() == expected
    rec.path.write_bytes(data + data.splitlines(keepends=True)[-1])
    with pytest.raises(ValueError, match="Extra"):
        verify()
    rec.path.write_bytes(data[:-3])
    with pytest.raises(ValueError, match="invalid"):
        verify()
    rec.path.write_bytes(data)
    index = folder / history.INDEX_FILE
    record_index = json.loads(index.read_bytes())
    record_index["members"][0]["node_j"] += 1
    write(index, record_index)
    with pytest.raises(ValueError, match="Changed member index"):
        verify()
    with pytest.raises(ValueError, match="Changed member index"):
        history.read_members(folder, 0.01)
