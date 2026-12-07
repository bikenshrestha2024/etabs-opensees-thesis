import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from components.nonlinear_time_history import source_purity as sp
from components.nonlinear_time_history.device_recording import active_device_catalog
from components.sections.mapping_audit import OVERRIDES, validate_device


class SourcePurityTests(unittest.TestCase):
    def test_active_device_reports_selected_sources_and_requires_mixing_reason(self):
        base = {"target": "FVD_MAXWELL", "citation": "L058",
                "parameters": {"K": 1000.0, "Cd": 40.0, "alpha": 0.3, "weight_reviewed": True}}
        group = {"source": "L058", "setup": "study building", "locator": "Methodology",
                 "use": "Research transfer for a matched benchmark", "parameters": ["K", "Cd"]}
        second = {"source": "L010", "setup": "nonlinear catalogue series", "locator": "Eq. 5",
                  "use": "Sensitivity case with an independently documented exponent", "parameters": ["alpha"]}
        base["parameters"]["source_provenance"] = {"groups": [group, second], "reviewed_on": "2026-12-07"}
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "0"}):
            with self.assertRaisesRegex(ValueError, "mix_reason"):
                validate_device(base)
            base["parameters"]["source_provenance"]["mix_reason"] = "Compare a different exponent as a separate sensitivity."
            validate_device(base)
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "1"}):
            with self.assertRaisesRegex(ValueError, "single.source"):
                validate_device(base)
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "0"}), TemporaryDirectory() as folder:
            Path(folder, OVERRIDES).write_text(json.dumps({"active": True, "assignments": {"FRAME:B1": base}}))
            frame = {"object": "B1", "nodes": [1, 2], "category": "BEAM"}
            with self.assertRaisesRegex(ValueError, "requires a BRACE"):
                active_device_catalog(folder, [frame], validate=True)
            frame["category"] = "BRACE"
            catalog = active_device_catalog(folder, [frame], validate=True)
        ledger = sp.assess("PEER_2015_12_SINGLE_SOURCE", device_catalog=catalog)
        device = ledger["components"][-1]
        self.assertEqual(device["element_tag"], 100001)
        self.assertEqual(device["sources"], ["L058", "L010"])
        self.assertEqual(device["source_provenance"]["groups"][1]["locator"], "Eq. 5")
        self.assertEqual(device["source_provenance"]["reviewed_on"], "2026-12-07")
        self.assertEqual(device["source_provenance"]["units"]["Cd"], "kN/(m/s)^alpha")
        self.assertTrue(ledger["mixed"])

    def test_legacy_device_citation_does_not_establish_single_source(self):
        selection = {"target": "FVD_MAXWELL", "citation": "Legacy project citation",
                     "parameters": {"K": 1000.0, "Cd": 40.0, "alpha": 1.0, "weight_reviewed": True}}
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "0"}):
            validate_device(selection)
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "1"}):
            with self.assertRaisesRegex(ValueError, "provenance"):
                validate_device(selection)
            group = {"source": "Project report", "setup": "Bench test D1", "locator": "Table 3",
                     "use": "Fit accepted force and velocity series", "parameters": ["K", "Cd", "alpha"]}
            declaration = {"groups": [group]}
            selection["parameters"]["source_provenance"] = declaration
            with self.assertRaisesRegex(ValueError, "reviewed_on"):
                validate_device(selection)
            declaration["reviewed_on"] = "2026-12-07"
            self.assertEqual(validate_device(selection)["status"], "SINGLE_DECLARED_SETUP")

    def test_brb_fatigue_uses_separate_core_provenance(self):
        backbone = {"core_area": 0.00443, "Fy": 300000, "E0": 200000000, "b": 0.02, "R0": 25,
                    "cR1": 0.925, "cR2": 0.15, "a1": 0.05, "a2": 1, "a3": 0.05, "a4": 1}
        fatigue = {"E0": 0.12, "m": -0.458, "strain_min": -0.1, "strain_max": 0.1, "yielding_length_m": 1.2}
        group = {"source": "Project test", "setup": "BRB A", "locator": "Backbone fit",
                 "use": "Fit axial force and displacement", "parameters": list(backbone)}
        declaration = {"groups": [group], "reviewed_on": "2026-12-07"}
        selection = {"target": "BRB_STEEL02", "citation": "Project test", "parameters": {
            **backbone, "weight_reviewed": True, "source_provenance": declaration,
            "fatigue": {**fatigue, "enabled": True, "yielding_segment_verified": True, "citation": "Cyclic fit"},
        }}
        with patch.dict(os.environ, {sp.ENV_REQUIRE: "1"}):
            with self.assertRaisesRegex(ValueError, "missing active inputs"):
                validate_device(selection)
            declaration["groups"].append({**group, "locator": "Cyclic fit",
                                          "parameters": ["fatigue." + key for key in fatigue]})
            provenance = validate_device(selection)
        self.assertEqual(provenance["values"]["E0"], 200000000)
        self.assertEqual(provenance["values"]["fatigue.E0"], 0.12)
        self.assertEqual(provenance["units"]["fatigue.yielding_length_m"], "m")
        self.assertEqual(provenance["fatigue_citation"], "Cyclic fit")

    def test_string_cannot_confirm_device_weight_review(self):
        selection = {"target": "FVD_MAXWELL", "citation": "Project citation",
                     "parameters": {"K": 1000.0, "Cd": 40.0, "alpha": 1.0, "weight_reviewed": "false"}}
        with self.assertRaisesRegex(ValueError, "physical-weight review"):
            validate_device(selection)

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
