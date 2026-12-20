"""Keep the two M6 stiffness sensitivity studies separate."""

import unittest
from pathlib import Path

from tools.kobe_recovery.m6_extender import check_shared, sizing_folder


class ExtenderEvidence(unittest.TestCase):
    def test_shared_uses_the_report_copy(self):
        study = Path("One_Metre")
        case = study / "M6_Edge_Kobe"
        self.assertEqual(sizing_folder(study, False), case / "Sizing")
        self.assertEqual(
            sizing_folder(study, True), case / "Load_Path/SharedPair/Sizing"
        )

    def test_shared_rejects_stale_modes_and_swapped_motion(self):
        basis = {
            "header_attachment": "SHARED_NODES",
            "before_host_removal": {"ElasticTimoshenkoBeam3d": 200},
            "artifacts": {"Modes.npz": "shared"},
        }
        motion = {"x_sha256": "a", "y_sha256": "b"}
        check_shared(basis, "shared", ["a", "b"], motion)
        for key, value in [
            ("header_attachment", "FOUR_INTERPOLATED_STATIONS"),
            (
                "before_host_removal",
                {"ElasticTimoshenkoBeam3d": 200, "ASDEmbeddedNodeElement": 1},
            ),
            ("artifacts", {"Modes.npz": "old"}),
        ]:
            with self.assertRaises(ValueError):
                check_shared({**basis, key: value}, "shared", ["a", "b"], motion)
        with self.assertRaises(ValueError):
            check_shared(basis, "shared", ["b", "a"], motion)
