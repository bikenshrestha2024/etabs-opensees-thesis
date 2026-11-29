"""Focused tag identity in the native exploratory runner; no solver execution."""
import unittest
from components.nonlinear_time_history.building_exploratory import (
    _diagnostic_suspect_tags, _run,
)


class ExploratorySuspectTagTests(unittest.TestCase):
    def test_invalid_tags_fail_before_native_dependencies_or_output_creation(self):
        for value in ([True], [110280.9], [0], [-1], ["110280.5"], None,
                      "110280", [110280] * 17):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _run({"diagnostic_suspect_tags": value, "limit_state": "Both"})

    def test_focus_option_validation_precedes_native_imports(self):
        for settings in ({"diagnostic_first_step_wall":"false"},
                         {"diagnostic_first_step_wall":True,"first_step_focus_tags":[True]},
                         {"diagnostic_first_step_wall":True,"first_step_focus_tags":[110280.5]},
                         {"diagnostic_first_step_wall":True,"first_step_focus_tags":[]}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                _run(dict(settings,limit_state="Both"))

    def test_exact_tag_identity_and_optional_empty_selection(self):
        for config, expected in (
                ({}, []),
                ({"diagnostic_suspect_tags": []}, []),
                ({"diagnostic_suspect_tags": [110280, 112778]}, [110280, 112778]),
                ({"diagnostic_suspect_tags": ["110280"]}, [110280]),
                ({"diagnostic_suspect_tags": [112778, 110280, 110280]}, [110280, 112778])):
            with self.subTest(config=config):
                self.assertEqual(_diagnostic_suspect_tags(config), expected)


if __name__ == "__main__":
    unittest.main()
