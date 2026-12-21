"""Coupled-wall check (launcher 44): geometry, cut resultants, coupling, signs and screens.

[REF docs/source/components/validation/coupled_wall.py.md]
"""
import importlib.util
import json
import math
from pathlib import Path

import pytest

from components.validation import coupled_wall as cw
from tests import coupled_wall_fixture as fx

ROOT = Path(__file__).resolve().parents[1]
HAS_OPS = importlib.util.find_spec("openseespy") is not None


def test_fck_from_material_grade_name():
    assert cw.fck_from_material("M45") == 45.0
    assert cw.fck_from_material("M27.5") == 27.5
    assert cw.fck_from_material("C30/37") is None
    assert cw.fck_from_material(None) is None


def test_geometry_levels_jambs_and_cut_nodes():
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    assert geo["levels"] == [0.0, 3.0]  # the roof level is not a cut
    lintel = geo["lintels"]["31"]
    assert lintel["left"]["pier"] == "P1" and lintel["right"]["pier"] == "P2"
    assert lintel["cut_nodes"] == sorted([fx._tag(3.0, 2.0), fx._tag(3.0, 3.0)])
    assert lintel["left"]["jamb"] == [fx._tag(2.0, 2.0), fx._tag(2.0, 3.0)]
    assert geo["lintel_materials"] == ["M30"]


def test_geometry_refuses_a_jamb_outside_one_pier():
    data, sets, plan = fx.model()
    plan["31"]["left_top"] = fx._tag(3.0, 3.0)  # lintel mid node: not a pier node
    with pytest.raises(ValueError, match="jamb belongs to 0 piers"):
        cw.geometry(data, sets, plan)


def test_cut_plan_sections_and_left_panels():
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    element_map, nodes = {}, {}
    for i, cell in enumerate(data["shells"], 1):
        element_map.setdefault("AREA:" + cell["object"], []).append(i)
        nodes[i] = cell["nodes"]
    cuts = cw.cut_plan(geo, element_map, nodes)
    base = cuts["P1"][0]
    assert len(base["items"]) == 2 and base["area_m2"] == pytest.approx(2.0 * fx.T)
    assert base["centre"] == pytest.approx([1.0, 0.0, 0.0])
    assert cuts["P2"][1]["centre"] == pytest.approx([5.0, 0.0, 3.0])
    left = geo["lintels"]["31"]["left_panels"]
    assert len(left) == 1 and sorted(left[0][1]) == geo["lintels"]["31"]["cut_nodes"]
    assert cw.cut_plan(geo, element_map, nodes, shell_lintels=False) and True


class _RigidRotation:
    """Fake domain: every node rotated rigidly by theta about +Y (uz = -theta x, ux = theta z)."""

    def __init__(self, coords, theta, nodes):
        self.coords, self.theta, self.nodes = coords, theta, nodes

    def nodeDisp(self, node, dof):
        x, _, z = self.coords[node]
        return {1: self.theta * z, 2: 0.0, 3: -self.theta * x}[dof]

    def eleForce(self, tag):
        return [0.0] * 6 * len(self.nodes.get(tag, [0, 0]))

    def eleNodes(self, tag):
        return self.nodes.get(tag, [0, 0])


def test_rigid_rotation_gives_zero_beam_rotation():
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    element_map, nodes = {}, {}
    for i, cell in enumerate(data["shells"], 1):
        element_map.setdefault("AREA:" + cell["object"], []).append(i)
        nodes[i] = cell["nodes"]
    fake = _RigidRotation(geo["coords"], 0.002, nodes)
    cuts = cw.cut_plan(geo, element_map, nodes, shell_lintels=False)
    state = cw.measure(fake, geo, cuts, hinge_tags={"31": 99, "32": 99})
    for row in state["lintels"].values():
        assert row["chord_rad"] == pytest.approx(-0.002)
        assert row["rotation_rad"] == pytest.approx(0.0, abs=1e-15)


def test_bending_sign_convention():
    assert cw.bending("X") == (1, 1.0) and cw.bending("Y") == (0, -1.0)


