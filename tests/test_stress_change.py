"""Stress change (launcher 45): shell and frame stresses, pier fibres, combinations, nodes, variants, report.

[REF docs/source/components/validation/stress_change.py.md]
"""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

from components.validation import stress_change as sc

ROOT = Path(__file__).resolve().parents[1]
HAS_OPS = importlib.util.find_spec("openseespy") is not None
needs_ops = pytest.mark.skipif(not HAS_OPS, reason="openseespy not installed")


def test_extrapolation_reproduces_a_bilinear_field():
    field = lambda x, y: 2.0 + 3.0 * x - 1.5 * y + 0.7 * x * y  # noqa: E731
    gauss = [field(a * sc._G, b * sc._G) for a, b in sc._NATURAL]
    corners = sc.EXTRAPOLATE @ np.asarray(gauss)
    assert corners == pytest.approx([field(a, b) for a, b in sc._NATURAL])


def test_wall_axes_do_not_depend_on_node_order():
    quad = [(0, 0, 0), (0, 2, 0), (0, 2, 3), (0, 0, 3)]
    axes = []
    for order in (quad, quad[2:] + quad[:2], quad[::-1]):
        a, b, (e1, e2) = sc.target_axes(order, "SHEAR WALL")
        axes.append(b)
        local = np.outer(e1, e1) * 1.0 + np.outer(e2, e2) * 2.0 + (np.outer(e1, e2) + np.outer(e2, e1)) * 0.5
        mapped = sc.tensor_map(a, b, e1, e2) @ np.array([1.0, 2.0, 0.5])
        assert mapped == pytest.approx([a @ local @ a, b @ local @ b, a @ local @ b])
    assert all(np.allclose(axes[0], b) for b in axes)
    with pytest.raises(ValueError, match="flat"):
        sc.target_axes([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], "SHEAR WALL")


def test_cut_section_and_fibre_coefficients_for_a_rectangle():
    section = sc.cut_section([((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), 0.3)])
    assert section["area"] == pytest.approx(0.6)
    assert section["centre"] == pytest.approx((1.0, 0.0))
    assert section["iyy"] == pytest.approx(0.3 * 2.0 ** 3 / 12)
    assert section["ixx"] == pytest.approx(2.0 * 0.3 ** 3 / 12)
    assert section["ixy"] == pytest.approx(0.0, abs=1e-12)
    rows = sc.fibre_coefficients(section, [(2.0, 0.15), (0.0, -0.15)])
    n, mx, my = 60.0, 9.0, 40.0
    sigma = rows @ np.array([n, mx, my])
    # sigma = N/A + Mx y / Ixx - My x / Iyy, measured from the centroid
    assert sigma[0] == pytest.approx(n / 0.6 + mx * 0.15 / section["ixx"] - my * 1.0 / section["iyy"])
    assert sigma[1] == pytest.approx(n / 0.6 - mx * 0.15 / section["ixx"] + my * 1.0 / section["iyy"])
    assert len(sc.fibre_points([((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), 0.3)])) == 4


def test_cut_section_of_an_l_shape_has_a_product_of_inertia():
    s = sc.cut_section([((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), 0.2), ((0.0, 0.0, 0.0), (0.0, 2.0, 0.0), 0.2)])
    assert s["centre"] == pytest.approx((0.5, 0.5))
    assert s["ixy"] < 0  # material lies at (+x, -y) and (-x, +y) of the centroid


def test_frame_extents_solid_and_hollow():
    solid = dict(properties=dict(A=0.48, Iy=0.6 * 0.8 ** 3 / 12, Iz=0.8 * 0.6 ** 3 / 12), physical_width_m=0.6,
                 physical_depth_m=0.8)
    assert sc.frame_extents(solid) == pytest.approx((0.3, 0.4))
    hollow = dict(properties=dict(A=0.0214, Iy=3.98e-4, Iz=3.98e-4), physical_width_m=0.35, physical_depth_m=0.35)
    assert sc.frame_extents(hollow) == pytest.approx((0.175, 0.175))


