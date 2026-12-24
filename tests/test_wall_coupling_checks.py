"""Recorder targets, envelope parsing and runner options of the nonlinear RC level."""
import numpy as np
import pytest

from components.nonlinear_time_history import damped_outrigger as runner
from components.nonlinear_time_history import wall_coupling_checks as checks


def _shell(name, category="SHEAR WALL"):
    return dict(object=name, category=category)


def test_shell_tags_follow_the_element_map_and_skip_replaced_headers():
    payload = dict(shells=[_shell("s", "SLAB"), _shell("a"), _shell("L"), _shell("a"), _shell("L")])
    element_map = {"AREA:s": [10], "AREA:a": [11, 12], "AREA:L": [9000001, 9000002, 9500001]}
    assert checks.shell_tags(payload, element_map) == {1: 11, 3: 12}
    # A replaced header may own as many elements as it had shells.
    element_map["AREA:L"] = [9000001, 9000002]
    assert checks.shell_tags(payload, element_map) == {1: 11, 3: 12}


def test_envelope_reads_the_absolute_row(tmp_path):
    path = tmp_path / "e.out"
    np.savetxt(path, [[-3, 0, -1, 0], [1, 2, 0, 5], [3, 2, 1, 5]])
    np.testing.assert_allclose(checks._peaks(path, 2), [[3, 2], [1, 5]])
    np.savetxt(path, [[1, 2, 3, 4]])
    with pytest.raises(ValueError, match="incomplete"):
        checks._peaks(path, 2)


def test_wall_grade_is_read_from_the_material_name():
    assert checks._grade("M45") == 45
    with pytest.raises(ValueError, match="no M grade"):
        checks._grade("CONC")


def test_nonlinear_options_default_to_confined_members_and_hinges():
    plan = runner.make_plan(event="Kobe", orientation="XY", limit_state="ULS")
    assert (plan["column_core"], plan["beam_core"], plan["coupling_beams"], plan["wall_boundaries"]) == (
        "CONFINED", "CONFINED", "HINGE", "ALL_ENDS")
    assert runner.CORES["CONFINED"]["column_core_confinement"] == "LITERATURE_CONSISTENT"
    for key in ("column_core", "beam_core", "coupling_beams", "wall_boundaries"):
        with pytest.raises(ValueError):
            runner.make_plan(event="Kobe", orientation="XY", limit_state="ULS", **{key: "OTHER"})


def test_hinge_nodes_start_above_reserved_tags():
    import inspect
    from components.model.lintel_beam_hinge import build_lintel_beam_hinges

    ops = pytest.importorskip("openseespy.opensees")
    assert "reserved_nodes" in inspect.signature(build_lintel_beam_hinges).parameters
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    xyz = {1: (0, 0, 0), 2: (1, 0, 0), 3: (2, 0, 0), 4: (0, 0, 1.5), 5: (1, 0, 1.5), 6: (2, 0, 1.5)}
    for tag, p in xyz.items():
        ops.node(tag, *map(float, p))
    row = dict(axis=0, z_bottom=0., z_top=1.5, left_bottom=1, left_top=4, right_bottom=3, right_top=6, mid_bottom=2, mid_top=5,
               s_left=0., s_right=2., e_kpa=3e7, nu=.2, tw_m=.6, depth_m=1.5, ln_m=2., basis="TBI", backbone=None, vu_kN=None,
               vn_kN=None, status="x", nbc105_5_5=None)
    data = dict(nodes={str(k): v for k, v in xyz.items()}, diaphragms=[dict(master_tag=7)])
    build_lintel_beam_hinges(ops, data, {"L": row}, reserved_nodes=("8", "9", "20"))
    assert min(set(ops.getNodeTags()) - set(xyz)) == 21
    ops.wipe()


def _loaded_pier(ops, push_out=0., split=False):
    """Two-panel pier, three rows high, with a stiff link beside its middle row and known top loads.

    ``split`` cuts the second panel of every row into two elements, as the elastic model does at wall edges.
    """
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    nodes = {}
    for k, z in enumerate((0., 1., 2.5, 3.5)):
        for i in range(3):
            nodes[str(3 * k + i + 1)] = [2. * i, 0., z]
            ops.node(3 * k + i + 1, 2. * i, 0., z)
    ops.fixZ(0., *[1] * 6)
    ops.nDMaterial("ElasticIsotropic", 1, 3e7, .3)
    ops.section("PlateFiber", 1, 1, .3)
    shells = []
    for tag, (k, i) in enumerate(((k, i) for k in range(3) for i in range(2)), 1):
        n = [3 * k + i + 1, 3 * k + i + 2, 3 * k + i + 5, 3 * k + i + 4]
        ops.element("ShellMITC4", tag, *n, 1)
        shells.append(dict(object=str(tag), category="SHEAR WALL", nodes=n))
    element_map = {f"AREA:{s['object']}": [int(s["object"])] for s in shells}
    if split:
        for k, z in enumerate((0., 1., 2.5, 3.5)):
            ops.node(101 + k, 3., 0., z)
        ops.fix(101, *[1] * 6)
        for k, tag in enumerate((2, 4, 6)):
            a, b, c, d = shells[tag - 1]["nodes"]
            ops.remove("element", tag)
            ops.element("ShellMITC4", tag, a, 101 + k, 102 + k, d, 1)
            ops.element("ShellMITC4", 10 + tag, 101 + k, b, c, 102 + k, 1)
            element_map[f"AREA:{tag}"].append(10 + tag)
    ops.geomTransf("Linear", 1, 1., 0., 0.)
    ops.element("elasticBeamColumn", 9_500_001, 6, 9, 9., 3e7, 1.2e7, 1., 1., 1., 1)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    for n in (10, 11, 12):
        ops.load(n, 10., push_out if n == 10 else 0., -1000., 0., 0., 0.)
    ops.system("UmfPack")
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.integrator("LoadControl", 1.)
    ops.algorithm("Linear")
    ops.analysis("Static")
    assert ops.analyze(1) == 0
    return dict(nodes=nodes, shells=shells), element_map


