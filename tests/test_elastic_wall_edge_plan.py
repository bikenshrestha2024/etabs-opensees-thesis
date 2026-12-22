import pytest
import json
from hashlib import sha256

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


def test_layout_remaps_only_verified_brace_changes(tmp_path):
    from components.model.elastic_wall_edges import layout_edge_plan

    shell = dict(category="SHEAR WALL", nodes=[1,2,3,4])
    frame = dict(category="BEAM", nodes=[1,2])
    base = dict(nodes={"1":[0,0,0]}, shells=[shell], frames=[frame,dict(frame, category="BRACE")],
                supports={}, diaphragms=[])
    plan = dict(geometry_sha256=geometry_sha256(base), new_nodes={},
                splits=[dict(parent=100003, parent_nodes=shell["nodes"],
                             children=[[100003,[1,2,5,6]], [100004,[6,5,3,4]]])],
                connectors=[dict(tag=100005)])
    hashes = {}
    for label, payload in (("Config", dict(elastic_wall_edge_plan=plan)), ("Data", base)):
        path = tmp_path / f"OpenSees_Complete_Model_{label}_V118.json"
        path.write_text(json.dumps(payload))
        hashes[path.name] = sha256(path.read_bytes()).hexdigest()
    cfg = dict(elastic_wall_edge_plan=plan, outrigger_layout=dict(source_export=str(tmp_path), source_sha256=hashes))
    variant = dict(base,frames=[frame])
    rebound = layout_edge_plan(variant,cfg)
    assert rebound["geometry_sha256"] == geometry_sha256(variant)
    assert rebound["splits"][0]["parent"] == 100002
    assert [v[0] for v in rebound["splits"][0]["children"]] == [100002,100003]
    assert rebound["connectors"][0]["tag"] == 100004
    assert plan["splits"][0]["parent"] == 100003
    for bad in (dict(variant,frames=[]), dict(variant,nodes={}),dict(variant,shells=[])):
        with pytest.raises(ValueError):
            layout_edge_plan(bad,cfg)
    with pytest.raises(ValueError):
        layout_edge_plan(variant,dict(cfg,elastic_wall_edge_plan=dict(plan,connectors=[])))
    path.write_bytes(b"{}")
    with pytest.raises(ValueError):
        layout_edge_plan(variant,cfg)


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


def test_elastic_coverage_rejects_unlinked_station_and_brace_only_node(monkeypatch):
    from tools.kobe_recovery import layout_preload as check
    monkeypatch.setattr(check, "PROJECT_PRIMARY_32", (1,))
    monkeypatch.setattr(check, "wall_sets", lambda _: {"S1":dict(objects=["o"], kind="SPANDREL")})
    model = dict(nodes={"1":[0,0,0], "2":[2,0,0], "3":[2,1,0], "4":[0,1,0],
                        "5":[1,0,0], "6":[1,-1,0], "7":[2,-1,0]},
                 shells=[dict(nodes=[1,2,3,4], category="SHEAR WALL", object="o"),
                         dict(nodes=[6,7,2,5], category="FLOOR")], frames=[])
    plan = dict(new_nodes={}, splits=[], connectors=[])
    with pytest.raises(ValueError, match="coverage"):
        check.coverage(model, plan)
    plan["connectors"].append(dict(nodes=[5,1,2,4]))
    assert check.coverage(model, plan)["structural_nodes"] == 7
    model["nodes"]["8"]=[10,0,0]
    model["frames"].append(dict(nodes=[1,8], category="BRACE"))
    with pytest.raises(ValueError, match="building connectivity"):
        check.coverage(model, plan)