@needs_ops
def test_sampler_wall_floor_and_column_against_hand_values():
    import openseespy.opensees as ops
    from tests import stress_change_fixture as fx
    payload, element_map = fx.build(ops, wall_load=600.0, floor_load=80.0, column_axial=500.0, column_shear=20.0)
    try:
        sampler = sc.Sampler(ops, payload, element_map)
        u = sampler.unpack(sampler())
    finally:
        ops.wipe()
    wall, floor, frame = u["wall"], u["floor"], u["frame"]
    assert wall.shape == (4, 4, 7) and floor.shape == (1, 4, 7) and frame.shape == (1, 2, 4)
    q = -600.0 / (2.0 * fx.T_WALL) / 1000.0
    for name in ("v_mid", "v_face_a", "v_face_b"):
        assert wall[..., sc.WALL_Q.index(name)] == pytest.approx(np.full((4, 4), q), rel=1e-6)
    assert abs(wall[..., sc.WALL_Q.index("h_mid")]).max() < 1e-9
    assert floor[..., sc.FLOOR_Q.index("x_mid")] == pytest.approx(np.full((1, 4), 80.0 / (1.0 * fx.T_FLOOR) / 1000.0))
    a, c, i = fx.COLUMN["A"], 0.25, fx.COLUMN["Iy"]
    base = frame[0, 0]
    assert base.max() == pytest.approx((-500.0 / a + 20.0 * 3.0 * c / i) / 1000.0, rel=1e-6)
    assert base.min() == pytest.approx((-500.0 / a - 20.0 * 3.0 * c / i) / 1000.0, rel=1e-6)
    assert frame[0, 1] == pytest.approx(np.full(4, -500.0 / a / 1000.0), rel=1e-6)
    # node averages equal the uniform field; no jump between the four wall elements
    assert u["wall_node"][:, 0] == pytest.approx(np.full(9, q), rel=1e-6)
    assert abs(sampler.jump("wall", wall)).max() < 1e-9


def test_node_mean_and_jump():
    class Fake:
        node_maps = {"wall": (np.array([0, 1, 1, 2]), np.array([1, 2, 1]))}
    corners = np.array([[[1.0], [3.0]], [[5.0], [7.0]]])  # two elements, two corners each, one quantity
    assert sc.Sampler.nodal(Fake, "wall", corners)[:, 0] == pytest.approx([1.0, 4.0, 7.0])
    assert sc.Sampler.jump(Fake, "wall", corners)[:, 0] == pytest.approx([0.0, 2.0, 0.0])


def _rows():
    base = dict(status="REQUIRES_RESPONSE_BASIS", load_pattern_factors={"Dead": 1.0, "Live": 0.3}, Ey_factor=0.0,
                Y_eccentricity="")
    stab = dict(base, load_pattern_factors={"Dead": 0.9})
    rows = []
    for method in ("ESM", "MRSM"):
        for g in (base, stab):
            for sign in (1.0, -1.0):
                rows.append(dict(g, case=f"{method}_{sign}_{len(rows)}", method=method, Ex_factor=sign,
                                 X_eccentricity="Eplus"))
    rows.append(dict(base, case="GRAV", method="Static", status="STATIC_LOADS_BOUND", Ex_factor=0.0,
                     X_eccentricity=""))
    return rows


def test_combine_states_envelopes_and_changes():
    pytest.importorskip("scipy")  # combine_states uses the NBC combination engine, which needs scipy
    full = sc._key({"Dead": 1.0, "Live": 1.0})
    gravity = {full: np.array([-10.0, 2.0]), sc._key({"Dead": 1.0, "Live": 0.3}): np.array([-8.0, 1.0]),
               sc._key({"Dead": 0.9}): np.array([-6.0, 0.5])}
    esm = {("X", "Eplus"): np.array([3.0, -4.0])}
    mrsm = {("X", "Eplus"): np.array([2.0, 5.0])}
    states, concurrent = sc.combine_states(_rows(), gravity, esm, mrsm, full)
    assert states["gravity_full"] == pytest.approx([-10.0, 2.0])
    assert states["esm_max"] == pytest.approx([-3.0, 5.0]) and states["esm_min"] == pytest.approx([-11.0, -3.5])
    assert states["mrsm_max"] == pytest.approx([-4.0, 6.0]) and states["mrsm_min"] == pytest.approx([-10.0, -4.5])
    assert states["esm_eq_max"] == pytest.approx([3.0, 4.0]) and states["mrsm_eq_min"] == pytest.approx([-2.0, -5.0])
    assert len(concurrent) == 4


def test_classify_reversal_and_storey():
    assert sc.classify(-5.0, -1.0, -9.0, 0.4) == "COMPRESSION_TO_TENSION"
    assert sc.classify(0.0, 2.0, -0.3, 3.0) == "TENSION_TO_COMPRESSION"
    assert sc.classify(-5.0, -1.0, -9.0, -0.5) == ""
    assert sc.storey_of(1.0, [0.0, 3.0, 6.0]) == 1 and sc.storey_of(4.0, [0.0, 3.0, 6.0]) == 2


def test_floor_levels_ignore_intermediate_wall_mesh_nodes():
    coords = {1: [0, 0, 0.0], 2: [1, 0, 1.15], 3: [1, 0, 2.3], 4: [1, 0, 3.8], 9: [0, 0, 0.0]}
    groups = [dict(master_xyz=[5, 5, 3.8]), dict(master_xyz=[5, 5, 2.3])]
    levels = sc.floor_levels(coords, [1, 9], groups)
    assert levels == [0.0, 2.3, 3.8]
    assert sc.storey_of(1.15, levels) == 1 and sc.storey_of(3.0, levels) == 2


