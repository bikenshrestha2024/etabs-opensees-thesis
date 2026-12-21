"""Check exact node membership without loading an OpenSees domain."""

import csv
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import phase_incidence as incidence


def fixture_maps():
    # Two lintels, each with two halves, a spring and six arms.
    opening, mapping, scan = {}, {}, {}
    for start, obj in ((0, 462), (10, 710)):
        tags = list(range(100 + start, 109 + start))
        mapping[f"AREA:{obj}"] = tags
        for i, members in enumerate(
            (
                (3,),
                (0, 3, 4),
                (4,),
                (5,),
                (1, 5, 6),
                (6,),
                (0, 2, 7),
                (1, 2, 8),
                (7,),
                (8,),
            ),
            1,
        ):
            node = start + i
            wall = [12 + start] if i <= 4 else []
            opening[node] = (
                set(wall),
                {obj},
                *(
                    {tags[j] for j in members if j in group}
                    for group in ((0, 1), (2,), range(3, 9))
                ),
            )
            scan[node] = (set(wall), {obj})
    # Node 1 belongs to both perimeters but its arm belongs only to 462.
    opening[1][1].add(710)
    for n in range(21, 25):
        opening[n] = ({35}, {710}, set(), set(), set())
        scan[n] = ({35}, set())
    walls = {n: row for n, row in opening.items() if row[0]}
    building = {**opening, 30: (set(), set(), set(), set(), set())}
    return opening, walls, building, mapping, scan


def test_perimeter_and_header_membership_are_distinct():
    counts = incidence._compare(*fixture_maps())
    assert counts == {
        "openings": 2,
        "opening_nodes": 24,
        "header_nodes": 20,
        "perimeter_only_nodes": 4,
        "shared_perimeter_nodes": 1,
        "wall_nodes": 12,
        "wall_panels": 3,
        "header_wall_nodes": 8,
        "scan_nodes": 24,
        "building_nodes": 25,
    }


@pytest.mark.parametrize(
    "fault", ["panels", "headers", "perimeter", "replacement", "role", "owner", "wall"]
)
def test_inventory_counts_cannot_hide_a_changed_attachment(fault):
    opening, walls, building, mapping, scan = fixture_maps()
    if fault == "panels":
        scan[1], scan[11] = ({22}, {462}), ({12}, {710})
    elif fault == "headers":
        scan[1], scan[11] = ({12}, {710}), ({22}, {462})
    elif fault == "perimeter":
        scan[1] = ({12}, {462, 710})
    elif fault == "replacement":
        scan[30] = scan.pop(21)
    elif fault == "role":
        mapping["AREA:462"][0], mapping["AREA:462"][2] = 102, 100
    elif fault == "owner":
        building[1] = building[11]
    else:
        walls[1] = walls[11]
    with pytest.raises(ValueError):
        incidence._compare(opening, walls, building, mapping, scan)


@pytest.mark.parametrize(
    "rows", [["1,23,462", "1,23,462"], ["1,23 23,462"], ["1,23,462 462"], ["1,23"]]
)
def test_invalid_scan_rows(tmp_path, rows):
    path = tmp_path / "Scan_Nodes.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["node", "wall_elements", "opening_ids"])
        writer.writerows(row.split(",") for row in rows)
    with pytest.raises(ValueError):
        incidence._inventory(path, ("wall_elements", "opening_ids"))


def test_missing_receipts_fail_closed(tmp_path):
    with pytest.raises(ValueError):
        incidence.audit(tmp_path, tmp_path / "XY")


def test_wrong_schedule_cannot_borrow_preload_inventory(tmp_path):
    source = tmp_path / "InvertedCommon"
    pilot = tmp_path / "XY"
    source.mkdir()
    pilot.mkdir()
    (source / "Schedule.json").write_text("{}")
    report = {
        "selection": {"selected": "Inverted"},
        "status": "SCREEN_COMPLETE",
        "schedule_sha256": incidence.sha(source / "Schedule.json"),
    }
    trial = {
        "scope": "M6",
        "trial_type": "INVERTED_V_RESEARCH",
        "device_layout": "Inverted",
        "wall_coupling_scan": True,
        "selection_sha256": "0" * 64,
    }
    (source / "Report.json").write_text(json.dumps(report))
    (pilot / "Trial.json").write_text(json.dumps(trial))
    (pilot / "Progress.json").write_text('{"orientation":"XY","layout":"M6"}')
    with pytest.raises(ValueError, match="Changed model, selection or pilot"):
        incidence.audit(tmp_path, pilot)


@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_saved_inverted_maps(axis):
    # Opt in with the exact verification directory, never infer a latest run.
    if not os.environ.get("M6_PHASE_CUBE"):
        pytest.skip("Set M6_PHASE_CUBE to the private inverted pilot Cube folder")
    cube = Path(os.environ["M6_PHASE_CUBE"])
    root = cube.parents[5] / "Joint_Review/Consistency/NodePhases"
    counts = incidence.audit(root, cube / axis)
    assert counts["orientation"] == axis
    assert counts["shared_perimeter_nodes"] == 288
    assert counts["header_wall_nodes"] == 600
    assert counts["perimeter_only_nodes"] == 408
    assert counts["scan_nodes"] == 5062


def test_transfer_arm_moment_includes_both_horizontal_forces():
    # r = (0, 0, 2), Fj = (3, -7, -1), r x Fj = (14, 6, 0).
    forces = [-3, 7, 1, -15, -4, 3, 3, -7, -1, 1, -2, -3]
    assert incidence._errors((0, 0, 2), forces) == (0, 0)
    forces[8] += 4
    forces[11] -= 5
    assert incidence._errors((0, 0, 2), forces) == (4, 5)
    forces[2] = float("nan")
    with pytest.raises(ValueError):
        incidence._errors((0, 0, 2), forces)


def test_corrupt_tie_capture_is_rejected(tmp_path):
    source = tmp_path / "InvertedCommon"
    source.mkdir()
    (source / "Capture.json").write_text('{"files":{"Native.json":"changed"}}')
    (source / "Native.json").write_text("{}")
    (source / "Report.json").write_text(
        json.dumps({"capture_sha256": incidence.sha(source / "Capture.json")})
    )
    with pytest.raises(ValueError, match="Changed tie capture"):
        incidence.ties(tmp_path)


def test_saved_gravity_ties():
    if not os.environ.get("M6_PHASE_CUBE"):
        pytest.skip("Set M6_PHASE_CUBE to the private inverted pilot Cube folder")
    cube = Path(os.environ["M6_PHASE_CUBE"])
    ties = incidence.ties(cube.parents[5] / "Joint_Review/Consistency/NodePhases")
    assert len(ties) == 100
    assert len({row["master"] for row in ties.values()}) == 25
    assert max(row["force_error_kN"] for row in ties.values()) < 1e-8
    assert max(row["moment_error_kNm"] for row in ties.values()) < 1e-8
    for name, tag, i, j in (
        ("462", 9500293, 16823, 7248),
        ("710", 9500305, 17030, 8002),
    ):
        row = ties[name]
        assert (row["tag"], row["node_i"], row["node_j"]) == (tag, i, j)
        assert row["master"] == 21175
        assert row["height_m"] == pytest.approx(0.75)
        assert row["Fx_kN"] == pytest.approx(-124.3907812)
        assert row["My_kNm"] == pytest.approx(-93.3094592)
