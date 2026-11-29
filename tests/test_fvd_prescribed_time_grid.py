"""FVD time-grid boundary tests, not native structural-response verification."""
import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

from components.validation import parameter_studies as study
from components.validation import visual_materials as visual


class PrescribedFVDTimeGridTests(unittest.TestCase):
    invalid = (float("inf"), float("nan"), 20., .007, 0., -1., True, 5e-324)

    def test_invalid_intervals_rejected_by_card_validation(self):
        for dt in self.invalid:
            with self.subTest(dt=dt), self.assertRaises(ValueError):
                study.check(dict(study.card("FVD"), dt_s=dt))

    def test_invalid_intervals_rejected_before_native_setup(self):
        package = ModuleType("openseespy")
        package.opensees = ModuleType("openseespy.opensees")
        package.opensees.wipe = Mock(side_effect=AssertionError("Native setup reached"))
        with patch.dict(sys.modules, {"openseespy": package,
                                      "openseespy.opensees": package.opensees}):
            for dt in self.invalid:
                with self.subTest(dt=dt), self.assertRaises(ValueError):
                    visual.damper_history(300000., 280.3, .3, dt=dt)
        package.opensees.wipe.assert_not_called()

    def test_existing_benchmark_grids_preserved(self):
        for dt, duration, count in ((.005, 12., 2400), (.002, 12., 6000),
                                    (.001, 4., 4000)):
            with self.subTest(dt=dt, duration=duration):
                self.assertEqual(visual._damper_time_grid(dt, duration), (dt, count))
                if duration == 12.:
                    study.check(dict(study.card("FVD"), dt_s=dt))


if __name__ == "__main__":
    unittest.main()
