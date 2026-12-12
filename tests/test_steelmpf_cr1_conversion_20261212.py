"""Regression: PEER prints absolute MP curvature a1 = 18.5; OpenSees SteelMPF needs cR1 = a1/R0 = 0.925."""
import pytest

ops = pytest.importorskip("openseespy.opensees")


def test_wall_reference_steel_stays_bounded_over_a_strain_cycle():
    from components.sections.definitions import define_wall_reference_materials, WALL_REFERENCE_PROFILE
    ops.wipe()
    define_wall_reference_materials(ops, "kN-m")
    tag = WALL_REFERENCE_PROFILE["tags"]["steel_x"]
    fy = WALL_REFERENCE_PROFILE["steel"]["fy_web_x_ksi"] * WALL_REFERENCE_PROFILE["ksi_to_mpa"] * 1000.0
    ops.uniaxialMaterial("Elastic", 999, 1.0)
    ops.testUniaxialMaterial(tag)
    peak = 0.0
    for e in (0.001, 0.004, -0.001, -0.004, 0.001, 0.003, -0.002, 0.0005):
        ops.setStrain(e)
        peak = max(peak, abs(ops.getStress()))
    # with cR1 = 18.5 the reversal gave about -989 MPa; a physical cycle stays within a hardening margin of fy
    assert peak < 1.4 * fy, (peak, fy)
    ops.wipe()
