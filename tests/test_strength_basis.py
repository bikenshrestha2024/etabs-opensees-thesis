"""Cube or cylinder strength: one conversion, and each formula gets the strength its source uses. [REF docs/source/components/sections/concrete_grade.py.md]"""
import ast
import math
from pathlib import Path
import re

import pytest

from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
from components.nonlinear_time_history import aci_wall_shear, record_demands
from components.sections import concrete_grade as grade
from components.sections import coupling_beam_hinge, lintel_diagonal_design

FOLDER = Path(grade.__file__).parents[1]


def test_one_conversion_there_and_back():
    assert grade.cylinder_strength(45) == 36. and grade.cube_strength(36) == 45.
    assert grade.cylinder_strength(45, .83) == pytest.approx(37.35)
    row = grade.grade_properties("M45")
    assert (row["fck_cube_mpa"], row["fc_cylinder_mpa"]) == (45., 36.)
    assert row["Ec_mpa"] == pytest.approx(5000 * math.sqrt(45))                      # IS 456 on the cube strength


def test_american_formulas_get_the_cylinder_strength():
    psi = aci_wall_shear.PSI
    assert aci_wall_shear.coupling_beam_limit(45) == pytest.approx(.85 * 10 * math.sqrt(36 / psi) * psi)
    assert aci_wall_shear.limit(45, 550, .05).concrete == pytest.approx(12 * math.sqrt(36 / psi) * psi)
    assert record_demands.expected_wall_shear(45, 550, 0.) == pytest.approx(1.5 * 2 * math.sqrt(1.3 * 36 / psi) * psi)


def test_the_coupling_hinge_table_gets_the_cylinder_strength():
    """Vn 3,257 kN of storeys 18 to 24. With the cube strength the limits were 0.0425 and 0.0625."""
    found = lintel_diagonal_design.hinge_for_demand(vu_kN=.87 * 3257, fck_mpa=45, fy_mpa=550, alpha_deg=33.)["backbone"]
    assert found["shear_ratio_psi_units"] == pytest.approx(3257 / 900 / math.sqrt(36) * 12.0432, rel=1e-4)
    assert (found["table5"]["a"], found["table5"]["b"]) == (pytest.approx(.03868, abs=2e-5), pytest.approx(.05868, abs=2e-5))
    saved = lintel_diagonal_design.hinge_for_demand(vu_kN=.87 * 3257, fck_mpa=45, fy_mpa=550, alpha_deg=33., fc_cylinder_mpa=45)["backbone"]
    assert saved["table5"]["a"] == pytest.approx(.04252, abs=2e-5)
    assert "fc_mpa" not in coupling_beam_hinge.shear_hinge_backbone.__kwdefaults__


def test_nbc_formula_takes_the_cube_strength_and_keeps_its_printed_factor(monkeypatch):
    """The 0.8 of NBC 105:2025 Annex A Eq. 5.2.2 belongs to the formula. Another conversion factor leaves it alone."""
    ask = dict(thickness_mm=545, wall_length_mm=4000, fck_mpa=45, fy_mpa=550, vertical_ratio=.01, horizontal_spacing_mm=100, factored_shear_kn=1000, rectangular=True)
    beta = .8 * 45 / 6.89
    wanted = .85 * math.sqrt(.8 * 45) * (math.sqrt(1 + 5 * beta) - 1) / (6 * beta)
    assert rc_wall_shear_design(**ask)["concrete_shear_strength_mpa"] == pytest.approx(wanted)
    monkeypatch.setenv(grade.ENV_CYLINDER_FACTOR, "0.9")
    assert rc_wall_shear_design(**ask)["concrete_shear_strength_mpa"] == pytest.approx(wanted)
    assert grade.cylinder_strength(45) == 36.


def test_frame_torsion_uses_the_cube_strength_in_the_is_456_modulus():
    from components.sections import definitions

    class Recorder:
        def __init__(self):
            self.sections = []

        def section(self, *values):
            self.sections.append(values)

        def __getattr__(self, name):
            return lambda *values: None

    ops, key = Recorder(), "RC_COLUMN_1250x1250_FIBER"
    definitions._define_rc(ops, key, material_parameters=dict(cover_fc_mpa=36., poisson_ratio=.2))
    q = definitions.RC_SECTION_CONFIG[key]
    torsion = definitions.rectangular_torsion_J(q["width_mm"], q["depth_mm"])
    assert ops.sections[0][3] == pytest.approx(5000 * math.sqrt(45) / 2.4 * torsion * 1e-9)       # kN m2


def _mixed(source):
    """Lines that convert a cube strength by hand or hand a cube strength to a parameter for the cylinder strength."""
    def cube(node):
        names = [getattr(n, "id", None) or getattr(n, "attr", None) or (n.value if isinstance(n, ast.Constant) else "") for n in ast.walk(node)]
        return any(isinstance(n, str) and re.fullmatch(r"(?i)(\w*_)?(fck|cube)(_\w*)?", n) for n in names)

    def converted(node):
        return any(isinstance(n, ast.Call) and "cylinder_strength" in ast.unparse(n.func) for n in ast.walk(node))

    factor = lambda node: isinstance(node, ast.Constant) and isinstance(node.value, float) and .75 <= node.value <= .9
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult) and any(factor(x) and cube(y) and not converted(y) for x, y in ((node.left, node.right), (node.right, node.left))):
            found.append(node.lineno)
        if isinstance(node, ast.keyword) and re.fullmatch(r"fc(_cylinder)?_mpa|fco(_mpa)?", node.arg or "") and cube(node.value) and not converted(node.value):
            found.append(node.value.lineno)
    return sorted(set(found))


def test_the_search_finds_the_old_mistakes():
    assert _mixed("root = (.8 * fck * PSI) ** .5") == [1] and _mixed('x = 0.8 * row["fck_MPa"]') == [1]
    assert _mixed("backbone(fc_mpa=fck_mpa)") == [1] and _mixed('backbone(fc_mpa=geometry["fck_mpa"])') == [1]
    assert _mixed("backbone(fc_cylinder_mpa=cylinder_strength(fck_mpa))") == [] and _mixed("tau = .62 * fck ** .5") == []


def test_no_module_writes_its_own_conversion():
    """New code calls ``cylinder_strength``. The exceptions are the printed factor of the NBC formula and the reader of the archived R84 runs."""
    found = {}
    for path in FOLDER.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name != "verified_source_values.py" and re.search(r"(?i)fck|cube", text) and (lines := _mixed(text)):
            found[path.name] = len(lines)
    assert found == {"annex_a_rc_detailing.py": 2, "chs457_history.py": 1}, found


def test_every_report_names_the_basis():
    for name in ("nbc105/sizing_schedule.py", "nonlinear_time_history/report_tables.py", "nonlinear_time_history/set_report.py",
                 "nonlinear_time_history/run_report.py", "ui/element_sizes.py"):
        assert "concrete_grade.BASIS_NOTE" in (FOLDER / name).read_text(encoding="utf-8"), name
    assert "cube strength" in grade.BASIS_NOTE and "cylinder strength" in grade.BASIS_NOTE
