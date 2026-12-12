"""Regression: PEER prints absolute MP curvature a1 = 18.5; OpenSees SteelMPF needs cR1 = a1/R0 = 0.925."""
import ast
import math
from pathlib import Path
from types import SimpleNamespace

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


def test_gui_fiber_source_uses_native_steelmpf_arguments_and_closes_cover_ring():
    path = Path(__file__).resolve().parents[1] / "components/ui/application.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    builder = next(node for node in ast.walk(tree)
                   if isinstance(node, ast.FunctionDef) and node.name == "_open_fiber_section_builder")
    generator = next(node for node in builder.body
                     if isinstance(node, ast.FunctionDef) and node.name == "generate_source")
    scope = {"math": math, "preset": SimpleNamespace(get=lambda: "Column"),
             "steel_model": SimpleNamespace(get=lambda: "SteelMPF")}
    exec(compile(ast.Module(body=[generator], type_ignores=[]), str(path), "exec"), scope)
    q = dict(fc=30, fcc=35, fpcu=5, fy=500, Es=200000, db=20, w=600, d=800,
             off=60, coreoff=45, layout="perimeter", coords=[], sec=12, coverTag=1,
             coreTag=2, steelTag=3, epsc0=-.002, fcu_cover=1, epsU=-.004,
             epsc0_core=-.003, epsU_core=-.015, b=.01, R0=18, cR1=.8,
             cR2=.12, nc=4, ncore=8)
    script = scope["generate_source"](q)
    source_tree = ast.parse(script)
    assert "'SteelMPF', STEEL_TAG, 500000, 500000, 2e+08, 0.01, 0.01, 18, 0.8, 0.12" in script
    patch_area = 0.0
    for call in (node for node in ast.walk(source_tree) if isinstance(node, ast.Call)):
        if isinstance(call.func, ast.Attribute) and call.func.attr == "patch":
            y1, z1, y2, z2 = map(ast.literal_eval, call.args[-4:])
            patch_area += (y2 - y1) * (z2 - z1)
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        exec(compile(source_tree, "gui_fiber_export.py", "exec"), {})
        ops.testUniaxialMaterial(q["steelTag"])
        ops.setStrain(.005)
        assert ops.getStress() > 0
        ops.setStrain(-.005)
        assert -550000 < ops.getStress() < -450000
        assert patch_area == pytest.approx(.6 * .8)
    finally:
        ops.wipe()
