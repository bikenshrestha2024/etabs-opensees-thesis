"""Check source-data preservation in the attached Studio display adapter."""

from copy import deepcopy
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from components.ui import opensees_studio_view as viewer


class StudioViewportTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "nodes": {"7": [0, 1, 3], "8": [2, 1, 3], "9": [2, 2, 3], "10": [0, 2, 3]},
            "supports": {"7": [1, 0, 1, 0, 1, 0]},
            "diaphragms": [{"master_tag": "20", "master_xyz": [1, 1.5, 3], "slave_node_tags": ["7", 8, 9, 10]}],
            "frames": [{"object": "Beam-A", "nodes": [7, "8"], "properties": {"section": "B1"}}],
            "shells": [{"object": "Slab-A", "nodes": [7, 8, 9, 10], "properties": {"thickness": 0.2}}],
            "unfactored_patterns": {"Live": {"8": [0, 0, -10, 0, 0, 0]}},
            "gravity": {"Live": {"8": [0, 0, -3, 0, 0, 0]}},
            "nodal_mass": {"8": 0.30581},
        }

    def test_display_geometry_preserves_saved_connectivity_and_source_data(self):
        model = ModuleType("app.model")
        model.Node = lambda tag, *xyz, support: SimpleNamespace(xyz=xyz, support=support)
        model.Element = lambda tag, **fields: SimpleNamespace(tag=tag, **fields)
        model.BoundaryConstraint = lambda tag, kind, **fields: SimpleNamespace(kind=kind, **fields)
        model.Project = lambda: SimpleNamespace(nodes={}, elements={}, constraints={})
        original = deepcopy(self.payload)

        with patch.dict(sys.modules, {"app.model": model}):
            project, records, masters, slave_masters = viewer._viewport_model(self.payload)

        self.assertEqual(project.nodes[7].xyz, (0.0, 1000.0, 3000.0))
        self.assertEqual(project.nodes[7].support, [True, False, True, False, True, False])
        self.assertEqual(project.nodes[20].support, [False, False, True, True, True, False])
        self.assertEqual(project.constraints[1].slaves, [7, 8, 9, 10])
        self.assertEqual(project.elements[100001].nodes, [7, 8])
        self.assertEqual(project.elements[100002].nodes, [7, 8, 9, 10])
        self.assertEqual(records[100002], original["shells"][0])
        self.assertEqual(masters[20], original["diaphragms"][0])
        self.assertEqual(slave_masters[8], [20])
        self.assertEqual(self.payload, original)

    def test_inspector_shows_distinct_unfactored_and_gravity_values(self):
        details = viewer._node_details(self.payload, 8, {}, {8: [20]})
        self.assertEqual(details["Unfactored nodal forces and moments (kN, kN·m)"]["Live"][2], -10)
        self.assertEqual(details["Saved gravity nodal forces and moments (kN, kN·m)"]["Live"][2], -3)
        self.assertEqual(details["Saved nodal mass (kN·s²/m)"], 0.30581)
        self.assertEqual(details["Diaphragm master tags"], [20])

    def test_child_refuses_a_replaced_assembly_before_launching_qt(self):
        with patch.object(viewer, "load_case", return_value=SimpleNamespace(model_sha256="changed")), \
                patch.object(viewer, "_case_window") as build_window:
            self.assertEqual(viewer.main(["--export", "case", "--model-sha256", "selected"]), 1)
        build_window.assert_not_called()
