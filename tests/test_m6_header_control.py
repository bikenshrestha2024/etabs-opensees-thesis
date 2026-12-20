"""No building model or native solver is started by these tests."""

import csv
import json
import os
from collections import defaultdict
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_header_control as control


def test_signed_vector_diagnostics_distinguish_constant_norm_and_alternation():
    opposing = control.vector_check([(1.0, -2.0), (-1.0, 2.0), (1.0, -2.0)])
    constant = control.vector_check([(1.0, -2.0)] * 3)
    assert (
        opposing["last_pair_sum_norm"] == opposing["two_apart_difference_norm"] == 0.0
    )
    assert constant["last_pair_sum_norm"] > 4
    with pytest.raises(ValueError):
        control.vector_check([(1.0, -2.0), (-1.0,), (1.0, -2.0)])


def test_retry_uses_same_clock_and_step_then_restores_newton():
    class Native:
        t = 0.4
        method = ("Newton",)

        def __init__(self):
            self.calls = []

        def getTime(self):
            return self.t

        def algorithm(self, *args):
            self.method = args

        def analyze(self, count, dt):
            self.calls.append((self.method, count, dt, self.t))
            if len(self.calls) == 1:
                return -3
            self.t += dt
            return 0

    ops = Native()
    retry = ("Newton", "-initialThenCurrent")
    code, retries = control.advance(ops, 0.01, retry, lambda: {"t_s": ops.t})
    assert code == 0 and len(retries) == 1
    assert ops.calls == [(("Newton",), 1, 0.01, 0.4), (retry, 1, 0.01, 0.4)]
    assert ops.method == ("Newton",)
    assert ops.t == pytest.approx(0.41)


def test_invalid_rollback_never_retries():
    class Bad:
        t = 0.4

        def getTime(self):
            return self.t

        def analyze(self, count, dt):
            self.t += dt
            return -3

    with pytest.raises(ValueError, match="rollback"):
        control.advance(Bad(), 0.01, ("NewtonLineSearch",), dict)


def test_rejection25_uses_line_search_again_after_one_retry():
    class Ops:
        t = 1.525
        current = ("NewtonLineSearch",)

        def getTime(self):
            return self.t

        def algorithm(self, *args):
            self.current = args

        def analyze(self, n, dt):
            assert n == 1 and dt == 0.005
            if self.current == ("NewtonLineSearch",):
                return -3
            assert self.current == ("Newton", "-initialThenCurrent")
            self.t += dt
            return 0

    ops = Ops()
    code, rejected = control.advance(
        ops, 0.005, ("Newton", "-initialThenCurrent"), dict, primary="NewtonLineSearch"
    )
    assert code == 0 and ops.t == pytest.approx(1.530)
    assert rejected == [{"algorithm": ["NewtonLineSearch"]}]
    assert ops.current == ("NewtonLineSearch",)


