"""Small, solver-independent regressions for the M6 gravity node audit."""

import csv
import math
import os
import sys
from pathlib import Path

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


@pytest.mark.parametrize("axis", ["X", "Y"])
def test_inverted_pair_uses_both_original_feet_and_continuous_beam_midpoint(axis):
    from tools.kobe_recovery import nodal_devices as devices

    def point(x, z):
        return [x, 0, z] if axis == "X" else [0, x, z]

    xyz = {1: point(0, 0), 2: point(6, 0)}
    xyz.update({10 + i: point(i, 3.8) for i in range(7)})
    beams = {100 + i: [10 + i, 11 + i] for i in range(6)}
    a = {
        "tag": 31,
        "nodes": [1, 16],
        "source_frame": "A",
        "storey": 13,
        "bay": "B",
        "axis": axis,
    }
    b = dict(a, tag=32, nodes=[2, 10], source_frame="B")
    left = dict(a, nodes=[1, 13], node_i=1, node_j=13, length_m=math.hypot(3, 3.8))
    right = dict(left, tag=32, nodes=[2, 13], node_i=2, source_frame="B")
    source = [a, b]
    devices.check_bay(source, [right, left], "Inverted")
    for invalid in (
        [left],
        [left, left],
        [left, dict(right, tag=800031)],
        [left, dict(right, nodes=[1, 13], node_i=1)],
        [left, dict(right, nodes=[2, 12], node_j=12)],
        [left, dict(right, nodes=[13, 2], node_i=13, node_j=2)],
        [left, dict(right, node_j=12)],
        [left, dict(right, source_frame="A")],
    ):
        with pytest.raises(ValueError):
            devices.check_bay(source, invalid, "Inverted")

    def paths(second=right, edges=beams, points=xyz):
        return devices.beam_paths(source, {31: left, 32: second}, points, edges)

    assert paths() == [
        {"apex": 13, "tags": [31, 32], "beam_tags": [105, 104, 103, 102, 101, 100]}
    ]
    with pytest.raises(ValueError):
        paths(points={**xyz, 13: point(3.1, 3.8)})
    with pytest.raises(ValueError):
        paths(edges={**beams, 105: [14, 16]})
    with pytest.raises(ValueError):
        paths(second=dict(right, length_m=7.1))
    # Identical coordinates with a disconnected tag are not the shared beam node.
    with pytest.raises(ValueError, match="Disconnected"):
        paths(
            edges={**beams, 102: [12, 42], 103: [42, 14]},
            points={**xyz, 42: xyz[13]},
        )


def test_inverted_capture_and_audit_are_isolated(monkeypatch, tmp_path):
    invoked = []
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    monkeypatch.setattr(
        audit,
        "capture",
        lambda folder, selected, inverted: invoked.append((folder, selected, inverted)),
    )
    monkeypatch.setattr(
        audit,
        "audit",
        lambda folder, inverted: (
            invoked.append((folder, inverted)) or {"status": "SCREEN_COMPLETE"}
        ),
    )
    for task in ("capture", "audit"):
        monkeypatch.setattr(sys, "argv", ["nodal_phases", task, "--inverted"])
        audit.main()
    assert invoked == [
        (tmp_path / "InvertedCommon", False, True),
        (tmp_path / "InvertedCommon", True),
    ]
    for flags in (
        ["--inverted", "--selected"],
        ["--inverted", "--name", "Selected"],
        ["--name", "Inverted"],
    ):
        monkeypatch.setattr(sys, "argv", ["nodal_phases", "capture", *flags])
        with pytest.raises(SystemExit):
            audit.main()


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_ROOT"), reason="Private inverted-V gravity"
)
def test_private_inverted_preload_has_two_real_legs_and_six_beam_edges_per_apex():
    from tools.kobe_recovery import inverted_design
    from tools.kobe_recovery import nodal_devices as devices

    root = Path(os.environ["M6_INVERTED_ROOT"]) / "NodePhases/InvertedCommon"
    proof = audit.direct.read(root / "Report.json")
    assert proof["status"] == "SCREEN_COMPLETE"
    assert proof["engineering_acceptance"] == "NOT_VERIFIED"
    assert [p["nodes"] for p in proof["phases"]] == [1408, 4662, 20755]
    assert all(p["failures"] == 0 for p in proof["phases"])
    selected = proof["selection"]
    assert selected["selected"] == "Inverted"
    assert selected["nominal"] == inverted_design.COMMON
    assert len(selected["steel_x_pairs"]) == 36
    assert len(selected["beam_paths"]) == 20
    assert len({t for p in selected["beam_paths"] for t in p["beam_tags"]}) == 120
    plan = inverted_design.schedule("M6", home=root.parents[3])
    assert audit.direct.digest(root / "Schedule.json") == proof["schedule_sha256"]
    assert plan == audit.direct.read(root / "Schedule.json")
    original = audit.direct.read(root / "Domain/Native_Device_Assignment.json")
    active = devices.validate(plan, original)
    assert sorted(active) == selected["active_fvd_tags"]
    assert len(active) == proof["active_fvds"] == 40
    with (root / "3_Building.csv").open(newline="") as stream:
        incidence = {
            int(r["node"]): set(map(int, r["FVD"].split()))
            for r in csv.DictReader(stream)
            if r["FVD"]
        }
    expected = {}
    for tag, row in active.items():
        for n in row["nodes"]:
            expected.setdefault(n, set()).add(tag)
    assert incidence == expected
    for path in selected["beam_paths"]:
        assert incidence[path["apex"]] == set(path["tags"])
        assert len({active[t]["node_i"] for t in path["tags"]}) == 2
        assert {active[t]["node_j"] for t in path["tags"]} == {path["apex"]}
    plan["links"][0]["parameters"]["Cd"] += 1
    with pytest.raises(ValueError, match="Maxwell"):
        devices.validate(plan, original)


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
