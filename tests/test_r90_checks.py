"""R90 design replay and coupling-beam cyclic sensitivity."""

import csv

import numpy as np
import pytest

from components.nonlinear_time_history.damped_outrigger import make_plan
from components.sections.coupling_beam_hinge import hinge_material
from components.sections.lintel_diagonal_design import hinge_for_demand
from components.sections.retained_fvd import REPORT


def table(name):
    with (REPORT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def test_all_fixed_section_results():
    rows = table("CouplingReplay")
    assert len({(v["layout"], v["beam"]) for v in rows}) == len(rows) == 700
    triggered = [v for v in rows if v["required"] == "1"]
    assert len(triggered) == 596
    assert sum(float(v["old_same_end"]) > 1 for v in triggered) == 596
    assert max(float(v["same_end"]) for v in rows) == pytest.approx(0.99840719)
    assert all(
        float(v["same_end"]) <= float(v["paired_case_max"]) + 1e-10 for v in rows
    )
    assert min(float(v["old_33deg"]) for v in triggered) > 1
    for v in rows:
        angle = np.radians(float(v["angle_deg"]))
        area = (
            (float(v["Veq_kN"]) / np.sin(angle) + float(v["Nabs_kN"]) / np.cos(angle))
            * 1000
            / 870
        )
        assert float(v["need_mm2"]) == pytest.approx(area)
        assert 0 < float(v["paired_case_max"]) <= float(v["interaction"]) + 1e-10 <= 1
        assert float(v["seat_reserve_mm"]) >= 200
    trials = table("AnnexBTrials")
    assert sum(float(v["use_500"]) > 1 for v in trials) == 46
    assert sum(float(v["use_550"]) > 1 for v in trials) == 44
    checks = table("ShearChecks")
    assert len(checks) == 11375
    spectrum = [q for q in checks if q["state"] == "ULS" and q["method"] == "MRSM"]
    assert (
        sum(float(q["depth_use"]) > 1 for q in spectrum if q["kind"] == "PIER") == 350
    )
    assert (
        sum(float(q["depth_use"]) > 1 for q in spectrum if q["kind"] == "COUPLING_BEAM")
        == 388
    )
    assert (
        sum(
            float(q["gross_beam_or_pier_use"]) > 1
            for q in spectrum
            if q["kind"] == "COUPLING_BEAM"
        )
        == 320
    )
    assert not any(
        float(q["depth_use"]) > 1 for q in checks if q["method"] == "Gravity"
    )


def test_trial_pinching_only_on_nonlinear_hinge():
    inputs = {"event": "Kobe", "orientation": "XY", "limit_state": "ULS"}
    assert make_plan(**inputs)["hinge_pinching"] == "TESTED"
    with pytest.raises(ValueError, match="pinching"):
        make_plan(**inputs, hinge_pinching="TRIAL")
    assert (
        make_plan(**inputs, hinge_pinching="TRIAL", level="NONLINEAR_RC")["hinge_pinching"]
        == "TRIAL"
    )


def test_same_monotonic_response_and_different_reloading():
    ops = pytest.importorskip("openseespy.opensees")
    points = hinge_for_demand(
        vu_kN=2718.577, fck_mpa=45, fy_mpa=500, alpha_deg=29.25, rigidity=20,
        fc_cylinder_mpa=45,    # as in the saved table, which put the cube strength here
    )["backbone"]["points"]
    rows = table("PinchingLoop")
    amp = 0.6 * points[1][0]
    path = np.concatenate(
        [np.linspace(i * amp, j * amp, 121)[1:] for i, j in [(0, 1), (1, -1), (-1, 1)]]
    )
    assert np.allclose(path, [float(r["slip_m"]) for r in rows])
    result = {}
    try:
        for mode, setting in (("REFERENCE", "NONE"), ("TRIAL", "TRIAL")):    # the table keeps the first name of NONE
            ops.wipe()
            kind, arguments = hinge_material(points, setting)
            ops.uniaxialMaterial(kind, 1, *arguments)
            ops.testUniaxialMaterial(1)
            values = []
            for x in path:
                ops.setStrain(float(x))
                values.append(ops.getStress())
            result[mode] = values
            assert np.allclose(
                values, [float(r[mode.lower() + "_kN"]) for r in rows], atol=1.0e-6
            )
        assert np.allclose(result["REFERENCE"][:120], result["TRIAL"][:120])
        assert not np.allclose(result["REFERENCE"], result["TRIAL"])
    finally:
        ops.wipe()


def test_legacy_jobs_stay_without_pinching():
    from components.ui.studio_damped_nltha import _asked

    legacy = {"duration_s": 0}
    assert _asked(legacy) == _asked({**legacy, "hinge_pinching": "NONE"})
    assert _asked(legacy) != _asked({**legacy, "hinge_pinching": "TRIAL"})