@pytest.mark.parametrize(
    ("axis", "node", "dt"), [("XY", 24626, 0.005), ("YX", 24763, 0.0025)]
)
def test_rejection25_must_match_source_record(tmp_path, axis, node, dt):
    folder = tmp_path / axis
    folder.mkdir()
    src = folder / "Rejected_Iterations.csv"
    with src.open("w", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(["failure_index", "algorithm", "code", "dt_s", "node_dofs"])
        for i in range(1, 26):
            w.writerow(
                [i, "NewtonLineSearch", -3, dt, json.dumps([{"node": node, "dof": 5}])]
            )
    assert control.rejection_entry(folder)["failure_index"] == "25"
    src.write_text(src.read_text().replace(str(node), "9"))
    with pytest.raises(ValueError, match="rejection 25"):
        control.rejection_entry(folder)


@pytest.mark.parametrize("constant", [True, False])
def test_only_midspan_hysteretic_law_can_change(constant):
    class Spy:
        def __init__(self):
            self.calls = []

        def uniaxialMaterial(self, *args):
            self.calls.append(args)

    ops = Spy()
    interface = control.ShearControl(ops, constant, (0.002, 6.0))
    rigid = ("Elastic", 1, 123.0)
    law = (
        "Hysteretic",
        2,
        6.0,
        0.002,
        6.0,
        0.04,
        1.8,
        0.08,
        -6.0,
        -0.002,
        -6.0,
        -0.04,
        -1.8,
        -0.08,
        1.0,
        1.0,
        0.0,
        0.0,
        0.0,
    )
    interface.uniaxialMaterial(*rigid)
    interface.uniaxialMaterial(*law)
    assert ops.calls == [rigid, ("Elastic", 2, 3000.0) if constant else law]
    with pytest.raises(ValueError):
        interface.uniaxialMaterial(*law)


@pytest.mark.parametrize("count", [40, 80])
@pytest.mark.parametrize("smooth", [True, False])
def test_leg_reversals_and_duration(count, smooth):
    trace = control.commands(0.005, count, smooth)
    assert len(trace) == 4 * count + 1
    assert trace[::count] == pytest.approx([0, 0.005, -0.005, 0.005, 0])
    assert 4 * count * (0.4 / count) == pytest.approx(1.6)
    assert (
        trace[1] < 0.005 / count if smooth else trace[1] == pytest.approx(0.005 / count)
    )


def test_refuse_changed_or_missing_source(tmp_path):
    folder = tmp_path / "XY"
    folder.mkdir()
    (folder / "Native_Assembly_And_Gravity.json").write_text(
        json.dumps({"scope": {"orientation": "YX"}})
    )
    with pytest.raises(ValueError, match="orientation"):
        control.inputs(folder)


def test_optional_native_receipts():
    if not os.getenv("M6_HEADER_586_RESULTS"):
        pytest.skip("Optional separately generated local control results")
    folder = Path(os.environ["M6_HEADER_586_RESULTS"])
    result = json.loads((folder / "Results.json").read_bytes())
    assert control.digest(folder / "History.csv") == result["history_sha256"]
    assert control.digest(Path(control.__file__)) == result["script_sha256"]
    assert result["object"] == "586" and len(result["runs"]) == 16
    assert result["engineering_acceptance"] is False
    assert (
        len(
            {
                (r["slab"], r["steps_per_leg"], r["amplitude_mm"], r["constant"])
                for r in result["runs"]
            }
        )
        == 16
    )
    for r in result["runs"]:
        assert r["balance_kN"] < 1e-6
        assert r["free_force_kN"] < 1e-5
        assert r["free_moment_kNm"] < 1e-5
        if r["constant"] or r["amplitude_mm"] == 0.05:
            assert r["code"] == 0 and r["accepted"] == 4 * r["steps_per_leg"]
        if r["amplitude_mm"] == 0.05:
            assert r["shear_kN"] < result["vy_kN"]
        if r["amplitude_mm"] == 5 and r["constant"]:
            assert r["shear_kN"] > result["vy_kN"]
        if r["amplitude_mm"] == 5 and not r["constant"]:
            assert r["code"] == -3 and r["accepted"] < 4 * r["steps_per_leg"]
            assert r["shear_kN"] == pytest.approx(result["vy_kN"])
        if r["code"]:
            assert r["failure"]["t_s"] == pytest.approx(r["time_s"])
    pairs = {}
    with (folder / "History.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if float(row["amplitude_mm"]) == 0.05:
                key = row["slab"], row["steps_per_leg"], row["time_s"]
                pairs.setdefault(key, {})[row["constant"]] = float(row["shear_kN"])
    assert len(pairs) == 960
    assert max(abs(p["True"] - p["False"]) for p in pairs.values()) < 1e-8


def test_local_comparison_refuses_a_different_accepted_history(monkeypatch):
    results = iter([({"code": -3}, [[1.0]]), ({"code": 0}, [[2.0]])])
    monkeypatch.setattr(control, "probe", lambda *args, **kwargs: next(results))
    with pytest.raises(ValueError, match="prefix"):
        control.local_comparison(None, None, 80, "-initialThenCurrent")


def test_optional_rejection25_receipts():
    if not os.getenv("M6_HEADER_25_RESULTS"):
        pytest.skip("Optional --rejection-25 native results")
    folder = Path(os.environ["M6_HEADER_25_RESULTS"])
    result = json.loads((folder / "Results.json").read_bytes())
    assert control.digest(folder / "History.csv") == result["history_sha256"]
    assert control.digest(Path(control.__file__)) == result["script_sha256"]
    assert result["engineering_acceptance"] is False
    oid, count = control.REJECTION_25[result["axis"]]
    assert result["object"] == oid and result["smooth"]
    assert result["convergence"] == {
        "test": "NormDispIncr",
        "tolerance": 1e-7,
        "max_iterations": 24,
    }
    assert result["source_rejection"]["failure_index"] == "25"
    assert float(result["source_rejection"]["dt_s"]) == pytest.approx(0.4 / count)
    baseline, retry = result["runs"]
    assert baseline["code"] == -3 and retry["code"] == 0
    assert baseline["failure"] == retry["rejected_attempts"][0]
    assert baseline["failure"]["algorithm"] == ["NewtonLineSearch"]
    assert (
        retry["matching_prefix_rows"]
        == baseline["accepted"]
        == {"576": 305, "825": 478}[oid]
    )
    assert retry["recovered_steps"] == [baseline["accepted"] + 1]
    (transition,) = retry["transitions"]
    assert (
        transition["prior_slip_increment_m"] * transition["recovered_slip_increment_m"]
        < 0
    )
    assert transition["after"]["iterations"] == 2
    assert transition["after"]["tangent_kN_m"] == pytest.approx(
        result["vy_kN"] / result["sy_m"]
    )
    assert retry["free_force_kN"] < 1e-6 and retry["free_moment_kNm"] < 1e-6
    with (folder / "History.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == retry["accepted"] == 4 * count
    path = control.commands(0.005, count, True)
    for k, row in enumerate(rows, 1):
        assert row["accepted_by"] == (
            "initial_current" if k in retry["recovered_steps"] else "line_search"
        )
        assert float(row["time_s"]) == pytest.approx(0.4 * k / count)
        assert float(row["displacement_m"]) == pytest.approx(path[k], abs=1e-10)
        assert abs(float(row["balance_kN"])) < 1e-6


def test_optional_solver_receipts():
    if not os.getenv("M6_HEADER_586_SOLVERS"):
        pytest.skip("Optional separately generated nonlinear solver comparison")
    folder = Path(os.environ["M6_HEADER_586_SOLVERS"])
    report = json.loads((folder / "Results.json").read_bytes())
    assert control.digest(folder / "History.csv") == report["history_sha256"]
    assert control.digest(Path(control.__file__)) == report["script_sha256"]
    assert report["engineering_acceptance"] is False
    assert report["convergence"] == {
        "test": "NormDispIncr",
        "tolerance": 1e-7,
        "max_iterations": 24,
    }
    assert report["newton_probe"]["initial_then_current"] == pytest.approx(
        [0.2, 0.8, 0]
    )
    history = defaultdict(list)
    with (folder / "History.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            assert row["constant"] == "False" and float(row["amplitude_mm"]) == 5
            key = row["policy"], row["slab"] == "True", int(row["steps_per_leg"])
            history[key].append(row)
    assert len(report["runs"]) == len(history) == 12
    for record in report["runs"]:
        method, slab, count = record["method"], record["slab"], record["steps_per_leg"]
        rows = history[method, slab, count]
        assert len(rows) == record["accepted"]
        assert record["shear_kN"] == pytest.approx(report["vy_kN"])
        assert record["free_force_kN"] < 1e-5 and record["free_moment_kNm"] < 1e-5
        if method == "initial_current":
            assert record["code"] == 0 and len(rows) == 4 * count
            assert record["retry"] == ["Newton", report["newton_probe"]["flag"]]
            assert (
                len(record["recovered_steps"]) == len(record["rejected_attempts"]) > 0
            )
        if method == "newton":
            assert record["code"] == -3
            failure = record["failure"]
            norms = failure["norm_disp_incr"]
            assert len(norms) == 24 and min(norms) > 1e-7
            assert norms[-1] == pytest.approx(failure["last_increment_norm"], rel=1e-10)
            if count == 40 and not report["smooth"]:
                diagnostic = record["adjacent_iterations"]
                assert diagnostic["caps"] == [22, 23, 24]
                assert diagnostic["dimension"] == (57 if slab else 24)
                assert max(norms[1:]) - min(norms[1:]) < 1e-11
                assert diagnostic["first_pair_sum_norm"] < 1e-12
                assert diagnostic["last_pair_sum_norm"] < 1e-12
                assert diagnostic["two_apart_difference_norm"] < 1e-12
                corrections = [
                    f["j_UZ_m"] - f["i_UZ_m"]
                    for f in [*diagnostic["early_stops"], failure]
                ]
                assert corrections[0] > 0
                assert corrections[0] == pytest.approx(-corrections[1], abs=1e-12)
                assert corrections[0] == pytest.approx(corrections[2], abs=1e-12)
        if method == "line_search":
            assert record["retry"] == ["NewtonLineSearch"]
        path = control.commands(0.005, count, report["smooth"])
        u = v = work = 0.0
        recovered = []
        for k, row in enumerate(rows, 1):
            assert float(row["time_s"]) == pytest.approx(0.4 * k / count)
            assert float(row["displacement_m"]) == pytest.approx(path[k], abs=1e-10)
            assert abs(float(row["balance_kN"])) < 1e-6
            if row["accepted_by"] != "newton":
                assert row["accepted_by"] == method
                recovered.append(k)
            slip, shear = float(row["slip_m"]), float(row["shear_kN"])
            work += 0.5 * (v + shear) * (slip - u)
            u, v = slip, shear
            assert float(row["work_kJ"]) == pytest.approx(work, abs=1e-10)
        assert recovered == record.get("recovered_steps", [])
        assert work == pytest.approx(record["work_kJ"], abs=1e-10)
