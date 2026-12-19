"""Deterministic cut equilibrium and source-load checks without OpenSees."""

import unittest

from tools.kobe_recovery.m6_offset_trial import equilibrium, member_loads


class TestM6Offsets(unittest.TestCase):
    def test_consistent_moments_and_single_weight(self):
        segment = {"object": "776", "nodes": [1, 2], "length": 2, "basis": [[1, 0, 0]]}
        rows = [
            {"source": "FRAME:776", "node": n, "downward_kN": w, "pattern": p}
            for n in (1, 2)
            for p, w in (("Self Weight", 4), ("Wall", 2))
        ]
        loads, _ = member_loads([segment], rows)
        self.assertEqual(loads[1], [0, 0, -6, 0, 2, 0])
        self.assertEqual(loads[2], [0, 0, -6, 0, -2, 0])
        with self.assertRaises(ValueError):
            member_loads([segment], rows[:-1])

    def test_balance_includes_joint_couple_and_lever_arm(self):
        xyz = {1: [0, 0, 0], 2: [2, 3, 0]}
        loads = {2: [0, 0, -2, 0, 1, 0]}
        reactions = {1: [0, 0, 2, 6, -5, 0]}
        self.assertEqual(equilibrium(xyz, loads, reactions), [0] * 6)
        reactions[1][4] = -4
        with self.assertRaises(ValueError):
            equilibrium(xyz, loads, reactions)
