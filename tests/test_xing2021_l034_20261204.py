"""Xing, Gardoni, Zhou and Aguaguina 2021 (L034): hand-derivable checks of the printed equations, tables and figure annotations.
[REF docs/source/components/sections/damped_outrigger_literature.py.md]
[REF L034 doi:10.1016/j.engstruct.2021.112868 Eqs. 7-12, 14, 38-43, Tables 1-11, Figs. 4-15]
Registry values only; no model behaviour is changed and no NLTHA or native acceptance is implied."""
import csv
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import damped_outrigger_literature as d  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

E = 200e9
BASE = dict(EA_c=E * 8.0, r=25.0, EI_core=E * 512.4, EI_out=E * 0.2, H=300.0)


class Xing2021Tests(unittest.TestCase):
    def test_registry_block(self):
        ids = {r["ID"] for r in csv.DictReader(open(ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv", encoding="utf-8"))}
        ks = vsv.keys("xing2021")
        self.assertGreater(len(ks), 380)
        self.assertIn("L034", ids)
        self.assertNotIn("L027", {vsv.get(k).source for k in ks})
        for k in ks:
            self.assertEqual(vsv.get(k).source, "L034", k)
        # 3 systems x 2 excitations: OOL 3 params + sigma, mean and sd, wind top has 2 segments
        self.assertEqual(len(vsv.keys("xing2021.ool.OR1.eq.")), 3 * 4 * 2)
        self.assertEqual(len(vsv.keys("xing2021.ool.OR1.wind.")), 4 * 4 * 2)
        self.assertEqual(len(vsv.keys("xing2021.odp.OVD1.eq.")), 3 * 7 * 2)
        self.assertEqual(len(vsv.keys("xing2021.odp.OBRB1.wind.")), 3 * 7 * 2)
        for k in ks:
            if k.endswith(".sd") or k.endswith("sigma.mean"):
                self.assertGreater(vsv.value(k), 0.0, k)

    def test_table1_units(self):
        self.assertAlmostEqual(vsv.value("xing2021.table1.C_d"), 8.0e6)  # 8e9 N s/m in kN s/m
        self.assertAlmostEqual(vsv.value("xing2021.table1.F_y"), 7200.0)  # kN
        self.assertAlmostEqual(vsv.value("xing2021.table1.k_B"), 1.6e6)  # kN/m
        self.assertAlmostEqual(vsv.value("xing2021.table1.E"), 200000.0)  # MPa

    def test_eq7_limits(self):
        self.assertAlmostEqual(d.xing2021_keq_or1(25.0, 1e30, 3.0, 2.0, 100.0), 2.0 * 625.0 * 3.0 / (2.0 * 100.0), places=6)  # kc -> inf
        # kc = kt: keq = r^2 kc/(m H)
        self.assertAlmostEqual(d.xing2021_keq_or1(25.0, 4.0, 4.0, 1.0, 10.0), 625.0 * 4.0 / 10.0)
        self.assertAlmostEqual(d.xing2021_kc(1.6e12, 0.7, 300.0), 7.6190476e9, delta=1e3)
        self.assertAlmostEqual(d.xing2021_kt(E * 0.2, 25.0), 3.0 * 4e10 / 15625.0)
        self.assertAlmostEqual(d.xing2021_ceq_or1(2.0), 0.08)

    def test_eq9_10_limits(self):
        kc, kt = 7.6e9, 2.0e9
        self.assertAlmostEqual(d.xing2021_beta(1.0, 0.0, kc), 0.0)
        self.assertAlmostEqual(d.xing2021_beta(1.0, 1e30, kc), 1.0, places=9)
        hi = d.xing2021_ovd1(25.0, kc, kt, 1e30, 1.0, 2e5, 300.0)  # locked damper: OR1 stiffness, no damping
        self.assertAlmostEqual(hi["keq"] / d.xing2021_keq_or1(25.0, kc, kt, 2e5, 300.0), 1.0, places=9)
        self.assertAlmostEqual(hi["Ceq"] / hi["keq"], 0.0, places=9)
        lo = d.xing2021_ovd1(25.0, kc, kt, 1e-6, 1.0, 2e5, 300.0)  # free damper: no stiffness
        self.assertLess(lo["keq"] / d.xing2021_keq_or1(25.0, kc, kt, 2e5, 300.0), 1e-9)
        # beta hand value: Omega Cd = kc gives |kc^2 (1 + i)|/(2 kc^2) = sqrt(2)/2
        self.assertAlmostEqual(d.xing2021_beta(2.0, kc / 2.0, kc), math.sqrt(2.0) / 2.0, places=12)
        # Table 1 damper with Omega = 2 pi 0.2 rad/s and kc at a = 0.7 (hand value 0.797); Omega = 0.2 rad/s would give 0.2055
        b = d.xing2021_beta(2 * math.pi * 0.2, 8e9, d.xing2021_kc(1.6e12, 0.7, 300.0))
        self.assertAlmostEqual(b, 0.797, places=2)
        self.assertAlmostEqual(d.xing2021_beta(0.2, 8e9, d.xing2021_kc(1.6e12, 0.7, 300.0)), 0.2055, places=3)

    def test_eq11_12_continuity_and_printed_form(self):
        kB, eta, xy = 1.6e9, 0.04, 0.0045
        self.assertAlmostEqual(d.xing2021_kBe(kB, eta, xy, xy), kB, delta=1.0)
        self.assertLess(d.xing2021_kBe(kB, eta, xy, 5 * xy), kB)
        self.assertGreater(d.xing2021_kBe(kB, eta, xy, 5 * xy), eta * kB)  # not below the post-yield stiffness
        self.assertAlmostEqual(d.xing2021_kb(3.0, 6.0), 2.0)
        el = d.xing2021_obrb1(25.0, 7.6e9, 2.0e9, kB, eta, xy, 0.5 * xy, 2e5, 300.0, 1.0)
        self.assertEqual(el["branch"], "elastic")
        self.assertAlmostEqual(el["Ceq"], 2 * 0.02 * 1.0)
        py = d.xing2021_obrb1(25.0, 7.6e9, 2.0e9, kB, eta, xy, 3 * xy, 2e5, 300.0, 1.0)
        self.assertEqual(py["branch"], "post-yield")
        # hand value of the printed bracket at xu = 3 xy: 1/3 + ln 3 - 1 = 0.43195
        br = 1.0 / 3.0 + math.log(3.0) - 1.0
        ref = 8 * 625.0 * (1 - eta) * kB * xy / (math.pi * 1.0 * 3 * xy * 2e5 * 300.0) * br
        self.assertAlmostEqual(py["Ceq"] / ref, 1.0, places=12)
        # documented observation: bracket -> 0 at xu = xy, so Ceq drops from 2 zeta0 w to 0 there; the usual bilinear form would be (1 - xy/xu)
        self.assertAlmostEqual(d.xing2021_obrb1(25.0, 7.6e9, 2.0e9, kB, eta, xy, xy * (1 + 1e-12), 2e5, 300.0, 1.0)["Ceq"], 0.0, places=6)
        self.assertNotAlmostEqual(br, 1.0 - 1.0 / 3.0, places=2)

    def test_omega_parameters_hand_values(self):
        # S1 = 1/(2 r^2 EAc) + 1/EIcore = 5e-16 + 9.758e-15
        self.assertAlmostEqual(d.xing2021_S1(BASE["EA_c"], 25.0, BASE["EI_core"]), 5e-16 + 1.0 / 1.0248e14, delta=1e-18)
        w0 = d.xing2021_omega0(**BASE)
        self.assertAlmostEqual(w0, 33.849, places=2)
        # w0 scales as 1/EIout: the printed fitted range 0..2 needs EIout about 16.9 times the Table 1 value, and Fig. 3a at 1000 x gives w0 = 0.0338
        self.assertAlmostEqual(w0 / 2.0, 16.92, places=2)
        w0_1000 = d.xing2021_omega0(BASE["EA_c"], 25.0, BASE["EI_core"], BASE["EI_out"] * 1000, 300.0)
        self.assertAlmostEqual(w0_1000, w0 / 1000.0, places=9)
        # Fig. 3a: OR1 earthquake OOL falls to about 0.6 at 1000 x (curves 0.56-0.60) and about 0.65-0.7 at 200 x
        self.assertTrue(0.55 < d.xing2021_ool("OR1", "eq", "top", w0_1000) < 0.65)
        w0_200 = d.xing2021_omega0(BASE["EA_c"], 25.0, BASE["EI_core"], BASE["EI_out"] * 200, 300.0)
        self.assertTrue(0.62 < d.xing2021_ool("OR1", "eq", "top", w0_200) < 0.72)
        # wd with beta0 = 1 equals w0; wB with kB -> infinity equals w0
        self.assertAlmostEqual(d.xing2021_omega_d(beta0=1.0, **BASE), w0, places=9)
        self.assertAlmostEqual(d.xing2021_omega_B(kB=1e300, **BASE), w0, places=9)
        # Table 1 kB = 1.6e9 N/m: S4 = S2 + 1/(H^2 kB)
        wB = d.xing2021_omega_B(kB=1.6e9, **BASE)
        self.assertAlmostEqual(wB - w0, (1.0 / (300.0 ** 2 * 1.6e9)) / (d.xing2021_S1(BASE["EA_c"], 25.0, BASE["EI_core"]) * 300.0), places=9)

    def test_eq39_ool_and_figure_end_points(self):
        # Table 2 top: 0.239 * 2^0.492 + 0.576 = 0.9121; Fig. 4a ends near 0.91
        self.assertAlmostEqual(d.xing2021_ool("OR1", "eq", "top", 2.0), 0.239 * 2 ** 0.492 + 0.576, places=12)
        self.assertAlmostEqual(d.xing2021_ool("OR1", "eq", "top", 2.0), 0.91, delta=0.01)
        self.assertAlmostEqual(d.xing2021_ool("OR1", "eq", "top", 0.0), 0.576)
        # Table 6 top at w = 2: 0.9. Fig. 10a ends near 0.91
        self.assertAlmostEqual(d.xing2021_ool("OBRB1", "eq", "top", 2.0), 0.244 * 2 ** 0.472 + 0.566, places=12)
        self.assertAlmostEqual(d.xing2021_ool("OBRB1", "eq", "top", 2.0), 0.91, delta=0.01)
        # Table 4 top at w = 2 is 0.150 * 2^0.78 + 0.619 = 0.88; Fig. 7a ends near 0.88
        self.assertAlmostEqual(d.xing2021_ool("OVD1", "eq", "top", 2.0), 0.88, delta=0.01)
        with self.assertRaises(ValueError):
            d.xing2021_ool("OR2", "eq", "top", 1.0)
        with self.assertRaises(ValueError):
            d.xing2021_ool("OR1", "eq", "top", -0.1)

    def test_conclusion_orderings_earthquake(self):
        # paper conclusion: base-moment OOL well below top and drift OOLs, drift slightly above top (most for OVD1)
        for s in ("OR1", "OVD1", "OBRB1"):
            top, drift, base = (d.xing2021_ool(s, "eq", r, 1.0) for r in ("top", "drift", "base"))
            self.assertLess(base, top - 0.2, s)
            self.assertGreater(drift, top, s)
        gap = {s: d.xing2021_ool(s, "eq", "drift", 1.0) - d.xing2021_ool(s, "eq", "top", 1.0) for s in ("OR1", "OVD1", "OBRB1")}
        self.assertGreater(gap["OVD1"], gap["OR1"])
        self.assertGreater(gap["OVD1"], gap["OBRB1"])

    def test_wind_breakpoints_and_documented_discrepancy(self):
        # upper segments reproduce the printed annotations
        for s, w in (("OR1", 0.278), ("OVD1", 0.198), ("OBRB1", 0.291)):
            up = d.xing2021_ool(s, "wind", "top", w, "upper")
            self.assertAlmostEqual(up, vsv.value(f"xing2021.ool.{s}.wind_top.annot_upper"), delta=0.005, msg=s)
            self.assertAlmostEqual(d.xing2021_ool(s, "wind", "top", w), up)  # at the breakpoint the upper segment is picked
            self.assertLess(d.xing2021_ool(s, "wind", "top", w * 0.5), 0.45)  # lower segment below 0.4H region
        # OBRB1 lower segment reproduces 0.374
        self.assertAlmostEqual(d.xing2021_ool("OBRB1", "wind", "top", 0.291, "lower"), 0.374, delta=0.001)
        # OR1 and OVD1 lower segments do NOT reproduce the printed 0.385 / 0.388 (documented): computed 0.365 and 0.352
        lo_or1 = d.xing2021_ool("OR1", "wind", "top", 0.278, "lower")
        lo_ovd = d.xing2021_ool("OVD1", "wind", "top", 0.198, "lower")
        self.assertAlmostEqual(lo_or1, 0.3654, delta=0.001)
        self.assertAlmostEqual(lo_ovd, 0.3514, delta=0.001)
        self.assertGreater(vsv.value("xing2021.discrepancy.or1_lower_segment_at_break") - lo_or1, 0.015)
        self.assertGreater(vsv.value("xing2021.discrepancy.ovd1_lower_segment_at_break") - lo_ovd, 0.03)
        # the jump is a step to the upper segment: upper - lower > 0.3 at the breakpoint
        self.assertGreater(d.xing2021_ool("OR1", "wind", "top", 0.278) - lo_or1, 0.3)

    def test_eq42_43_surface_against_contour_labels(self):
        # Fig. 12b top-left contour label about 4 at (log10 gamma = -1, a = 1): Eq. 42 gives 3.963
        self.assertAlmostEqual(d.xing2021_odp_omega0("OVD1", "eq", "top", -1.0, 1.0), 1.678 * -1 + 1.451 * -1 + -0.912 + -0.150 + 2.317 + 5.837, places=9)
        self.assertAlmostEqual(d.xing2021_odp_omega0("OVD1", "eq", "top", -1.0, 1.0), 3.963, places=9)
        # Fig. 14b contours at gamma_Fy = 0: about 3.5 near a = 1 (Eq. 43 gives 3.317) and 2 at a = 0.9 (gives 1.971)
        self.assertAlmostEqual(d.xing2021_odp_omega0("OBRB1", "eq", "top", 0.0, 1.0), 5.308 - 19.154 + 17.163, places=9)
        self.assertAlmostEqual(d.xing2021_odp_omega0("OBRB1", "eq", "top", 0.0, 0.9), 1.9714, places=3)
        # Eq. 43 is linear in gamma (not log10): slope at x = 0, a = 1 is th2 + th5 a
        h = 1e-6
        slope = (d.xing2021_odp_omega0("OBRB1", "eq", "top", h, 1.0) - d.xing2021_odp_omega0("OBRB1", "eq", "top", 0.0, 1.0)) / h
        self.assertAlmostEqual(slope, 0.060 - 0.083, places=5)
        with self.assertRaises(ValueError):
            d.xing2021_odp_omega0("OR1", "eq", "top", 0.0, 0.5)

    def test_odp_roots_roundtrip(self):
        for sysn, x in (("OVD1", 0.4), ("OBRB1", 2.0)):
            a = 0.8
            w = d.xing2021_odp_omega0(sysn, "eq", "top", x, a)
            roots = d.xing2021_odp_roots(sysn, "eq", "top", w, a)
            self.assertTrue(any(abs(r - x) < 1e-6 for r in roots), (sysn, roots))
        self.assertEqual(d.xing2021_odp_roots("OVD1", "eq", "top", 1e3, 0.8), [])

    def test_gamma_conversions(self):
        g = d.xing2021_gamma_cd(8e9, 1.0, 200e9, 3.0)
        self.assertAlmostEqual(g, 8e9 / (4e-3 * 200e9 * 3.0))
        self.assertAlmostEqual(d.xing2021_Cd_from_gamma(g, 1.0, 200e9, 3.0), 8e9, delta=1e-3)
        gf = d.xing2021_gamma_Fy(7.2e6, 1.6e9, 3.0)
        self.assertAlmostEqual(gf, 7.2e6 / (9e-4 * 1.6e9 * 3.0))
        self.assertAlmostEqual(d.xing2021_Fy_from_gamma(gf, 1.6e9, 3.0), 7.2e6, delta=1e-6)

    def test_clough_penzien_psd(self):
        # at w = 0 the high-pass filter is zero; both factors positive elsewhere; S scales with S0
        self.assertEqual(d.xing2021_clough_penzien_psd(0.0), 0.0)
        a = d.xing2021_clough_penzien_psd(5.0, 1.0, 20.0, 0.8, 1.0, 0.742)
        self.assertGreater(a, 0.0)
        self.assertAlmostEqual(d.xing2021_clough_penzien_psd(5.0, 3.0, 20.0, 0.8, 1.0, 0.742), 3 * a)
        # hand value at w = wg = wf: soil factor (1 + 4 xi_g^2)/(4 xi_g^2), filter factor 1 S0/(4 xi_f^2)
        w = 7.0
        hand = (1 + 4 * 0.64) / (4 * 0.64) * 1.0 / (4 * 0.742 ** 2)
        self.assertAlmostEqual(d.xing2021_clough_penzien_psd(w, 1.0, w, 0.8, w, 0.742), hand, places=12)


if __name__ == "__main__":
    unittest.main()
