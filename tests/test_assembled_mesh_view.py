"""Regression tests for the on-demand assembled 3D mesh viewer."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from components.ui.assembled_mesh_view import build_mesh_lines, render


class AssembledMeshViewerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = {"floor_subdivisions": 4}
        self.source = {
            "nodes": {
                "1": [0, 0, 0], "2": [1, 0, 0], "3": [1, 1, 0],
                "4": [0, 1, 0], "5": [2, 0, 0], "6": [2, 1, 0],
            },
            "shells": [
                {"nodes": [1, 2, 3, 4], "category": "FLOOR"},
                {"nodes": [2, 5, 6, 3], "category": "FLOOR"},
            ],
            "frames": [{"nodes": [1, 2]}],
        }
        config_bytes = json.dumps(self.config).encode("utf-8")
        (self.root / "OpenSees_Complete_Model_Config_V118.json").write_bytes(config_bytes)
        self.source["config_sha256"] = hashlib.sha256(config_bytes).hexdigest()
        (self.root / "OpenSees_Complete_Model_Data_V118.json").write_text(
            json.dumps(self.source), encoding="utf-8"
        )

    def test_shared_shell_edge_rendered_once(self):
        lines = build_mesh_lines(self.source)
        self.assertEqual(len(lines["FLOOR"]), 7)
        self.assertEqual(len(lines["FRAME"]), 1)
        self.assertEqual(len(lines["SHEAR WALL"]), 0)

    def test_coordinate_reuse_retains_every_edge_and_category(self):
        from unittest.mock import patch
        from components.ui import assembled_mesh_view as viewer

        payload = self.source
        payload["shells"].extend([
            {"nodes": [4, 3, 2, 1], "category": "SHEAR WALL"},
            {"nodes": [1, 2, 3, 4], "category": "OTHER"},
            {"nodes": [4, 3, 2, 1], "category": "FLOOR"},
        ])
        payload["frames"].append({"nodes": [2, 1]})
        original = viewer._xyz
        with patch.object(viewer, "_xyz", wraps=original) as checked:
            actual = build_mesh_lines(payload)
            self.assertEqual(checked.call_count, 6)
        expected_tags = {
            "FLOOR": [(1, 2), (2, 3), (3, 4), (4, 1),
                      (2, 5), (5, 6), (6, 3)],
            "SHEAR WALL": [(4, 3), (3, 2), (2, 1), (1, 4)],
            "OTHER SHELL": [(1, 2), (2, 3), (3, 4), (4, 1)],
            "FRAME": [(1, 2)],
        }
        expected = {
            category: [(original(payload["nodes"], a),
                        original(payload["nodes"], b)) for a, b in pairs]
            for category, pairs in expected_tags.items()
        }
        self.assertEqual(actual, expected)
        payload["nodes"]["1"] = [0., 0., 3.123456789012345]
        fresh = build_mesh_lines(payload)
        self.assertEqual(fresh["FLOOR"][0][0], (0., 0., 3.123456789012345))
        self.assertEqual(actual["FLOOR"][0][0], (0., 0., 0.))

    def test_coordinate_reuse_preserves_nonfinite_and_unreferenced_behavior(self):
        self.source["nodes"]["unused"] = [float("nan"), 0, 0]
        self.assertEqual(len(build_mesh_lines(self.source)["FLOOR"]), 7)
        self.source["nodes"]["6"] = [float("inf"), 0, 0]
        with self.assertRaisesRegex(ValueError, "Nonfinite assembled node coordinate: 6"):
            build_mesh_lines(self.source)

    def test_view_is_on_demand_and_leaves_sources_unchanged(self):
        before = (self.root / "OpenSees_Complete_Model_Data_V118.json").read_bytes()
        target = render(self.root)
        self.assertTrue(target.is_file())
        self.assertIn("02_MODEL", str(target))
        # Plotly JSON serializes non-ASCII title characters using Unicode
        # escapes; the browser renders the same 4×4 heading.
        self.assertIn(json.dumps("4×4")[1:-1],
                      target.read_text(encoding="utf-8"))
        self.assertTrue((target.parent / "plotly.min.js").is_file())
        self.assertEqual(
            (self.root / "OpenSees_Complete_Model_Data_V118.json").read_bytes(),
            before,
        )

    def test_reject_stale_model_hash(self):
        (self.root / "OpenSees_Complete_Model_Config_V118.json").write_text(
            '{"floor_subdivisions":8}', encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Stale assembled mesh"):
            render(self.root)
        self.assertFalse((self.root / "02_MODEL").exists())

    def test_reject_missing_shell_corner(self):
        self.source["shells"][0]["nodes"][0] = 999
        with self.assertRaisesRegex(ValueError, "Missing assembled node"):
            build_mesh_lines(self.source)


if __name__ == "__main__":
    unittest.main()
