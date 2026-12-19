"""Independent checks of the fixed-instant six-channel acceleration diagnostic."""

import unittest

from tools.kobe_recovery.m6_jump_trial import channels, compare_rows, newmark


class JumpTests(unittest.TestCase):
    def test_only_six_free_massive_channels_and_correct_sign(self):
        predicted = [[-90, -80], [-4, -3], [81, 78], [13, 5]]
        tags = [4074, 2434, 4080, 4075]
        free = {(n, j) for n in tags for j in (2, 3) if j == 3 or n in tags[2:]}
        rows = channels(tags, predicted, free, lambda n, j: 2.0)
        self.assertEqual(set(rows), free)
        self.assertEqual(rows[4080, 2], -40.5)
        self.assertEqual(rows[4074, 3], 40.0)
        with self.assertRaises(ValueError):
            channels(tags, predicted, free, lambda n, j: 0.0)
        with self.assertRaises(ValueError):
            channels(tags, predicted, free | {(4074, 2)}, lambda n, j: 2.0)

    def test_newmark_restart_uses_right_limit_acceleration(self):
        self.assertLess(max(newmark((0, 1, 2), (0.11, 1.2, 2), 0.1)), 1e-12)
        self.assertGreater(max(newmark((0, 1, 0), (0.11, 1.2, 2), 0.1)), 0.09)

    def test_compare_checks_common_prefix_and_excludes_event(self):
        before = {"time_s": 2.59, "max_free_kN": 100, "a4080_y_m_s2": 5}
        after = {"time_s": 2.65, "max_free_kN": 8, "a4080_y_m_s2": -2}
        jump = [before, after]
        noop = [before, dict(after, a4080_y_m_s2=0)]
        result = compare_rows(jump, noop)
        self.assertEqual(result["matching_prefix_steps"], 1)
        self.assertEqual(result["jump"]["max_abs_a4080_y_m_s2"], 2)
        self.assertEqual(result["noop"]["max_free_kN"], 8)
        with self.assertRaisesRegex(ValueError, "history"):
            compare_rows(jump, [dict(before, max_free_kN=101), after])
        with self.assertRaisesRegex(ValueError, "clock"):
            compare_rows(jump, [before])
