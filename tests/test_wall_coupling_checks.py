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


def test_nonlinear_options_default_to_confined_columns_and_hinges():
    plan = runner.make_plan(event="Kobe", orientation="XY", limit_state="ULS")
    assert (plan["column_core"], plan["coupling_beams"], plan["wall_boundaries"]) == ("CONFINED", "HINGE", "WEB")
    assert runner.CORES["CONFINED"]["column_core_confinement"] == "LITERATURE_CONSISTENT"
    for key in ("column_core", "coupling_beams", "wall_boundaries"):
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
