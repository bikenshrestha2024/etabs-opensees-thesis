import csv, json, tempfile, unittest
from pathlib import Path
import numpy as np
from tools import charney_pdelta_damping_sensitivity as tool
from components.nbc105.constants import GRAVITY_M_S2


class CharneyPDeltaSensitivityTests(unittest.TestCase):
    def test_negligible_load_gives_no_change(self):
        r = tool.analyse([3.0] * 5, [1e-6] * 5, [1000.0] * 5)
        for row in r["modes"]:
            self.assertAlmostEqual(row["change_committed_vs_initial_percent"], 0.0, places=3)

    def test_fitted_modes_hit_target_on_K0(self):
        r = tool.analyse([3.0] * 8, [1e-6] * 8, [1000.0] * 8, modes=(1, 5))
        self.assertAlmostEqual(r["modes"][0]["zeta_committed_Kt"], 0.05, places=6)

    def test_two_storey_hand_check(self):
        h, w, k = [3.0, 3.0], [500.0, 500.0], [2.0e5, 2.0e5]
        r = tool.analyse(h, w, k, modes=(1, 2), report_modes=2)
        m = w[0] / GRAVITY_M_S2
        Kt = np.array([[2e5 - 500 / 3, -2e5 + 500 / 3], [-2e5 + 500 / 3, 4e5 - 500 / 3 - 1000 / 3]])
        wt = np.sqrt(np.linalg.eigvalsh(Kt / m))
        self.assertAlmostEqual(r["modes"][0]["period_Kt_s"], 2 * np.pi / wt[0], places=9)
        self.assertGreater(r["modes"][0]["period_Kt_s"], r["modes"][0]["period_K0_s"])

    def test_buckled_idealisation_rejected(self):
        with self.assertRaises(ValueError):
            tool.analyse([3.0] * 3, [1e6] * 3, [10.0] * 3, modes=(1, 2))

    def test_bad_modes_and_input_rejected(self):
        with self.assertRaises(ValueError):
            tool.analyse([3.0] * 3, [1.0] * 3, [1000.0] * 3, modes=(2, 2))
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.csv"; p.write_text("storey,height_m,weight_kN\nA,3,10\n")
            with self.assertRaises(ValueError):
                tool.read_storeys(p)

    def test_cli_writes_json_only_when_asked(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.csv"
            with p.open("w", newline="") as f:
                wr = csv.writer(f); wr.writerow(["storey", "height_m", "weight_kN", "stiffness_kN_per_m"])
                for i in range(6): wr.writerow([f"S{6-i}", 3.0, 4000.0, 3.0e5])
            self.assertEqual(tool.main([str(p), "--modes", "1", "4"]), 0)
            self.assertEqual(list(Path(t).glob("*.json")), [])
            out = Path(t) / "o"
            self.assertEqual(tool.main([str(p), "--modes", "1", "4", "--out", str(out)]), 0)
            self.assertIn("theta_max", json.loads((out / "charney_pdelta_damping_sensitivity.json").read_text()))


if __name__ == "__main__":
    unittest.main()
