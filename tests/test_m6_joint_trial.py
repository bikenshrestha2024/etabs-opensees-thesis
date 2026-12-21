"""Cyclic joint controls. Optional history checks use only a completed private comparison."""

import csv
import hashlib
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_joint_trial as j


def test_motion_reverses_and_closes():
    a = 0.0002
    assert j.motion(0, a) == (0, 0, 0)
    assert j.motion(0.4, a)[0] == pytest.approx(0.00076)
    assert j.motion(1.2, a)[0] == pytest.approx(-0.00076)
    assert j.motion(1.6, a) == pytest.approx((0, 0, 0), abs=1e-12)
    t, h = 0.23, 1e-6
    _, velocity, accel = j.motion(t, a)
    for k, target in enumerate((velocity, accel)):
        assert (j.motion(t + h, a)[k] - j.motion(t - h, a)[k]) / (
            2 * h
        ) == pytest.approx(target)


def test_gravity_keeps_moments_and_live_fraction():
    data = {
        "m": {
            "gravity": {
                "Wall": {"1": [0, 0, -40, 5, 6, 0]},
                "Live": {"1": [0, 0, -3, 0.6, 0.9, 0]},
            },
            "unfactored_patterns": {
                "Wall": {"1": [0, 0, -40, 5, 6, 0]},
                "Live": {"1": [0, 0, -10, 2, 3, 0]},
            },
        }
    }
    assert j.gravity(data, 1) == pytest.approx((0, 0, -43, 5.6, 6.9, 0))
    assert j.gravity(data, 2) == (0,) * 6
    data["m"]["gravity"]["Live"]["1"][2] = -0.9
    with pytest.raises(ValueError, match="preload"):
        j.gravity(data, 1)


def test_variant_order_keeps_identical_inputs():
    plan = list(j.suite())
    controls = ("direct", "matched", "fitted")
    for n in range(3):
        assert [case for case, _ in plan[n * 3 : n * 3 + 3]] == list(
            controls[n:] + controls[:n]
        )
        assert {params[1:] for _, params in plan[n * 3 : n * 3 + 3]} == {(0.01, 0.0002)}
    for variant in controls:
        assert dict(plan)[variant + "_half"] == (variant, 0.005, 0.0002)


class Domain:
    def __init__(self):
        self.wiped = False
        self.calls = 0

    def getEleTags(self):
        return []

    def eleNodes(self, k):
        return [16823 if k == 1 else 17030, 25038]

    def analyze(self, *args):
        self.calls += 1
        return -3

    def wipe(self):
        self.wiped = True


def test_missing_members_rejected():
    with pytest.raises(ValueError, match="Joint membership"):
        j.interfaces(Domain(), {})


def test_failed_step_is_never_sampled_or_ranked(monkeypatch, tmp_path):
    op = Domain()

    def initial(*args):
        assert op.calls == 0
        return {"t": 0, "free_node": 2, "free_dof": 3, "free_kN": 0.5}

    monkeypatch.setattr(j, "assemble", lambda *args: ([1], [2], [1, 2], -10.0))
    monkeypatch.setattr(j, "setup", lambda *args: None)
    monkeypatch.setattr(j, "interfaces", lambda *args: {})
    monkeypatch.setattr(j, "sample", initial)
    monkeypatch.setattr(j, "suite", lambda: [("direct", ("direct", 0.01, 0.0002))])
    case = j.benchmark(op, {}, tmp_path)["direct"]
    assert op.wiped and op.calls == 1
    assert "median_solve_s" not in case
    row = case["runs"][0]
    assert row["code"] == -3 and not row["complete"] and row["accepted_s"] == 0
    assert len((tmp_path / "History.csv").read_text().splitlines()) == 2
    with pytest.raises(FileExistsError):
        j.benchmark(op, {}, tmp_path)


