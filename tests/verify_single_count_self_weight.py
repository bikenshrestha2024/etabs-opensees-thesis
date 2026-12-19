"""Test no duplicate self-weight sources and native rounded SHS area mapping."""
import unittest

import pytest

from components.model.single_count_self_weight import audit_self_weight_patterns, audit_slab_weight_delivery


def test_slab_weight_is_delivered_once_at_the_source_joints():
    data = {
        "nodes": {"1": [0, 0, 3], "2": [2, 0, 3], "3": [2, 4, 3], "4": [0, 4, 3]},
        "shells": [{"category": "FLOOR", "object": "A", "nodes": [1, 2, 3, 4],
                    "properties": {"property": "Slab 150", "thickness": .15, "weight": 25}}],
        "single_count_self_weight_audit": {
            "joint_volume_policy": "AUDIT_ONLY",
            "etabs_pattern_rows": [{"pattern": "SW", "etabs_self_weight_multiplier": 1.,
                                    "configured_gravity_factor": 1.2}],
        },
        "load_provenance": [
            {"component": "self_weight_floor", "source": "AREA:A", "pattern": "SW",
             "node": tag, "downward_kN": 7.5} for tag in range(1, 5)
        ],
        "unfactored_patterns": {"SW": {
            str(tag): [0, 0, -7.5, 0, 0, 0] for tag in range(1, 5)
        }},
        "gravity": {"SW": {str(tag): [0, 0, -9, 0, 0, 0] for tag in range(1, 5)}},
    }
    result, joints = audit_slab_weight_delivery(data)
    assert result["slab_weight_kN"] == 30.
    assert result["slab_weight_moments_kNm"] == [-60., 30.]
    assert len(joints) == 4

    # Swapping the same total between slab joints preserves base FZ.
    data["load_provenance"][0]["downward_kN"] += 1.
    data["load_provenance"][1]["downward_kN"] -= 1.
    with pytest.raises(ValueError, match="Slab self-weight"):
        audit_slab_weight_delivery(data)
from components.model.assembly import _frame_property

class CountWeightTests(unittest.TestCase):
    def args(self,patterns):
        return audit_self_weight_patterns(
            patterns,{"Self Weight":1.,"Dead":1.,"Live":.3},
            {"Self Weight":1.,"Dead":1.,"Live":.3},
            beam_weight_policy="GROSS_SECTION_LENGTH",
            joint_volume_policy="AUDIT_ONLY")
    def test_single_source_weight_from_volume_once(self):
        data=self.args([{"pattern":"Self Weight","multiplier":1.0},
                        {"pattern":"Live","multiplier":0.0}])
        self.assertEqual(data["full_DL_LL_physical_self_weight_coefficient"],1.)
        self.assertEqual(data["configured_gravity_self_weight_coefficient"],1.)
        self.assertIn("NOT_ESTABLISHED",data["geometric_joint_solid_ownership"])
    def test_zero_weight_seismic_patterns_need_no_gravity_factors(self):
        source=[
            {"pattern":"Self Weight","multiplier":1.0},
            {"pattern":"Live","multiplier":0.0},
            {"pattern":"Roof Live","multiplier":0.0},
            {"pattern":"EQX","multiplier":0.0},
            {"pattern":"EQY","multiplier":0.0},
            {"pattern":"~RSX P DeltaECC","multiplier":0.0},
        ]
        result=self.args(source)
        self.assertEqual(result["full_DL_LL_physical_self_weight_coefficient"],1.)
        self.assertEqual(result["configured_gravity_self_weight_coefficient"],1.)
        self.assertEqual(result["seismic_mass_self_weight_coefficient"],1.)
        eq=next(x for x in result["etabs_pattern_rows"] if x["pattern"]=="EQX")
        self.assertIsNone(eq["configured_gravity_factor"])
        self.assertEqual(eq["factor_status"],"ZERO_SELF_WEIGHT_NO_FACTORS_NEEDED")
    def test_nonzero_seismic_pattern_without_factors_still_fails(self):
        with self.assertRaisesRegex(ValueError,"NONZERO self-weight EQX"):
            self.args([{"pattern":"Self Weight","multiplier":.75},
                       {"pattern":"EQX","multiplier":.25}])
    def test_malformed_zero_weight_pattern_still_fails(self):
        with self.assertRaisesRegex(ValueError,"Invalid ETABS self-weight"):
            self.args([{"pattern":"Self Weight","multiplier":1.0},
                       {"pattern":"EQX","multiplier":"not-a-number"}])
    def test_two_nonzero_patterns_cannot_double_count_volume(self):
        with self.assertRaisesRegex(ValueError,"DOUBLE COUNT"):
            self.args([{"pattern":"Self Weight","multiplier":1.0},
                       {"pattern":"Dead","multiplier":1.0}])
    def test_duplicate_pattern_names_are_blocked(self):
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            self.args([{"pattern":"Dead","multiplier":.5},
                       {"pattern":"Dead","multiplier":.5}])
    def test_split_source_weight_total_one_is_allowed(self):
        data=self.args([{"pattern":"Self Weight","multiplier":.5},
                        {"pattern":"Dead","multiplier":.5}])
        self.assertEqual(data["full_DL_LL_physical_self_weight_coefficient"],1.)
    def test_legitimate_uls_dead_amplification_not_double_counted(self):
        data=audit_self_weight_patterns(
            [{"pattern":"Dead","multiplier":1.}],
            {"Dead":1.2},{"Dead":1.},
            beam_weight_policy="GROSS_SECTION_LENGTH",
            joint_volume_policy="AUDIT_ONLY")
        self.assertEqual(data["full_DL_LL_physical_self_weight_coefficient"],1.)
        self.assertAlmostEqual(data["configured_gravity_self_weight_coefficient"],1.2)
    def test_beam_overlap_double_subtraction_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"DOUBLE SUBTRACTION"):
            audit_self_weight_patterns(
                [{"pattern":"Dead","multiplier":1.}],
                {"Dead":1.},{"Dead":1.},
                beam_weight_policy="ETABS_BEAM_CLEAR_LENGTH",
                joint_volume_policy="VERIFIED_SINGLE_OWNER")
    def test_native_shs_props_replace_sharp_corner_guess(self):
        row=dict(section_type="tube_square",
                 assigned_section="SHS 350 350 16",width_m=.35,depth_m=.35,
                 tube_flange_thickness_m=.016,tube_web_thickness_m=.016,
                 E_kN_m2=2e8,G_kN_m2=7.8e7,weight_per_volume=77.)
        nominal=_frame_property(row)
        native={"SHS 350 350 16":{"A":nominal["A"]*.979,
                                  "Iy":nominal["Iy"]*.99,
                                  "Iz":nominal["Iz"]*.99,
                                  "J":nominal["J"]*.99}}
        corrected=_frame_property(row,native)
        self.assertAlmostEqual(corrected["A"],native["SHS 350 350 16"]["A"])
        self.assertAlmostEqual(corrected["J"],native["SHS 350 350 16"]["J"])
        self.assertEqual(corrected["weight"],77.)
        self.assertLess(corrected["A"],nominal["A"])

if __name__=="__main__":
    unittest.main()
