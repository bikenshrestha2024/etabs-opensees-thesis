import pytest

from components.model.elastic_wall_edges import apply_elastic_wall_edges
from components.model.input_identity import geometry_sha256
from components.linear_time_history.runner_and_gui import _linear_orientations
from components.shared.transient_runtime import workload


class Domain:
    def __init__(self):
        self.nodes = {1, 2, 3, 4, 5}
        self.elements = {10: [1, 2, 3, 4]}
        self.commands = []

    def getNodeTags(self):
        return list(self.nodes)

    def getEleTags(self):
        return list(self.elements)

    def eleNodes(self, tag):
        return self.elements[tag]

    def node(self, tag, *point):
        self.nodes.add(tag)

    def remove(self, kind, tag):
        del self.elements[tag]

    def element(self, kind, tag, *args):
        self.commands.append((kind, tag, args))
        self.elements[tag] = list(args[:4])


def test_repair_reuses_parent_section_and_refuses_a_different_mesh():
    model = {"nodes": {"1": [0., 0., 0.]}, "shells": [], "frames": []}
    plan = {"geometry_sha256": geometry_sha256(model), "new_nodes": {"6": [1., 0., 0.5]},
            "splits": [{"parent": 10, "parent_nodes": [1, 2, 3, 4],
                        "children": [[10, [1, 2, 6, 5]], [11, [5, 6, 3, 4]]]}],
            "connectors": [{"tag": 12, "nodes": [6, 1, 2, 3], "penalty_kPa": 30_000., "kind": "wall-slab"}]}
    domain = Domain()
    mapping = {"AREA:1": [10]}
    apply_elastic_wall_edges(domain, model, plan, {10: 99}, mapping)
    assert mapping == {"AREA:1": [10, 11]}
    assert domain.commands[:2] == [
        ("ShellMITC4", 10, (1, 2, 6, 5, 99)), ("ShellMITC4", 11, (5, 6, 3, 4, 99)),
    ]
    domain = Domain()
    with pytest.raises(ValueError, match="geometry"):
        apply_elastic_wall_edges(domain, {**model, "nodes": {"1": [2., 0., 0.]}}, plan, {10: 99}, mapping)
    assert domain.commands == []


def test_single_orientation_is_limited_to_preliminary_3d_worker():
    assert _linear_orientations({}) == ("XY", "YX")
    assert _linear_orientations({"motion_mode": "X_ONLY_SCREENING"}) == ("X_ONLY",)
    assert _linear_orientations({"preliminary_selection": True, "preliminary_orientation": "YX"}) == ("YX",)
    with pytest.raises(ValueError, match="preliminary"):
        _linear_orientations({"preliminary_orientation": "YX"})


def test_worker_workload_uses_its_actual_orientation():
    config = {"T1_x_s": 2.0, "T1_y_s": 2.0, "Tn_x_s": 0.2, "Tn_y_s": 0.2}
    motion = {"pair_id": "pair", "dt_x": 0.01, "dt_y": 0.01, "x": [0, 1, 0], "y": [0, -1, 0]}
    report = workload([motion], config, orientations=("YX",))
    assert report["total_cases"] == 1
    assert report["total_requested_steps"] == 2
    assert report["cases"][0]["case"] == "pair_YX"
