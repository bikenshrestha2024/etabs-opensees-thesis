"""Cracked wall panel in OpenSeesPy: the Krylov sequence finishes load cycles at one fixed tolerance."""
import json
from pathlib import Path

import openseespy.opensees as ops
import pytest

from components.nonlinear_time_history.material_source_sets import peer_single_source
from components.nonlinear_time_history.runner_and_gui import KRYLOV_LIMITS, KRYLOV_METHODS, _advance_nonlinear_interval
from components.validation.parameter_studies import CM, MPF

ROOT = Path(__file__).resolve().parent.parent
WIDTH, HEIGHT, THICK = 1.2, 3.8, 0.6


def panel(axial_mpa):
    """Fixed base, sliding top without rotation, axial stress applied first."""
    source = peer_single_source()
    steel, concrete, law = source["wall_steel"], source["wall_concrete"], source["fsam"]
    patch = json.loads((ROOT / "Material_Catalog/PEER_Web_ESFI_Patch.json").read_text(encoding="utf-8-sig"))["parameters"]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, (x, z) in enumerate(((0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)), 1):
        ops.node(tag, x, 0.0, z)
        ops.fix(tag, *([1] * 6 if tag < 3 else [0, 1, 0, 1, 1, 1]))
    ops.uniaxialMaterial("SteelMPF", 11, *[steel[k] * (1000 if k in ("fyp", "fyn", "E0") else 1) for k in MPF])
    ops.uniaxialMaterial("ConcreteCM", 12, *[concrete[k] * (1000 if k in ("fpcc", "Ec", "ft") else 1) for k in CM])
    ops.nDMaterial("FSAM", 13, 0.0, 11, 11, 12, patch["rho_x"], patch["rho_y"], law["nu"], law["alpha"])
    ops.element("E_SFI_MVLEM_3D", 21, 1, 2, 3, 4, 5, "-thick", *[THICK] * 5, "-width", *[WIDTH / 5] * 5, "-mat", *[13] * 5,
                "-CoR", 0.4, "-ThickMod", 0.63, "-Poisson", patch["nu"])
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for tag in (3, 4):
        ops.load(tag, 0, 0, -axial_mpa * 1000 * WIDTH * THICK / 2, 0, 0, 0)
    ops.equalDOF(3, 4, 1)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-6, 40)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.1)
    ops.analysis("Static", "-noWarnings")
    assert ops.analyze(10) == 0
    ops.loadConst("-time", 0.0)
    ops.timeSeries("Linear", 3)
    ops.pattern("Plain", 3, 3)
    ops.load(3, 1, 0, 0, 0, 0, 0)


def cycles(sequence, axial_mpa, drifts=(0.0025, 0.005), step=1e-4):
    """Drift reached before every method of the sequence rejects a step, and whether all cycles finished."""
    panel(axial_mpa)
    now = 0.0
    for drift in drifts:
        for target in (drift, -drift, 0.0):
            sign = 1 if target > now else -1
            ops.integrator("DisplacementControl", 3, 1, sign * step * HEIGHT)
            for _ in range(round(abs(target - now) / step)):
                for algorithm, limit in sequence:
                    ops.test("NormDispIncr", 1e-6, limit)
                    ops.algorithm(*algorithm)
                    if ops.analyze(1) == 0:
                        break
                else:
                    ops.wipe()
                    return now, False
                now += sign * step
            now = target
    ops.wipe()
    return now, True


@pytest.mark.parametrize("axial_mpa", (0.0, 3.0, 6.0))
def test_krylov_sequence_finishes_wall_cycles(axial_mpa):
    assert cycles(tuple(KRYLOV_METHODS.values()), axial_mpa)[1]


class Recorder:
    """Solver stand-in that rejects a chosen number of attempts."""

    def __init__(self, rejected):
        self.rejected, self.now, self.calls = rejected, 0.0, []

    def getTime(self):
        return self.now

    def test(self, _name, tolerance, limit, _flag):
        self.setting = (tolerance, limit)

    def algorithm(self, *arguments):
        self.calls.append((arguments, *self.setting))

    def analyze(self, _count, dt):
        if self.rejected:
            self.rejected -= 1
            return -3
        self.now += dt
        return 0

    def getNodeTags(self):
        return []

    def testIter(self):
        return 3


def test_strategy_uses_krylov_from_the_first_attempt_at_one_tolerance():
    domain = Recorder(3)
    settings = dict(recovery_strategy="KRYLOV_ONLY", efficient_recovery=True, convergence_tolerance=1e-7)
    _advance_nonlinear_interval(domain, 0.01, diagnostics=settings)
    assert domain.now == pytest.approx(0.01)
    assert {call[1] for call in domain.calls} == {1e-7}
    # Current tangent only, on the full step, the half step and the quarter step.
    first = KRYLOV_METHODS["KrylovCurrentTangent"][0], KRYLOV_LIMITS["KrylovCurrentTangent"]
    assert [(c[0], c[2]) for c in domain.calls[:3]] == [first] * 3
    assert settings["bisections"] == 3


def test_smallest_step_keeps_the_long_iteration_limits():
    domain = Recorder(3)
    settings = dict(recovery_strategy="KRYLOV_ONLY", efficient_recovery=True, convergence_tolerance=1e-6)
    _advance_nonlinear_interval(domain, 0.01, max_depth=1, diagnostics=settings)
    long, short = [limit for _, limit in KRYLOV_METHODS.values()], KRYLOV_LIMITS["KrylovCurrentTangent"]
    assert [c[2] for c in domain.calls[:3]] == [short, *long] and short < min(long)
