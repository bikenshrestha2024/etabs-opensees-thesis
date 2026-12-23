"""[REF docs/source/components/model/lintel_beam_hinge.py.md]"""
import pytest

from components.model.lintel_beam_hinge import hinge_stiffness_factor
from components.nonlinear_time_history.damped_outrigger import make_plan
from components.sections.lintel_diagonal_design import hinge_for_demand

DEMAND = dict(vu_kN=1500, fy_mpa=500, alpha_deg=35, fck_mpa=55.8)


def test_softer_start_changes_only_the_elastic_slip():
    stiff, soft = hinge_for_demand(**DEMAND), hinge_for_demand(**DEMAND, rigidity=20.0)
    a, b = stiff["backbone"], soft["backbone"]
    assert b["points"][0][0] == pytest.approx(10 * a["points"][0][0])
    assert [f for _, f in b["points"]] == [f for _, f in a["points"]]
    plastic = [[s - points[0][0] for s, _ in points] for points in (a["points"], b["points"])]
    assert plastic[1] == pytest.approx(plastic[0])
    assert b["table5"] == a["table5"]
    # Beam and hinge act in series: 0.5% extra shear flexibility at 200 and 5% at 20.
    kb = stiff["k_beam_kN_per_m"]
    vn, slip = b["points"][0][1], b["points"][0][0]
    assert slip / (vn / kb) == pytest.approx(0.05)


def test_factor_is_read_from_the_run_settings(monkeypatch):
    monkeypatch.delenv("OPENSEES_LINTEL_HINGE_STIFFNESS", raising=False)
    assert hinge_stiffness_factor() == 200.0
    monkeypatch.setenv("OPENSEES_LINTEL_HINGE_STIFFNESS", "20")
    assert hinge_stiffness_factor() == 20.0
    monkeypatch.setenv("OPENSEES_LINTEL_HINGE_STIFFNESS", "5")
    with pytest.raises(ValueError):
        hinge_stiffness_factor()


def test_building_runs_start_at_20_and_200_stays_selectable():
    base = dict(event="Kobe", orientation="YX", limit_state="ULS")
    assert make_plan(**base)["hinge_stiffness"] == 20.0
    assert make_plan(**base, hinge_stiffness=200.0)["hinge_stiffness"] == 200.0
    with pytest.raises(ValueError):
        make_plan(**base, hinge_stiffness=50.0)