@pytest.mark.skipif(not HAS_OPS, reason="openseespy not installed")
def test_shell_coupled_wall_equilibrium_and_coupling():
    import openseespy.opensees as ops
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    loads = {fx._tag(0.0, 6.0): 300.0, fx._tag(6.0, 6.0): 300.0, fx._tag(0.0, 3.0): 150.0, fx._tag(6.0, 3.0): 150.0}
    element_map = fx.build_ops(ops, data, loads)
    try:
        cuts = cw.cut_plan(geo, element_map, {t: ops.eleNodes(t) for tags in element_map.values() for t in tags})
        state = cw.measure(ops, geo, cuts)
        rows = cw.coupling_rows(geo, state, "X", [(3.0, 300.0), (6.0, 600.0)])
    finally:
        ops.wipe()
    base, first = rows
    # walls are the whole structure: they carry all of the shear and the overturning moment
    assert base["wall_shear_kN"] == pytest.approx(900.0, rel=1e-9)
    assert base["wall_overturning_kNm"] == pytest.approx(300.0 * 3.0 + 600.0 * 6.0, rel=1e-9)
    assert base["wall_overturning_share"] == pytest.approx(1.0, rel=1e-9)
    assert first["wall_overturning_kNm"] == pytest.approx(600.0 * 3.0, rel=1e-9)
    # the only vertical forces on a pier above a cut come from the lintels
    for row in rows:
        for t in row["piers"].values():
            assert t["N_kN"] == pytest.approx(t["beam_shear_sum_kN"], rel=1e-8, abs=1e-6)
        assert 0.0 < row["degree_of_coupling"] < 1.0
        assert row["axial_couple_kNm"] == pytest.approx(row["degree_of_coupling"] * row["wall_overturning_kNm"])
    # +X load: the left pier is in tension, the right in compression
    assert base["piers"]["P1"]["N_kN"] > 0 > base["piers"]["P2"]["N_kN"]
    assert base["piers"]["P1"]["N_kN"] == pytest.approx(-base["piers"]["P2"]["N_kN"], rel=1e-8)


@pytest.mark.skipif(not HAS_OPS, reason="openseespy not installed")
def test_spring_and_shell_cut_give_the_same_sign():
    import openseespy.opensees as ops
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    lintel = geo["lintels"]["31"]
    # zeroLength between a fixed left node (I) and a right node pushed up by +P: right acts on left with +P
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 3.0, 0.0, 2.5)
    ops.node(2, 3.0, 0.0, 2.5)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.fix(2, 1, 1, 0, 1, 1, 1)
    ops.uniaxialMaterial("Elastic", 1, 1.0e6)
    ops.element("zeroLength", 7, 1, 2, "-mat", 1, "-dir", 3)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 0.0, 0.0, 250.0, 0.0, 0.0, 0.0)
    ops.system("BandGeneral"); ops.numberer("Plain"); ops.constraints("Plain")
    ops.integrator("LoadControl", 1.0); ops.algorithm("Linear"); ops.analysis("Static")
    assert ops.analyze(1) == 0
    spring = -float(ops.eleForce(7)[2])
    ops.wipe()
    assert spring == pytest.approx(250.0)
    # shell lintel: the measured cut shear is the force the right part applies to the left part
    loads = {fx._tag(0.0, 6.0): 300.0, fx._tag(6.0, 6.0): 300.0}
    element_map = fx.build_ops(ops, data, loads)
    try:
        cuts = cw.cut_plan(geo, element_map, {t: ops.eleNodes(t) for tags in element_map.values() for t in tags})
        shear = cw.measure(ops, geo, cuts)["lintels"]["31"]["shear_kN"]
        left_force = sum(ops.eleForce(t)[6 * list(ops.eleNodes(t)).index(n) + 2]
                         for t, nodes in lintel["left_panels"] for n in nodes)
    finally:
        ops.wipe()
    assert shear == pytest.approx(left_force)
    assert shear > 0  # +X sway: the right pier pushes the beam's left half up onto the tension pier


def _analysed(v_raw, rot_raw, scale=1.1):
    values = {"lintel|31|shear_kN": v_raw, "lintel|31|rotation_rad": rot_raw,
              "lintel|32|shear_kN": 0.5 * v_raw, "lintel|32|rotation_rad": 0.5 * rot_raw}
    rsa = dict(values=values, force_scale=scale)
    other = dict(values={k: 0.1 * v for k, v in values.items()}, force_scale=scale)
    esm = {a: dict(lintels={"31": 1.0, "32": 2.0}) for a in "XY"}
    return dict(rsa=dict(X=rsa, Y=other), esm=esm)


