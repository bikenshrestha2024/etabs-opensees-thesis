"""Verify source-backed exploratory FSAM command ranges; no native qualification.

[REF docs/source/components/nonlinear_time_history/research_building_materials.py.md]
"""
import unittest
from unittest.mock import patch

from components.nonlinear_time_history.research_building_materials import (
    MATERIAL_OVERRIDE_BOUNDS, validate_material_overrides,
)
from components.nonlinear_time_history.material_source_sets import default_candidates
from components.sections.verified_source_values import value


class FsamOverrideRanges(unittest.TestCase):
    def test_registry_bounds(self):
        for name, registry in (
            ('wall.fsam_nu', 'peer2015_12.fsam.nu_range_max'),
            ('wall.fsam_alpha', 'peer2015_12.fsam.alfadow_range_max'),
        ):
            self.assertEqual(MATERIAL_OVERRIDE_BOUNDS[name], (0., value(registry, '1')))

    def test_valid(self):
        for key, v in [('wall.fsam_nu', .8), ('wall.fsam_nu', 1.2),
                       ('wall.fsam_alpha', .01), ('wall.fsam_alpha', .049),
                       ('brace.b', .01)]:
            with self.subTest(key=key, v=v):
                self.assertEqual(validate_material_overrides({key: v}), {key: v})

    def test_invalid(self):
        for key, v in [('wall.fsam_nu', 0.), ('wall.fsam_nu', 1.5),
                       ('wall.fsam_nu', 2.), ('wall.fsam_alpha', 0.),
                       ('wall.fsam_alpha', .05), ('wall.fsam_alpha', .5),
                       ('wall.fsam_alpha', float('nan')), ('wall.fsam_nu', True)]:
            with self.subTest(key=key, v=v), self.assertRaises(ValueError):
                validate_material_overrides({key: v})

    def test_suggested_candidates_do_not_round_to_open_bound(self):
        key = 'wall.fsam_alpha'
        with patch('components.nonlinear_time_history.material_source_sets.baseline_values',
                   return_value={key: .04999999}):
            text, reason = default_candidates(key, 'PUBLISHED_REFERENCE')
        self.assertEqual(text, '')
        self.assertTrue(reason)
        with patch('components.nonlinear_time_history.material_source_sets.baseline_values',
                   return_value={key: .01}):
            text, _ = default_candidates(key, 'PUBLISHED_REFERENCE')
        self.assertEqual(text, '0.009, 0.01, 0.011')
        for raw in text.split(','):
            validate_material_overrides({key: raw})
