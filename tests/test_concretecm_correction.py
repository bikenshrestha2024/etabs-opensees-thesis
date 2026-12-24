"""The wall-concrete correction. [REF docs/source/tests/test_concretecm_correction.py.md]"""
import json
import math
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from components.nonlinear_time_history import concretecm_correction as cc

ROOT = Path(__file__).resolve().parents[1]


def _fresh(code):
    """Each native check runs in its own process, because the correction stays active in a process."""
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


def _registered():
    try:
        import openseespy.opensees as ops
        return cc.library_identity(ops)["sha256"] == cc.LIBRARY_SHA256
    except Exception:
        return False


native = pytest.mark.skipif(not _registered(), reason="needs the registered Windows OpenSeesPy library")
START = "import json, openseespy.opensees as ops\nfrom components.nonlinear_time_history import concretecm_correction as cc\n"


def test_the_replacement_code_has_the_same_length_and_changes_two_places():
    assert [c["name"] for c in cc.CORRECTIONS] == ["RULE_12_END_POINT", "ONE_CURVE_CHOICE"]
    for item in cc.CORRECTIONS:
        assert len(item["before"]) == len(item["after"]) and item["before"] != item["after"]


@native
def test_the_installed_library_has_both_defects():
    rows = _fresh(START + "print(json.dumps(cc.behaviour(ops)))")
    wrong = {row["defect"] for row in rows if not row["matches"]}
    assert wrong == {"RULE_12_END_POINT", "ONE_CURVE_CHOICE"}


@native
def test_prepare_corrects_the_loaded_copy_and_leaves_the_file_alone():
    out = _fresh(START + "a = cc.prepare(ops); b = cc.prepare(ops)\n"
                 "print(json.dumps([a, b, cc.library_identity(ops)]))")
    first, second, after = out
    assert first["status"] == "CORRECTED_IN_MEMORY" and second["status"] == "CORRECTED_IN_MEMORY"
    assert all(row["matches"] for row in first["checks"]) and len(first["checks"]) >= 6
    assert after["sha256"] == cc.LIBRARY_SHA256 == first["library_sha256"]
    assert first["file_on_disk_changed"] is False and str(Path.home()) not in json.dumps(first)


@native
def test_off_puts_the_original_code_back_for_comparison_runs():
    out = _fresh(START + "cc.prepare(ops); off = cc.prepare(ops, 'OFF')\nprint(json.dumps([off, cc.behaviour(ops)]))")
    assert out[0]["status"] == "ORIGINAL_BY_REQUEST"
    assert not all(row["matches"] for row in out[1])


@native
def test_a_wall_concrete_history_stays_within_its_strength():
    """Random earthquake-like strains. The original library reaches 1e13 kPa on such paths."""
    code = START + '''
import numpy as np
cc.prepare(ops); worst = 0.0
for seed in range(150):
    rng = np.random.default_rng(seed); x = np.linspace(0, 1, 600); size = 10 ** rng.uniform(-4.5, -2.4)
    e = -10 ** rng.uniform(-4.5, -3) * np.minimum(1, x * 20) + sum(size * rng.uniform(.05, 1) * np.sin(2 * np.pi * (f * x + rng.uniform())) / 2 for f in (3, 7, 18, 45, 110))
    ops.wipe(); ops.uniaxialMaterial("ConcreteCM", 1, *cc.CARD); ops.testUniaxialMaterial(1)
    for value in e:
        ops.setStrain(float(value)); worst = max(worst, abs(ops.getStress()))
        for step in (-1e-11, 1e-11):
            ops.setTrialStrain(float(value) + step); worst = max(worst, abs(ops.getStress()))
        ops.setTrialStrain(float(value))
print(json.dumps(worst))
'''
    assert _fresh(code) <= -cc.CARD[0] * (1 + 1e-9)


class _Library:
    """A stand-in whose concrete is right or wrong."""

    def __init__(self, correct):
        self.correct, self.row = correct, None

    def wipe(self):
        self.step = []

    def uniaxialMaterial(self, *_):
        pass

    def testUniaxialMaterial(self, _):
        pass

    def setStrain(self, value):
        self.step.append(round(value * 1e6, 6))

    def _expected(self):
        return next(c["expected"] for c in cc.CASES if list(c["microstrain"]) == self.step)

    def getStress(self):
        return self._expected()[0] if self.correct else math.inf

    def getTangent(self):
        return self._expected()[1]


def test_another_library_is_accepted_only_when_its_concrete_is_right(monkeypatch):
    monkeypatch.setattr(cc, "library_identity", lambda ops: dict(sha256="0" * 64, name="opensees.so"))
    assert cc.prepare(_Library(True))["status"] == "LIBRARY_ALREADY_CORRECT"
    with pytest.raises(RuntimeError, match="concretecm_correction"):
        cc.prepare(_Library(False))
    assert cc.prepare(_Library(False), "OFF")["status"] == "ORIGINAL_BY_REQUEST"
    with pytest.raises(ValueError):
        cc.prepare(_Library(True), "MAYBE")


def test_unexpected_code_in_the_registered_library_is_refused(monkeypatch):
    # Keep the registered Windows path under test on Linux CI without changing the interpreter platform.
    monkeypatch.setattr(cc, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(cc, "library_identity", lambda ops: dict(sha256=cc.LIBRARY_SHA256, name="opensees.pyd"))
    monkeypatch.setattr(cc, "_read", lambda ops, address, size: b"\0" * size)
    monkeypatch.setattr(cc, "_write", lambda *a: pytest.fail("must not write"))
    with pytest.raises(RuntimeError, match="unexpected"):
        cc.prepare(SimpleNamespace(wipe=lambda: None))


def test_every_nonlinear_wall_run_uses_the_correction_and_saves_it():
    text = (ROOT / "components/nonlinear_time_history/building_exploratory.py").read_text(encoding="utf-8")
    assert "concretecm_correction.prepare(" in text and "wall_concrete_library" in text
