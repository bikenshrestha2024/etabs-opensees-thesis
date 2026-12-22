"""The one-factorisation preset reaches the full-Newton P-Delta state and falls back to Newton when it stalls."""
import ast

import pytest

from components.gravity.runner_source import runner_source
from components.gravity.solver_stack import ELASTIC_SOLVER, ELASTIC_STEPS, run_static_analysis

ops = pytest.importorskip("openseespy.opensees")
H, EI = 4.0, 2.0e4
K = 3 * EI / H ** 3


def _tip(axial, steps, **solver):
    """Tip sway of a cantilever with one PDelta column, and its closed form V / (3EI/h^3 - P/h)."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, 0); ops.node(2, 0, 0, H); ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.geomTransf("PDelta", 1, 0, 1, 0)
    ops.element("elasticBeamColumn", 1, 1, 2, 0.1, EI / 1e-3, 1e7, 1e-3, 1e-3, 1e-3, 1)
    ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
    ops.load(2, 5.0, 0, -axial, 0, 0, 0)
    assert run_static_analysis(ops, steps, **solver) == 0
    sway = ops.nodeDisp(2, 1)
    ops.wipe()
    return sway, 5.0 / (K - axial / H)


def test_preset_equals_newton_and_the_closed_form(capsys):
    axial = 0.2 * K * H
    fast, exact = _tip(axial, ELASTIC_STEPS, **ELASTIC_SOLVER)
    newton, _ = _tip(axial, 20, system="UmfPack")
    assert fast == pytest.approx(exact, abs=1e-8) and newton == pytest.approx(exact, abs=1e-8)  # the 1e-8 m test
    assert "continuing with Newton" not in capsys.readouterr().out


def test_a_stalled_step_is_repeated_with_newton(capsys):
    accepted = []
    sway, exact = _tip(0.97 * K * H, 2, max_iterations=10, on_accept=lambda: accepted.append(1), **ELASTIC_SOLVER)
    assert "continuing with Newton" in capsys.readouterr().out
    assert sway == pytest.approx(exact, abs=1e-8) and len(accepted) == 2


def test_gravity_runner_uses_the_preset_only_for_elastic_models(tmp_path):
    source = runner_source(tmp_path / "OpenSees_Complete_Gravity_Model.py", tmp_path / "Gravity_Result_V110.json", [1], 100.0, 5)
    ast.parse(source)
    assert "getattr(_stack, 'ELASTIC_SOLVER', None) if model_report.get('mode') == 'elastic' else None" in source
    assert "_ct.record_gravity(ops,RESULT_PATH.parent" in source and "RESPONSE_ERRORS.append('component_transfer: '" in source
