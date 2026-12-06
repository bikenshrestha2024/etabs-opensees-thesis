"""Check support identity before six-component reaction recovery.

[REF docs/source/components/shared/response_recorders.py.md]
Mocked recorder command contract, not native ETABS/OpenSees equivalence.
"""
import unittest
from unittest.mock import Mock

from components.shared.response_recorders import REACTION_COMPONENTS, support_resultants


class SupportReactionIdentityTests(unittest.TestCase):
    def test_duplicate_supports_are_rejected_before_solver_queries(self):
        for vectorized in (False, True):
            for tags in ([101, 101], [101, '101'], [102, 101, 102]):
                with self.subTest(vectorized=vectorized, tags=tags):
                    ops = Mock()
                    ops.nodeReaction.side_effect = lambda node, dof=None: (1., 2., 3., 4., 5., 6.) if dof is None else float(dof)
                    with self.assertRaisesRegex(ValueError, 'Duplicate support'):
                        support_resultants(ops, iter(tags), vectorized=vectorized)
                    self.assertEqual(ops.mock_calls, [])

    def test_unique_support_order_and_six_components_remain_unchanged(self):
        values = {101: (10., -8., 13., 1.2, -2.2, 4.5),
                  102: (-3., 2., 8., 3.3, -5.1, 6.7)}
        expected = dict(zip(REACTION_COMPONENTS, (7., -6., 21., 4.5, -7.3, 11.2)))
        for vectorized in (False, True):
            with self.subTest(vectorized=vectorized):
                ops = Mock()
                ops.nodeReaction.side_effect = lambda node, dof=None: values[node] if dof is None else values[node][dof - 1]
                result = support_resultants(ops, iter([102, '101']), vectorized=vectorized)
                self.assertEqual(list(result), list(expected))
                for key, value in expected.items():
                    self.assertAlmostEqual(result[key], value)
                ops.reactions.assert_called_once_with()
                self.assertEqual(ops.nodeReaction.call_count, 2 if vectorized else 12)
                self.assertEqual(ops.nodeReaction.call_args_list[0].args[0], 102)
