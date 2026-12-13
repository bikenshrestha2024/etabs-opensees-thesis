"""M30/Fe500 basis must use IS 456 M30 Ec and ft even when OPENSEES_CONCRETE_GRADE is unset.

[REF components/sections/concrete_grade.py (IS 456:2000 Table 2 derivation); register row C03]
Conflict closed 2026-12-08: the nominal card (Ec 24000, ft 2.0) disagreed with the grade override
(Ec 27386.1, ft 2.4961) depending on an environment variable. No native solver needed.
"""
import json
import os
from pathlib import Path
from unittest.mock import Mock, patch

from components.nonlinear_time_history.research_building_materials import define_building_materials

WALL = {"shells": [{"category": "SHEAR WALL", "properties": {"property": "W1", "thickness": 0.2}}]}


def _run(tmp_path, env):
    (tmp_path / "OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(WALL), encoding="utf-8")
    base = {k: v for k, v in os.environ.items() if k != "OPENSEES_CONCRETE_GRADE"}
    base.update(env)
    with patch.dict(os.environ, base, clear=True):
        return define_building_materials(Mock(), WALL, tmp_path)["report"]


def test_m30_basis_without_grade_env_uses_is456_m30_values(tmp_path):
    r = _run(tmp_path, {"OPENSEES_RESEARCH_MATERIAL_BASIS": "M30_FE500_SENSITIVITY"})
    assert abs(r["wall_concrete"]["Ec"] - 27386.127875) < 1e-3
    assert abs(r["wall_concrete"]["ft"] - 2.496100588) < 1e-6
    assert r["wall_concrete"]["fpcc"] == -24.0
    assert r["concrete_grade"]["grade"] == "M30"


def test_published_basis_is_not_changed_by_the_m30_default(tmp_path):
    r = _run(tmp_path, {"OPENSEES_RESEARCH_MATERIAL_BASIS": "PUBLISHED_REFERENCE"})
    assert r["concrete_grade"] is None
    assert abs(r["wall_concrete"]["Ec"] - 37253.87119627273) < 1e-6


def test_peer_steelmpf_cR1_is_the_printed_a1_over_R0_not_a_conflict():
    """PEER_Web_SteelMPF stores the printed a1 (18.5); the ESFI card stores OpenSees cR1 = a1/R0."""
    root = Path(__file__).resolve().parents[1] / "Material_Catalog"
    mpf = json.loads((root / "PEER_Web_SteelMPF.json").read_text(encoding="utf-8"))["parameters"]
    esfi = json.loads((root / "PEER_Web_ESFI_Patch.json").read_text(encoding="utf-8"))["wall_steel"]
    assert abs(mpf["cR1"] / mpf["R0"] - esfi["cR1"]) < 1e-12
    assert mpf["cR2"] == esfi["cR2"] and mpf["R0"] == esfi["R0"]
def test_high_strength_wall_uses_fib_logarithmic_tensile_strength_branch():
    import math
    from components.sections.concrete_grade import grade_properties

    result = grade_properties("M60", cylinder_factor=1.0)
    expected = 2.12 * math.log(1 + 68.0 / 10)
    assert abs(result["wall_concrete_updates"]["ft"] - expected) < 1e-10
    assert abs(result["wall_concrete_updates"]["et"] - expected / result["Ec_mpa"]) < 1e-12
