"""The ratios of gravity, ESM and MRSM are taken apart by load case, and together they give the known highest ratio.

[REF docs/validation/20261231_FINAL_RUNS/README.md; docs/validation/20261231_FINAL_RUNS/linear_methods.py]
"""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

FILE = Path(__file__).resolve().parents[1] / "docs/validation/20261231_FINAL_RUNS/linear_methods.py"
spec = importlib.util.spec_from_file_location("linear_methods", FILE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Methods(unittest.TestCase):
    def test_every_load_case_belongs_to_one_method(self):
        names = {"ULS_GRAVITY": "Gravity", "SLS_GRAVITY": "Gravity", "ESM_ULS_E_X_PM_PARALLEL_XEplus": "ESM", "ESM_SLS_STABILITY_Y": "ESM", "MRSM_ULS_E_X": "MRSM",
                 "FRAME25_PD_ULS_E_Y_PM_PARALLEL_YEminus": "Frame alone"}
        self.assertEqual({k: m.method_of(k) for k in names}, names)
        with self.assertRaises(ValueError):
            m.method_of("LTHA_1")

    def test_a_part_keeps_only_its_cases(self):
        whole = SimpleNamespace(names=["ULS_GRAVITY", "ESM_A", "MRSM_A"], signed=[True, True, False], frame_g=np.arange(3.), frame_e=np.arange(3.), wall_g=np.arange(3.), wall_e=np.arange(3.), pulls={1: 2.})
        part = m.part(whole, "MRSM")
        self.assertEqual((part.names, part.signed, part.frame_g.tolist(), part.wall_e.tolist(), part.pulls), (["MRSM_A"], [False], [2.], [2.], {1: 2.}))
        self.assertEqual(len(whole.names), 3)
        self.assertIsNone(m.part(whole, "Frame alone"))

    def test_the_highest_row_names_its_case_and_place(self):
        rows = [dict(beam="a", z_m=4., use=.2, case="ESM_A"), dict(beam="b", z_m=8., use=.5, case="ESM_B")]
        self.assertEqual(m.highest(rows, "beam", "use"), (.5, "b", 8., "ESM_B"))
        self.assertIsNone(m.highest([], "beam", "use"))

    def test_together_they_must_give_the_known_ratio(self):
        rows = [dict(layout="M0", member="Beams", method=k, use=v) for k, v in (("Gravity", .4), ("ESM", .9811))]
        m.agree(rows, [dict(layout="M0", state="ULS", use_Beams=".9811")])
        with self.assertRaises(SystemExit):
            m.agree(rows, [dict(layout="M0", state="ULS", use_Beams=".95")])


if __name__ == "__main__":
    unittest.main()
