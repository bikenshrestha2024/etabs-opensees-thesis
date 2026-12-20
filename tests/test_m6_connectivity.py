"""Small, solver-free regression cases for the M6 connection audit."""

import unittest

from tools.kobe_recovery.m6_connectivity import (
    check_edges,
    check_floors,
    check_release,
    check_transfer,
)


class TestConnections(unittest.TestCase):
    def test_station_checks_all_six_resultants(self):
        xyz = {1: (0, 0, 0), 2: (2, 0, 0), 3: (1, 0, 0)}
        station = {
            "xyz": xyz[3],
            "supports": [1, 2],
            "support_coordinates_m": [xyz[1], xyz[2]],
            "operators": [[[0.5 * (i == j) for j in range(6)] for i in range(6)] for _ in range(2)],
        }
        self.assertEqual(check_transfer(3, station, xyz, {1, 2}), 0)
        station["operators"][1][5][5] = -0.5
        with self.assertRaisesRegex(ValueError, "station 3"):
            check_transfer(3, station, xyz, {1, 2})

    def test_floor_requires_a_unique_master_and_unique_slave(self):
        xyz = {1: (0, 0, 3), 2: (2, 0, 3)}
        row = {
            "master_tag": 10,
            "master_xyz": [1, 0, 3],
            "slave_node_tags": [1, 2],
            "storey_number": 1,
            "diaphragm_name": "D1",
        }
        source = [dict(row)]
        check_floors([row], source, xyz, {1, 2})
        for change in ({"slave_node_tags": [1, 2, 1]}, {"master_tag": 2}, {"master_xyz": [1, 0, 4]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_floors([{**row, **change}], source, xyz, {1, 2})

    def test_unjoined_interior_node_is_reported_on_skew_edge(self):
        xyz = {1: (0, 0, 3), 2: (1, 1, 3), 3: (0.5, 0.5, 3)}
        check_edges(xyz, {(1, 3), (2, 3)})
        with self.assertRaisesRegex(ValueError, "node 3"):
            check_edges(xyz, {(1, 2)})

    def test_brace_releases_do_not_apply_to_rc(self):
        raw = [[False] * 3 + [True] * 3, [False] * 4 + [True] * 2, [0] * 6, [0] * 6, 0]
        row = {
            "object": "42",
            "category": "BRACE",
            "hinged_brace": True,
            "release_i": True,
            "release_j": True,
        }
        check_release(row, raw)
        with self.assertRaisesRegex(ValueError, "42"):
            check_release({**row, "category": "BEAM"}, raw)
        raw[2][4] = 10
        with self.assertRaisesRegex(ValueError, "42"):
            check_release(row, raw)
