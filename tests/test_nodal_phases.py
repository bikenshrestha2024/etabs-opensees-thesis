"""Small, solver-independent regressions for the M6 gravity node audit."""

import pytest

from tools.kobe_recovery import nodal_phases as audit


def test_transformation_orders_slave_local_equations_before_master():
    # For UX UY RZ retained by a rigid diaphragm the first three are UZ RX RY.
    assert audit.equations(
        "FLOOR_SLAVE", [3, 4, 5, 0, 1, 2], [0, 1, -1, -1, -1, 2]
    ) == [None, None, 3, 4, 5, None]
    with pytest.raises(ValueError, match="retained"):
        audit.equations("FLOOR_SLAVE", [3, 4, 5, 0, 1, 8], [0, 1, -1, -1, -1, 2])
    assert audit.equations("MASTER", [0, 1, -1, -1, -1, 2], []) == [
        0,
        1,
        None,
        None,
        None,
        2,
    ]
    assert audit.equations("BASE_TIE", [-1] * 6, [-1] * 6) == [None] * 6


def test_diaphragm_force_transfer_includes_eccentricity_and_omits_free_z():
    assert audit.project([2, 3, 11, 4, 5, 7], 4, -2) == [2, 3, 0, 0, 0, 23]


def test_nonfinite_state_and_wrong_vector_width_fail_closed():
    with pytest.raises(ValueError):
        audit.vector([0, 0, float("nan"), 0, 0, 0])
    with pytest.raises(ValueError):
        audit.vector([1, 2, 3])


def test_perimeter_includes_lower_jamb_and_sill_and_retains_midpoint_pair():
    head = {
        "left_jamb": (1, 2, 3),
        "right_jamb": (4, 5, 6),
        "top_seats": (3, 7, 6),
        "bottom_mid": 8,
        "i": 9,
        "j": 10,
        "halves": (31, 32),
        "hinge": 33,
        "arms": tuple(range(34, 40)),
    }
    points = {
        1: (1, 5, 3),
        2: (1, 5, 4),
        3: (1, 5, 5),
        4: (3, 5, 3),
        5: (3, 5, 4),
        6: (3, 5, 5),
        7: (2, 5, 5),
        8: (2, 5, 3),
        9: (2, 5, 4),
        10: (2, 5, 4),
        11: (1, 5, 1),
        12: (2, 5, 1),
        13: (3, 5, 1),
        14: (1, 5, 2),
        15: (3, 5, 2),
        16: (2, 4, 1),
    }
    nodes, edges = audit.perimeter(head, points, 1)
    assert nodes == set(range(1, 16))
    assert (11, 14) in edges and (14, 1) in edges
    assert (11, 12) in edges and (12, 13) in edges
    with pytest.raises(ValueError, match="interior"):
        audit.perimeter(head, {**points, 17: (2, 5, 2)}, 1)


def test_retained_actions_must_cancel_as_force_and_moment():
    # Each end is balanced in Z. Equal opposite X at different Y leaves RZ.
    nodes = {i: {"xyz": [0, y, 0]} for i, y in enumerate((0, -2, 2))}
    refs = {
        0: {"role": "MASTER"},
        1: {"role": "FLOOR_SLAVE", "retained": 0},
        2: {"role": "FLOOR_SLAVE", "retained": 0},
    }
    actions = {0: [0] * 6, 1: [3, 0, 0, 0, 0, 0], 2: [-3, 0, 0, 0, 0, 0]}
    result = audit.diaphragms(nodes, refs, actions)
    assert result[0] == [0, 0, 0, 0, 0, 12]
    assert actions[0] == [0] * 6


def test_tied_force_is_excluded_only_for_expected_mask():
    row = {"role": "FLOOR_SLAVE", "retained": 9}
    slave = {
        "eq": [3, 4, 5, 0, 1, 2],
        "fixed": [],
        "tied": [1, 2, 6],
        "parents": [9],
        "xyz": [1, -2, 6],
        "u": [4, 3, 0, 0, 0, 2],
    }
    main = {"eq": [0, 1, -1, -1, -1, 2], "xyz": [0, 0, 6], "u": [0, 1, 0, 0, 0, 2]}
    eq, error = audit.mask(slave, row, {9: main})
    assert error == 0
    assert eq == [None, None, 3, 4, 5, None]
    with pytest.raises(ValueError, match="constraint"):
        audit.mask({**slave, "tied": [1, 2, 3]}, row, {9: main})


