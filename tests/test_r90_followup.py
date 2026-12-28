"""Regression checks for exact Studio selections and fixed-size checks.
[REF docs/source/components/ui/studio_member_groups.py.md]
[REF docs/source/components/nbc105/r90_followup.py.md]
"""

from types import SimpleNamespace

import pytest

from components.model.common_sections import FRAMES
from components.nbc105 import r90_followup as check
from components.ui import studio_member_groups as groups


def test_shared_nodes_do_not_activate_other_elements():
    view = SimpleNamespace(sel_nodes=set(), sel_elements={1, 2}, update=lambda: None)
    view.project = SimpleNamespace(
        nodes={1, 2, 3, 4, 5},
        elements={
            1: SimpleNamespace(nodes=[1, 2]),
            2: SimpleNamespace(nodes=[3, 4]),
            3: SimpleNamespace(nodes=[1, 4]),
            4: SimpleNamespace(nodes=[2, 5]),
        },
    )
    assert groups.isolate_tcl(view)
    assert view.hidden_elements == {3, 4}
    assert view.hidden_nodes == {5}
    view.sel_nodes = {1}
    assert not groups.isolate_tcl(view)


def test_coupling_beams_are_shells_with_their_own_section():
    roles = ["BEAM", "COLUMN", "BRACE", "FVD", "SHEAR WALL", "SHEAR WALL", "FLOOR"]
    kinds = ["beam", "beam", "truss", "damper", "shell", "shell", "shell"]
    project = {
        "sections": [
            {"tag": 1, "b": 480, "h": 1000},
            {"tag": 2, "t": 600},
            {"tag": 3, "t": 140},
            {"tag": 4, "b": 1100, "h": 1100},
            {"tag": 5, "b": 350, "h": 350},
            {"tag": 6, "b": 1250, "h": 1250},
        ],
        "structure_groups": {"FVD bay": [4]},
        "elements": [
            {
                "tag": i,
                "group": role,
                "sec": [1, 4, 5, 5, 2, 2, 3, 6][i - 1],
                "kind": kinds[i - 1],
            }
            for i, role in enumerate(roles, 1)
        ],
    }
    evidence = {
        "element_assignments": [
            {"studio_element": i, "source_object": str(i)} for i in range(1, 8)
        ]
    }
    project["elements"].append({"tag": 8, "sec": 6, "kind": "beam", "group": "COLUMN"})
    evidence["element_assignments"].append({"studio_element": 8, "source_object": "8"})
    groups.assign(project, evidence, {"6"})
    assert project["structure_groups"]["02 Columns · 1100 × 1100 mm"] == [2]
    assert project["structure_groups"]["03 Columns · 1250 × 1250 mm"] == [8]
    assert project["structure_groups"][groups.SIZED["COUPLING BEAM"]] == [6]
    assert project["structure_groups"][groups.SIZED["SHEAR WALL"]] == [5]
    assert project["structure_groups"][groups.SIZED["FVD"]] == [4]
    assert project["structure_groups"]["FVD bay"] == [4]
    assert project["elements"][5]["sec"] != project["elements"][4]["sec"]
    assert sum(evidence["member_group_counts"].values()) == 8


def test_coupling_beam_elements_join_their_size_group():
    """The normal review shows the beams of the elastic runs. Their links stay out of the size selectors."""
    rows = [("SHEAR WALL", "shell", 1), ("COUPLING BEAM", "beam", 2), ("COUPLING BEAM", "beam", 2), ("COUPLING BEAM LINK", "beam", 3)]
    project = dict(sections=[dict(tag=1, t=600), dict(tag=2, name="Coupling beam 600 x 1500", b=600, h=1500), dict(tag=3, name="Coupling beam link", b=600, h=1500)],
                   elements=[dict(tag=i, group=g, kind=k, sec=s) for i, (g, k, s) in enumerate(rows, 1)])
    evidence = dict(element_assignments=[dict(studio_element=i, source_object=o) for i, o in enumerate(("5", "6", "6", "6"), 1)])
    groups.assign(project, evidence, {"6"})
    beams = groups.SIZED["COUPLING BEAM"]
    assert project["structure_groups"][beams] == [2, 3] and project["structure_groups"]["Coupling beam links"] == [4]
    assert project["sections"][1]["name"] == "Coupling beams · 600 × 1500 mm"
    assert evidence["member_group_counts"][beams] == 2 and set(evidence["member_group_counts"]) == set(groups.SIZED.values())
    project["sections"][1]["h"] = 1200
    with pytest.raises(ValueError, match="COUPLING BEAM"):
        groups.assign(project, evidence, {"6"})


