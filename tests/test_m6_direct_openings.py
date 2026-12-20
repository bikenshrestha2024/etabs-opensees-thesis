"""Check the accepted-state Direct recorder independently of any building files."""

import csv
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_direct_trial as direct
from tools.kobe_recovery import m6_member_history as members
from tools.kobe_recovery import m6_opening_history as history


class Fake:
    def __init__(self):
        self.calls = []
        self.shear, self.slip, self.tangent = 10.0, 0.001, 10000.0

    def eleType(self, tag):
        return "ZeroLength"

    def eleNodes(self, tag):
        return tag * 2, tag * 2 + 1

    def nodeCoord(self, node):
        return [0.0, 0.0, 0.0]

    def eleResponse(self, tag, *args):
        assert args == ("material", 1, "stressStrainTangent")
        self.calls.append(tag)
        return [self.shear, self.slip, self.tangent]

    def eleForce(self, tag):
        forces = [0.0] * 12
        forces[2], forces[8] = -10.0, 10.0
        return forces

    def nodeDisp(self, node, dof):
        assert dof == 3
        return 0.001 if node % 2 else 0.0


class Base:
    def __init__(self, ops, attempt, *args, **kwargs):
        self.samples = []
        self.opening_history = None

    def record(self, time_s):
        self.samples.append(time_s)


@pytest.fixture
def staged(tmp_path, monkeypatch):
    # This fixture only builds opening elements. Check the companion's accepted
    # clock here, and exercise its native element queries in the member suite.
    samples = []

    def capture(ops, attempt, mapping):
        return SimpleNamespace(samples=samples, record=samples.append)

    monkeypatch.setattr(members, "MemberHistory", capture)
    rows = [{"object": str(i), "story": "Story1", "bay": "A"} for i in range(829, 929)]
    (tmp_path / "M6_Coupling_Research_Demand.json").write_text(
        json.dumps({"lintels": rows})
    )
    mapping = {"AREA:" + r["object"]: [9000084 + i] for i, r in enumerate(rows)}
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "map.json").write_text(json.dumps(mapping))
    return SimpleNamespace(GridRecorder=Base, MAP_FILE="map.json")


def test_accepted_only_single_sampling_and_identity(staged, tmp_path):
    op, trial = Fake(), {}
    cls = direct.direct_recorder(staged, trial)
    assert trial["opening_recorder_sha256"] == direct.digest(Path(history.__file__))
    assert trial["opening_history_file"] == "Opening_Shears.csv"
    recorder = cls(op, tmp_path, {}, {}, wall_types=(), story_masters=[])
    op.slip, op.tangent = 0.002, 0.0
    recorder.record(0.005)
    op.shear, op.slip, op.tangent = 9.0, 0.0015, -1000.0
    recorder.record(0.0075)
    with pytest.raises(ValueError, match="clock"):
        recorder.record(0.0075)
    assert recorder.samples == [0.005, 0.0075]
    assert trial["member_history_file"] == members.HISTORY_FILE
    assert trial["member_index_file"] == members.INDEX_FILE
    assert trial["member_recorder_sha256"] == direct.digest(Path(members.__file__))
    assert recorder._direct_members.samples == recorder.samples
    assert op.calls == list(range(9000084, 9000184)) * 3
    output = tmp_path / trial["opening_history_file"]
    with output.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 300
    assert [float(r["time_s"]) for r in rows[::100]] == [0.0, 0.005, 0.0075]
    assert [float(r["tangent_kN_per_m"]) for r in rows[::100]] == [
        10000.0,
        0.0,
        -1000.0,
    ]
    assert [float(r["signed_work_kJ"]) for r in rows[::100]] == pytest.approx(
        [0.0, 0.01, 0.00525]
    )
    assert rows[-1]["slip_reversal"] == "1"
    with pytest.raises(FileExistsError):
        cls(op, tmp_path)
    assert len(op.calls) == 300