def test_source_crossings_are_rejected_and_exact_parallel_tags_are_allowed():
    from tools.kobe_recovery import nodal_devices as devices

    a = {
        "tag": 11,
        "source_frame": "A",
        "storey": 13,
        "bay": "A",
        "axis": "X",
        "nodes": [1, 2],
    }
    b = dict(a, tag=12, source_frame="B", nodes=[3, 4])
    pair = [a, b]
    twin = [a, dict(a, tag=800011)]
    devices.check_bay(pair, twin, "Twin")
    devices.check_bay(pair, [b], "Single")
    for selected, kind in (
        (pair, "Twin"),
        (pair, "Crossed"),
        ([a, a], "Twin"),
        ([a, b], "Single"),
        ([dict(a, nodes=[2, 1])], "Single"),
        ([dict(a, source_frame="B")], "Single"),
        ([], "Single"),
    ):
        with pytest.raises(ValueError):
            devices.check_bay(pair, selected, kind)


def test_uncrossed_braces_are_detected_even_when_chords_share_midpoint():
    from tools.kobe_recovery import nodal_devices as devices

    points = {1: [0, 0, 0], 2: [6, 0, 4], 3: [6, 0, 0], 4: [0, 0, 4]}
    assert devices.full_x({13: [1, 2], 14: [3, 4]}, points) == [[13, 14]]
    with pytest.raises(ValueError):
        devices.full_x({13: [1, 2], 14: [1, 2]}, points)
    with pytest.raises(ValueError):
        devices.full_x({13: [1, 2], 14: [3, 4]}, {**points, 3: [5, 0, 0], 4: [1, 0, 4]})
    with pytest.raises(ValueError):
        devices.full_x({13: [1, 2], 14: [3, 4]}, {**points, 3: points[1], 4: points[2]})


def test_independent_refresh_channels_preserve_missing_values():
    from tools.kobe_recovery import nodal_refresh as refresh

    rows = refresh.empty([1, 2, 3])
    refresh.attach(rows, [1, 2], "frame_kPa", 0.0)
    refresh.attach(rows, [2], "frame_kPa", 0.05)
    assert rows[1]["frame_kPa"] == 0
    assert rows[2]["frame_kPa"] == 0.05
    assert rows[3]["frame_kPa"] is None
    with pytest.raises(ValueError):
        refresh.attach(rows, [2], "frame_kPa", float("nan"))


def test_slab_actions_separate_bending_from_membrane_and_shear():
    from tools.kobe_recovery import nodal_refresh as refresh

    row = [0.0, 2.0, 3.0, 4.0, -9.0, 6.0, 7.0, 8.0] * 4
    assert refresh.slab_changes(row, [0.0] * 32) == (8.0, 9.0)
    with pytest.raises(ValueError):
        refresh.slab_changes(row, [0.0] * 8)


def test_fixed_components_remain_visible_but_only_free_components_are_screened(
    tmp_path,
):
    from tools.kobe_recovery.m6_joint_audit import TYPES

    row = {
        "fixed": [3, 4, 5],
        "tied": [],
        "parents": [],
        "eq": [0, 1, -1, -1, -1, 2],
        "xyz": [0, 0, 4],
        "u": [0] * 6,
        "load": [0] * 6,
        "reaction": [0, 0, 2, 4, 0, 0],
    }
    ref = {
        **{k: [] for k in TYPES},
        "role": "MASTER",
        "retained": "",
        "vertical_foot": "",
    }
    args = ({1: [0] * 6}, {1: row["reaction"]}, {1: [0, 0, 2, 4, 0, -0.001]})
    result = audit.screen(1, row, ref, {1: row}, [1, 1, 1], *args, {}, set())
    assert result["reaction_UZ"] == 2 and result["residual_UZ"] is None
    assert result["failures"] == "equilibrium RZ"
    stats = audit.phase(tmp_path, 3, "Building", [1], lambda _: result)
    assert stats["failures"] == 1 and stats["max_moment_kNm"] == 0.001
    assert stats["max_force_kN"] == 0
    with pytest.raises(FileExistsError):
        audit.phase(tmp_path, 3, "Building", [1], lambda _: result)


def test_source_load_is_subtracted_at_each_element_end_once():
    load = [2, 1, -8, 0, 0, 0]
    action = [0, 0, -2, 0, 0, 0]
    model = {"gravity": {"Dead": {"2": load}, "Live": {"2": action}}}
    elements = {
        10: {"nodes": [1, 2], "actions": [-v for v in load] + load},
        20: {"nodes": [2, 3], "actions": action + [-v for v in action]},
    }
    _, net = audit.assemble([1, 2, 3], elements, model)
    assert net == {1: [-v for v in load], 2: [0] * 6, 3: [-v for v in action]}
