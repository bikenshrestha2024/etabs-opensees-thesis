"""NBC 105:2025 Table 3-1 wall stiffness factor used by the elastic builder."""
import pytest

from components.model.wall_effective_stiffness import (
    BASES, DEFAULT_NEW_EXPORT_BASIS, wall_stiffness_factor)
from components.nbc105.constants import NBC105_TABLE_3_1_FLEXURAL as T31
from components.validation.stiffness_sensitivity import as_built_from_config


def test_factors_come_from_table_3_1():
    assert wall_stiffness_factor("GROSS", "ULS") == 1.0
    assert wall_stiffness_factor("NBC_TABLE_3_1_CRACKED", "ULS") == T31["wall_cracked"][0] == 0.5
    assert wall_stiffness_factor("NBC_TABLE_3_1_CRACKED", "SLS") == T31["wall_cracked"][1] == 0.7
    assert wall_stiffness_factor("NBC_TABLE_3_1_UNCRACKED", "ULS") == T31["wall_uncracked"][0] == 0.8
    assert wall_stiffness_factor("NBC_TABLE_3_1_UNCRACKED", "SLS") == T31["wall_uncracked"][1] == 0.9


def test_default_and_rejections():
    assert DEFAULT_NEW_EXPORT_BASIS == "NBC_TABLE_3_1_CRACKED" and DEFAULT_NEW_EXPORT_BASIS in BASES
    with pytest.raises(ValueError):
        wall_stiffness_factor("HALF", "ULS")
    with pytest.raises(ValueError):
        wall_stiffness_factor("GROSS", "SERVICE")


def test_sensitivity_reads_the_built_wall_factor():
    cfg = {"slab_bending_factor": .25, "slab_bending_factor_sls": .35}
    assert as_built_from_config(cfg)["wall"] == 1.0  # saved exports without the setting stay gross
    cfg["wall_flexural_stiffness_basis"] = "NBC_TABLE_3_1_CRACKED"
    assert as_built_from_config(cfg)["wall"] == 0.5
    assert as_built_from_config(cfg, "SLS")["wall"] == 0.7


def test_builder_scales_wall_e_and_reports_the_basis():
    import inspect
    from components.model import assembly
    src = inspect.getsource(assembly.build_complete_model)
    assert "net_concrete(p['E'],p['thickness'],plate)" in src          # the concrete beside the plate, then the cracked factor
    assert "wall_E*wall_stiffness_factor" in src
    assert "wall_flexural_stiffness_basis=wall_stiffness_basis" in src