def test_the_steel_plates_have_a_group_of_their_own():
    from components.nonlinear_time_history import wall_steel_plates as plates

    rows = [("SHEAR WALL", "shell", 1), ("COUPLING BEAM", "beam", 2), (plates.GROUP, "shell", 3)]
    project = dict(sections=[dict(tag=1, t=600), dict(tag=2, name="Coupling beam 600 x 1500", b=600, h=1500), dict(tag=3, name="Steel plate 25 mm", t=25.)],
                   elements=[dict(tag=i, group=g, kind=k, sec=s) for i, (g, k, s) in enumerate(rows, 1)])
    evidence = dict(element_assignments=[dict(studio_element=i, source_object=o) for i, o in enumerate(("5", "6", "5"), 1)])
    groups.assign(project, evidence, {"6"})
    assert project["structure_groups"][groups.PLATES] == [3] and evidence["member_group_counts"][groups.PLATES] == 1
    assert project["structure_groups"][groups.SIZED["SHEAR WALL"]] == [1] and project["sections"][2]["name"] == "Steel plates in the walls · 25 mm"
    assert groups.PLATES in groups._groups_for(project["structure_groups"]).values() and groups.complete(evidence)
    assert not groups.complete({}) and groups.complete(dict(member_group_counts={name: 1 for name in groups.SIZED.values()}))


def test_symmetric_column_bound_in_tension():
    limit = 0.87 * 500 * 0.04 * 1100**2 / 1000
    assert check.tension_bound(limit, 0, 0, 1100) == pytest.approx(1)
    assert check.tension_bound(17892, 505, -3177, 1100) > 1
    assert check.tension_bound(17892, 3177, 505, 1100, 550) > 1
    assert check.tension_bound(-4000, 0, 0, 1100) == 0
    with pytest.raises(ValueError):
        check.tension_bound(float("nan"), 0, 0, 1100)


def test_side_steel_cannot_turn_a_shear_failure_into_a_pass():
    curve, _ = check.side_trial()
    mr = float(check.rc.moment_capacity(curve, 0))
    assert 4378 < mr < 4500
    row = check.beam_detail(check.rc.Face(10, 36, 2), mr, 5.375, 0, 0, 0, 32)
    assert row["sway_kN"] == pytest.approx(2.8 * mr / 5.375)
    assert row["capacity_shear"] == "FLAG"
    assert row["tail_mm"] == 432 and row["straight_mm"] == 1296


def test_wall_replay_preserves_native_tags_and_source():
    plan = {
        "new_nodes": {"5": [0, 0, 1], "6": [1, 0, 1]},
        "connectors": [{"kind": "wall-corner"}],
        "splits": [
            {
                "parent": 7,
                "parent_nodes": [1, 2, 3, 4],
                "children": [[7, [1, 2, 6, 5]], [9, [5, 6, 3, 4]]],
            }
        ],
    }
    project = {
        "nodes": [{"tag": i} for i in range(1, 5)],
        "elements": [{"tag": 7, "group": "SHEAR WALL", "nodes": [1, 2, 3, 4]}],
    }
    evidence = {"element_assignments": [{"studio_element": 7, "source_object": "pier"}]}
    groups.replay_wall_splits(project, evidence, plan)
    assert project["nodes"][-1]["z"] == 1000
    assert not any(project["nodes"][-1]["support"])
    assert [(e["tag"], e["nodes"]) for e in project["elements"]] == [
        (7, [1, 2, 6, 5]),
        (9, [5, 6, 3, 4]),
    ]
    assert [e["source_object"] for e in evidence["element_assignments"]] == [
        "pier",
        "pier",
    ]
    assert evidence["linear_wall_mesh"]["solver_only_connectors"] == {"wall-corner": 1}


def test_the_steel_plate_of_a_split_panel_is_split_with_it():
    """The plates take the tags of the solver, so a reader finds the same plate in Studio and in the results."""
    from components.nonlinear_time_history import wall_steel_plates as plates

    ends = [1, 2, 3, 4]
    children = [[7, [1, 2, 6, 5]], [9, [5, 6, 3, 4]]]
    plan = dict(new_nodes={"5": [0, 0, 1], "6": [1, 0, 1]}, connectors=[], splits=[dict(parent=7, parent_nodes=ends, children=children)])
    own = plates.TAG_BASE + 2
    project = dict(nodes=[dict(tag=i) for i in range(1, 5)],
                   elements=[dict(tag=7, group="SHEAR WALL", nodes=ends), dict(tag=own, group=plates.GROUP, nodes=ends)])
    evidence = dict(element_assignments=[dict(studio_element=tag, source_object="pier") for tag in (7, own)])
    groups.replay_wall_splits(project, evidence, plan)
    assert [(e["tag"], e["nodes"]) for e in project["elements"]] == [*map(tuple, children), (own, children[0][1]), (own + plates.PART, children[1][1])]
    shells = [dict(properties={}), dict(properties={}), dict(properties=dict(steel_plate_m=.025))]
    assert {e["tag"] for e in project["elements"][2:]} == set(plates.elastic_members(shells, {2: [7, 9]}))


