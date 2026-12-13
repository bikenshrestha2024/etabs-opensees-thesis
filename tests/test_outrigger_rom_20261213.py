"""Reduced-order outrigger model: period calibration, damper effect, energy balance.

[REF docs/source/components/nonlinear_time_history/outrigger_rom.py.md]
"""
import math, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.nonlinear_time_history import outrigger_rom as R

BASE = dict(n_storey=10, height_m=40.0, period_s=1.0, storey_mass=[1000.0] * 10, outrigger_node=6, c_m=5.0, n_links=8)


def pulse(dt=0.01, n=600):
    return [0.2 * math.sin(2 * math.pi * 1.0 * i * dt) * min(1.0, i * dt) if i * dt < 3 else 0.0 for i in range(n)], dt


class T(unittest.TestCase):
    def test_period_matches_target(self):
        a, dt = pulse()
        self.assertAlmostEqual(R.simulate(a, dt, **BASE)["period_s"], 1.0, places=3)

    def test_damper_reduces_roof(self):
        a, dt = pulse()
        bare = R.simulate(a, dt, **BASE)["peak_roof_m"]
        d = R.simulate(a, dt, **BASE, K=2.0e4, Cd=800.0, alpha=0.5)
        self.assertLess(d["peak_roof_m"], bare)
        self.assertGreater(d["peak_force_kN"], 0.0)

    def test_dashpot_energy_not_above_input(self):
        a, dt = pulse()
        d = R.simulate(a, dt, **BASE, K=2.0e4, Cd=800.0, alpha=1.0)
        self.assertGreater(d["e_link_kNm"], 0.0)
        self.assertLessEqual(d["e_link_kNm"], d["e_input_kNm"] * 1.02)


if __name__ == "__main__":
    unittest.main()
