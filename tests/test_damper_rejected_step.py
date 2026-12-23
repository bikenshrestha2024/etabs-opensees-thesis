"""[REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]"""
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history.building_exploratory import _damper_recovery
from components.nonlinear_time_history.runner_and_gui import _advance_nonlinear_interval, _configure_nonlinear_transient

DAMPER = 710001


def _run(ops, folder, *, reject, recover, halves=False):
    """Free vibration of one mass with a spring and a damper. The third step can lose its first attempt.

    With halves the third step is taken as two half steps, without a rejected attempt.
    """
    folder.mkdir()
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0.0, 0.0, 0.0)
    ops.node(2, 1.0, 0.0, 0.0)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 0, *[1] * 5)
    ops.mass(2, 10.0, *[0.0] * 5)
    ops.uniaxialMaterial("Elastic", 1, 4.0e3)
    ops.uniaxialMaterial("ViscousDamper", 2, 2.0e4, 50.0, 0.4)
    ops.element("twoNodeLink", 1, 1, 2, "-mat", 1, "-dir", 1)
    ops.element("twoNodeLink", DAMPER, 1, 2, "-mat", 2, "-dir", 1)
    ops.timeSeries("Path", 1, "-dt", 0.01, "-values", 0.0, 50.0, 90.0, 60.0, 10.0, 0.0, 0.0)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 1.0, *[0.0] * 5)
    diag = dict(evidence_output_path=str(folder / "evidence.json"), capture_equation_correction=True,
                recovery_strategy="KRYLOV_ONLY", efficient_recovery=True, convergence_test="NormDispIncr",
                convergence_tolerance=1e-10, convergence_max_iterations=40)
    _configure_nonlinear_transient(ops, tolerance=1e-10, linear_solver="UmfPack")
    proxy = Mock(wraps=ops)
    on_reject = _damper_recovery(proxy, diag, [dict(tag=DAMPER, kind="FVD")], "UmfPack") if recover else None
    trace = []
    for step in range(5):
        if reject and step == 2:
            pending = [True]

            def test(name, tolerance, iterations, flag):
                if pending:
                    pending.pop()
                    return ops.test(name, 1e-30, 1, flag)
                return ops.test(name, tolerance, iterations, flag)

            proxy.test.side_effect = test
        for dt in (0.005, 0.005) if halves and step == 2 else (0.01,):
            _advance_nonlinear_interval(proxy, dt, diagnostics=diag, on_reject=on_reject)
        trace += [ops.nodeDisp(2, 1), ops.nodeVel(2, 1), ops.eleResponse(DAMPER, "basicForce")[0]]
    return trace, diag


def test_damped_model_recovers_from_a_rejected_step(tmp_path):
    ops = pytest.importorskip("openseespy.opensees")
    try:
        clean, _ = _run(ops, tmp_path / "clean", reject=False, recover=True, halves=True)
        with pytest.raises(RuntimeError, match="Non-finite trial response"):
            _run(ops, tmp_path / "old", reject=True, recover=False)
        recovered, diag = _run(ops, tmp_path / "new", reject=True, recover=True)
    finally:
        ops.wipe()
    assert diag["maxwell_rollback_recoveries"] == 1
    assert diag["bisections"] == 1
    assert max(map(abs, clean)) > 1.0
    assert recovered == pytest.approx(clean, rel=1e-6, abs=1e-9)


def test_layouts_without_dampers_keep_their_retry_rules():
    diag = {}
    assert _damper_recovery(None, diag, [], "UmfPack") is None
    assert diag == {}
