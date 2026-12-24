"""RC fibre beams under a rigid floor. [REF docs/source/tests/test_beam_axial_release.py.md]"""
import numpy as np
import pytest

from components.model import beam_axial_release as release
from components.nonlinear_time_history.damped_outrigger import make_plan
from components.nonlinear_time_history.designed_reinforcement import DesignedModel

ops = pytest.importorskip("openseespy.opensees")
WIDTH, DEPTH, SPAN = 600., 800., 6.
E, AREA = 33.5e6, WIDTH * DEPTH * 1e-6


@pytest.fixture(autouse=True)
def space():
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    yield
    ops.wipe()


def _section():
    """600 x 800 beam, three 25 mm bars at the top and at the bottom, 10 mm hoops at 100 mm."""
    bars = [(y, z, 490.9) for z in (-337.5, 337.5) for y in (-237.5, 0., 237.5)]
    return DesignedModel(ops, dict(steel_fy_MPa=500.)).section("BEAM", WIDTH, DEPTH, 45., bars, 40., 10., 100., 25., 4, 2)


def _beam(ratio, floor):
    """One beam bent at both ends. ``floor`` keeps its two ends the same distance apart, as a rigid floor does."""
    ops.node(1, 0., 0., 0.)
    ops.node(2, SPAN, 0., 0.)
    ops.fix(1, 1, 1, 1, 1, 0, 1)
    ops.fix(2, int(floor), 1, 1, 1, 0, 1)
    ops.geomTransf("PDelta", 1, 0., 0., 1.)
    release.integrate(ops, 1, _section(), ratio, modulus=E, area=AREA)
    ops.element("forceBeamColumn", 1, 1, 2, 1, 1, "-iter", 30, 1e-10)


def _bend(turns=(.0025, -.0025, .005, -.005, .01, -.01, 0.)):
    """End moment history and the largest axial force of the beam while both ends turn together."""
    ops.timeSeries("Path", 1, "-dt", 1., "-values", 0., *turns)
    ops.pattern("Plain", 1, 1)
    ops.sp(1, 5, 1.)
    ops.sp(2, 5, 1.)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-9, 60)
    ops.algorithm("KrylovNewton")
    ops.integrator("LoadControl", .02)
    ops.analysis("Static", "-noWarnings")
    moment, axial = [], 0.
    for _ in range(50 * len(turns)):
        assert ops.analyze(1) == 0
        force = ops.eleResponse(1, "localForce")
        moment.append(force[4])
        axial = max(axial, abs(force[0]))
    return np.array(moment), axial


def test_a_released_beam_under_a_rigid_floor_bends_like_a_beam_that_is_free_to_lengthen():
    results = {}
    for name, ratio, floor in (("free", release.HELD, False), ("held", release.HELD, True), ("released", release.START, True)):
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        _beam(ratio, floor)
        results[name] = _bend()
    strength = abs(results["free"][0]).max()
    # Hand value: 1473 mm2 x 500 MPa x about 0.70 m lever arm = 515 kNm at yield, plus hardening.
    assert 515 < strength < 800
    assert abs(results["held"][0]).max() > 1.5 * strength and results["held"][1] > 2000
    np.testing.assert_allclose(results["released"][0], results["free"][0], atol=.005 * strength)
    assert results["released"][1] < 10


def test_the_release_leaves_bending_shear_and_torsion_stiffness_unchanged():
    moved = []
    for ratio in (release.HELD, release.START):
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(1, 0., 0., 0.)
        ops.node(2, SPAN, 0., 0.)
        ops.fix(1, *[1] * 6)
        ops.geomTransf("Linear", 1, 0., 0., 1.)
        release.integrate(ops, 1, _section(), ratio, modulus=E, area=AREA)
        ops.element("forceBeamColumn", 1, 1, 2, 1, 1, "-iter", 30, 1e-10)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 0., 3., 5., 2., 0., 0.)
        ops.system("UmfPack")
        ops.test("NormDispIncr", 1e-10, 60)
        ops.integrator("LoadControl", 1.)
        ops.analysis("Static", "-noWarnings")
        assert ops.analyze(1) == 0
        moved.append([ops.nodeDisp(2, dof) for dof in (2, 3, 4, 5, 6)])
    np.testing.assert_allclose(moved[1], moved[0], rtol=1e-4)


def test_beam_lengthening_is_reported():
    _beam(release.START, floor=True)
    _bend((.01,))
    grown = release.lengthening(ops, 1, SPAN)
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    _beam(release.HELD, floor=False)
    _bend((.01,))
    assert ops.nodeDisp(2, 1) > .002
    assert grown == pytest.approx(ops.nodeDisp(2, 1), rel=.02)
    assert release.lengthening(ops, 1, SPAN) is None


def test_the_run_setting_reaches_the_model_and_the_old_beams_stay_available(monkeypatch):
    monkeypatch.delenv(release.SETTING, raising=False)
    assert release.axial_ratio() == release.HELD
    monkeypatch.setenv(release.SETTING, "1e-05")
    assert release.axial_ratio() == 1e-5
    monkeypatch.setenv(release.SETTING, "0.5")
    with pytest.raises(ValueError, match="beam axial stiffness"):
        release.axial_ratio()
    base = dict(event="Kobe", orientation="XY", limit_state="ULS")
    assert make_plan(**base)["beam_axial"] == release.START < 1e-3
    assert make_plan(**base, beam_axial=1.0)["beam_axial"] == release.HELD
    with pytest.raises(ValueError):
        make_plan(**base, beam_axial=.5)


def test_compatibility_torsion_reduces_only_the_torsion_of_the_named_beams():
    """NBC 105:2025 section 3.4, printed p. 19: 10 % of the uncracked torsional stiffness for compatibility torsion."""
    row = dict(width_mm=480., depth_mm=1000., fck_MPa=45., top=[3, 25., 1], bottom=[3, 25., 1], side=[0, 0.],
               hoops=dict(hoop_mm=10., legs=4, spacing_mm=100.))
    design = dict(steel_fy_MPa=500., cover_mm=dict(BEAM=40., COLUMN=40.), columns=[], beams=[dict(row, segments=[0, 1]), dict(row, segments=[2])])
    payload = dict(frames=[dict(category="BEAM", object=name) for name in ("7", "7", "8")])
    model = DesignedModel(ops, design)
    tags = model.frames(payload, {"7": .1})
    assert tags[0] == tags[1] != tags[2] and [r["torsion_factor"] for r in model.rows] == [.1, 1.]
    assert model.frames(payload)[0] == tags[2], "without a factor every beam keeps its full torsional stiffness"
    twist = {}
    for n, tag in enumerate((tags[0], tags[2]), 1):
        a, b = 10 * n + 1, 10 * n + 2
        ops.node(a, 0., 0., 0.)
        ops.node(b, SPAN, 0., 0.)
        ops.fix(a, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("Linear", 50 + n, 0., 0., 1.)
        ops.beamIntegration("Lobatto", 50 + n, tag, 5)
        ops.element("forceBeamColumn", 50 + n, a, b, 50 + n, 50 + n)
    ops.timeSeries("Linear", 9)
    ops.pattern("Plain", 9, 9)
    for n in (1, 2):
        ops.load(10 * n + 2, 0., 0., 0., 5., 0., 0.)
    ops.system("BandGeneral")
    ops.numberer("RCM")
    ops.constraints("Plain")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Newton")
    ops.test("NormUnbalance", 1e-8, 20)
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    twist = [ops.nodeDisp(10 * n + 2, 4) for n in (1, 2)]
    assert twist[0] == pytest.approx(10 * twist[1], rel=1e-6)
