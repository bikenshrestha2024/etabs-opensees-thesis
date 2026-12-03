import unittest

from components.sections import steel_cyclic_chang_mander_1994 as S
from components.sections import steel_cyclic_driver_chang_mander_1994 as D

P = D.SteelParams(es=200000.0, fy=420.0, eps_sh=0.01, eps_su=0.12, fsu=620.0, esh_mod=6000.0)


def run(hist, sign=1, n=200):
    m = D.SteelCyclicModel(P)
    out = []
    for tgt in hist:
        cur = m.eps
        for k in range(1, n + 1):
            f = m.set_strain(cur + (sign * tgt - cur) * k / n)
        out.append(f)
    return m, out


class TestSteelDriver(unittest.TestCase):
    def test_monotonic_matches_register_curve(self):
        for e in (0.001, 0.005, 0.02, 0.05, 0.1):  # the rounded knee of Eq. 2-45 near e_y differs from the piecewise curve by design
            _, f = run([e])
            self.assertAlmostEqual(f[0], S.monotonic_stress(e, P.es, P.fy, P.eps_sh, P.eps_su, P.fsu, P.esh_mod), delta=0.01 * P.fsu)

    def test_full_rule_flow_matches_fig_2_16(self):
        m, _ = run([0.02, -0.002, 0.012, 0.0, 0.01, -0.001, 0.02])
        self.assertEqual(m.rule_log, [1, 3, 5, 7, 9, 7, 3, 5])
        self.assertEqual(m.fallbacks, 0)

    def test_complete_cycles_use_envelopes(self):
        m, _ = run([0.005, -0.005, 0.02, -0.02, 0.03])
        self.assertEqual(m.rule_log, [1, 3, 2, 4, 1, 3, 2, 4, 1])

    def test_mirror_symmetry_of_stress_and_rule_parity(self):
        h = [0.02, -0.002, 0.012, 0.0, 0.01, -0.001, 0.02]
        a, fa = run(h)
        b, fb = run(h, sign=-1)
        for x, y in zip(fa, fb):
            self.assertAlmostEqual(x, -y, places=9)
        self.assertEqual([r + 1 for r in a.rule_log], b.rule_log)

    def test_stress_continuous_across_reversals(self):
        m = D.SteelCyclicModel(P)
        prev = 0.0
        e = 0.0
        path = [0.02, -0.002, 0.012, 0.0, 0.01]
        step = 1e-5
        worst = 0.0
        for tgt in path:
            n = int(abs(tgt - e) / step)
            sgn = 1 if tgt > e else -1
            for _ in range(n):
                e += sgn * step
                f = m.set_strain(e)
                worst = max(worst, abs(f - prev))
                prev = f
        self.assertLess(worst, 1.01 * P.es * step)  # the tangent never exceeds Es, so no step may exceed an elastic increment

    def test_rejoins_envelope_at_target(self):
        m, f = run([0.02, -0.002, 0.03])
        self.assertEqual(m.rule, 1)
        self.assertAlmostEqual(f[-1], S.monotonic_stress(0.03, P.es, P.fy, P.eps_sh, P.eps_su, P.fsu, P.esh_mod), delta=0.05 * P.fsu)

    def test_elastic_cycles_do_not_degrade_or_shift(self):
        m, _ = run([0.001, -0.001, 0.001, -0.001])
        self.assertGreater(m.scale, 0.9999)  # Eq. 2-63 softens the elastic unloading slightly, so a tiny formula plastic strain remains
        self.assertLessEqual(m.scale, 1.0)
        self.assertEqual(m.origin, {1: 0.0, -1: 0.0})

    def test_large_cycles_degrade_monotonically(self):
        m = D.SteelCyclicModel(P)
        scales = []
        for tgt in [0.03, -0.03, 0.03, -0.03, 0.03, -0.03]:
            cur = m.eps
            for k in range(1, 201):
                m.set_strain(cur + (tgt - cur) * k / 200)
            scales.append(m.scale)
        self.assertTrue(all(b <= a + 1e-12 for a, b in zip(scales, scales[1:])))
        self.assertLess(scales[-1], 1.0)
        self.assertGreater(scales[-1], 0.0)


if __name__ == "__main__":
    unittest.main()


def test_explicit_rules_1_and_2_antisymmetric():
    from components.sections import steel_cyclic_driver_chang_mander_1994 as SD
    p = SD.SteelParams(es=200000.0, fy=420.0, eps_sh=0.01, eps_su=0.1, fsu=600.0, esh_mod=5000.0)
    for e in (0.001, 0.005, 0.03):
        s1, t1 = SD.rule_1(e, p)
        s2, t2 = SD.rule_2(-e, p)
        assert s2 == -s1 and t2 == t1
