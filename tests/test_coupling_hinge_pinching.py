"""Pinching of the coupling-beam shear hinge. [REF docs/source/components/sections/coupling_beam_hinge.py.md]"""
import numpy as np
import openseespy.opensees as ops
import pytest

from components.model import lintel_beam_hinge as beams
from components.nonlinear_time_history.damped_outrigger import make_plan
from components.sections import coupling_beam_hinge as hinge
from components.sections.lintel_diagonal_design import hinge_for_demand
from components.sections.verified_source_values import value
from components.ui.studio_damped_nltha import job_command

BASE = dict(event="Kobe", orientation="XY", limit_state="ULS")


@pytest.fixture(scope="module")
def points():
    return hinge_for_demand(vu_kN=2700, fy_mpa=500, alpha_deg=33, fck_mpa=45, rigidity=20.0)["backbone"]["points"]


def drive(points, pinching, path, steps=200):
    """Force of the hinge at every step of a displacement path."""
    kind, arguments = hinge.hinge_material(points, pinching)
    ops.wipe()
    ops.uniaxialMaterial(kind, 1, *arguments)
    ops.testUniaxialMaterial(1)
    slip = np.concatenate([np.linspace(a, b, steps)[1:] for a, b in zip([0.0, *path], path)])
    force = []
    for s in slip:
        ops.setStrain(float(s))
        force.append(ops.getStress())
    ops.wipe()
    return slip, np.array(force)


def test_first_loading_keeps_the_same_strength_curve(points):
    slip, pinched = drive(points, "TESTED", [1.2 * points[2][0]], steps=2000)
    _, plain = drive(points, "NONE", [1.2 * points[2][0]], steps=2000)
    assert pinched == pytest.approx(plain, abs=1e-3 * points[0][1])


@pytest.mark.parametrize("rotation", [0.0025, 0.01, 0.03])
def test_reloading_starts_at_the_tested_force_and_aims_at_the_last_peak(points, rotation):
    peak, strength = 2.0 * rotation, points[0][1]
    slip, force = drive(points, "TESTED", [peak, -peak, peak, -peak, peak], steps=2001)
    assert np.isfinite(force).all() and np.abs(force).max() == pytest.approx(strength, rel=1e-3)
    s, f = slip[-2000:], force[-2000:]                 # last way from the negative to the positive peak
    unload = value("koh2017.P07.uForce", "1") * strength
    corner = -peak + (strength + unload) / (strength / points[0][0])
    line = unload + (strength - unload) * (s - corner) / (peak - corner)
    on_the_way = s > corner + 0.02 * peak
    assert f[on_the_way] == pytest.approx(line[on_the_way], abs=0.03 * strength)


def test_pinching_lowers_the_energy_of_a_loop(points):
    def work(pinching):
        s, f = drive(points, pinching, [0.02, -0.02] * 3 + [0.0])
        return float(np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(s)))

    assert 0.80 < work("TESTED") / work("NONE") < 0.92


def test_an_irregular_path_stays_inside_the_strength_curve(points):
    path = (np.random.default_rng(7).normal(0, 0.012, 60)).tolist()
    s, f = drive(points, "TESTED", path)
    assert np.isfinite(f).all() and np.abs(f).max() <= points[0][1] * 1.001
    assert np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(s)) > 0


def test_the_setting_is_checked(monkeypatch, points):
    monkeypatch.delenv("OPENSEES_LINTEL_HINGE_PINCHING", raising=False)
    assert beams.hinge_pinching() == "TESTED"
    monkeypatch.setenv("OPENSEES_LINTEL_HINGE_PINCHING", "none")
    assert beams.hinge_pinching() == "NONE"
    monkeypatch.setenv("OPENSEES_LINTEL_HINGE_PINCHING", "0.5")
    with pytest.raises(ValueError, match="TESTED, NONE, TRIAL or D80_FIT"):
        beams.hinge_pinching()
    with pytest.raises(ValueError, match="TESTED, NONE, TRIAL or D80_FIT"):
        hinge.hinge_material(points, "SOME")


def test_a_building_run_has_pinching_and_names_it_in_its_command(tmp_path):
    assert make_plan(**BASE)["hinge_pinching"] == "TESTED"
    plan = make_plan(**BASE, hinge_pinching="NONE")
    command = job_command(dict(root=tmp_path, model_sha256="0" * 64, plan=plan))
    assert command[command.index("--hinge-pinching") + 1] == "NONE"
    with pytest.raises(ValueError, match="pinching"):
        make_plan(**BASE, hinge_pinching="SOME")
