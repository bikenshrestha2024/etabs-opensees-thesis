"""Exercise solver and material guards without importing an OpenSees runtime."""

import csv
import io
import math
import os
from itertools import pairwise
from pathlib import Path
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import m6_direct_view as view
from tools.kobe_recovery import m6_fitted_kobe as run
from tools.kobe_recovery import m6_fitted_review as monitor
from tools.kobe_recovery import m6_fitted_sections as sections


@pytest.mark.parametrize("value", [math.nan, -1, 2, math.inf])
def test_dual_checks_both_blocks(value):
    for idx in (1, 4):
        values = [100, 1e-9, 0, 100, 0.001, 0]
        assert run.check_norms(values, 2, 3, 1e-8, 0.01) == (1e-9, 0.001)
        values[idx] = value
        with pytest.raises(ValueError):
            run.check_norms(values, 2, 3, 1e-8, 0.01)


@pytest.mark.parametrize("count", [0, -1, 4])
def test_missing_iteration(count):
    with pytest.raises(ValueError):
        run.check_norms([0] * 6, count, 3, 1e-8, 0.01)
    with pytest.raises(ValueError):
        run.check_norms([0] * 3, 1, 3, 1e-8, 0.01)


def test_advance_checks_rejected_and_accepted_ledger():
    ops = Mock()
    ops.getTime.return_value = 0.25
    ops.analyze.side_effect = [-3, 0]
    ops.testIter.return_value = 2
    ops.testNorm.side_effect = [[0, 4, 0, 5], [0.1, 1e-9, 12, 0.001]]
    buf = io.StringIO()
    probe = run.DualTest(ops, buf, 0.01)
    with pytest.raises(ValueError):
        probe.analyze(1, 0.01)
    for desc in [
        ("EnergyIncr", 1e-8, 2, 0),
        ("NormDispIncr", 0.001, 2, 0),
        ("NormDispIncr", 1e-8, 2, 5),
    ]:
        with pytest.raises(ValueError):
            probe.test(*desc)
    for dt, method, code in [(0.01, "ModifiedNewton", -3), (0.005, "Newton", 0)]:
        probe.test("NormDispIncr", run.DISP, 2, 0)
        ops.test.assert_called_with("NormDispAndUnbalance", 1e-8, 0.01, 2, 0)
        probe.algorithm(method)
        assert probe.analyze(1, dt) == code
    assert [row["result"] for row in csv.DictReader(buf.getvalue().splitlines())] == [
        "-3",
        "0",
    ]


def test_equilibrium_is_required_even_after_success():
    prefix = "ASSEMBLED_EQUILIBRIUM/0/"
    fields = {
        prefix + k: 0.0
        for k in (
            "l2_force_kN",
            "l2_moment_kNm",
            "unclassified_equation_count",
            "ambiguous_equation_count",
            "node_equation_query_failures",
        )
    }
    run.check_equilibrium(fields, 0.01)
    with pytest.raises(ValueError):
        run.check_equilibrium({**fields, prefix + "ambiguous_equation_count": 1}, 0.01)
    for key in fields:
        with pytest.raises(ValueError):
            run.check_equilibrium({**fields, key: math.nan}, 0.01)
    with pytest.raises(ValueError):
        run.check_equilibrium(
            {**fields, prefix + "l2_force_kN": 0.008, prefix + "l2_moment_kNm": 0.008},
            0.01,
        )


@pytest.mark.parametrize("confined", [True, False])
def test_layer_identity(confined):
    api = Mock()
    adapter = sections.LayerFactory(api, (1, 2, 3), 11, confined)
    layers = [1, 0.01, 2, 0.01, 3, 0.01, 4, 0.54, 3, 0.01, 2, 0.01, 1, 0.01]
    with pytest.raises(ValueError):
        adapter.section("LayeredShell", 11, 7, *layers)
    if confined:
        adapter.uniaxialMaterial("ConcreteCM", 11, 70)
        api.uniaxialMaterial.assert_not_called()
    adapter.nDMaterial("FSAM" if confined else sections.LAW, 11, 0)
    api.nDMaterial.assert_called_once_with(sections.LAW, 11, 1, 2, 3)
    with pytest.raises(ValueError):
        adapter.section("LayeredShell", 11, 7, *layers[:-1], 0.05)
    adapter.section("LayeredShell", 11, 7, *layers)
    with pytest.raises(ValueError):
        adapter.section("LayeredShell", 11, 7, *layers)
    api.section.assert_called_once()


def test_partial_csv_and_wrong_clock(tmp_path):
    f = tmp_path / "Building_History.csv"
    text = (
        ",".join(monitor.COLUMNS)
        + "\n0,0,0,0,0,0,0\n0.01,.001,-.002,3,-4,.0001,.0002\n"
    )
    f.write_text(text + "0.02,.0012")
    assert monitor.series(f, 0.01)[-1] == [0.01, 1, -2, 3, -4, 0.01, 0.02]
    with pytest.raises(ValueError):
        monitor.series(f, 0.02)
    f.write_text(text + "0.01,0,0,0,0,0,0\n")
    with pytest.raises(ValueError):
        monitor.series(f, 0.01)


def test_cube_has_priority_and_missing_data_do_not_fall_back(tmp_path):
    d = tmp_path / "M6_Edge_Kobe" / "Load_Path" / "Step_Trials" / "Direct"
    root = tmp_path / "Fitted_Kobe"
    root.mkdir()
    assert view.fitted_file(d) is None
    (root / "Review.html").write_text("older")
    assert view.fitted_file(d) == root / "Review.html"
    assert all(c["status"] == "Check receipts" for c in monitor.publish(root))
    assert view.fitted_file(d) == root / "Cube.html"
    assert view.fitted_file(tmp_path) is None


@pytest.mark.skipif(
    not os.getenv("M6_CUBE_REVIEW"), reason="Private fitted Kobe receipt"
)
@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_recorded_aggregation(axis):
    root = Path(os.environ["M6_CUBE_REVIEW"])
    case = monitor.collect(root, axis)
    assert case["variant"] == "Cube"
    assert case["peak"] == pytest.approx(36, abs=1e-5)
    assert case["rhs"] <= 0.01
    folder = root / "Cube" / axis
    support = monitor.read(folder / "Progress.json")["scope"]["physical_supports"]
    rows = monitor.rows(folder / "Physical_32_Reactions.csv")
    floors = monitor.rows(folder / "Storey_Centre_History.csv")
    devices = monitor.rows(folder / "Native_Device_History.csv")
    for t, x, y, vx, vy, dx, dy in case["points"]:
        base = [next(rows) for _ in range(32)]
        levels = [next(floors) for _ in range(25)]
        links = [next(devices) for _ in range(40)]
        assert all(abs(float(r["time_s"]) - t) < 1e-9 for r in base + levels + links)
        assert sorted(int(r["support_tag"]) for r in base) == sorted(support)
        assert [int(r["storey"]) for r in levels] == list(range(1, 26))
        assert len({r["element_tag"] for r in links if r["device_kind"] == "FVD"}) == 40
        for component, roof, shear, drift in (("X", x, vx, dx), ("Y", y, vy, dy)):
            assert math.fsum(
                float(r["F" + component.lower() + "_kN"]) for r in base
            ) == pytest.approx(shear, abs=1e-7)
            u = [0.0] + [float(r["U" + component + "_m"]) for r in levels]
            assert u[-1] * 1000 == pytest.approx(roof)
            assert max(abs(b - a) for a, b in pairwise(u)) * 100 / 3.8 == pytest.approx(
                drift, abs=1e-9
            )
