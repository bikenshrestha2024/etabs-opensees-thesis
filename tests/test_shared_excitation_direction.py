"""Regression tests for exact translational DOF validation before solver mutation.

[REF docs/source/components/shared/runtime_utilities.py.md]
Mocked command contract only; no native structural analysis is performed.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from components.shared.runtime_utilities import add_path_excitation


class ExcitationDirectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.record = Path(self.tmp.name) / 'motion.dat'
        self.record.write_text('0\n0.1\n0\n', encoding='ascii')

    def excitation(self, ops, direction):
        return add_path_excitation(
            ops, direction=direction, dt=0.01,
            file_path=self.record, factor=9.81,
        )

    def test_invalid_directions_rejected_without_solver_calls(self):
        for direction in (1.5, 2.9, 3.1, True, False, 0, 4, None,
                          float('nan'), float('inf'), '1.5'):
            with self.subTest(direction=direction):
                ops = Mock()
                ops.getLoadPatternTags.return_value = []
                ops.getTimeSeriesTags.return_value = []
                with self.assertRaises(ValueError):
                    self.excitation(ops, direction)
                self.assertEqual(ops.mock_calls, [])

    def test_valid_directions_keep_command_and_tag_contract(self):
        for direction, expected in ((1, 1), (2, 2), (3, 3), (2.0, 2), ('3', 3)):
            with self.subTest(direction=direction):
                ops = Mock()
                ops.getLoadPatternTags.return_value = [910000]
                ops.getTimeSeriesTags.return_value = [910001]
                self.assertEqual(self.excitation(ops, direction), (910002, 910002))
                ops.timeSeries.assert_called_once_with(
                    'Path', 910002, '-dt', 0.01, '-filePath', str(self.record), '-factor', 9.81,
                )
                ops.pattern.assert_called_once_with('UniformExcitation', 910002, expected, '-accel', 910002)


if __name__ == '__main__':
    unittest.main()
