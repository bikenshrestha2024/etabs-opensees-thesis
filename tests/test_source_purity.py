import os
import unittest

from components.nonlinear_time_history import source_purity as sp


class SourcePurityTests(unittest.TestCase):
    def test_default_single_source_is_pure(self):
        led = sp.assess("PEER_2015_12_SINGLE_SOURCE")
        self.assertFalse(led["mixed"])
        self.assertEqual(len(led["components"][0]["sources"]), 1)
        sp.enforce(led, require=True)

    def test_published_reference_mixes_wall_and_frame(self):
        led = sp.assess("PUBLISHED_REFERENCE")
        self.assertTrue(led["mixed"])
        with self.assertRaises(ValueError):
            sp.enforce(led, require=True)
        self.assertFalse(sp.assess("PUBLISHED_REFERENCE", transition_profile="PEER_APPENDIX_EXACT")["components"][0]["mixed"])

    def test_grade_confinement_and_override_each_mix(self):
        base = "PEER_2015_12_SINGLE_SOURCE"
        for kw in (dict(grade_selected=True), dict(confinement_mode="LITERATURE"),
                   dict(material_overrides={"wall.fsam_nu": 1.0}), dict(material_overrides={"frame.cover_fc_mpa": 30.0})):
            led = sp.assess(base, **kw)
            self.assertTrue(led["mixed"], kw)

    def test_brace_override_stays_with_brace_and_mixes_only_with_a_literature_option(self):
        overrides = {"brace.fy_mpa": 300.0}
        base = "PEER_2015_12_SINGLE_SOURCE"
        ordinary = sp.enforce(sp.assess(base, material_overrides=overrides), require=True)
        self.assertEqual(ordinary["components"][2]["sources"], [sp.USER])
        literature = sp.assess(base, material_overrides=overrides, brace_option="KARAMANCI_LIGNOS_2014")
        self.assertFalse(literature["components"][1]["mixed"])
        self.assertTrue(literature["components"][2]["mixed"])
        with self.assertRaisesRegex(ValueError, "brace steel"):
            sp.enforce(literature, require=True)

    def test_scott_is_attributed_when_its_core_strain_or_residual_is_selected(self):
        base = "PEER_2015_12_SINGLE_SOURCE"
        for mode, law, overrides, expected in (
            ("UNCONFINED", "Concrete01", {}, False),
            ("LITERATURE_CODE_MINIMUM", "Concrete04", {}, True),
            ("LITERATURE_CONSISTENT", "Concrete04", {}, False),
            ("LITERATURE_CONSISTENT", "Concrete01", {}, True),
            ("LITERATURE_CONSISTENT", "Concrete01", {"frame.core_fpcu_mpa": 4.0}, False),
        ):
            with self.subTest(mode=mode, law=law, overrides=overrides):
                ledger = sp.assess(base, confinement_mode=mode, confinement_core_model=law, material_overrides=overrides)
                sources = ledger["components"][1]["literature_sources"]
                self.assertEqual(any(s.startswith("L074 ") for s in sources), expected)

    def test_env_switch_and_default_off(self):
        led = sp.assess("PUBLISHED_REFERENCE")
        old = os.environ.pop(sp.ENV_REQUIRE, None)
        try:
            sp.enforce(led)
            os.environ[sp.ENV_REQUIRE] = "1"
            with self.assertRaises(ValueError):
                sp.enforce(led)
        finally:
            os.environ.pop(sp.ENV_REQUIRE, None)
            if old is not None:
                os.environ[sp.ENV_REQUIRE] = old

    def test_kolozvari2019_not_applied(self):
        self.assertTrue(any("L094" in n for n in sp.assess("PEER_2015_12_SINGLE_SOURCE")["notes"]))


if __name__ == "__main__":
    unittest.main()
