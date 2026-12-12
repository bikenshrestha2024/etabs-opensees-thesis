import math
from components.nonlinear_time_history import damped_nltha_input_register as reg


def test_register_rows_have_status_and_gaps_are_not_filled():
    rows = reg.build_register({"inherent_damping_ratio": 0.025, "convergence_tolerance": 1e-6})
    by = {r["input"]: r for r in rows}
    assert by["alpha (velocity exponent)"]["status"] == reg.LITERATURE
    assert by["Temperature dependence of Cd"]["value"] is None and by["Temperature dependence of Cd"]["status"] == reg.GAP
    assert by["Boundary-zone length"]["status"] == reg.GAP


def test_cd_mm_to_m_conversion_is_consistent():
    rows = {r["input"]: r for r in reg.build_register()}
    assert "True" in rows["Cd, kN-m-s basis"]["note"]


def test_capacity_check_flags_unbuildable_linear_lot():
    lot = {"assignments": {"F1": {"parameters": {"Cd": 664919.0, "alpha": 1.0, "K": 475113.0}}}}
    chk = reg.lot_capacity_check(lot, 2000.0)["F1"]
    assert math.isclose(chk["velocity_at_Fmax_m_s"], 2000.0 / 664919.0)
    assert chk["velocity_at_Fmax_m_s"] < 0.01