def test_full_gravity_factors_are_one_on_dead_and_live():
    payload = dict(unfactored_patterns={"Self Weight": {"1": [0, 0, -1, 0, 0, 0]}, "Live": {"1": [0, 0, -1, 0, 0, 0]},
                                        "Unused": {"1": [0, 0, 0, 0, 0, 0]}})
    assert sc.full_gravity_factors(payload, {}) == {"Self Weight": 1.0, "Live": 1.0}
    with pytest.raises(ValueError, match="dead"):
        sc.full_gravity_factors(dict(unfactored_patterns={"Live": {"1": [0, 0, -1, 0, 0, 0]}}), {})


def _fixture_run(ops, name, scale):
    from tests import stress_change_fixture as fx
    samples = []
    for wall, column in ((600.0, 500.0), (0.0, 0.0)):
        payload, element_map = fx.build(ops, wall_load=wall * scale, floor_load=10.0, column_axial=column,
                                        column_shear=0.0 if wall else 20.0 * scale)
        sampler = sc.Sampler(ops, payload, element_map)
        samples.append(sampler())
    ops.wipe()
    full = sc._key({"Dead": 1.0, "Live": 1.0})
    gravity = {full: samples[0], sc._key({"Dead": 1.0, "Live": 0.3}): 0.8 * samples[0],
               sc._key({"Dead": 0.9}): 0.6 * samples[0]}
    states, concurrent = sc.combine_states(_rows(), gravity, {("X", "Eplus"): samples[1]},
                                           {("X", "Eplus"): 0.9 * samples[1]}, full)
    coords = {int(k): v for k, v in payload["nodes"].items()}
    meta = dict(modal=dict(mass_percent={"X": 95.0, "Y": 94.0}), site={}, full_gravity_factors={})
    return sc.assemble_run(name, dict(label=name), meta, coords, sampler, states, concurrent)


@needs_ops
def test_run_metrics_variant_comparison_and_report(tmp_path):
    import openseespy.opensees as ops
    base = _fixture_run(ops, "base", 1.0)
    variant = _fixture_run(ops, "variant", 1.5)
    nodes = base["nodes"]["wall"]
    assert nodes["eq_basis"] == "MRSM"
    assert nodes["gravity_min"] == pytest.approx(np.full(9, -1.0), rel=1e-6)
    column = base["elements"]["frame"]
    assert column["eq_change"][0] == pytest.approx(0.9 * 20.0 * 3.0 * 0.25 / (0.5 ** 4 / 12) / 1000.0, rel=1e-6)
    saved = sc.load_run(sc.save_run(base, tmp_path / "runs" / "base"))
    assert saved["states"]["gravity_full"] == pytest.approx(base["states"]["gravity_full"])
    comparison = sc.compare_runs(saved, variant)
    assert comparison["unmatched"]["wall_node"] == (0, 0)
    wall = comparison["families"]["wall_node"]
    assert wall["gravity_min"] == pytest.approx(np.full(9, -0.5), rel=1e-6)
    from components.validation.stress_change_report import publish, tables
    t = tables(dict(runs=[saved, variant], comparisons=[(saved, variant, comparison)]), top=3)
    assert {r["group"] for r in t["variants"]} >= {"WALL NODE", "WALL", "COLUMN"}
    assert t["summary"][0]["column_eq_change_max_mpa"] == pytest.approx(column["eq_change"][0])
    assert all(r["rank"] <= 3 for r in t["hot"])
    written = publish(dict(runs=[saved, variant], comparisons=[(saved, variant, comparison)]), tmp_path / "out", top=3)
    names = {p.name for p in written}
    assert {"Summary.csv", "Hot_Spots.csv", "Variant_Changes.csv", "Stress_Change_Height.png"} <= names


def _launcher():
    spec = importlib.util.spec_from_file_location("launcher45", ROOT / "45_STRESS_CHANGE.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_launcher_argument_errors(tmp_path, capsys):
    launcher = _launcher()
    export = tmp_path / "export"
    export.mkdir()
    with pytest.raises(SystemExit):
        launcher.main(["--exports", str(export), "--out", str(export / "out")])
    assert "outside every export" in capsys.readouterr().err
    other = tmp_path / "x" / "export"
    other.mkdir(parents=True)
    with pytest.raises(SystemExit):
        launcher.main(["--exports", str(export), str(other), "--out", str(tmp_path / "out")])
    assert "different folder names" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        launcher.main(["--runs", str(export), "--exports", str(other), "--out", str(tmp_path / "out")])
    assert math.isfinite(1.0)
