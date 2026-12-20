"""Small Direct joint audit cases, with no archive, solver or external data."""

import unittest
from unittest.mock import patch

from tools.kobe_recovery import m6_joint_audit as audit


class TestDirectJoints(unittest.TestCase):
    def test_nearby_tags_crossing_cell_boundary_need_an_explanation(self):
        xyz = {1: (0.999e-7, 0, 1), 2: (1.001e-7, 0, 1), 3: (1, 0, 0), 4: (1, 0, 0)}
        headers = [{"i": 3, "j": 4}]
        close, masters = audit.check_pairs(xyz, {1}, {2: 1}, headers)
        self.assertEqual(masters, {1: 2})
        self.assertEqual(close, {1: 2, 2: 1, 3: 4, 4: 3})
        with self.assertRaisesRegex(ValueError, "Unexplained"):
            audit.check_pairs(xyz, {1}, {2: 9}, headers)
        with self.assertRaisesRegex(ValueError, "Missing split"):
            audit.check_pairs({**xyz, 4: (2, 0, 0)}, {1}, {2: 1}, headers)

    def test_hinge_requires_uz_and_five_stiff_materials(self):
        cmd = audit.HeaderCommands()
        cmd.uniaxialMaterial("Elastic", 1, audit.hinge.HINGE_RIGID_STIFFNESS)
        cmd.uniaxialMaterial("Hysteretic", 2)
        args = ("-mat", 2, 1, 1, 1, 1, 1, "-dir")
        cmd.element("zeroLength", 8, 20, 21, *args, 3, 1, 2, 4, 5, 6)
        self.assertEqual(cmd.check_hinge(8), (20, 21))
        cmd.element("zeroLength", 9, 20, 21, *args, 2, 1, 3, 4, 5, 6)
        with self.assertRaisesRegex(ValueError, "restraint"):
            cmd.check_hinge(9)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cmd.element("zeroLength", 9, 20, 21)
        cmd.materials[1] = ("Elastic", (0,))
        with self.assertRaisesRegex(ValueError, "restraint"):
            cmd.check_hinge(8)

    def test_colocation_is_not_connectivity(self):
        graph = {11: {12}, 12: {11}, 13: {14}, 14: {13}}
        self.assertEqual(audit.reach(graph, 11), {11, 12})
        graph[12].add(13)
        self.assertEqual(audit.reach(graph, 11), set(graph))

    def test_crossing_and_vertical_path_are_checked_independently(self):
        members = [
            {
                "story": 13,
                "bay": "A",
                "role": "CO",
                "kind": "FVD",
                "node_i": 1,
                "node_j": 2,
                "core_end": "i",
                "xyz_i": (0, 0, 0),
                "xyz_j": (2, 0, 2),
            },
            {
                "story": 13,
                "bay": "A",
                "role": "CO",
                "kind": "FVD",
                "node_i": 3,
                "node_j": 4,
                "core_end": "j",
                "xyz_i": (2, 0, 0),
                "xyz_j": (0, 0, 2),
            },
        ]
        inc = {
            n: {"FLOOR": [], "BEAM": [], ("PIER" if n in (1, 4) else "COLUMN"): []}
            for n in range(1, 5)
        }
        paths = {n: [n, 100 + n] for n in inc}
        fixed = {101, 102, 103, 104}
        levels = audit.critical(members, paths, inc, fixed, inc)
        self.assertEqual(levels["13"]["independent_crossings"], 1)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            audit.critical(members, paths, inc, fixed - {104}, inc)
        members[0]["xyz_j"] = (3, 0, 2)
        with self.assertRaisesRegex(ValueError, "crossing"):
            audit.critical(members, paths, inc, fixed, inc)

    def test_different_companion_archive_is_rejected_before_geometry(self):
        checked = {"files": {"map": "A"}}
        with (
            patch.object(audit.m6_connectivity, "audit", return_value=checked),
            patch.object(audit, "digest", return_value="B"),
            self.assertRaisesRegex(ValueError, "Different archive input map"),
        ):
            audit.pair(audit.Path("dummy"))