def test_existing_recorder_cannot_be_wrapped_twice(staged, tmp_path):
    class AlreadyRecording(Base):
        def __init__(self, *args):
            self.opening_history = object()

    staged.GridRecorder = AlreadyRecording
    with pytest.raises(ValueError, match="already"):
        direct.direct_recorder(staged, {})(Fake(), tmp_path)


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [1.0, 2.0],
        [10.0, 0.001, float("nan")],
        [-10.0, 0.001, 0.0],
        [10.0, -0.001, 0.0],
    ],
)
def test_slot_must_match_gravity(staged, tmp_path, bad):
    op = Fake()
    op.eleResponse = lambda *args: bad
    with pytest.raises(ValueError, match="material"):
        direct.direct_recorder(staged, {})(op, tmp_path)
    assert not (tmp_path / "Opening_Shears.csv").exists()


def test_reject_helper_substitution(staged, monkeypatch, tmp_path):
    monkeypatch.setattr(history, "__file__", str(tmp_path / "m6_opening_history.py"))
    with pytest.raises(ValueError, match="recorder"):
        direct.direct_recorder(staged, {})


def test_changed_identity_blocked_before_sampling(staged, monkeypatch, tmp_path):
    cls = direct.direct_recorder(staged, {})
    monkeypatch.setattr(direct, "digest", lambda path: "changed")
    with pytest.raises(ValueError, match="Changed opening recorder"):
        cls(Fake(), tmp_path)
    assert not (tmp_path / history.HISTORY_FILE).exists()


def test_bad_late_triplet_keeps_previous_batch(staged, tmp_path):
    op = Fake()
    recorder = direct.direct_recorder(staged, {})(op, tmp_path)
    original = op.eleResponse

    def fail_last(tag, *args):
        if tag == 9000183:
            return [9.0, 0.002, float("inf")]
        return original(tag, *args)

    op.eleResponse = fail_last
    file = tmp_path / history.HISTORY_FILE
    gravity = file.read_bytes()
    with pytest.raises(ValueError, match="material"):
        recorder.record(0.01)
    assert file.read_bytes() == gravity
    assert recorder._direct_members.samples == []


def test_native_slot_on_isolated_zero_length(tmp_path):
    """The native probe runs in its own process, with no project model or files."""
    command = """
import sys
sys.path.insert(0, sys.argv[1])
from tools.kobe_recovery.m6_opening_history import material_state
import openseespy.opensees as op

op.wipe()
op.model("basic", "-ndm", 3, "-ndf", 6)
for n in (1, 2, 3):
    op.node(n, 0., 0., 0.)
    op.fix(n, 1, 1, int(n == 1), 1, 1, 1)
op.uniaxialMaterial("Hysteretic", 1, 10., .001, 10., .003, 8., .005, -10., -.001, -10., -.003, -8., -.005, 1., 1., 0., 0., 0.)
op.uniaxialMaterial("Elastic", 2, 1e8)
op.element("zeroLength", 1, 1, 2, "-mat", 1, 2, 2, 2, 2, 2, "-dir", 3, 1, 2, 4, 5, 6)
op.element("zeroLength", 2, 1, 3, "-mat", 2, "-dir", 3)
steps = [.0005, .002, .004, .0035, 0.]
op.timeSeries("Path", 1, "-dt", 1., "-values", 0., *steps, 0., "-useLast")
op.pattern("Plain", 1, 1)
op.sp(2, 3, 1.)
op.constraints("Transformation")
op.numberer("Plain")
op.system("BandGeneral")
op.test("NormDispIncr", 1e-10, 10)
op.algorithm("Newton")
op.integrator("LoadControl", 1.)
op.analysis("Static")

for prescribed, expected in zip(steps[:4], [(5., 10000.), (10., 0.), (9., -1000.), (4., 10000.)], strict=True):
    assert op.analyze(1) == 0
    slip, shear, tangent = material_state(op, 1)
    assert slip == prescribed == op.nodeDisp(2, 3) - op.nodeDisp(1, 3)
    assert shear == op.eleForce(1)[8] == -op.eleForce(1)[2]
    assert (shear, tangent) == expected
op.wipe()
"""
    if importlib.util.find_spec("openseespy") is None:
        pytest.skip("Native OpenSeesPy unavailable")
    subprocess.run(
        [sys.executable, "-B", "-c", command, str(Path(__file__).resolve().parents[1])],
        cwd=tmp_path,
        check=True,
        timeout=30,
        env={
            **os.environ,
            "PYTHONOPTIMIZE": "0",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
        },
    )
