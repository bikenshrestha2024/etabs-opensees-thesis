"""Synthetic logic checks only. No project histories, solver or artifacts required."""
import unittest
import cuts45 as audit

np = audit.np


class CutCheck(unittest.TestCase):
    def setUp(self):
        self.wall = dict(net_mm=545, thickness_mm=600, plate_mm=55, length_mm=2000, fck_MPa=45,
                         horizontal_bars=[16, 100], vertical_steel_mm2=15000)
        self.clock = np.arange(4) * .0025
        self.x = np.zeros((4, 4, 6))
        self.x[:, 1:, 0] = [[-10,10,0], [-110,20,-10], [70,-140,100], [-40,0,40]]
        self.x[3, 1, 1:3] = [40000, 300]
        self.x[:, 0] = self.x[:, 1:].sum(axis=1)
        self.cut = dict(pier="X", z_m=0, peak_shear_time_s=.0025,
                        at_peak_shear_kN=dict(zip(audit.PARTS, self.x[1, :, 0])))
        for col, key in audit.step_cuts._LIMITS.items():
            y = self.x[:, col // 6, col % 6]
            self.cut[key] = y.min(), y.max()

    def evaluate(self):
        return audit.member(self.cut, self.wall, 5, self.clock, 2.125, self.x)

    def test_coincident_peaks(self):
        row, records, residual = self.evaluate()
        self.assertEqual(len(records), 13)
        self.assertEqual(row["total_V_kN"], -100)
        self.assertEqual(row["plate_fraction"], 1.1)
        self.assertEqual(row["rc_fraction"], -.2)
        self.assertEqual(row["link_fraction"], .1)
        self.assertEqual(row["rc_peak_abs_kN"], 140)
        self.assertEqual(row["NMV_record_s"], 2.1325)
        self.assertGreater(row["NMV_reference"], 1)
        self.assertEqual(row["gross_area_mm2"], row["plate_area_mm2"] + row["rc_area_mm2"])
        self.assertEqual(row["capacity_kN"], .9 * .6 * 345 * 55 * 2000 / 1000)
        self.assertEqual(residual.max(), 0.)
        self.assertIsNone(records[-1]["plate_fraction"])

    def test_off_axis_imbalance(self):
        self.x[3, 3, 5] += .001
        with self.assertRaises(AssertionError):
            self.evaluate()

    def test_stale_clock(self):
        self.cut["peak_shear_time_s"] = .005
        with self.assertRaises(AssertionError):
            self.evaluate()

    def test_misassigned_thickness(self):
        self.wall["plate_mm"] = 36
        with self.assertRaises(AssertionError):
            self.evaluate()

    def test_missing_channel(self):
        self.x[2, 3, 1] = np.nan
        with self.assertRaises(AssertionError):
            self.evaluate()


if __name__ == "__main__":
    unittest.main()
