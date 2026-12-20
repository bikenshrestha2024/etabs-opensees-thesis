"""Tests independent of the private solver and motion files."""

import unittest

from tools.kobe_recovery.m6_shared_sizing import check_headers, verify_pair


class SharedSizing(unittest.TestCase):
    def test_headers_must_match_shared_inventory(self):
        counts = {"ElasticTimoshenkoBeam3d": 200, "ZeroLength": 100}
        check_headers(100, 0, counts, True)
        for case in [
            (100, 400, counts, True),
            (100, 0, {**counts, "ASDEmbeddedNodeElement": 1}, True),
            (100, 0, counts, False),
            (100, 0, {**counts, "ElasticTimoshenkoBeam3d": 600}, True),
        ]:
            with self.assertRaises(ValueError):
                check_headers(*case)

    def test_step_comparison_and_coefficient(self):
        row = {"Cd": 5471, "force_kN": 2000.0, "dt_s": 0.00125}
        self.assertAlmostEqual(verify_pair(row, 5471, 2001.0), 0.0005)
        for cd, coarse in [(6283, 2000.0), (5471, 2011.0), (5471, float("nan"))]:
            with self.assertRaises(ValueError):
                verify_pair(row, cd, coarse)
