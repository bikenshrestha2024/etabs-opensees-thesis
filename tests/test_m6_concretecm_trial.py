"""Check the isolated ConcreteCM loading protocol without a native solver."""

import unittest
from unittest.mock import Mock

from tools.kobe_recovery.m6_concretecm_trial import (
    PATH,
    compare,
    parameters,
    repeat,
    response,
)


class ConcreteCMTrialTests(unittest.TestCase):
    def test_sign_units_and_wall_identity(self):
        panel = {
            "source_wall": "16",
            "confined_peak_mpa": 50.0,
            "confined_peak_strain": 0.005,
            "confined_initial_modulus_mpa": 30000.0,
            "compression_shape": 1.5,
        }
        self.assertEqual(parameters(panel)[:4], [-50000.0, -0.005, 30000000.0, 1.5])
        with self.assertRaises(ValueError):
            parameters(dict(panel, source_wall="17"))

    def test_one_extra_uncommitted_trial(self):
        for extra in (False, True):
            api = Mock()
            api.getStress.return_value = api.getTangent.return_value = 1.0
            response(api, [], extra)
            calls = api.method_calls
            strains, commits = [], []
            for method, args, _ in calls:
                if method == "setTrialStrain":
                    strains.append(round(args[0] * 1e6))
                elif method == "commitState":
                    commits.append(strains[-1])
            self.assertEqual(commits, list(PATH))
            self.assertEqual(
                strains,
                [-500, 100, -200, -199, 200, -300]
                + ([-299] if extra else [])
                + [300, 280, 290, 285, 288],
            )

    def test_comparison_does_not_require_buggy_behavior(self):
        a = [(1.0, 2.0)] * len(PATH)
        self.assertEqual(compare(a, a)["difference_kN_m2"], 0.0)
        b = a[:-1] + [(0.75, 5.0)]
        self.assertEqual(compare(a, b)["difference_kN_m2"], 0.25)
        with self.assertRaises(ValueError):
            compare(a, b[::-1])

    def test_repeated_path_has_no_extra_trials_and_keeps_outliers(self):
        api = Mock()
        api.getTangent.return_value = 1.0
        api.getStress.side_effect = [1.0, 2.0, 3.0, 4.0, 5.0] * 23 + [
            1.0,
            2.0,
            3.0,
            4.0,
            1e260,
        ]
        report = repeat(api, [])
        strains = [round(c.args[0] * 1e6) for c in api.setTrialStrain.call_args_list]
        self.assertEqual(strains, [100, 80, 90, 85, 88] * 24)
        self.assertEqual(api.commitState.call_count, 120)
        self.assertEqual(api.uniaxialMaterial.call_count, 24)
        self.assertEqual(report["distinct_final_stresses"], 2)
        self.assertEqual(report["final_stress_kN_m2"][-1], 1e260)
