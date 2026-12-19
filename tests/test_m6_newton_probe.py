from tools.kobe_recovery.m6_newton_probe import verify_newton
import pytest


def test_reject_existing_domain():
    class Existing:
        def getNodeTags(self):
            return [1]

    with pytest.raises(ValueError, match="fresh domain"):
        verify_newton(Existing())


def test_detect_ignored_flag(monkeypatch):
    class Stub:
        def getNodeTags(self):
            return []

        def getEleTags(self):
            return []

        def wipe(self):
            self.cleaned = True

    op = Stub()
    monkeypatch.setattr(
        "tools.kobe_recovery.m6_newton_probe._history", lambda *a: [1.0, 0.0]
    )
    with pytest.raises(ValueError, match="tangent sequence"):
        verify_newton(op)
    assert op.cleaned


def test_tangent_sequence_in_project_engine():
    import os

    if not os.environ.get("M6_OPENING_ROOT"):
        pytest.skip("requires the local M6 solver build")
    op = pytest.importorskip("openseespy.opensees")
    op.wipe()
    result = verify_newton(op)
    assert result["ordinary"] == pytest.approx([1.0, 0.0])
    assert result["initial_then_current"] == pytest.approx([0.2, 0.8, 0.0])
    assert not op.getNodeTags()
