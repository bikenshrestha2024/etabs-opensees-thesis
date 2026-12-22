"""Generated ESM runner records the NBC 105:2025 §5.1.1 Rayleigh period of its own case.

The block is executed from the generated script on synthetic response rows and
compared with components.nbc105.clause_05_dynamic_characteristics.rayleigh_period_s
and the §5.1 lesser-of rule (adopted_period_s).
"""
import json
import math
import tempfile
from pathlib import Path

from components.equivalent_static.calculation_and_gui import write_outputs
from components.equivalent_static.code_basis import calculate_esm
from components.nbc105.clause_05_dynamic_characteristics import adopted_period_s, rayleigh_period_s


def _generated(period_s):
    stories = [dict(height_m=4. * i, story_number=i, story_name=f"S{i}", master_node_tag=100 + i,
                    dead_load_kN=1000., storage_live_load_kN=0., other_live_load_kN=100.,
                    roof_live_load_kN_ignored=0.) for i in (1, 2, 3)]
    result = calculate_esm(stories, limit_state="ULS", period_s=period_s, soil_type="C",
                           zoning_factor_z=0.35, importance_factor_i=1., r_mu=3.5, omega_u=1.4,
                           omega_s=1.2, diagnostic_reference=True)
    return stories, result


def _run_block(script, rows, out):
    lines = script.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("_RAY_W="))
    end = next(i for i, line in enumerate(lines) if line.startswith("print('NBC 5.1 Rayleigh"))
    ns = dict(ESM_RESPONSE=rows, ESM_DIRECTION="X", ESM_CASE="ULS_X+_E0", OUTPUT_DIR=str(out),
              math=math, json=json, os=__import__("os"))
    exec("\n".join(lines[start:end]), ns)
    return json.loads((out / "NBC105_ESM_Rayleigh_Period_ULS_X+_E0.json").read_text(encoding="utf-8"))


def test_rayleigh_record_matches_library_and_flags_period_above_rayleigh():
    stories, result = _generated(2.0)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        script = Path(write_outputs(root / "story.csv", stories, result, "X", 1, False, (0., 0), root,
                                    model_script=str(root / "model.py"))[2]).read_text(encoding="utf-8")
        assert "NBC105_ESM_Rayleigh_Period_" in script
        forces = [r["lateral_force_kN"] for r in result["stories"]]
        disp = [0.004, 0.011, 0.020]
        rows = [dict(story_number=s["story_number"], Fx_kN=f, Fy_kN=0., U_elastic_m=d)
                for s, f, d in zip(result["stories"], forces, disp)]
        record = _run_block(script, rows, root)
    weights = [s["seismic_weight_kN"] for s in result["stories"]]
    expected = rayleigh_period_s(weights, disp, forces)
    assert math.isclose(record["rayleigh_T1_s"], expected, rel_tol=1e-12)
    assert record["design_T1_used_s"] == 2.0
    lesser = adopted_period_s(2.0 / 1.25, expected)["adopted_s"]
    if expected < 2.0:
        assert lesser == expected
        assert record["status"] == "REVIEW_DESIGN_PERIOD_EXCEEDS_RAYLEIGH_5_1_ADOPTS_LESSER"
    else:
        assert record["status"] == "DESIGN_PERIOD_NOT_ABOVE_RAYLEIGH"


def test_rayleigh_record_reports_consistent_period():
    stories, result = _generated(0.2)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        script = Path(write_outputs(root / "story.csv", stories, result, "X", 1, False, (0., 0), root,
                                    model_script=str(root / "model.py"))[2]).read_text(encoding="utf-8")
        forces = [r["lateral_force_kN"] for r in result["stories"]]
        rows = [dict(story_number=s["story_number"], Fx_kN=f, Fy_kN=0., U_elastic_m=d)
                for s, f, d in zip(result["stories"], forces, (0.004, 0.011, 0.020))]
        record = _run_block(script, rows, root)
    assert record["rayleigh_T1_s"] > 0.2
    assert record["status"] == "DESIGN_PERIOD_NOT_ABOVE_RAYLEIGH"