def test_lintel_rows_trigger_rotation_screen_and_shell_case():
    data, sets, plan = fx.model()
    geo = cw.geometry(data, sets, plan)
    cfg = dict(limit_state="ULS", rmu=3.5)
    rows = {r["object"]: r for r in cw.lintel_rows(geo, _analysed(400.0, 0.001), cfg, fck=30.0, fck_source="test",
                                                   fy=500.0, alpha=33.0, basis="TBI")}
    r = rows["31"]
    assert r["governing_axis"] == "X" and r["v_design_kN"] == pytest.approx(440.0)
    assert r["tau_ve_mpa"] == pytest.approx(440.0 / (1000 * fx.T * 1.0))
    trigger = 0.1 * math.sqrt(30.0) * 2.0 / 1.0
    assert r["trigger_tau_mpa"] == pytest.approx(trigger)
    assert r["diagonals_required"] is (r["tau_ve_mpa"] > trigger)
    assert r["rotation_design_rad"] == pytest.approx(3.5 * 0.001)
    assert r["vn_candidate_kN"] == pytest.approx(440.0 / 0.87, rel=1e-3)
    assert r["yield_rotation_rad"] == pytest.approx(r["vn_candidate_kN"] * 0.001 / 400.0)
    assert r["plastic_rotation_rad"] == pytest.approx(3.5 * 0.001 - r["yield_rotation_rad"])
    assert r["rotation_screen"] == "WITHIN_A"
    shell = cw.lintel_rows(geo, _analysed(400.0, 0.001), cfg, fck=30.0, fck_source="test", fy=500.0, alpha=33.0,
                           basis=None)
    assert all(s["rotation_screen"] == "NOT_APPLICABLE_SHELL_LINTEL" and "yield_rotation_rad" not in s for s in shell)
    sls = cw.lintel_rows(geo, _analysed(400.0, 0.001), dict(limit_state="SLS", rmu=3.5), fck=30.0, fck_source="t",
                         fy=500.0, alpha=33.0, basis="TBI")
    assert sls[0]["rotation_design_rad"] == pytest.approx(0.001)


def test_spectrum_config_requires_adopted_periods():
    good = dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05,
                T1_X=2.0, T1_Y=1.7)
    assert cw.spectrum_config(good)["T1_Y"] == 1.7
    with pytest.raises(ValueError, match="T1_Y"):
        cw.spectrum_config({k: v for k, v in good.items() if k != "T1_Y"})


def _launcher():
    spec = importlib.util.spec_from_file_location("launcher44", ROOT / "44_COUPLED_WALL_CHECK.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_launcher_refuses_output_inside_an_export_and_bad_spectrum(tmp_path, capsys):
    launcher = _launcher()
    export = tmp_path / "export"
    export.mkdir()
    spectrum = tmp_path / "spectrum.json"
    spectrum.write_text(json.dumps(dict(limit_state="ULS", soil="C")), encoding="utf-8")
    with pytest.raises(SystemExit):
        launcher.main(["--exports", str(export), "--spectrum", str(spectrum), "--out", str(export / "out")])
    assert "outside every export" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        launcher.main(["--exports", str(export), "--spectrum", str(spectrum), "--out", str(tmp_path / "out")])
    assert "--spectrum" in capsys.readouterr().err


def test_report_tables_and_comparison():
    from components.validation.coupled_wall_report import tables
    esm_rows = [dict(level=0, z_m=0.0, storey_shear_kN=10.0, applied_overturning_kNm=50.0, wall_shear_kN=9.0,
                     wall_shear_share=0.9, wall_overturning_kNm=40.0, pier_moment_sum_kNm=10.0, axial_couple_kNm=30.0,
                     degree_of_coupling=0.75, wall_overturning_share=0.8, note="", piers={})]
    esm = {a: dict(base_shear_kN=10.0, period_s=2.0, rows=esm_rows) for a in "XY"}
    rsa = {a: dict(base_shear_kN=9.0, force_scale=1.11, mass_ratio=0.93, mass_90_met=True, first_mode_90=12) for a in "XY"}
    beam = dict(object="31", story="Story1", spandrel="S1", z_bottom_m=2.0, governing_axis="X", v_design_kN=100.0,
                diagonals_required=True, tau_ve_mpa=1.0)
    runs = [dict(export="E", lintel_model=m, periods_s=[2.0, 1.0], esm=esm, rsa=rsa, piers_by_level=[],
                 lintels=[dict(beam, v_design_kN=v)], status=cw.STATUS) for m, v in (("SHELL", 100.0), ("TBI", 60.0))]
    t = tables(dict(runs=runs))
    assert len(t["summary"]) == 4 and t["summary"][0]["dc_base"] == 0.75
    assert t["summary"][0]["lintels_diagonals_required"] == 1
    assert t["compare"] == [dict(export="E", object="31", story="Story1", spandrel="S1", z_bottom_m=2.0,
                                 reference_model="SHELL", model="TBI", v_design_reference_kN=100.0,
                                 v_design_model_kN=60.0, ratio=0.6)]
    assert len(t["modes"]) == 4
