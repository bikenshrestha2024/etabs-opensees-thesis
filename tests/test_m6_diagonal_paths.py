"""Local fixtures for the solver-free M6 diagonal audit."""

import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.kobe_recovery.m6_diagonal_paths import (
    blocks,
    floor_map,
    in_plane,
    maxwell_error,
    retries,
    vertical_paths,
)


class DiagonalChecks(unittest.TestCase):
    def test_vertical_paths_exclude_sideways_edges_and_unrestrained_feet(self):
        nodes = {1: (2, 0, 0), 2: (2, 0, 3), 3: (2, 0, 6), 4: (3, 0, 3)}
        edges = [[2, 1], [2, 3], [4, 2]]
        self.assertEqual(vertical_paths(nodes, edges, {1}, {3}), {3: [3, 2, 1]})
        for joints in [{4}, {3, 4}]:
            with self.assertRaisesRegex(ValueError, "vertical"):
                vertical_paths(nodes, edges, {1}, joints)
        with self.assertRaisesRegex(ValueError, "vertical"):
            vertical_paths(nodes, edges[1:], {1}, {3})

    def test_duplicate_floor_and_out_of_plane_joint(self):
        group = {"storey_number": 1, "master_tag": 11, "master_xyz": [0, 0, 3], "slave_node_tags": [1]}
        self.assertEqual(floor_map({1: [0, 1, 3]}, [group]), {1: 1})
        with self.assertRaises(ValueError):
            floor_map({1: [0, 1, 4]}, [group])
        with self.assertRaises(ValueError):
            floor_map({1: [0, 1, 3]}, [group, dict(group, master_tag=12)])

    def test_clock_duplicate_and_missing_force(self):
        rows = [(0.0, {"tag": str(n)}) for n in (1, 2)]
        self.assertEqual(len(list(blocks(rows, "tag", {1, 2}))), 1)
        for bad in [rows[:1], rows + rows[:1], rows + [(0.3, {"tag": "2"})]]:
            with self.assertRaises(ValueError):
                list(blocks(bad, "tag", {1, 2}))

    def test_rotating_diaphragms_with_nonzero_master_origins(self):
        # ux = UX - theta * y, uy = UY + theta * x.
        p = [4.0, 8.0, 3.0]
        self.assertAlmostEqual(in_plane(p, (1.0, 6.0, 0.1, -0.2, 0.02), (1, 0, 0)), 0.06)
        self.assertAlmostEqual(in_plane(p, (1.0, 6.0, 0.1, -0.2, 0.02), (0, 1, 0)), -0.14)

    def test_signed_force_comparison_includes_spring(self):
        # Average piston speed of 0.25 m/s and growing spring extension.
        self.assertAlmostEqual(maxwell_error(0.1, 0.03, 2.0, 3.0, 200.0, 10.0, 1.0), 0.0)
        self.assertAlmostEqual(maxwell_error(0.1, 0.03, -2.0, -3.0, 200.0, 10.0, 1.0), 0.06)
        self.assertAlmostEqual(maxwell_error(0.1, -0.03, -2.0, -3.0, 200.0, 10.0, 1.0), 0.0)

    def test_retry_only_accepts_rollback_signature_at_previous_commit(self):
        log = (
            "failure_index,attempt,committed_s,dt_s,algorithm,active_links,flagged_links,node_dofs\n"
            "1,1,0,0.01,Newton,1,1,[]\n"
        )
        scan = {
            "algorithm": "Newton",
            "analysis_time_s": 0.0,
            "attempt_dt_s": 0.01,
            "scan_scope": "FULL_DOMAIN",
            "return_code": -3,
            "query_errors": [],
            "last_iterate_correction": {"status": "RETAINED_SOLVER_CORRECTION", "nonfinite_equations": 0},
            "nonfinite_nodes": [],
            "nonfinite_element_response_count": 1,
            "nonfinite_elements": [{"tag": 100, "response": "globalForce", "values": ["nan"]}],
        }
        events = [(0.005, {"failed_attempts": "1", "rollback_recoveries": "1"})]

        def check(**changes):
            data = json.dumps({"attempt": 1, "scan": {**scan, **changes}})
            with (
                patch.object(Path, "open", return_value=io.StringIO(log)),
                patch("gzip.open", return_value=io.StringIO(data)),
            ):
                return retries(Path("."), events, {100: None}, {2, 3})

        self.assertEqual(check()["recovered_intervals"], 1)
        for changes in [
            {"analysis_time_s": 0.001},
            {"nonfinite_nodes": [2]},
            {"nonfinite_elements": [{"tag": 2, "response": "globalForce", "values": ["nan"]}]},
        ]:
            with self.assertRaisesRegex(ValueError, "Unclassified"):
                check(**changes)
