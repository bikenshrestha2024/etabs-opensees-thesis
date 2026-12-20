"""Component cut checks. Uses no native solvers or external data by default."""

import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from tools.kobe_recovery import m6_joint215 as trial


def side(tag):
    return SimpleNamespace(
        model="M6",
        input_sha256="ABC",
        damping={},
        xyz={tag: 0},
        masses={tag: 0},
        loads={tag: 0},
        tags={tag: 0},
        top=[tag],
        base=[],
        panels=[tag],
    )


def test_no_duplicate_nodes_or_changed_motions():
    assert trial.join(side(1), side(2)).top == [1, 2]
    with pytest.raises(ValueError, match="Duplicate"):
        trial.join(side(1), side(1))
    other = side(2)
    other.input_sha256 = "different"
    with pytest.raises(ValueError, match="Mismatched"):
        trial.join(side(1), other)


def test_exclude_other_storeys_and_check_patch_area():
    model = dict(
        nodes={"1": [9, 6, 7.6], "2": [9, 6, 3.8]},
        shells=[dict(category="FLOOR", nodes=[1], area=0.5) for _ in range(8)],
    )
    model["shells"].append(dict(category="FLOOR", nodes=[2], area=0.5))
    assert len(trial.patch(model)) == 8
    model["shells"][0]["area"] = 0.25
    with pytest.raises(ValueError, match="Incomplete"):
        trial.patch(model)


def test_end_force_sign_and_unbalanced_component():
    a = trial.Attachment.__new__(trial.Attachment)
    a.ends = {118470: 2, 118471: 8, 19: 2}
    a.arm = 19
    a.hinge = 20
    a.mass = 1.5
    a.log = []
    api = SimpleNamespace(
        eleForce=lambda t: [
            0,
            0,
            {118470: -18, 19: 12}.get(t, 0),
            0,
            0,
            0,
            0,
            0,
            {118471: 3, 20: 14}.get(t, 0),
        ],
        eleNodes=lambda t: [44, 45],
        nodeAccel=lambda n, j: 2.0,
        nodeReaction=lambda n, j: {215: -1.5, 18659: 1.5}[n],
        nodeDisp=lambda n, j: 0 if n == 44 else 0.0001,
    )
    a.sample(api, 0.01)
    assert a.log[0] == [0.01, -18, 3, 12, -3, 3, -1.5, 1.5, 14, 0.0001]


def test_saved_joint_diagnostics_if_present():
    base = os.getenv("M6_OPENING_ROOT")
    if not base:
        pytest.skip("No private cut histories")
    target = Path(base) / "Load_Path/Joint215"
    receipts = list(target.glob("*_28375000/Review.json"))
    if not receipts:
        pytest.skip("No local histories for joint 215")
    signatures = set()
    for meta in receipts:
        d = json.loads(meta.read_bytes())
        signatures.add((d["motion"], d["model"], d["demand"]))
        t = meta.with_name("Transfer.csv")
        assert sha256(t.read_bytes()).hexdigest() == d["csv_sha256"]
        with t.open() as stream:
            rows = list(csv.DictReader(stream))
        assert abs(float(rows[-1]["time_s"]) - d["accepted"]) < 1.0e-9
        assert d["unreliable"] or abs(d["accepted"] - d["end"]) < 1.0e-8
        for r in rows:
            assert all(math.isfinite(float(x)) for x in r.values())
            assert sum(
                float(r[k]) for k in ("wall118470_kN", "wall118471_kN", "arm_kN")
            ) == pytest.approx(float(r["resisting_sum_kN"]))
    assert len(signatures) == 1