def test_pier_force_is_the_applied_load_at_every_cut(tmp_path, monkeypatch):
    import json

    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops)
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {"X0_Z0-3.5_X0-4": range(6)})
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    now = pier.forces()
    np.testing.assert_allclose(np.abs(now[:, 0] + now[:, 2]), 30., rtol=1e-6)
    np.testing.assert_allclose(np.abs(now[:, 1] + now[:, 3]), 3000., rtol=1e-6)
    # 30 kN at 3.5 m bends every cut about its middle. The vertical loads are symmetric.
    np.testing.assert_allclose(np.abs(pier.latest[:, 2]), [30. * 3.5, 30. * 2.5, 30. * 1.], rtol=1e-6)
    np.testing.assert_allclose(np.abs(pier.latest[:, 0]), 30., rtol=1e-6)
    # The link beside the middle row takes a real share, so walls alone do not balance there.
    assert abs(now[1, 3]) > 300 and now[0, 3] == now[2, 3] == 0
    # Adding absolute node forces, as the first version did, invents shear from balanced in-plane stress.
    base = [ops.eleResponse(t, "globalForce") for t in (1, 2)]
    assert sum(abs(v[0]) + abs(v[6]) for v in base) > 5 * 30
    shared = {}
    pier.sample(0., shared=shared)
    assert set(shared) == set(pier.tags)
    for t in shared:
        assert shared[t] == (ops.eleResponse(t, "globalForce") or ops.eleResponse(t, "globalForces"))
    saved = json.loads((tmp_path / checks.SECTIONS).read_text())
    assert saved["samples"] == 1 and len(saved["cuts"]) == 3
    assert checks._pier_shear(tmp_path, {}, {}, {}, "X0_Z0-3.5_X0-4") == (pytest.approx(30.), "SIMULTANEOUS_AT_ACCEPTED_STEPS")
    ops.wipe()


def test_a_pier_of_split_shells_carries_the_same_load(tmp_path, monkeypatch):
    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops, split=True)
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {"X0_Z0-3.5_X0-4": range(6)})
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    pier.forces()
    np.testing.assert_allclose(np.abs(pier.latest[:, 0]), 30., rtol=1e-6)
    np.testing.assert_allclose(np.abs(pier.latest[:, 1]), 3000., rtol=1e-6)
    np.testing.assert_allclose(np.abs(pier.latest[:, 2]), [30. * 3.5, 30. * 2.5, 30. * 1.], rtol=1e-6)
    ops.wipe()


def test_pier_shear_moment_and_torsion_across_the_wall(tmp_path, monkeypatch):
    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops, push_out=5.)
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {"X0_Z0-3.5_X0-4": range(6)})
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    pier.forces()
    shear, moment, torsion = pier.latest[:, 3:].T
    np.testing.assert_allclose(np.abs(shear), 5., rtol=1e-6)
    np.testing.assert_allclose(np.abs(moment), [5. * 3.5, 5. * 2.5, 5. * 1.], rtol=1e-6)
    # The push acts on one wall edge, 2 m from the middle of the wall.
    np.testing.assert_allclose(np.abs(torsion), 10., rtol=1e-6)
    ops.wipe()


def test_old_records_fall_back_to_signed_sums(tmp_path):
    nodes = {"1": [0, 0, 0], "2": [1, 0, 0], "3": [1, 0, 1], "4": [0, 0, 1]}
    value = np.zeros((2, 4, 6))
    value[0, :2, 0], value[1, :2, 0] = [-500, 480], [-490, 510]
    shear, basis = checks._pier_shear(tmp_path, {0: ([1, 2, 3, 4], value)}, {"X0": [0]}, nodes, "X0")
    assert shear == 20 and basis.startswith("SIGNED")


