"""Solver-free tests for ordered measured-response comparisons."""
import math
import unittest

from components.validation.visual_workbench import reference_metrics


class ReferenceMetricsTests(unittest.TestCase):
    def test_empty_histories_have_actionable_error(self):
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            reference_metrics([], [])

    def test_duplicate_or_reversed_steps_are_rejected(self):
        for steps in ((0, 0), (1, 0)):
            with self.subTest(steps=steps):
                rows = [dict(step=s, x=0., y=0.) for s in steps]
                with self.assertRaisesRegex(ValueError, 'strictly increasing'):
                    reference_metrics(rows, rows)

    def test_finite_large_residuals_have_finite_rms(self):
        sim = [dict(step=0, x=0., y=1e200), dict(step=1, x=1., y=0.)]
        ref = [dict(row, y=0.) for row in sim]
        result = reference_metrics(sim, ref)
        self.assertTrue(math.isfinite(result['y_RMSE']))
        self.assertTrue(math.isclose(result['y_RMSE'], 1e200 / math.sqrt(2)))

    def test_small_residuals_do_not_underflow(self):
        sim = [dict(step=0, x=0., y=1e-200)]
        ref = [dict(step=0, x=0., y=0.)]
        self.assertEqual(reference_metrics(sim, ref)['y_RMSE'], 1e-200)

    def test_unrepresentable_difference_is_rejected(self):
        sim = [dict(step=0, x=1e308, y=0.)]
        ref = [dict(step=0, x=-1e308, y=0.)]
        with self.assertRaisesRegex(ValueError, 'nonfinite residual'):
            reference_metrics(sim, ref)

    def test_cyclic_order_and_metrics_only_status(self):
        sim = [dict(step=i, x=x, y=y) for i, (x, y) in
               enumerate(((0., 0.), (1., 4.), (-1., -4.), (0., 0.)))]
        ref = [dict(row, y=row['y'] - 2.) for row in sim]
        result = reference_metrics(sim, ref)
        self.assertEqual(result['y_RMSE'], 2.)
        self.assertEqual(result['x_max_absolute_difference'], 0.)
        self.assertEqual(result['status'], 'METRICS_ONLY_NOT_VALIDATED')

    def test_mismatched_and_nonfinite_inputs_rejected(self):
        rows = [dict(step=0, x=0., y=0.)]
        for ref in ([], [dict(step=1, x=0., y=0.)],
                    [dict(step=0, x=0., y=math.nan)]):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                reference_metrics(rows, ref)
