"""Storey cuts and envelopes of the full recorder set on a two-storey frame with known statics."""
import csv

import numpy as np
import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history import full_recorders as f
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE as BASE

BAY, HEIGHT, PUSH, WEIGHT = 6.0, 3.0, 10.0, 100.0


@pytest.fixture
def frame():
    """Two storeys, one bay in X. Both columns of a storey lie at X = 0 and X = 6."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for level in range(3):
        for side in range(2):
            ops.node(10 * level + side + 1, BAY * side, 0.0, HEIGHT * level)
    ops.fix(1, *[1] * 6)
    ops.fix(2, *[1] * 6)
    ops.geomTransf("Linear", 1, 0, 1, 0)
    ops.geomTransf("Linear", 2, 0, 0, 1)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    frames = []

    def member(category, i, j, transform):
        ops.element("elasticBeamColumn", BASE + len(frames), i, j, 0.25, 3e7, 1.25e7, 0.01, 0.005, 0.005, transform)
        frames.append(dict(category=category, object=len(frames) + 1))

    for level in range(2):
        for side in range(2):
            member("COLUMN", 10 * level + side + 1, 10 * level + side + 11, 1)
        member("BEAM", 10 * level + 11, 10 * level + 12, 2)
        for side in range(2):
            ops.load(10 * level + side + 11, 0, 0, -WEIGHT, 0, 0, 0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-10, 10)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    yield dict(frames=frames, base_z_m=0.0,
               diaphragms=[dict(master_xyz=[1.0, 0.0, HEIGHT * k]) for k in (1, 2)])
    ops.wipe()


def test_storey_actions_match_statics(frame, tmp_path):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    # The two storeys carry 400 kN and 200 kN. Moments are taken about X = 1 m.
    assert np.allclose(recorder.gravity[:, f.GROUPS.index("columns"), 2], [4 * WEIGHT, 2 * WEIGHT])
    assert np.allclose(recorder.gravity.sum(axis=1)[:, 4], [-4 * WEIGHT * (BAY / 2 - 1), -2 * WEIGHT * (BAY / 2 - 1)])
    ops.pattern("Plain", 2, 1)
    for level in (1, 2):
        ops.load(10 * level + 1, PUSH, 0, 0, 0, 0, 0)
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    rows = list(csv.DictReader((tmp_path / f.STOREY).open()))
    assert float(rows[-1]["S1_total_VX_kN"]) == pytest.approx(-2 * PUSH)
    assert float(rows[-1]["S2_columns_VX_kN"]) == pytest.approx(-PUSH)
    assert abs(float(rows[-1]["S1_total_MY_kNm"])) == pytest.approx(PUSH * HEIGHT * 3)
    assert abs(float(rows[-1]["S2_total_MY_kNm"])) == pytest.approx(PUSH * HEIGHT)
    reaction = list(csv.DictReader((tmp_path / f.REACTIONS).open()))[-1]
    assert float(reaction["N1_FX_kN"]) + float(reaction["N2_FX_kN"]) == pytest.approx(-2 * PUSH)
    peaks = list(csv.DictReader((tmp_path / f.STOREY_PEAKS).open(encoding="utf-8-sig")))
    assert len(peaks) == 2 * len(f.GROUPS) * len(f.ACTIONS)


def test_native_envelope_keeps_every_member(frame, tmp_path):
    recorder = f.FullRecorders(ops, frame, tmp_path, wall_tags=[], supports=[1, 2])
    assert ops.analyze(1) == 0
    recorder.sample(1.0)
    recorder.close()
    ops.wipe()
    row, data = f.read_peaks(tmp_path, "Column_Peak_Local_Force.out")
    assert len(row["tags"]) == 4 and data.shape == (3, 4, 12)
    assert data[2][:, 0].max() == pytest.approx(2 * WEIGHT, rel=1e-3)
    (tmp_path / "Column_Peak_Local_Force.out").write_text("1 2 3\n")
    with pytest.raises(ValueError, match="incomplete"):
        f.read_peaks(tmp_path, "Column_Peak_Local_Force.out")