PIERS = ["X6_Z0-2.3_X6-8", "X6_Z0-2.3_X10-14", "X6_Z0-2.3_X16-18", "Y6_Z0-3.8_X6-12"]


def test_piers_beside_an_opening_make_one_wall_plane():
    joined = checks.wall_planes(PIERS, ["X6_Z2.3_gap8-10", "X6_Z2.3_gap14-16"])
    assert joined == {"X6_Z0-2.3_X6-18": PIERS[:3], "Y6_Z0-3.8_X6-12": PIERS[3:]}
    # Two walls in one line without an opening between them stay two walls.
    apart = checks.wall_planes(PIERS, ["X6_Z2.3_gap8-10"])
    assert list(apart) == ["X6_Z0-2.3_X6-14", "X6_Z0-2.3_X16-18", "Y6_Z0-3.8_X6-12"]


def test_plane_shear_is_the_simultaneous_sum_of_its_piers(tmp_path, monkeypatch):
    import json

    ops = pytest.importorskip("openseespy.opensees")
    payload, element_map = _loaded_pier(ops)
    names = ["X0_Z0-3.5_X0-2", "X0_Z0-3.5_X2-4"]
    monkeypatch.setattr(checks, "_pier_shells", lambda *a: {names[0]: [0, 2, 4], names[1]: [1, 3, 5]})
    pier = checks.PierForces(ops, payload, "x", element_map, tmp_path)
    pier.sample(.5)
    saved = json.loads((tmp_path / checks.SECTIONS).read_text())["planes"]
    assert [(p["line"], p["piers"], p["z_m"]) for p in saved] == [("X0_Z0-3.5", names, z) for z in (0., 1., 2.5)]
    np.testing.assert_allclose([p["shear_kN"] for p in saved], 30., rtol=1e-6)
    assert {p["peak_shear_time_s"] for p in saved} == {.5}
    ops.wipe()


def _pier_rows():
    sizes = {PIERS[0]: (2000., 500.), PIERS[1]: (4000., 1000.), PIERS[2]: (2000., 500.), PIERS[3]: (6000., 800.)}
    return [dict(pier=p, z_min_m=0., length_mm=l, thickness_mm=t, stress_limit_MPa=4., stress_ratio=1.) for p, (l, t) in sizes.items()]


def test_plane_stress_uses_the_net_area_between_the_openings(tmp_path):
    import json

    planes = [dict(line="X6_Z0-2.3", piers=PIERS[:3], z_m=z, shear_kN=v, peak_shear_time_s=t) for z, v, t in ((0., 9600., 3.), (1.15, 24000., 4.))]
    planes.append(dict(line="Y6_Z0-3.8", piers=PIERS[3:], z_m=0., shear_kN=7680., peak_shear_time_s=5.))
    (tmp_path / checks.SECTIONS).write_text(json.dumps(dict(cuts=[], planes=planes)))
    core, solid = checks.plane_rows(tmp_path, _pier_rows(), ["X6_Z2.3_gap8-10", "X6_Z2.3_gap14-16"])
    # 24,000 kN over 0.8 x (0.5 x 2 + 1.0 x 4 + 0.5 x 2) m2 is 5.0 MPa against 4.0 MPa.
    assert core == dict(plane="X6_Z0-2.3_X6-18", z_min_m=0., piers=3, net_area_m2=pytest.approx(6.), shear_kN=24000., peak_shear_time_s=4.,
                        stress_MPa=pytest.approx(5.), stress_limit_MPa=4., stress_ratio=pytest.approx(1.25), screen="STRESS_ABOVE_LIMIT")
    assert solid["stress_ratio"] == pytest.approx(.5) and solid["screen"] == "WITHIN_SCREEN"


def test_runs_made_before_the_plane_peaks_use_the_saved_histories(tmp_path, monkeypatch):
    import json
    from components.nonlinear_time_history import member_histories

    (tmp_path / checks.SECTIONS).write_text(json.dumps(dict(cuts=[])))
    assert checks.plane_rows(tmp_path, _pier_rows(), []) == []          # nothing saved to add up
    for name in (member_histories.INDEX, member_histories.DATA):
        (tmp_path / name).write_bytes(b"")
    shear = np.array([[3000., 9000., -2000., 100.], [-1000., 8000., 5000., -7680.]])

    class Saved:
        time = np.array([0.02, 0.04])

        def __init__(self, folder):
            assert folder == tmp_path

        def group(self, kind):
            return [p + "@0" for p in PIERS], ["N_kN", "V_kN"], np.stack([0 * shear, shear], axis=2)

    monkeypatch.setattr(member_histories, "SavedHistories", Saved)
    core, solid = checks.plane_rows(tmp_path, _pier_rows(), ["X6_Z2.3_gap8-10", "X6_Z2.3_gap14-16"])
    assert (core["shear_kN"], core["peak_shear_time_s"]) == (12000., .04)      # 12,000 kN together, not 3,000 + 9,000 + 5,000
    assert solid["shear_kN"] == 7680.
