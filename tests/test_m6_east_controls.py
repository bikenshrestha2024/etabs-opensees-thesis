"""Tests for the east YX action comparison and confined-core interception."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from tools.kobe_recovery.m6_east_controls import common, metrics, replacement


class EastControlsTests(unittest.TestCase):
    def test_common_clock_removes_extra_commits_and_rejects_missing_knot(self):
        rows = [{"t_s": t} for t in (0.005, 0.01, 0.0125, 0.015, 0.02, 0.03)]
        self.assertEqual(common(rows, 0.02), [rows[1], rows[4]])
        for invalid in ([rows[1], rows[1], rows[4]], rows[2:]):
            with self.assertRaises(ValueError):
                common(invalid, 0.02)

    def test_chord_cancels_constant_shear_and_range_cancels_offset(self):
        u = ([-1.0, 0.3, 1.0], [1.0, 2.0, 0.5])
        rows = [
            {"base_X_kN": 100 - 5 * x, "base_Y_kN": 20 - 7 * y, "base_Z_kN": 3, "corner_UY_m": 4 + y}
            for x, y in zip(*u, strict=True)
        ]
        result = metrics(rows, u, 3.0)
        self.assertAlmostEqual(result["chord_X_kN_m"], 5.0)
        self.assertAlmostEqual(result["chord_Y_kN_m"], 7.0)
        self.assertAlmostEqual(result["corner_Y_range_ratio"], 0.5)
        self.assertEqual(result["peak_X_kN"], 105.0)

    def test_core_only_no_added_steel(self):
        api = Mock()

        def section(proxy, tag, *_):
            proxy.nDMaterial("FSAM", tag, 0.0, 101, 101, tag, 0.0, 0.0, 0.3, 1.0)
            proxy.nDMaterial("PlateFromPlaneStress", tag + 1, tag, 12.0)
            proxy.section("LayeredShell", tag, 7)

        h = SimpleNamespace(confined=SimpleNamespace(section=section))
        changed = {}
        substitute = replacement(h, changed)
        substitute.confined.section(
            api,
            40,
            {"E": 30000.0, "nu": 0.2},
            {"confined_fcc_mpa": -55.0},
            None,
            {"wall_concrete": {"ft": -3.0}},
        )
        self.assertEqual(changed, {40: [30000.0, 0.2, 3000.0, 55000.0]})
        api.nDMaterial.assert_any_call("PlasticDamageConcretePlaneStress", 40, 30000.0, 0.2, 3000.0, 55000.0)
        api.nDMaterial.assert_any_call("PlateFromPlaneStress", 41, 40, 12.0)
        api.section.assert_called_once_with("LayeredShell", 40, 7)
        self.assertIs(h.confined.section, section)