def test_mesh_trial_reuses_jamb_nodes_and_detects_detached_header():
    from components.model.r90_wall_mesh import inspect, refine

    nodes = {i + 4 * z: (i, 0, z) for i in range(4) for z in (0, 1)}
    panels = [
        (10 + i, "header" if i == 1 else "pier", (i, i + 1, i + 5, i + 4))
        for i in range(3)
    ]
    coords, trial = refine(nodes, panels, [0.25, 0.5, 0.75])
    assert len(coords) == 20 and len(trial) == 12
    assert (
        inspect(coords, trial, {"header"})[0] == inspect(nodes, panels, {"header"})[0]
    )
    with pytest.raises(ValueError, match="interfaces"):
        inspect(coords, trial[1:], {"header"})


def test_a_plated_wall_shows_the_concrete_beside_the_plate():
    from components.nonlinear_time_history import wall_steel_plates as plates

    def view(concrete, plate):
        rows = [("SHEAR WALL", "shell", 1), ("SHEAR WALL", "shell", 4), ("COUPLING BEAM", "beam", 2), (plates.GROUP, "shell", 3)]
        return (dict(sections=[dict(tag=1, t=concrete), dict(tag=2, name="Coupling beam", b=600, h=1500), dict(tag=3, name="Plate", t=plate), dict(tag=4, t=600.)],
                     elements=[dict(tag=i, group=g, kind=k, sec=s) for i, (g, k, s) in enumerate(rows, 1)]),
                dict(element_assignments=[dict(studio_element=i, source_object=o) for i, o in enumerate("5765", 1)]))

    project, evidence = view(564., 36.)
    groups.assign(project, evidence, {"6"})
    assert project["structure_groups"][groups.SIZED["SHEAR WALL"]] == [1, 2]
    assert project["sections"][0]["name"] == "Shear walls · 600 mm, 564 mm of it concrete" and project["sections"][3]["name"] == "Shear walls · 600 mm"
    for concrete, plate in ((564., 28.), (500., 36.)):
        with pytest.raises(ValueError, match="SHEAR WALL"):
            groups.assign(*view(concrete, plate), {"6"})


def test_the_beam_group_shows_the_size_of_the_model_and_takes_one_size_only():
    def view(*sizes):
        rows = [("BEAM", "beam", i) for i in range(1, len(sizes) + 1)] + [("COUPLING BEAM", "beam", 9)]
        project = dict(sections=[dict(tag=i, name="Beam", b=float(b), h=float(h)) for i, (b, h) in enumerate(sizes, 1)]
                       + [dict(tag=9, name="Coupling beam", b=600, h=1500)],
                       elements=[dict(tag=i, group=g, kind=k, sec=s) for i, (g, k, s) in enumerate(rows, 1)])
        return project, dict(element_assignments=[dict(studio_element=i, source_object=str(s)) for i, (_, _, s) in enumerate(rows, 1)])

    now = tuple(int(v) for v in next(iter(FRAMES["BEAM"])).split()[1].split("*"))
    for size, name in ((now, "01 Beams · {} × {} mm".format(*now)), ((550, 1000), "01 Beams · 550 × 1000 mm"), ((480, 1000), groups.SIZED["BEAM"])):
        project, evidence = view(size)
        groups.assign(project, evidence, {"9"})
        assert project["structure_groups"][name] == [1] and groups.complete(evidence)
        assert groups._groups_for(project["structure_groups"])["BEAM"] == name
    for sizes in (((600, 800),), ((550, 1000), (480, 1000))):
        with pytest.raises(ValueError, match="BEAM"):
            groups.assign(*view(*sizes), {"9"})


def test_the_brace_group_shows_the_section_of_the_model():
    label = groups.brace_group("350*350*16 SHS ribs 84*15")
    assert label == "04 Braces · SHS 350 × 350 × 16 · ribs 84 × 15 mm"
    assert groups.brace_group("457.2*19.05 CHS") == "04 Braces · CHS 457.2 × 19.05 mm"
    assert groups.brace_group("350*350*16 SHS ribs 90*14") == groups.SIZED["BRACE"]
    assert groups.brace_group("unknown") == groups.brace_group(None) == groups.SIZED["BRACE"]
    project = dict(sections=[dict(tag=1, b=350, h=350), dict(tag=2, name="Coupling beam 600 x 1500", b=600, h=1500)],
                   elements=[dict(tag=1, group="BRACE", kind="beam", sec=1), dict(tag=2, group="COUPLING BEAM", kind="beam", sec=2)])
    evidence = dict(element_assignments=[dict(studio_element=1, source_object="7"), dict(studio_element=2, source_object="8")])
    groups.assign(project, evidence, {"8"}, "350*350*16 SHS ribs 84*15")
    assert project["structure_groups"][label] == [1] and groups.SIZED["BRACE"] not in evidence["member_group_counts"]
    assert groups.complete(evidence)
    shown = {**project["structure_groups"], groups.SIZED["BEAM"]: [3]}
    assert groups._groups_for(shown)["BRACE"] == label and groups._groups_for({groups.SIZED["BEAM"]: [3]})["BRACE"] == groups.SIZED["BRACE"]