@pytest.mark.skipif(
    not os.getenv("M6_JOINT_RESULTS"), reason="Private joint comparison"
)
@pytest.mark.parametrize(
    ("folder", "plan"),
    [
        ("Native", j.suite),
        ("Algorithms", j.solver_suite),
        ("Series", j.stiffness_suite),
        ("Fine", j.refinement_suite),
    ],
)
def test_accepted_records(folder, plan):
    p = Path(os.environ["M6_JOINT_RESULTS"]) / folder
    report = json.loads((p / "Report.json").read_bytes())
    assert (
        hashlib.sha256((p / "History.csv").read_bytes()).hexdigest()
        == report["history_sha256"]
    )
    data = {}
    with (p / "History.csv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            key = row.pop("case"), int(row.pop("repeat"))
            data.setdefault(key, []).append({k: float(v) for k, v in row.items()})
    assert len(data) == len(list(plan()))
    for case, params in plan():
        v, dt, a = params[:3]
        k = params[3] if len(params) > 3 else 1.0
        algo = params[4] if len(params) > 4 else "Newton"
        row = report["results"][case]["runs"][0]
        assert (
            row["variant"],
            row["dt"],
            row["drift"],
            row["K_factor"],
            row["algorithm"],
        ) == (v, dt, a, k, algo)
    for name, info in report["results"].items():
        for i, run in enumerate(info["runs"], 1):
            rows = data[name, i]
            assert len(rows) == 1 + round(run["accepted_s"] / run["dt"])
            assert (
                run["complete"]
                == (run["code"] == 0)
                == (len(rows) == 1 + round(1.6 / run["dt"]))
            )
            for k, row in enumerate(rows):
                assert row["t"] == pytest.approx(k * run["dt"])
                assert row["dx_mm"] == pytest.approx(
                    j.motion(row["t"], run["drift"])[0] * 1000, abs=1.0e-8
                )
                for n, g in (
                    (1304, -172.393654078),
                    (1308, -44.135109813),
                    (1312, -15.791560286),
                    (16824, -11.2466781),
                    (17031, -11.2466781),
                ):
                    net = sum(row[f"n{n}_{group}_kN"] for group in j.JOINTS[n]) - g
                    assert net == pytest.approx(row[f"n{n}_error_kN"], abs=1e-7)
            assert run["peak_abs"] == j.describe(rows)["peak_abs"]
            assert sum(r["iterations"] for r in rows) == run["iterations"]
            if i > 1:
                for ref, other in zip(data[name, 1], rows, strict=True):
                    assert other == pytest.approx(ref, abs=1e-7)


def test_algorithm_controls():
    for variant in ("direct", "fitted"):
        rows = [p for name, p in j.solver_suite() if p[0] == variant and p[2] == 0.0002]
        assert len(rows) == 6
        assert len({p[:-1] for p in rows}) == 1
        assert sum(p[-1] == "Newton" for p in rows) == 3


@pytest.mark.skipif(not os.getenv("M6_JOINT_RESULTS"), reason="Private joint trace")
def test_panel_receipt():
    p = Path(os.environ["M6_JOINT_RESULTS"])
    records = {}
    with (p / "Native" / "History.csv").open(encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            if r["repeat"] == "1":
                records[r["case"], round(float(r["t"]), 5)] = r
    counts = {}
    with (p / "Trace" / "Panels.csv").open(encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            name = r["case"] + ("_half" if float(r["dt"]) < 0.01 else "")
            t = round(float(r["t"]), 5)
            group = counts.setdefault((name, t), set())
            key = int(r["tag"]), int(r["gp"])
            assert (
                key not in group
                and key[0] in (118358, 118359)
                and key[1] in range(1, 5)
            )
            group.add(key)
            assert float(r["norm"]) <= 1.0e-8
            ref = records[name, t]
            if ref["free_node"] == "18544" and ref["free_dof"] == "3":
                assert abs(float(r["free_z_kN"])) == pytest.approx(
                    float(ref["free_kN"]), abs=1.0e-7
                )
    assert len(counts) == 390
    assert all(len(g) == 8 for g in counts.values())


def test_compliance_pairs_are_controlled():
    cases = list(j.stiffness_suite())
    assert len(cases) == len(dict(cases)) == 8
    assert all(args[2:4] == (0.0006, 0.5) for _, args in cases)
    pairs = list(j.refinement_suite())
    assert len(pairs) == len(dict(pairs)) == 4
    for v in ("direct", "fitted"):
        controls = [args for _, args in pairs if args[0] == v]
        assert [p[3] for p in controls] == [1.0, 0.5]
        assert all(p[1:3] == (0.0025, 0.0006) for p in controls)
        assert len({p[4] for p in controls}) == 1
