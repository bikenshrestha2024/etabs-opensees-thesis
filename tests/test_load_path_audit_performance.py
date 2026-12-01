"""Verify unchanged load-path results and bounded-memory source hashing.

[REF docs/source/components/model/load_and_diaphragm_audit.py.md]
Synthetic regression evidence, not native structural acceptance.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from components.model.load_and_diaphragm_audit import audit, implementation_digest


class LoadPathAuditPerformance(unittest.TestCase):
    def test_digest_preserves_legacy_bytes_without_whole_file_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            components = root / "components"
            model = components / "model"
            model.mkdir(parents=True)
            (model / "assembly.py").write_bytes(b"")
            (model / "a.py").write_bytes(b"x" * (1024 * 1024 + 3) + b"\r\n\x00")
            (components / "z.py").write_bytes(b"last\xff")
            (components / "ignored.txt").write_bytes(b"not Python")
            expected = hashlib.sha256(b"".join(
                str(path.relative_to(root)).encode() + path.read_bytes()
                for path in sorted(components.rglob("*.py"))
            )).hexdigest()
            with patch.object(Path, "read_bytes", side_effect=AssertionError("whole-file allocation")):
                self.assertEqual(implementation_digest(root), expected)
                self.assertEqual(implementation_digest(components), expected)
            (model / "a.py").write_bytes(b"changed")
            self.assertNotEqual(implementation_digest(root), expected)

    def test_repeated_area_loads_preserve_connection_counts_and_forces(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "OpenSees_Complete_Model_Config_V118.json").write_text(
                json.dumps({"gravity_factors": {"Dead": 1.0, "Live": 1.0},
                            "mass_factors": {"Dead": 1.0, "Live": 0.3}}),
                encoding="utf-8")
            data = {
                "nodes": {"1": [0, 0, 3], "2": [2, 0, 3], "3": [2, 2, 3], "4": [0, 2, 3],
                          "5": [2, 0, 0], "6": [2, 2, 0]},
                "frames": [{"nodes": [1, 2]}],
                "shells": [{"object": "F", "category": "FLOOR", "nodes": [1, 2, 3, 4], "area": 4.0},
                           {"object": "W", "category": "SHEAR WALL", "nodes": [2, 3, 6, 5], "area": 6.0}],
                "diaphragms": [],
            }
            loads = {"applied_area_loads": [
                {"object": "F", "pattern": "Dead", "value": 2.0, "direction_code": 6},
                {"object": "F", "pattern": "Live", "value": 1.5, "direction_code": 6},
            ]}
            result = audit(folder, data, {}, loads)
            rows = result["area_load_records"]
            self.assertEqual([r["beam_wall_connection_nodes"] for r in rows], [3, 3])
            self.assertEqual([r["unfactored_vertical_force_kN"] for r in rows], [8.0, 6.0])
            self.assertEqual([r["resultant_and_moment_error"] for r in rows], [0.0, 0.0])
            self.assertEqual([r["gravity_factor"] for r in rows], [1.0, 1.0])
            self.assertEqual([r["seismic_mass_weight_factor"] for r in rows], [1.0, 0.3])
            self.assertEqual(result["area_unfactored_global_z_kN_by_pattern"], {"Dead": 8.0, "Live": 6.0})

    def test_geometry_reuse_keeps_signed_loads_and_does_not_cross_audits(self):
        class CountedArea(float):
            conversions = 0

            def __float__(self):
                type(self).conversions += 1
                return super().__float__()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "OpenSees_Complete_Model_Config_V118.json").write_text(
                json.dumps({"gravity_factors": {"Dead": 1.0, "Live": 1.0},
                            "mass_factors": {"Dead": 1.0, "Live": 0.3}}),
                encoding="utf-8")
            data = {
                "nodes": {"1": [0, 0, 3], "2": [2, 0, 3], "3": [2, 2, 3], "4": [0, 2, 3]},
                "frames": [{"nodes": [1, 2]}],
                "shells": [{"object": "F", "category": "FLOOR", "nodes": [1, 2, 3, 4],
                            "area": CountedArea(4.0)}],
                "diaphragms": [],
            }
            loads = {"applied_area_loads": [
                {"object": "F", "pattern": "Dead", "value": 2.0, "direction_code": 6},
                {"object": "F", "pattern": "Live", "value": 1.5, "direction_code": 1},
                {"object": "F", "pattern": "Live", "value": 0.0, "direction_code": 6},
            ]}
            result = audit(folder, data, {}, loads)
            self.assertEqual(CountedArea.conversions, 1)
            self.assertEqual([r["unfactored_vertical_force_kN"] for r in result["area_load_records"]],
                             [8.0, -6.0, 0.0])
            self.assertEqual([r["resultant_and_moment_error"] for r in result["area_load_records"]],
                             [0.0, 0.0, 0.0])
            data["shells"][0]["area"] = CountedArea(8.0)
            result = audit(folder, data, {}, loads)
            self.assertEqual(CountedArea.conversions, 2)
            self.assertEqual([r["unfactored_vertical_force_kN"] for r in result["area_load_records"]],
                             [16.0, -12.0, 0.0])
